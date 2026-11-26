from datetime import UTC, datetime
from typing import Literal
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncEngine, async_sessionmaker

from app.db.models import CalendarJob, Order


async def retry_failed_calendar_job(
    engine: AsyncEngine, order_id: UUID
) -> Literal["scheduled", "order_not_found", "job_not_found", "job_not_failed"]:
    sessions = async_sessionmaker(engine, expire_on_commit=False)
    async with sessions() as session, session.begin():
        order = await session.get(Order, order_id)
        if order is None:
            return "order_not_found"
        job = await session.scalar(
            select(CalendarJob)
            .where(CalendarJob.order_id == order_id)
            .with_for_update()
        )
        if job is None:
            return "job_not_found"
        if job.status != "failed":
            return "job_not_failed"
        job.status = "pending"
        job.attempt_count = 0
        job.next_attempt_at = datetime.now(UTC)
        job.last_error = None
        return "scheduled"
