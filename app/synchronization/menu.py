from dataclasses import asdict, dataclass
import re
from typing import Any
from uuid import uuid4

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncEngine, async_sessionmaker

from app.db.models import MenuItem
from app.synchronization.sources import RowsSource

MENU_HEADERS = (
    "id",
    "name",
    "description",
    "category",
    "ingredients",
    "allergens",
    "dietary_tags",
    "price_minor",
    "available",
    "image_path",
)
_TRUE = {"true", "1", "yes"}
_FALSE = {"false", "0", "no"}
_IMAGE_PATH = re.compile(r"dishes/[A-Za-z0-9_-]+\.(?:jpg|jpeg|png)")
MENU_SYNC_LOCK_KEY = 7_041_503_202_611_71
POSTGRES_INTEGER_MAX = 2_147_483_647


class MenuSourceValidationError(RuntimeError):
    pass


@dataclass(frozen=True)
class MenuSourceItem:
    source_row_id: str
    name: str
    description: str | None
    category: str
    ingredients: tuple[str, ...]
    allergens: tuple[str, ...]
    dietary_tags: tuple[str, ...]
    price_minor: int
    available: bool
    image_path: str | None

    def values(self) -> dict[str, object]:
        values = asdict(self)
        values["ingredients"] = list(self.ingredients)
        values["allergens"] = list(self.allergens)
        values["dietary_tags"] = list(self.dietary_tags)
        values["currency"] = "EUR"
        return values


@dataclass(frozen=True)
class MenuSyncResult:
    read: int
    created: int
    updated: int
    deactivated: int
    unchanged: int


def _required_text(value: Any, field: str, row_number: int, maximum: int) -> str:
    if value is None:
        raise MenuSourceValidationError(f"row {row_number}: invalid {field}")
    parsed = str(value).strip()
    if not parsed or len(parsed) > maximum or any(ord(char) < 32 for char in parsed):
        raise MenuSourceValidationError(f"row {row_number}: invalid {field}")
    return parsed


def _optional_text(value: Any, field: str, row_number: int) -> str | None:
    if value is None:
        raise MenuSourceValidationError(f"row {row_number}: invalid {field}")
    parsed = str(value).strip()
    if not parsed:
        return None
    if any(ord(char) < 32 and char not in "\n\t" for char in parsed):
        raise MenuSourceValidationError(f"row {row_number}: invalid {field}")
    return parsed


def _list(value: Any, field: str, row_number: int) -> tuple[str, ...]:
    if value is None:
        raise MenuSourceValidationError(f"row {row_number}: invalid {field}")
    raw = str(value).strip()
    if not raw:
        return ()
    parts = tuple(part.strip() for part in raw.split(";"))
    if any(not part or any(ord(char) < 32 for char in part) for part in parts):
        raise MenuSourceValidationError(f"row {row_number}: invalid {field}")
    return parts


def _boolean(value: Any, row_number: int) -> bool:
    if value is None:
        raise MenuSourceValidationError(f"row {row_number}: invalid available")
    if isinstance(value, bool):
        return value
    parsed = str(value).strip().casefold()
    if parsed in _TRUE:
        return True
    if parsed in _FALSE:
        return False
    raise MenuSourceValidationError(f"row {row_number}: invalid available")


def parse_menu_rows(rows: list[dict[str, Any]]) -> tuple[MenuSourceItem, ...]:
    if not rows:
        raise MenuSourceValidationError("Menu source must not be empty")
    parsed: list[MenuSourceItem] = []
    seen: set[str] = set()
    for row_number, row in enumerate(rows, start=2):
        if set(row) != set(MENU_HEADERS):
            raise MenuSourceValidationError(
                f"row {row_number}: Menu headers must exactly match the contract"
            )
        source_id = _required_text(row["id"], "id", row_number, 255)
        if source_id in seen:
            raise MenuSourceValidationError(f"row {row_number}: duplicate id")
        seen.add(source_id)
        if row["price_minor"] is None:
            raise MenuSourceValidationError(f"row {row_number}: invalid price_minor")
        price_raw = str(row["price_minor"]).strip()
        try:
            price = int(price_raw)
        except ValueError:
            price = -1
        if price < 0 or price > POSTGRES_INTEGER_MAX or str(price) != price_raw:
            raise MenuSourceValidationError(f"row {row_number}: invalid price_minor")
        if row["image_path"] is None:
            raise MenuSourceValidationError(f"row {row_number}: invalid image_path")
        image_path = str(row["image_path"]).strip() or None
        if image_path is not None and (
            len(image_path) > 255 or _IMAGE_PATH.fullmatch(image_path) is None
        ):
            raise MenuSourceValidationError(f"row {row_number}: invalid image_path")
        ingredients = _list(row["ingredients"], "ingredients", row_number)
        if not ingredients:
            raise MenuSourceValidationError(f"row {row_number}: invalid ingredients")
        parsed.append(
            MenuSourceItem(
                source_row_id=source_id,
                name=_required_text(row["name"], "name", row_number, 255),
                description=_optional_text(
                    row["description"], "description", row_number
                ),
                category=_required_text(row["category"], "category", row_number, 120),
                ingredients=ingredients,
                allergens=_list(row["allergens"], "allergens", row_number),
                dietary_tags=_list(row["dietary_tags"], "dietary_tags", row_number),
                price_minor=price,
                available=_boolean(row["available"], row_number),
                image_path=image_path,
            )
        )
    return tuple(parsed)


class MenuSyncService:
    def __init__(self, engine: AsyncEngine, source: RowsSource) -> None:
        self._sessions = async_sessionmaker(engine, expire_on_commit=False)
        self._source = source

    async def sync(self) -> MenuSyncResult:
        items = parse_menu_rows(await self._source.load_rows())
        source_ids = {item.source_row_id for item in items}
        created = updated = deactivated = unchanged = 0
        async with self._sessions() as session, session.begin():
            await session.execute(
                text("SELECT pg_advisory_xact_lock(:key)"),
                {"key": MENU_SYNC_LOCK_KEY},
            )
            existing_rows = (
                (
                    await session.execute(
                        select(MenuItem)
                        .order_by(MenuItem.source_row_id)
                        .with_for_update()
                    )
                )
                .scalars()
                .all()
            )
            existing = {row.source_row_id: row for row in existing_rows}
            for item in items:
                row = existing.get(item.source_row_id)
                values = item.values()
                if row is None:
                    session.add(MenuItem(id=uuid4(), **values))
                    created += 1
                    continue
                changed = False
                for field, value in values.items():
                    if getattr(row, field) != value:
                        setattr(row, field, value)
                        changed = True
                if changed:
                    updated += 1
                else:
                    unchanged += 1
            for row in existing_rows:
                if row.source_row_id not in source_ids and row.available:
                    row.available = False
                    deactivated += 1
            await session.flush()
            await self._after_mutations()
        return MenuSyncResult(len(items), created, updated, deactivated, unchanged)

    async def _after_mutations(self) -> None:
        """Test seam executed inside the transaction after all mutations."""
