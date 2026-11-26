import argparse
import asyncio
from uuid import UUID

from app.calendar.retry import retry_failed_calendar_job
from app.core.config import get_settings
from app.db.session import create_engine


def _arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Schedule a failed Calendar job for a new bounded retry cycle."
    )
    parser.add_argument("order_id", type=UUID, help="Exact durable order UUID")
    return parser.parse_args()


async def _run(order_id: UUID) -> int:
    settings = get_settings()
    engine = create_engine(settings.database_url)
    try:
        outcome = await retry_failed_calendar_job(engine, order_id)
    finally:
        await engine.dispose()
    messages = {
        "scheduled": "Calendar retry scheduled.",
        "order_not_found": "Order not found.",
        "job_not_found": "Calendar job not found.",
        "job_not_failed": "Calendar job is not failed; no changes made.",
    }
    print(messages[outcome])
    return 0 if outcome == "scheduled" else 1


def main() -> None:
    args = _arguments()
    raise SystemExit(asyncio.run(_run(args.order_id)))


if __name__ == "__main__":
    main()
