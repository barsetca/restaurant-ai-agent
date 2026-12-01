from dataclasses import dataclass
from datetime import UTC, datetime
import json
from typing import Any

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncEngine, async_sessionmaker

from app.db.models import RestaurantSetting
from app.orders.settings import (
    DELIVERY_SETTING_KEYS,
    OrderSettingsError,
    delivery_fee_from_values,
    delivery_settings_from_values,
)
from app.synchronization.sources import RowsSource
from app.synchronization.menu import POSTGRES_INTEGER_MAX

SETTINGS_HEADERS = ("key", "value")
SETTINGS_SYNC_LOCK_KEY = 7_041_503_202_611_72


class SettingsSourceValidationError(RuntimeError):
    pass


@dataclass(frozen=True)
class SettingsSyncResult:
    read: int
    created: int
    updated: int
    unchanged: int


def parse_settings_rows(rows: list[dict[str, Any]]) -> dict[str, str]:
    values: dict[str, str] = {}
    for row_number, row in enumerate(rows, start=2):
        if set(row) != set(SETTINGS_HEADERS):
            raise SettingsSourceValidationError(
                f"row {row_number}: Settings headers must exactly match the contract"
            )
        if row["key"] is None or row["value"] is None:
            raise SettingsSourceValidationError(f"row {row_number}: missing value")
        key = str(row["key"]).strip()
        value = str(row["value"]).strip()
        if key in values:
            raise SettingsSourceValidationError(f"row {row_number}: duplicate key")
        if key not in DELIVERY_SETTING_KEYS:
            raise SettingsSourceValidationError(f"row {row_number}: unknown key")
        values[key] = value
    if set(values) != DELIVERY_SETTING_KEYS:
        raise SettingsSourceValidationError("Settings source must contain all six keys")
    try:
        delivery_fee = delivery_fee_from_values(values)
        delivery_settings_from_values(values)
    except OrderSettingsError:
        raise SettingsSourceValidationError(
            "Settings source contains invalid values"
        ) from None
    if delivery_fee > POSTGRES_INTEGER_MAX:
        raise SettingsSourceValidationError("Settings source contains invalid values")
    schedule = json.loads(values["delivery_schedule"])
    values["delivery_schedule"] = json.dumps(
        schedule, ensure_ascii=False, separators=(",", ":")
    )
    return values


class SettingsSyncService:
    def __init__(self, engine: AsyncEngine, source: RowsSource) -> None:
        self._sessions = async_sessionmaker(engine, expire_on_commit=False)
        self._source = source

    async def sync(self) -> SettingsSyncResult:
        values = parse_settings_rows(await self._source.load_rows())
        created = updated = unchanged = 0
        async with self._sessions() as session, session.begin():
            await session.execute(
                text("SELECT pg_advisory_xact_lock(:key)"),
                {"key": SETTINGS_SYNC_LOCK_KEY},
            )
            rows = (
                (
                    await session.execute(
                        select(RestaurantSetting)
                        .where(RestaurantSetting.key.in_(DELIVERY_SETTING_KEYS))
                        .order_by(RestaurantSetting.key)
                        .with_for_update()
                    )
                )
                .scalars()
                .all()
            )
            existing = {row.key: row for row in rows}
            for key, value in values.items():
                row = existing.get(key)
                if row is None:
                    session.add(RestaurantSetting(key=key, value=value))
                    created += 1
                elif row.value != value:
                    row.value = value
                    row.updated_at = datetime.now(UTC)
                    updated += 1
                else:
                    unchanged += 1
            await session.flush()
            await self._after_mutations()
        return SettingsSyncResult(len(values), created, updated, unchanged)

    async def _after_mutations(self) -> None:
        """Test seam executed inside the transaction after all mutations."""
