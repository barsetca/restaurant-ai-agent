import logging
from dataclasses import dataclass
from datetime import datetime
from typing import Literal
from uuid import UUID, uuid4

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

from app.db.models import CalendarJob, MenuItem, Order, OrderItem, RestaurantSetting
from app.orders.contracts import ConfirmedOrder
from app.orders.delivery_slots import is_delivery_slot_available
from app.orders.settings import (
    DELIVERY_SETTING_KEYS,
    OrderSettingsError,
    delivery_fee_from_values,
    delivery_settings_from_values,
)

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class PlacementResult:
    outcome: Literal[
        "placed",
        "reconfirmation_required",
        "item_unavailable",
        "delivery_slot_invalid",
        "retryable_failure",
        "unknown",
        "ownership_mismatch",
        "snapshot_mismatch",
    ]
    order_id: UUID | None = None
    current_items: tuple[dict[str, object], ...] = ()
    delivery_fee_minor: int | None = None


class _ValidationStop(Exception):
    def __init__(self, result: PlacementResult) -> None:
        self.result = result


class OrderPlacementService:
    """Atomically validate and persist one confirmed checkout snapshot."""

    def __init__(self, engine: AsyncEngine) -> None:
        self._sessions = async_sessionmaker(engine, expire_on_commit=False)

    async def place(
        self,
        snapshot: ConfirmedOrder,
        *,
        telegram_user_id: int,
        now: datetime,
    ) -> PlacementResult:
        existing = await self._reconcile(snapshot, telegram_user_id)
        if existing is not None:
            return existing

        session = self._sessions()
        commit_started = False
        try:
            async with session:
                await session.begin()
                await session.execute(
                    text("SET TRANSACTION ISOLATION LEVEL SERIALIZABLE")
                )
                result = await self._validate_and_insert(
                    session, snapshot, telegram_user_id=telegram_user_id, now=now
                )
                commit_started = True
                await session.commit()
                return result
        except _ValidationStop as stop:
            await session.rollback()
            return stop.result
        except Exception as exc:
            try:
                await session.rollback()
            except Exception:
                pass
            reconciled = await self._reconcile_after_failure(snapshot, telegram_user_id)
            if reconciled is not None:
                return reconciled
            logger.error(
                "Durable order placement failed",
                extra={
                    "exception_type": type(exc).__name__,
                    "commit_started": commit_started,
                },
            )
            return PlacementResult("unknown" if commit_started else "retryable_failure")

    async def _validate_and_insert(
        self,
        session: AsyncSession,
        snapshot: ConfirmedOrder,
        *,
        telegram_user_id: int,
        now: datetime,
    ) -> PlacementResult:
        expected_ids = [UUID(str(item["dish_id"])) for item in snapshot.items]
        rows = (
            (
                await session.execute(
                    select(MenuItem)
                    .where(MenuItem.id.in_(expected_ids))
                    .with_for_update(read=True)
                )
            )
            .scalars()
            .all()
        )
        by_id = {row.id: row for row in rows}
        current_items: list[dict[str, object]] = []
        for expected in snapshot.items:
            dish_id = UUID(str(expected["dish_id"]))
            row = by_id.get(dish_id)
            if row is None or not row.available:
                raise _ValidationStop(PlacementResult("item_unavailable"))
            quantity = int(expected["quantity"])
            current_items.append(
                {
                    "dish_id": str(row.id),
                    "name": row.name,
                    "quantity": quantity,
                    "unit_price_minor": row.price_minor,
                    "line_total_minor": row.price_minor * quantity,
                }
            )

        setting_rows = await session.execute(
            select(RestaurantSetting.key, RestaurantSetting.value)
            .where(RestaurantSetting.key.in_(DELIVERY_SETTING_KEYS))
            .with_for_update(read=True)
        )
        values = dict(setting_rows.tuples().all())
        try:
            delivery_fee = delivery_fee_from_values(values)
            delivery = delivery_settings_from_values(values)
        except OrderSettingsError:
            raise _ValidationStop(PlacementResult("retryable_failure")) from None
        if not is_delivery_slot_available(snapshot.requested_at, now, delivery):
            raise _ValidationStop(PlacementResult("delivery_slot_invalid"))

        subtotal = sum(int(item["line_total_minor"]) for item in current_items)
        current_total = subtotal + delivery_fee
        if (
            tuple(current_items) != tuple(snapshot.items)
            or subtotal != snapshot.subtotal_minor
            or delivery_fee != snapshot.delivery_fee_minor
            or current_total != snapshot.total_minor
        ):
            raise _ValidationStop(
                PlacementResult(
                    "reconfirmation_required",
                    current_items=tuple(current_items),
                    delivery_fee_minor=delivery_fee,
                )
            )

        order_id = uuid4()
        requested_at = datetime.fromisoformat(snapshot.requested_at or "")
        session.add(
            Order(
                id=order_id,
                telegram_user_id=telegram_user_id,
                customer_name=snapshot.customer_name,
                phone=snapshot.phone,
                address=snapshot.address,
                requested_at=requested_at,
                subtotal_minor=snapshot.subtotal_minor,
                delivery_fee_minor=snapshot.delivery_fee_minor,
                total_minor=snapshot.total_minor,
                currency="EUR",
                status="calendar_pending",
                confirmation_key=snapshot.confirmation_key,
            )
        )
        await session.flush()
        for item in current_items:
            session.add(
                OrderItem(
                    id=uuid4(),
                    order_id=order_id,
                    menu_item_id=UUID(str(item["dish_id"])),
                    quantity=int(item["quantity"]),
                    unit_price_minor=int(item["unit_price_minor"]),
                    line_total_minor=int(item["line_total_minor"]),
                    name_snapshot=str(item["name"]),
                )
            )
        session.add(
            CalendarJob(
                id=uuid4(),
                order_id=order_id,
                attempt_count=0,
                status="pending",
            )
        )
        await session.flush()
        return PlacementResult("placed", order_id=order_id)

    async def _reconcile_after_failure(
        self, snapshot: ConfirmedOrder, telegram_user_id: int
    ) -> PlacementResult | None:
        try:
            result = await self._reconcile(snapshot, telegram_user_id)
        except Exception as exc:
            logger.warning(
                "Durable order reconciliation unavailable",
                extra={"exception_type": type(exc).__name__},
            )
            return PlacementResult("unknown")
        return result

    async def _reconcile(
        self, snapshot: ConfirmedOrder, telegram_user_id: int
    ) -> PlacementResult | None:
        async with self._sessions() as session:
            order = await session.scalar(
                select(Order).where(Order.confirmation_key == snapshot.confirmation_key)
            )
            if order is None:
                return None
            if order.telegram_user_id != telegram_user_id:
                return PlacementResult("ownership_mismatch")
            items = (
                (
                    await session.execute(
                        select(OrderItem)
                        .where(OrderItem.order_id == order.id)
                        .order_by(OrderItem.id)
                    )
                )
                .scalars()
                .all()
            )
            expected = sorted(
                (
                    str(item["dish_id"]),
                    str(item["name"]),
                    int(item["quantity"]),
                    int(item["unit_price_minor"]),
                    int(item["line_total_minor"]),
                )
                for item in snapshot.items
            )
            actual = sorted(
                (
                    str(item.menu_item_id),
                    item.name_snapshot,
                    item.quantity,
                    item.unit_price_minor,
                    item.line_total_minor,
                )
                for item in items
            )
            snapshot_requested = (
                datetime.fromisoformat(snapshot.requested_at)
                if snapshot.requested_at is not None
                else None
            )
            matches = (
                order.customer_name == snapshot.customer_name
                and order.phone == snapshot.phone
                and order.address == snapshot.address
                and order.requested_at == snapshot_requested
                and order.subtotal_minor == snapshot.subtotal_minor
                and order.delivery_fee_minor == snapshot.delivery_fee_minor
                and order.total_minor == snapshot.total_minor
                and order.currency == snapshot.currency
                and actual == expected
            )
            if not matches:
                return PlacementResult("snapshot_mismatch")
            return PlacementResult("placed", order_id=order.id)
