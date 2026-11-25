import asyncio
import json
import logging
import os
from uuid import UUID

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncEngine, async_sessionmaker

from app.core.config import get_settings
from app.core.logging import configure_logging
from app.db.models import MenuItem
from app.db.session import create_engine

logger = logging.getLogger(__name__)

DEV_DISH_IMAGES = {
    UUID("4368ecde-06b7-5bda-bae2-cc632f366708"): "dishes/bruschetta_tomatoes.jpg",
    UUID("91b016b7-d794-52a9-961d-d151925584ac"): "dishes/baked_camembert.jpg",
    UUID("6eaca0e0-8e8c-5787-a4ca-f7f6ba14415e"): "dishes/garlic_shrimp.jpg",
    UUID("3877421c-e545-5f1b-b931-24129f918135"): "dishes/greek_salad.jpg",
    UUID("99dd84d6-1be4-5699-8033-ca756e5c6375"): "dishes/warm_chicken_salad.jpg",
    UUID("310b59ea-56f9-5283-95bf-02a8cf1490a5"): "dishes/roasted_beet_salad.jpg",
    UUID("ff8fae76-8f8e-560d-8383-18f68d09d40c"): "dishes/beef_stroganoff_mash.jpg",
    UUID("dfab0d9e-ecd2-5c2c-9cd6-c27917e9906c"): "dishes/salmon_vegetables.jpg",
    UUID("1db38644-43ac-5e1a-b05c-2d682cbb9543"): "dishes/forest_mushroom_risotto.jpg",
    UUID("02a3676c-2c7e-5325-b47b-770347a9a0a1"): "dishes/ratatouille_couscous.jpg",
    UUID("b4ff81ab-64ae-5e4b-8d9f-2c0b977eaafe"): "dishes/duck_leg_orange.jpg",
    UUID("0a471e01-5ddf-5b25-89b8-4099a98c0032"): "dishes/tiramisu.jpg",
    UUID("f015e218-adf8-5936-963f-57a61b83204f"): "dishes/panna_cotta_berries.png",
    UUID("54875b8a-6563-56a0-b2a6-ae4f60126766"): "dishes/homemade_lemonade.jpg",
    UUID("78c2aa31-eb0e-5b6e-91ef-de83dfeeb27b"): "dishes/espresso.png",
}


def require_explicit_development_environment() -> None:
    if os.environ.get("APP_ENV") != "development":
        raise RuntimeError("APP_ENV=development must be set explicitly")


async def seed_dish_images(engine: AsyncEngine) -> dict[str, int | str]:
    require_explicit_development_environment()
    sessions = async_sessionmaker(engine, expire_on_commit=False)
    expected_ids = tuple(DEV_DISH_IMAGES)
    async with sessions() as session, session.begin():
        found = set(
            (
                await session.scalars(
                    select(MenuItem.id).where(MenuItem.id.in_(expected_ids))
                )
            ).all()
        )
        if set(expected_ids) - found:
            raise RuntimeError(
                "All 15 development menu dishes must exist; no records were changed"
            )
        for dish_id, image_path in DEV_DISH_IMAGES.items():
            await session.execute(
                update(MenuItem)
                .where(MenuItem.id == dish_id)
                .values(image_path=image_path)
            )
    return {
        "status": "ok",
        "dataset": "development_dish_images",
        "updated": len(DEV_DISH_IMAGES),
    }


async def _run() -> int:
    try:
        require_explicit_development_environment()
    except RuntimeError as exc:
        print(json.dumps({"status": "error", "message": str(exc)}))
        return 1
    settings = get_settings()
    configure_logging(settings.log_level)
    engine = create_engine(settings.database_url)
    try:
        print(
            json.dumps(
                await seed_dish_images(engine), ensure_ascii=False, sort_keys=True
            )
        )
        return 0
    except Exception:
        logger.error("Development dish image seed failed")
        print(
            json.dumps(
                {
                    "status": "error",
                    "message": (
                        "Development dish image seed failed; verify the target "
                        "database and menu seed."
                    ),
                }
            )
        )
        return 1
    finally:
        await engine.dispose()


def main() -> int:
    return asyncio.run(_run())


if __name__ == "__main__":
    raise SystemExit(main())
