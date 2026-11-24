from datetime import datetime, time
from zoneinfo import ZoneInfo

import pytest

from app.orders.delivery_slots import (
    DeliverySettings,
    available_delivery_dates,
    delivery_slots_for_date,
    is_delivery_slot_available,
    nearest_delivery_slot,
)

MADRID = ZoneInfo("Europe/Madrid")


def settings(
    *days: tuple[tuple[time, time], ...], lead: int = 60, horizon: int = 7
) -> DeliverySettings:
    schedule = days or tuple(((time(12), time(22)),) for _ in range(7))
    return DeliverySettings(MADRID, schedule, 30, lead, horizon)


@pytest.mark.parametrize(
    ("now", "expected"),
    [
        ("2026-11-23T12:10:00+01:00", "2026-11-23T13:30:00+01:00"),
        ("2026-11-23T20:45:00+01:00", "2026-11-24T12:00:00+01:00"),
        ("2026-11-23T22:05:00+01:00", "2026-11-24T12:00:00+01:00"),
    ],
)
def test_asap_during_near_close_and_after_close(now: str, expected: str) -> None:
    result = nearest_delivery_slot(datetime.fromisoformat(now), settings())
    assert result is not None
    assert result.isoformat() == expected


def test_asap_skips_weekend_and_finds_next_workday() -> None:
    weekdays = tuple(((time(12), time(22)),) for _ in range(5)) + ((), ())
    result = nearest_delivery_slot(
        datetime.fromisoformat("2026-11-28T10:00:00+01:00"), settings(*weekdays)
    )
    assert result is not None
    assert result.isoformat() == "2026-11-30T12:00:00+01:00"


def test_asap_returns_none_when_horizon_has_no_slots() -> None:
    assert (
        nearest_delivery_slot(
            datetime.fromisoformat("2026-11-23T10:00:00+01:00"),
            settings(*((),) * 7, horizon=3),
        )
        is None
    )


def test_selected_slot_becomes_invalid_after_time_or_schedule_change() -> None:
    current = settings()
    selected = "2026-11-23T13:30:00+01:00"
    assert is_delivery_slot_available(
        selected, datetime.fromisoformat("2026-11-23T12:10:00+01:00"), current
    )
    assert not is_delivery_slot_available(
        selected, datetime.fromisoformat("2026-11-23T13:00:00+01:00"), current
    )
    closed_monday = ((),) + current.schedule[1:]
    assert not is_delivery_slot_available(
        selected,
        datetime.fromisoformat("2026-11-23T12:10:00+01:00"),
        settings(*closed_monday),
    )


def test_available_dates_and_slots_follow_dst_offsets() -> None:
    spring_now = datetime.fromisoformat("2026-03-28T10:00:00+01:00")
    spring_dates = available_delivery_dates(spring_now, settings(lead=0))
    spring_slots = delivery_slots_for_date(
        spring_dates[1], spring_now, settings(lead=0)
    )
    assert spring_slots[0].isoformat() == "2026-03-29T12:00:00+02:00"

    autumn_now = datetime.fromisoformat("2026-10-24T10:00:00+02:00")
    autumn_dates = available_delivery_dates(autumn_now, settings(lead=0))
    autumn_slots = delivery_slots_for_date(
        autumn_dates[1], autumn_now, settings(lead=0)
    )
    assert autumn_slots[0].isoformat() == "2026-10-25T12:00:00+01:00"


def test_date_list_omits_closed_days_and_is_horizon_bounded() -> None:
    weekdays = tuple(((time(12), time(14)),) for _ in range(5)) + ((), ())
    result = available_delivery_dates(
        datetime.fromisoformat("2026-11-27T10:00:00+01:00"),
        settings(*weekdays, lead=0, horizon=3),
    )
    assert [item.isoformat() for item in result] == ["2026-11-27", "2026-11-30"]
