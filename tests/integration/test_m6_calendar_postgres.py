import os
from datetime import UTC, datetime, timedelta
from urllib.parse import urlparse
from uuid import uuid4

import pytest
from sqlalchemy import delete, func, select, update
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.calendar.google import CalendarError, CalendarEventResult, event_id_for_order
from app.calendar.retry import retry_failed_calendar_job
from app.calendar.worker import CalendarWorker
from app.db.models import CalendarJob, MenuItem, Order, OrderItem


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


class _Adapter:
    def __init__(self, errors: list[CalendarError] | None = None) -> None:
        self.errors = list(errors or [])
        self.calls: list[tuple] = []
        self.closed = False

    async def ensure_event(self, order_id, event):
        self.calls.append((order_id, event))
        if self.errors:
            raise self.errors.pop(0)
        return CalendarEventResult(event_id_for_order(order_id))

    def close(self) -> None:
        self.closed = True


class _FailFinalizeOnceWorker(CalendarWorker):
    def __init__(self, *args, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        self.failed = False

    async def _record_success(self, claimed, event_id):
        if not self.failed:
            self.failed = True
            raise RuntimeError("synthetic database finalization failure")
        await super()._record_success(claimed, event_id)


async def _create_order(sessions, marker: str):
    item_id = uuid4()
    order_id = uuid4()
    job_id = uuid4()
    requested_at = datetime(2026, 12, 2, 18, 0, tzinfo=UTC)
    async with sessions() as session, session.begin():
        session.add(
            MenuItem(
                id=item_id,
                source_row_id=f"calendar-{marker}-{order_id}",
                name="Synthetic dish",
                description="Synthetic",
                ingredients=[],
                allergens=[],
                dietary_tags=[],
                category="test",
                price_minor=1000,
                currency="EUR",
                available=True,
            )
        )
        session.add(
            Order(
                id=order_id,
                telegram_user_id=101,
                customer_name="Synthetic Customer",
                phone="+34000000000",
                address="Synthetic Address 1",
                requested_at=requested_at,
                subtotal_minor=2000,
                delivery_fee_minor=350,
                total_minor=2350,
                currency="EUR",
                status="calendar_pending",
                confirmation_key=f"calendar-{marker}-{order_id}",
            )
        )
        await session.flush()
        session.add(
            OrderItem(
                id=uuid4(),
                order_id=order_id,
                menu_item_id=item_id,
                quantity=2,
                unit_price_minor=1000,
                line_total_minor=2000,
                name_snapshot="Synthetic dish",
            )
        )
        session.add(
            CalendarJob(
                id=job_id,
                order_id=order_id,
                attempt_count=0,
                status="pending",
            )
        )
    return order_id, job_id, item_id


async def _state(sessions, order_id):
    async with sessions() as session:
        order = await session.get(Order, order_id)
        job = await session.scalar(
            select(CalendarJob).where(CalendarJob.order_id == order_id)
        )
        return (
            order.status,
            order.calendar_event_id,
            job.status,
            job.attempt_count,
            job.next_attempt_at,
            job.last_error,
        )


@pytest.mark.integration
async def test_calendar_worker_retry_recovery_and_manual_retry_postgres() -> None:
    engine = create_async_engine(_database_url())
    sessions = async_sessionmaker(engine, expire_on_commit=False)
    marker = uuid4().hex
    created: list[tuple] = []
    try:
        success = await _create_order(sessions, marker)
        created.append(success)
        adapter = _Adapter()
        worker = CalendarWorker(engine, adapter)
        assert await worker.process_once() is True
        state = await _state(sessions, success[0])
        assert state[:4] == (
            "placed",
            event_id_for_order(success[0]),
            "succeeded",
            1,
        )
        assert await worker.process_once() is False
        assert len(adapter.calls) == 1

        transient = await _create_order(sessions, marker)
        created.append(transient)
        adapter = _Adapter([CalendarError("network_error", transient=True)])
        worker = CalendarWorker(engine, adapter)
        before = datetime.now(UTC)
        assert await worker.process_once() is True
        state = await _state(sessions, transient[0])
        assert state[0] == "calendar_pending"
        assert state[2:4] == ("pending", 1)
        assert (
            before + timedelta(seconds=29)
            <= state[4]
            <= datetime.now(UTC) + timedelta(seconds=31)
        )
        assert state[5] == "network_error"

        permanent = await _create_order(sessions, marker)
        created.append(permanent)
        adapter = _Adapter([CalendarError("google_permission_denied", transient=False)])
        assert await CalendarWorker(engine, adapter).process_once() is True
        state = await _state(sessions, permanent[0])
        assert state[0] == "calendar_pending"
        assert state[2:] == ("failed", 1, None, "google_permission_denied")

        exhausted = await _create_order(sessions, marker)
        created.append(exhausted)
        async with sessions() as session, session.begin():
            await session.execute(
                update(CalendarJob)
                .where(CalendarJob.order_id == exhausted[0])
                .values(attempt_count=4)
            )
        adapter = _Adapter([CalendarError("google_http_500", transient=True)])
        assert await CalendarWorker(engine, adapter).process_once() is True
        state = await _state(sessions, exhausted[0])
        assert state[2:] == ("failed", 5, None, "google_http_500")

        recovering = await _create_order(sessions, marker)
        created.append(recovering)
        async with sessions() as session, session.begin():
            await session.execute(
                update(CalendarJob)
                .where(CalendarJob.order_id == recovering[0])
                .values(status="processing", attempt_count=1)
            )
        worker = CalendarWorker(engine, _Adapter())
        assert await worker.recover_processing_jobs() == 1
        assert (await _state(sessions, recovering[0]))[2] == "pending"
        assert await worker.process_once() is True
        assert (await _state(sessions, recovering[0]))[2] == "succeeded"

        finalize = await _create_order(sessions, marker)
        created.append(finalize)
        async with sessions() as session, session.begin():
            await session.execute(
                update(CalendarJob)
                .where(CalendarJob.order_id == finalize[0])
                .values(attempt_count=4)
            )
        adapter = _Adapter()
        worker = _FailFinalizeOnceWorker(engine, adapter)
        assert await worker.process_once() is True
        assert (await _state(sessions, finalize[0]))[2] == "pending"
        assert await worker.process_once() is True
        state = await _state(sessions, finalize[0])
        assert state[0:4] == (
            "placed",
            event_id_for_order(finalize[0]),
            "succeeded",
            6,
        )
        assert len(adapter.calls) == 2
        assert all(call[0] == finalize[0] for call in adapter.calls)

        async with sessions() as session:
            jobs_before = await session.scalar(
                select(func.count()).select_from(CalendarJob)
            )
        assert await retry_failed_calendar_job(engine, permanent[0]) == "scheduled"
        state = await _state(sessions, permanent[0])
        assert state[2] == "pending"
        assert state[3] == 0
        assert state[5] is None
        async with sessions() as session:
            jobs_after = await session.scalar(
                select(func.count()).select_from(CalendarJob)
            )
        assert jobs_after == jobs_before
        assert await retry_failed_calendar_job(engine, success[0]) == "job_not_failed"
        assert await retry_failed_calendar_job(engine, uuid4()) == "order_not_found"
    finally:
        order_ids = [row[0] for row in created]
        item_ids = [row[2] for row in created]
        if order_ids:
            async with sessions() as session, session.begin():
                await session.execute(
                    delete(CalendarJob).where(CalendarJob.order_id.in_(order_ids))
                )
                await session.execute(
                    delete(OrderItem).where(OrderItem.order_id.in_(order_ids))
                )
                await session.execute(delete(Order).where(Order.id.in_(order_ids)))
                await session.execute(delete(MenuItem).where(MenuItem.id.in_(item_ids)))
        await engine.dispose()
