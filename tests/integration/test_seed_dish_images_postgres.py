import os
from urllib.parse import urlparse
from uuid import uuid4

import pytest
from sqlalchemy import delete, func, select, update
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.db.models import MenuItem
from scripts.seed_dish_images import DEV_DISH_IMAGES, seed_dish_images
from scripts.seed_menu import DEV_MENU_ITEMS, seed_menu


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


def _non_media_values(item: MenuItem) -> tuple[object, ...]:
    return (
        item.source_row_id,
        item.name,
        item.description,
        tuple(item.ingredients),
        tuple(item.allergens),
        tuple(item.dietary_tags),
        item.category,
        item.price_minor,
        item.currency,
        item.available,
    )


@pytest.mark.integration
async def test_image_seed_is_idempotent_path_only_and_rolls_back(monkeypatch) -> None:
    monkeypatch.setenv("APP_ENV", "development")
    engine = create_async_engine(_database_url())
    sessions = async_sessionmaker(engine, expire_on_commit=False)
    owned_ids = tuple(DEV_DISH_IMAGES)
    unrelated_id = uuid4()
    try:
        await seed_menu(engine)
        async with sessions() as session, session.begin():
            session.add(
                MenuItem(
                    id=unrelated_id,
                    source_row_id=f"image-seed-test-{unrelated_id.hex}",
                    name="Unrelated synthetic dish",
                    description="Must not change",
                    ingredients=["synthetic"],
                    allergens=[],
                    dietary_tags=[],
                    category="test",
                    price_minor=1,
                    currency="EUR",
                    available=True,
                    image_path="dishes/unrelated.jpg",
                )
            )
        async with sessions() as session:
            before_count = await session.scalar(
                select(func.count()).select_from(MenuItem)
            )
            before_items = {
                item.id: _non_media_values(item)
                for item in (
                    await session.scalars(
                        select(MenuItem).where(MenuItem.id.in_(owned_ids))
                    )
                ).all()
            }

        first = await seed_dish_images(engine)
        second = await seed_dish_images(engine)
        assert (
            first
            == second
            == {
                "status": "ok",
                "dataset": "development_dish_images",
                "updated": 15,
            }
        )
        async with sessions() as session:
            after_count = await session.scalar(
                select(func.count()).select_from(MenuItem)
            )
            seeded = (
                await session.scalars(
                    select(MenuItem).where(MenuItem.id.in_(owned_ids))
                )
            ).all()
            unrelated = await session.get(MenuItem, unrelated_id)
        assert after_count == before_count
        assert len(seeded) == len(DEV_MENU_ITEMS) == 15
        assert {item.id: item.image_path for item in seeded} == DEV_DISH_IMAGES
        assert {item.id: _non_media_values(item) for item in seeded} == before_items
        assert unrelated is not None and unrelated.image_path == "dishes/unrelated.jpg"

        missing_id = owned_ids[0]
        async with sessions() as session, session.begin():
            await session.execute(
                update(MenuItem)
                .where(MenuItem.id.in_(owned_ids))
                .values(image_path=None)
            )
            await session.execute(delete(MenuItem).where(MenuItem.id == missing_id))
        with pytest.raises(RuntimeError, match="All 15 development menu dishes"):
            await seed_dish_images(engine)
        async with sessions() as session:
            remaining_paths = (
                await session.scalars(
                    select(MenuItem.image_path).where(MenuItem.id.in_(owned_ids))
                )
            ).all()
        assert remaining_paths == [None] * 14
    finally:
        async with sessions() as session, session.begin():
            await session.execute(
                delete(MenuItem).where(MenuItem.id.in_((*owned_ids, unrelated_id)))
            )
        await engine.dispose()
