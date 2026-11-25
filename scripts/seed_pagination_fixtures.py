"""Manual DEV-only create/status/remove utility for Telegram pagination fixtures."""

import argparse
import asyncio
from dataclasses import asdict, dataclass
import json
import logging
import os
from uuid import UUID, uuid5

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncEngine, async_sessionmaker

from app.core.config import get_settings
from app.core.logging import configure_logging
from app.db.models import MenuItem
from app.db.session import create_engine

logger = logging.getLogger(__name__)
FIXTURE_NAMESPACE = UUID("f81d510a-e14e-51d2-b42e-0cf1df2d0c39")
FIXTURE_PREFIX = "pagination-fixture-"
MAIN_CATEGORY = "Тест я проверка пагинации"
OTHER_CATEGORIES = tuple(f"Тест а категории {letter}" for letter in "АБВГДЕ")


@dataclass(frozen=True)
class Fixture:
    source_row_id: str
    name: str
    category: str
    available: bool = True

    @property
    def id(self) -> UUID:
        return uuid5(FIXTURE_NAMESPACE, self.source_row_id)

    def values(self) -> dict[str, object]:
        value = asdict(self)
        value.update(
            description="Временное DEV блюдо для ручной проверки пагинации.",
            ingredients=["тестовый ингредиент"],
            allergens=[],
            dietary_tags=[],
            price_minor=1000,
            currency="EUR",
            image_path=None,
            id=self.id,
        )
        return value


FIXTURES = tuple(
    [
        Fixture(
            f"{FIXTURE_PREFIX}main-{letter}", f"Проверка блюда {letter}", MAIN_CATEGORY
        )
        for letter in "АБВГДЕЖЗИЙКЛ"
    ]
    + [
        Fixture(
            f"{FIXTURE_PREFIX}hidden-{letter}",
            f"Скрытая проверка {letter}",
            MAIN_CATEGORY,
            False,
        )
        for letter in "АБ"
    ]
    + [
        Fixture(
            f"{FIXTURE_PREFIX}category-{letter}",
            f"Проверка категории {letter}",
            category,
        )
        for letter, category in zip("АБВГДЕ", OTHER_CATEGORIES, strict=True)
    ]
)


def require_explicit_development_environment() -> None:
    if os.environ.get("APP_ENV") != "development":
        raise RuntimeError("APP_ENV=development must be set explicitly")


def validate_fixtures() -> None:
    if len(FIXTURES) != 20 or len({item.id for item in FIXTURES}) != 20:
        raise ValueError("pagination fixtures must contain 20 unique UUIDs")
    if len({item.source_row_id for item in FIXTURES}) != 20:
        raise ValueError("pagination fixture source IDs must be unique")
    if {item.category for item in FIXTURES} != {MAIN_CATEGORY, *OTHER_CATEGORIES}:
        raise ValueError("pagination fixtures must contain seven categories")
    if sum(item.available for item in FIXTURES) != 18:
        raise ValueError("pagination fixtures must contain 18 available dishes")


async def status(engine: AsyncEngine) -> dict[str, object]:
    sessions = async_sessionmaker(engine, expire_on_commit=False)
    ids, sources = (
        tuple(item.id for item in FIXTURES),
        tuple(item.source_row_id for item in FIXTURES),
    )
    async with sessions() as session:
        rows = (
            (
                await session.execute(
                    select(MenuItem).where(
                        or_(MenuItem.id.in_(ids), MenuItem.source_row_id.in_(sources))
                    )
                )
            )
            .scalars()
            .all()
        )
        pairs = {(row.id, row.source_row_id) for row in rows}
        expected = {(item.id, item.source_row_id) for item in FIXTURES}
        state = (
            "ABSENT"
            if not pairs
            else "COMPLETE"
            if pairs == expected
            else "PARTIAL"
            if pairs.issubset(expected)
            else "CONFLICT"
        )
        total = await session.scalar(select(func.count()).select_from(MenuItem))
        available = await session.scalar(
            select(func.count())
            .select_from(MenuItem)
            .where(MenuItem.available.is_(True))
        )
        categories = await session.scalar(
            select(func.count(func.distinct(MenuItem.category))).where(
                MenuItem.available.is_(True)
            )
        )
    main = sorted(
        (row.name for row in rows if row.category == MAIN_CATEGORY and row.available),
        key=str.casefold,
    )
    return {
        "status": state,
        "expected": 20,
        "actual": len(rows),
        "available": sum(row.available for row in rows),
        "unavailable": sum(not row.available for row in rows),
        "fixture_categories": len({row.category for row in rows}),
        "main_dishes": main,
        "catalog_total": total,
        "catalog_available": available,
        "visible_categories": categories,
        "expected_pages": {"categories": [10, 2], "main_dishes": [5, 5, 2]},
    }


async def create(engine: AsyncEngine) -> dict[str, object]:
    require_explicit_development_environment()
    validate_fixtures()
    sessions = async_sessionmaker(engine, expire_on_commit=False)
    ids, sources = (
        tuple(item.id for item in FIXTURES),
        tuple(item.source_row_id for item in FIXTURES),
    )
    expected = {(item.id, item.source_row_id) for item in FIXTURES}
    async with sessions() as session, session.begin():
        rows = (
            (
                await session.execute(
                    select(MenuItem.id, MenuItem.source_row_id).where(
                        or_(MenuItem.id.in_(ids), MenuItem.source_row_id.in_(sources))
                    )
                )
            )
            .tuples()
            .all()
        )
        found = set(rows)
        if found == expected:
            pass
        elif found:
            raise RuntimeError(
                "Pagination fixture conflict or partial dataset; no records were changed"
            )
        else:
            session.add_all(MenuItem(**item.values()) for item in FIXTURES)
    return await status(engine)


async def remove(engine: AsyncEngine) -> dict[str, object]:
    require_explicit_development_environment()
    validate_fixtures()
    sessions = async_sessionmaker(engine, expire_on_commit=False)
    ids, sources = (
        tuple(item.id for item in FIXTURES),
        tuple(item.source_row_id for item in FIXTURES),
    )
    expected = {(item.id, item.source_row_id) for item in FIXTURES}
    async with sessions() as session, session.begin():
        rows = (
            (
                await session.execute(
                    select(MenuItem).where(
                        or_(MenuItem.id.in_(ids), MenuItem.source_row_id.in_(sources))
                    )
                )
            )
            .scalars()
            .all()
        )
        found = {(row.id, row.source_row_id) for row in rows}
        if not found:
            return await status(engine)
        if found != expected:
            raise RuntimeError(
                "Pagination fixture conflict or partial dataset; no records were changed"
            )
        for row in rows:
            await session.delete(row)
    return await status(engine)


async def _run(mode: str) -> int:
    if mode != "status":
        require_explicit_development_environment()
    settings = get_settings()
    configure_logging(settings.log_level)
    engine = create_engine(settings.database_url)
    try:
        result = await {"create": create, "status": status, "remove": remove}[mode](
            engine
        )
        print(json.dumps(result, ensure_ascii=False, sort_keys=True))
        return 0
    except Exception as exc:
        logger.error("Pagination fixture %s failed", mode)
        print(json.dumps({"status": "error", "message": str(exc)}, ensure_ascii=False))
        return 1
    finally:
        await engine.dispose()


def main() -> int:
    parser = argparse.ArgumentParser(description="Manual DEV pagination fixtures")
    parser.add_argument("mode", choices=("create", "status", "remove"))
    return asyncio.run(_run(parser.parse_args().mode))


if __name__ == "__main__":
    raise SystemExit(main())
