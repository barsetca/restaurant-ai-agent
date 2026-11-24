import json

from scripts.seed_settings import DEV_DELIVERY_SCHEDULE, DEV_RESTAURANT_SETTINGS


def test_dev_settings_are_explicit_demo_values_without_delivery_fee() -> None:
    assert set(DEV_RESTAURANT_SETTINGS) == {
        "restaurant_timezone",
        "delivery_schedule",
        "delivery_slot_step_minutes",
        "delivery_min_lead_minutes",
        "delivery_booking_horizon_days",
    }
    assert DEV_RESTAURANT_SETTINGS["restaurant_timezone"] == "Europe/Madrid"
    assert json.loads(DEV_RESTAURANT_SETTINGS["delivery_schedule"]) == (
        DEV_DELIVERY_SCHEDULE
    )
    assert DEV_DELIVERY_SCHEDULE["sunday"] == []
    assert any(len(intervals) > 1 for intervals in DEV_DELIVERY_SCHEDULE.values())
