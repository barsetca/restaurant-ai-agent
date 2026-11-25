import os
from urllib.parse import urlparse

import pytest
from sqlalchemy.ext.asyncio import create_async_engine

from app.menu.repository import MenuRepository
from app.menu.service import MenuService
from scripts.seed_menu import seed_menu
from scripts.seed_pagination_fixtures import MAIN_CATEGORY, create, remove, status


def _url() -> str:
    url = os.getenv("TEST_DATABASE_URL", "")
    if not url:
        pytest.skip("TEST_DATABASE_URL is not set")
    if (
        "test"
        not in urlparse(url.replace("postgresql+asyncpg", "postgresql")).path.lower()
    ):
        pytest.fail("TEST_DATABASE_URL must contain test")
    return url


@pytest.mark.integration
async def test_pagination_fixture_cycle(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("APP_ENV", "development")
    engine = create_async_engine(_url())
    try:
        await remove(engine)
        await seed_menu(engine)
        initial = await status(engine)
        assert initial["status"] == "ABSENT"
        created = await create(engine)
        assert created["status"] == "COMPLETE"
        assert created["catalog_total"] == initial["catalog_total"] + 20
        assert created["catalog_available"] == initial["catalog_available"] + 18
        assert created["visible_categories"] == initial["visible_categories"] + 7
        assert created["expected_pages"] == {
            "categories": [10, 2],
            "main_dishes": [5, 5, 2],
        }
        service = MenuService(MenuRepository(engine))
        categories = await service.list_categories()
        assert (
            categories.categories[initial["visible_categories"] + 6].name
            == MAIN_CATEGORY
        )
        page = await service.browse_menu(MAIN_CATEGORY, offset=10)
        assert len(page.items) == 2 and page.has_more is False
        assert (await create(engine))["status"] == "COMPLETE"
        assert (await remove(engine))["status"] == "ABSENT"
    finally:
        await remove(engine)
        await engine.dispose()
