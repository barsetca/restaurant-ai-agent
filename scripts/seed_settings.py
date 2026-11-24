import asyncio
import json
import logging

from sqlalchemy import func, select, text
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncEngine, async_sessionmaker

from app.core.config import get_settings
from app.core.logging import configure_logging
from app.db.models import RestaurantSetting
from app.db.session import create_engine

logger = logging.getLogger(__name__)

SEED_ADVISORY_LOCK_KEY = 7_041_503_202_611_19
DEV_DELIVERY_SCHEDULE = {
    "monday": [["12:00", "16:00"], ["18:00", "22:00"]],
    "tuesday": [["12:00", "16:00"], ["18:00", "22:00"]],
    "wednesday": [["12:00", "16:00"], ["18:00", "22:00"]],
    "thursday": [["12:00", "16:00"], ["18:00", "22:00"]],
    "friday": [["12:00", "16:00"], ["18:00", "23:00"]],
    "saturday": [["13:00", "23:00"]],
    "sunday": [],
}
DEV_RESTAURANT_SETTINGS = {
    "restaurant_timezone": "Europe/Madrid",
    "delivery_schedule": json.dumps(
        DEV_DELIVERY_SCHEDULE, ensure_ascii=False, separators=(",", ":")
    ),
    "delivery_slot_step_minutes": "30",
    "delivery_min_lead_minutes": "60",
    "delivery_booking_horizon_days": "7",
}


async def seed_settings(engine: AsyncEngine) -> dict[str, int | str]:
    sessions = async_sessionmaker(engine, expire_on_commit=False)
    async with sessions() as session, session.begin():
        await session.execute(
            text("SELECT pg_advisory_xact_lock(:key)"),
            {"key": SEED_ADVISORY_LOCK_KEY},
        )
        existing = await session.scalar(
            select(func.count())
            .select_from(RestaurantSetting)
            .where(RestaurantSetting.key.in_(DEV_RESTAURANT_SETTINGS))
        )
        statement = insert(RestaurantSetting).values(
            [
                {"key": key, "value": value}
                for key, value in DEV_RESTAURANT_SETTINGS.items()
            ]
        )
        await session.execute(statement.on_conflict_do_nothing(index_elements=["key"]))
    return {
        "status": "ok",
        "dataset": "development_restaurant_settings",
        "created": len(DEV_RESTAURANT_SETTINGS) - int(existing or 0),
        "preserved": int(existing or 0),
        "total": len(DEV_RESTAURANT_SETTINGS),
    }


async def _run() -> int:
    settings = get_settings()
    configure_logging(settings.log_level)
    engine = create_engine(settings.database_url)
    try:
        result = await seed_settings(engine)
        print(json.dumps(result, ensure_ascii=False, sort_keys=True))
        return 0
    except Exception:
        logger.error("Development restaurant settings seed failed")
        print(
            json.dumps(
                {
                    "status": "error",
                    "message": "Development settings seed failed; check database readiness.",
                },
                ensure_ascii=False,
            )
        )
        return 1
    finally:
        await engine.dispose()


def main() -> int:
    return asyncio.run(_run())


if __name__ == "__main__":
    raise SystemExit(main())
