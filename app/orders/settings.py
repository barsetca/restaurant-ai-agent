from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import time
import json
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

from app.db.models import RestaurantSetting
from app.orders.delivery_slots import DeliverySettings

DELIVERY_FEE_KEY = "delivery_fee_minor"
RESTAURANT_TIMEZONE_KEY = "restaurant_timezone"
DELIVERY_SCHEDULE_KEY = "delivery_schedule"
DELIVERY_SLOT_STEP_KEY = "delivery_slot_step_minutes"
DELIVERY_MIN_LEAD_KEY = "delivery_min_lead_minutes"
DELIVERY_BOOKING_HORIZON_KEY = "delivery_booking_horizon_days"
DELIVERY_SETTING_KEYS = {
    DELIVERY_FEE_KEY,
    RESTAURANT_TIMEZONE_KEY,
    DELIVERY_SCHEDULE_KEY,
    DELIVERY_SLOT_STEP_KEY,
    DELIVERY_MIN_LEAD_KEY,
    DELIVERY_BOOKING_HORIZON_KEY,
}
WEEKDAYS = (
    "monday",
    "tuesday",
    "wednesday",
    "thursday",
    "friday",
    "saturday",
    "sunday",
)


class OrderSettingsError(RuntimeError):
    public_message = "Оформление заказа временно недоступно. Попробуйте позже."


class OrderSettingsRepository:
    def __init__(self, engine: AsyncEngine) -> None:
        self._session_factory = async_sessionmaker(engine, expire_on_commit=False)

    @asynccontextmanager
    async def _read_session(self) -> AsyncIterator[AsyncSession]:
        async with self._session_factory() as session:
            async with session.begin():
                await session.execute(text("SET TRANSACTION READ ONLY"))
                yield session

    async def get_delivery_fee_minor(self) -> int:
        async with self._read_session() as session:
            value = await session.scalar(
                select(RestaurantSetting.value).where(
                    RestaurantSetting.key == DELIVERY_FEE_KEY
                )
            )
        try:
            fee = int(value) if value is not None else -1
        except (TypeError, ValueError):
            fee = -1
        if fee < 0 or str(fee) != value:
            raise OrderSettingsError
        return fee

    async def get_delivery_settings(self) -> DeliverySettings:
        async with self._read_session() as session:
            rows = await session.execute(
                select(RestaurantSetting.key, RestaurantSetting.value).where(
                    RestaurantSetting.key.in_(DELIVERY_SETTING_KEYS)
                )
            )
        values = dict(rows.tuples().all())
        return delivery_settings_from_values(values)


def delivery_fee_from_values(values: dict[str, str]) -> int:
    value = values.get(DELIVERY_FEE_KEY)
    try:
        fee = int(value) if value is not None else -1
    except (TypeError, ValueError):
        fee = -1
    if fee < 0 or str(fee) != value:
        raise OrderSettingsError
    return fee


def delivery_settings_from_values(values: dict[str, str]) -> DeliverySettings:
    """Validate a settings snapshot already read by the caller's transaction."""
    try:
        timezone = ZoneInfo(values[RESTAURANT_TIMEZONE_KEY])
        schedule = _parse_schedule(values[DELIVERY_SCHEDULE_KEY])
        step = _canonical_positive_int(values[DELIVERY_SLOT_STEP_KEY])
        lead = _canonical_nonnegative_int(values[DELIVERY_MIN_LEAD_KEY])
        horizon = _canonical_nonnegative_int(values[DELIVERY_BOOKING_HORIZON_KEY])
    except (KeyError, TypeError, ValueError, ZoneInfoNotFoundError):
        raise OrderSettingsError from None
    if step > 1440 or lead > 10080 or horizon > 365:
        raise OrderSettingsError
    return DeliverySettings(
        timezone=timezone,
        schedule=schedule,
        slot_step_minutes=step,
        min_lead_minutes=lead,
        booking_horizon_days=horizon,
    )


def _canonical_positive_int(value: str) -> int:
    parsed = _canonical_nonnegative_int(value)
    if parsed == 0:
        raise ValueError
    return parsed


def _canonical_nonnegative_int(value: str) -> int:
    parsed = int(value)
    if parsed < 0 or str(parsed) != value:
        raise ValueError
    return parsed


def _parse_schedule(value: str) -> tuple[tuple[tuple[time, time], ...], ...]:
    raw = json.loads(value)
    if not isinstance(raw, dict) or set(raw) != set(WEEKDAYS):
        raise ValueError
    parsed_days: list[tuple[tuple[time, time], ...]] = []
    for weekday in WEEKDAYS:
        intervals = raw[weekday]
        if not isinstance(intervals, list):
            raise ValueError
        parsed: list[tuple[time, time]] = []
        for interval in intervals:
            if not isinstance(interval, list) or len(interval) != 2:
                raise ValueError
            start, end = (time.fromisoformat(item) for item in interval)
            if start >= end or (parsed and start < parsed[-1][1]):
                raise ValueError
            parsed.append((start, end))
        parsed_days.append(tuple(parsed))
    return tuple(parsed_days)
