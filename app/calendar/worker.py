import asyncio
from contextlib import suppress
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
import logging
from typing import Any
from uuid import UUID

from sqlalchemy import or_, select, update
from sqlalchemy.ext.asyncio import AsyncEngine, async_sessionmaker

from app.calendar.google import CalendarError, GoogleCalendarAdapter, ORDER_PROPERTY
from app.db.models import CalendarJob, Order, OrderItem

logger = logging.getLogger(__name__)

MAX_ATTEMPTS = 5
RETRY_DELAYS = (
    timedelta(seconds=30),
    timedelta(minutes=2),
    timedelta(minutes=10),
    timedelta(minutes=30),
)


@dataclass(frozen=True)
class ClaimedJob:
    job_id: UUID
    order_id: UUID
    attempt_count: int
    event: dict[str, Any]


def _money(minor: int, currency: str) -> str:
    return f"{minor / 100:.2f} {currency}"


def build_calendar_event(order: Order, items: list[OrderItem]) -> dict[str, Any]:
    if order.requested_at is None or order.requested_at.tzinfo is None:
        raise CalendarError("invalid_requested_at", transient=False)
    lines = [
        f"Клиент: {order.customer_name}",
        f"Телефон: {order.phone}",
        f"Адрес: {order.address}",
        "Позиции:",
    ]
    for item in items:
        lines.append(
            f"- {item.name_snapshot} × {item.quantity}: "
            f"{_money(item.line_total_minor, order.currency)} "
            f"({_money(item.unit_price_minor, order.currency)} за единицу)"
        )
    lines.extend(
        [
            f"Subtotal: {_money(order.subtotal_minor, order.currency)}",
            f"Delivery fee: {_money(order.delivery_fee_minor, order.currency)}",
            f"Total: {_money(order.total_minor, order.currency)}",
        ]
    )
    start = order.requested_at
    return {
        "summary": f"Заказ № {order.id}",
        "description": "\n".join(lines),
        "start": {"dateTime": start.isoformat()},
        "end": {"dateTime": (start + timedelta(minutes=30)).isoformat()},
        "extendedProperties": {"private": {ORDER_PROPERTY: str(order.id)}},
    }


class CalendarWorker:
    def __init__(
        self,
        engine: AsyncEngine,
        adapter: GoogleCalendarAdapter,
        *,
        poll_interval_seconds: float = 5.0,
    ) -> None:
        self._sessions = async_sessionmaker(engine, expire_on_commit=False)
        self._adapter = adapter
        self._poll_interval = poll_interval_seconds
        self._stop = asyncio.Event()
        self._task: asyncio.Task[None] | None = None

    async def start(self) -> None:
        await self.recover_processing_jobs()
        self._task = asyncio.create_task(self._run(), name="calendar-worker")

    async def stop(self) -> None:
        self._stop.set()
        if self._task is not None:
            self._task.cancel()
            with suppress(asyncio.CancelledError):
                await self._task
        self._adapter.close()

    async def recover_processing_jobs(self) -> int:
        async with self._sessions() as session, session.begin():
            result = await session.execute(
                update(CalendarJob)
                .where(CalendarJob.status == "processing")
                .values(status="pending", next_attempt_at=datetime.now(UTC))
            )
            return int(result.rowcount or 0)

    async def process_once(self) -> bool:
        claimed = await self._claim_due_job()
        if claimed is None:
            return False
        try:
            result = await self._adapter.ensure_event(claimed.order_id, claimed.event)
        except CalendarError as exc:
            await self._record_failure(claimed, exc)
            return True
        try:
            await self._record_success(claimed, result.event_id)
        except Exception:
            logger.exception(
                "Calendar database finalization failed",
                extra={"error_code": "database_finalize_failed"},
            )
            await self._requeue_after_finalize_failure(claimed.job_id)
        return True

    async def _run(self) -> None:
        while not self._stop.is_set():
            try:
                processed = await self.process_once()
            except Exception as exc:
                logger.error(
                    "Calendar worker iteration failed",
                    extra={"exception_type": type(exc).__name__},
                )
                processed = False
            if not processed:
                try:
                    await asyncio.wait_for(
                        self._stop.wait(), timeout=self._poll_interval
                    )
                except TimeoutError:
                    pass

    async def _claim_due_job(self) -> ClaimedJob | None:
        now = datetime.now(UTC)
        async with self._sessions() as session, session.begin():
            job = await session.scalar(
                select(CalendarJob)
                .where(
                    CalendarJob.status == "pending",
                    or_(
                        CalendarJob.next_attempt_at.is_(None),
                        CalendarJob.next_attempt_at <= now,
                    ),
                )
                .order_by(
                    CalendarJob.next_attempt_at.asc().nullsfirst(), CalendarJob.id
                )
                .with_for_update(skip_locked=True)
                .limit(1)
            )
            if job is None:
                return None
            order = await session.get(Order, job.order_id)
            if order is None:
                job.status = "failed"
                job.last_error = "order_missing"
                job.next_attempt_at = None
                return None
            items = list(
                (
                    await session.scalars(
                        select(OrderItem)
                        .where(OrderItem.order_id == order.id)
                        .order_by(OrderItem.id)
                    )
                ).all()
            )
            try:
                event = build_calendar_event(order, items)
            except CalendarError as exc:
                job.status = "failed"
                job.last_error = exc.code
                job.next_attempt_at = None
                return None
            job.status = "processing"
            job.attempt_count += 1
            job.next_attempt_at = None
            job.last_error = None
            await session.flush()
            return ClaimedJob(job.id, order.id, job.attempt_count, event)

    async def _record_success(self, claimed: ClaimedJob, event_id: str) -> None:
        async with self._sessions() as session, session.begin():
            job = await session.scalar(
                select(CalendarJob)
                .where(CalendarJob.id == claimed.job_id)
                .with_for_update()
            )
            order = await session.scalar(
                select(Order).where(Order.id == claimed.order_id).with_for_update()
            )
            if job is None or order is None or job.status != "processing":
                raise RuntimeError("calendar_job_state_changed")
            order.calendar_event_id = event_id
            order.status = "placed"
            job.status = "succeeded"
            job.next_attempt_at = None
            job.last_error = None

    async def _record_failure(self, claimed: ClaimedJob, error: CalendarError) -> None:
        async with self._sessions() as session, session.begin():
            job = await session.scalar(
                select(CalendarJob)
                .where(CalendarJob.id == claimed.job_id)
                .with_for_update()
            )
            if job is None or job.status != "processing":
                return
            job.last_error = error.code[:200]
            if not error.transient or claimed.attempt_count >= MAX_ATTEMPTS:
                job.status = "failed"
                job.next_attempt_at = None
                return
            job.status = "pending"
            job.next_attempt_at = (
                datetime.now(UTC) + RETRY_DELAYS[claimed.attempt_count - 1]
            )

    async def _requeue_after_finalize_failure(self, job_id: UUID) -> None:
        try:
            async with self._sessions() as session, session.begin():
                await session.execute(
                    update(CalendarJob)
                    .where(
                        CalendarJob.id == job_id,
                        CalendarJob.status == "processing",
                    )
                    .values(status="pending", next_attempt_at=datetime.now(UTC))
                )
        except Exception:
            logger.error(
                "Calendar job remains recoverable after database failure",
                extra={"error_code": "database_requeue_failed"},
            )
