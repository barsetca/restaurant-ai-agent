import os
from datetime import datetime
from urllib.parse import urlparse
from uuid import UUID, uuid4

import pytest
from sqlalchemy import delete, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.db.models import CalendarJob, MenuItem, Order, OrderItem, RestaurantSetting
from app.orders.contracts import ConfirmedOrder
from app.orders.delivery_slots import nearest_delivery_slot
from app.orders.placement import OrderPlacementService
from app.orders.settings import (
    DELIVERY_FEE_KEY,
    delivery_settings_from_values,
)
from scripts.seed_settings import DEV_RESTAURANT_SETTINGS


def _database_url() -> str:
    url = os.getenv("TEST_DATABASE_URL", "")
    if not url:
        pytest.skip("TEST_DATABASE_URL is not set")
    database_name = urlparse(
        url.replace("postgresql+asyncpg", "postgresql")
    ).path.lower()
    if "test" not in database_name:
        pytest.fail("TEST_DATABASE_URL must use a database containing 'test'")
    return url


def _snapshot(
    item_id: UUID, item_name: str, requested_at: datetime, key: str
) -> ConfirmedOrder:
    return ConfirmedOrder(
        items=[
            {
                "dish_id": str(item_id),
                "name": item_name,
                "quantity": 2,
                "unit_price_minor": 1000,
                "line_total_minor": 2000,
            }
        ],
        subtotal_minor=2000,
        delivery_fee_minor=350,
        total_minor=2350,
        draft_revision=4,
        fingerprint="a" * 64,
        customer_name="Иван Тестов",
        phone="+34600000001",
        address="Calle Sintética 10",
        requested_at=requested_at.isoformat(),
        confirmation_key=key,
        confirmed_at=datetime.now().astimezone().isoformat(),
    )


class _FailAfterFlushPlacement(OrderPlacementService):
    async def _validate_and_insert(self, *args, **kwargs):
        await super()._validate_and_insert(*args, **kwargs)
        raise RuntimeError("synthetic pre-commit failure")


