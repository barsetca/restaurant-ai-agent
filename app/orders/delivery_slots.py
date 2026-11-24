from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo


@dataclass(frozen=True)
class DeliverySettings:
    timezone: ZoneInfo
    schedule: tuple[tuple[tuple[time, time], ...], ...]
    slot_step_minutes: int
    min_lead_minutes: int
    booking_horizon_days: int


def nearest_delivery_slot(now: datetime, settings: DeliverySettings) -> datetime | None:
    local_now = now.astimezone(settings.timezone)
    for offset in range(settings.booking_horizon_days + 1):
        day = local_now.date() + timedelta(days=offset)
        slots = delivery_slots_for_date(day, now, settings)
        if slots:
            return slots[0]
    return None


def available_delivery_dates(
    now: datetime, settings: DeliverySettings
) -> tuple[date, ...]:
    local_now = now.astimezone(settings.timezone)
    dates: list[date] = []
    for offset in range(settings.booking_horizon_days + 1):
        day = local_now.date() + timedelta(days=offset)
        if delivery_slots_for_date(day, now, settings):
            dates.append(day)
    return tuple(dates)


def delivery_slots_for_date(
    day: date, now: datetime, settings: DeliverySettings
) -> tuple[datetime, ...]:
    local_now = now.astimezone(settings.timezone)
    if not (
        local_now.date()
        <= day
        <= local_now.date() + timedelta(days=settings.booking_horizon_days)
    ):
        return ()
    earliest = local_now + timedelta(minutes=settings.min_lead_minutes)
    slots: list[datetime] = []
    for start, end in settings.schedule[day.weekday()]:
        interval_start = datetime.combine(day, start, settings.timezone)
        interval_end = datetime.combine(day, end, settings.timezone)
        candidate = _ceil_to_step(
            max(interval_start, earliest), settings.slot_step_minutes
        )
        while candidate < interval_end:
            if _is_real_local_time(candidate, settings.timezone):
                slots.append(candidate)
            candidate += timedelta(minutes=settings.slot_step_minutes)
    return tuple(slots)


def is_delivery_slot_available(
    requested_at: str | datetime | None,
    now: datetime,
    settings: DeliverySettings,
) -> bool:
    candidate = _as_local_datetime(requested_at, settings.timezone)
    if candidate is None or not _is_real_local_time(candidate, settings.timezone):
        return False
    local_now = now.astimezone(settings.timezone)
    if candidate < local_now + timedelta(minutes=settings.min_lead_minutes):
        return False
    if candidate.date() > local_now.date() + timedelta(
        days=settings.booking_horizon_days
    ):
        return False
    minutes_since_midnight = candidate.hour * 60 + candidate.minute
    if (
        minutes_since_midnight % settings.slot_step_minutes
        or candidate.second
        or candidate.microsecond
    ):
        return False
    return any(
        _in_interval(candidate.timetz().replace(tzinfo=None), start, end)
        for start, end in settings.schedule[candidate.weekday()]
    )


def delivery_slot_unavailability_reason(
    requested_at: str | datetime | None,
    now: datetime,
    settings: DeliverySettings,
) -> str | None:
    candidate = _as_local_datetime(requested_at, settings.timezone)
    if candidate is None or not _is_real_local_time(candidate, settings.timezone):
        return "invalid"
    local_now = now.astimezone(settings.timezone)
    if candidate <= local_now:
        return "past"
    if candidate < local_now + timedelta(minutes=settings.min_lead_minutes):
        return "lead"
    if candidate.date() > local_now.date() + timedelta(
        days=settings.booking_horizon_days
    ):
        return "horizon"
    minutes_since_midnight = candidate.hour * 60 + candidate.minute
    if (
        minutes_since_midnight % settings.slot_step_minutes
        or candidate.second
        or candidate.microsecond
    ):
        return "step"
    if not any(
        _in_interval(candidate.timetz().replace(tzinfo=None), start, end)
        for start, end in settings.schedule[candidate.weekday()]
    ):
        return "closed"
    return None


def _ceil_to_step(value: datetime, step_minutes: int) -> datetime:
    midnight = value.replace(hour=0, minute=0, second=0, microsecond=0)
    elapsed_minutes = int((value - midnight).total_seconds() // 60)
    if value.second or value.microsecond:
        elapsed_minutes += 1
    rounded = ((elapsed_minutes + step_minutes - 1) // step_minutes) * step_minutes
    return midnight + timedelta(minutes=rounded)


def _as_local_datetime(
    value: str | datetime | None, timezone: ZoneInfo
) -> datetime | None:
    if value is None:
        return None
    try:
        parsed = datetime.fromisoformat(value) if isinstance(value, str) else value
    except ValueError:
        return None
    if parsed.tzinfo is None:
        return None
    return parsed.astimezone(timezone)


def _in_interval(value: time, start: time, end: time) -> bool:
    return start <= value < end


def _is_real_local_time(value: datetime, timezone: ZoneInfo) -> bool:
    roundtrip = value.astimezone(ZoneInfo("UTC")).astimezone(timezone)
    return roundtrip.replace(tzinfo=None) == value.replace(tzinfo=None)