@pytest.mark.integration
async def test_m6_placement_transaction_idempotency_and_reconciliation(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    database_url = _database_url()
    engine = create_async_engine(database_url)
    sessions = async_sessionmaker(engine, expire_on_commit=False)
    marker = uuid4().hex
    item_id = uuid4()
    item_name = f"M6 synthetic dish {marker[:8]}"
    setting_values = {DELIVERY_FEE_KEY: "350", **DEV_RESTAURANT_SETTINGS}
    delivery = delivery_settings_from_values(setting_values)
    now = datetime.now(delivery.timezone)
    requested_at = nearest_delivery_slot(now, delivery)
    if requested_at is None:
        pytest.fail("synthetic delivery schedule has no available slot")

    async with sessions() as session, session.begin():
        session.add(
            MenuItem(
                id=item_id,
                source_row_id=f"m6-test-{marker}",
                name=item_name,
                description="Synthetic placement fixture",
                ingredients=["test"],
                allergens=[],
                dietary_tags=[],
                category="test",
                price_minor=1000,
                currency="EUR",
                available=True,
            )
        )
        for key, value in setting_values.items():
            await session.merge(RestaurantSetting(key=key, value=value))

    snapshot = _snapshot(item_id, item_name, requested_at, marker)
    service = OrderPlacementService(engine)
    changed_key = uuid4().hex
    fee_key = uuid4().hex
    unavailable_key = uuid4().hex
    invalid_slot_key = uuid4().hex
    rollback_key = uuid4().hex
    ambiguous_key = uuid4().hex
    sequence_keys = [uuid4().hex for _ in range(6)]
    try:
        before = await _counts(sessions, marker)
        assert before == (0, 0, 0)

        placed = await service.place(snapshot, telegram_user_id=101, now=now)
        assert placed.outcome == "placed"
        assert placed.order_id is not None
        assert await _counts(sessions, marker) == (1, 1, 1)

        repeated = await service.place(snapshot, telegram_user_id=101, now=now)
        assert repeated == placed
        assert await _counts(sessions, marker) == (1, 1, 1)
        assert (
            await service.place(snapshot, telegram_user_id=202, now=now)
        ).outcome == "ownership_mismatch"

        async with sessions() as session, session.begin():
            await session.execute(
                update(MenuItem).where(MenuItem.id == item_id).values(price_minor=1500)
            )
        historical = await service.place(snapshot, telegram_user_id=101, now=now)
        assert historical.outcome == "placed"
        async with sessions() as session:
            persisted_price = await session.scalar(
                select(OrderItem.unit_price_minor).where(
                    OrderItem.order_id == placed.order_id
                )
            )
        assert persisted_price == 1000

        changed = snapshot.model_copy(update={"confirmation_key": changed_key})
        assert (
            await service.place(changed, telegram_user_id=101, now=now)
        ).outcome == "reconfirmation_required"
        assert await _counts(sessions, changed_key) == (0, 0, 0)

        async with sessions() as session, session.begin():
            await session.execute(
                update(MenuItem).where(MenuItem.id == item_id).values(price_minor=1000)
            )
            await session.execute(
                update(RestaurantSetting)
                .where(RestaurantSetting.key == DELIVERY_FEE_KEY)
                .values(value="400")
            )
        fee_changed = snapshot.model_copy(update={"confirmation_key": fee_key})
        assert (
            await service.place(fee_changed, telegram_user_id=101, now=now)
        ).outcome == "reconfirmation_required"
        assert await _counts(sessions, fee_key) == (0, 0, 0)

        async with sessions() as session, session.begin():
            await session.execute(
                update(RestaurantSetting)
                .where(RestaurantSetting.key == DELIVERY_FEE_KEY)
                .values(value="350")
            )
            await session.execute(
                update(MenuItem).where(MenuItem.id == item_id).values(available=False)
            )
        unavailable = snapshot.model_copy(update={"confirmation_key": unavailable_key})
        assert (
            await service.place(unavailable, telegram_user_id=101, now=now)
        ).outcome == "item_unavailable"
        assert await _counts(sessions, unavailable_key) == (0, 0, 0)

        async with sessions() as session, session.begin():
            await session.execute(
                update(MenuItem).where(MenuItem.id == item_id).values(available=True)
            )
        invalid_slot = snapshot.model_copy(
            update={
                "confirmation_key": invalid_slot_key,
                "requested_at": now.isoformat(),
            }
        )
        assert (
            await service.place(invalid_slot, telegram_user_id=101, now=now)
        ).outcome == "delivery_slot_invalid"
        assert await _counts(sessions, invalid_slot_key) == (0, 0, 0)

        rollback_snapshot = snapshot.model_copy(
            update={"confirmation_key": rollback_key}
        )
        failed = await _FailAfterFlushPlacement(engine).place(
            rollback_snapshot, telegram_user_id=101, now=now
        )
        assert failed.outcome == "retryable_failure"
        assert await _counts(sessions, rollback_key) == (0, 0, 0)

        ambiguous_snapshot = snapshot.model_copy(
            update={"confirmation_key": ambiguous_key}
        )
        original_commit = AsyncSession.commit
        raised = False

        async def committed_then_disconnected(session: AsyncSession) -> None:
            nonlocal raised
            await original_commit(session)
            if not raised:
                raised = True
                raise ConnectionError("synthetic ambiguous commit outcome")

        monkeypatch.setattr(AsyncSession, "commit", committed_then_disconnected)
        reconciled = await service.place(
            ambiguous_snapshot, telegram_user_id=101, now=now
        )
        assert reconciled.outcome == "placed"
        assert await _counts(sessions, ambiguous_key) == (1, 1, 1)

        for key in sequence_keys:
            sequenced = await service.place(
                snapshot.model_copy(update={"confirmation_key": key}),
                telegram_user_id=101,
                now=now,
            )
            assert sequenced.outcome == "placed"
        sequence_counts = [await _counts(sessions, key) for key in sequence_keys]
        assert all(count == (1, 1, 1) for count in sequence_counts)
    finally:
        monkeypatch.undo()
        async with sessions() as session, session.begin():
            order_ids = select(Order.id).where(
                Order.confirmation_key.in_(
                    [
                        marker,
                        changed_key,
                        fee_key,
                        unavailable_key,
                        invalid_slot_key,
                        rollback_key,
                        ambiguous_key,
                        *sequence_keys,
                    ]
                )
            )
            await session.execute(
                delete(CalendarJob).where(CalendarJob.order_id.in_(order_ids))
            )
            await session.execute(
                delete(OrderItem).where(OrderItem.order_id.in_(order_ids))
            )
            await session.execute(delete(Order).where(Order.id.in_(order_ids)))
            await session.execute(delete(MenuItem).where(MenuItem.id == item_id))
        await engine.dispose()


async def _counts(
    sessions: async_sessionmaker[AsyncSession], confirmation_key: str
) -> tuple[int, int, int]:
    async with sessions() as session:
        order_id = await session.scalar(
            select(Order.id).where(Order.confirmation_key == confirmation_key)
        )
        if order_id is None:
            return 0, 0, 0
        return (
            int(
                await session.scalar(
                    select(func.count()).select_from(Order).where(Order.id == order_id)
                )
                or 0
            ),
            int(
                await session.scalar(
                    select(func.count())
                    .select_from(OrderItem)
                    .where(OrderItem.order_id == order_id)
                )
                or 0
            ),
            int(
                await session.scalar(
                    select(func.count())
                    .select_from(CalendarJob)
                    .where(CalendarJob.order_id == order_id)
                )
                or 0
            ),
        )
