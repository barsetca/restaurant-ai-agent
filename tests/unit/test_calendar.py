from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import Mock
from uuid import UUID, uuid4

import pytest
from requests import Timeout

from app.calendar.google import (
    CalendarError,
    CalendarOwnershipError,
    GoogleCalendarAdapter,
    ORDER_PROPERTY,
    event_id_for_order,
)
from app.calendar.worker import MAX_ATTEMPTS, RETRY_DELAYS, build_calendar_event


class _Response:
    def __init__(self, status_code: int, body: dict | None = None) -> None:
        self.status_code = status_code
        self._body = body or {}

    def json(self) -> dict:
        return self._body


def _owned(order_id: UUID) -> dict:
    return {
        "id": event_id_for_order(order_id),
        "extendedProperties": {"private": {ORDER_PROPERTY: str(order_id)}},
    }


def _adapter(session: Mock) -> GoogleCalendarAdapter:
    return GoogleCalendarAdapter(
        "unused.json",
        "synthetic@example.test",
        timeout_seconds=7,
        session=session,
    )


def test_event_is_built_only_from_persisted_order_snapshot() -> None:
    order_id = UUID("12345678-1234-5678-1234-567812345678")
    requested_at = datetime(2026, 12, 1, 19, 30, tzinfo=timezone(timedelta(hours=1)))
    order = SimpleNamespace(
        id=order_id,
        customer_name="Synthetic Customer",
        phone="+34000000000",
        address="Synthetic Address 1",
        requested_at=requested_at,
        subtotal_minor=2450,
        delivery_fee_minor=350,
        total_minor=2800,
        currency="EUR",
    )
    items = [
        SimpleNamespace(
            name_snapshot="Persisted Dish",
            quantity=2,
            unit_price_minor=1225,
            line_total_minor=2450,
        )
    ]

    event = build_calendar_event(order, items)

    assert event["summary"] == f"Заказ № {order_id}"
    assert event["start"]["dateTime"] == "2026-12-01T19:30:00+01:00"
    assert event["end"]["dateTime"] == "2026-12-01T20:00:00+01:00"
    assert "Persisted Dish × 2" in event["description"]
    assert "24.50 EUR" in event["description"]
    assert "3.50 EUR" in event["description"]
    assert "28.00 EUR" in event["description"]
    assert event["extendedProperties"]["private"][ORDER_PROPERTY] == str(order_id)
    assert event_id_for_order(order_id) == "ord12345678123456781234567812345678"


def test_retry_policy_is_exactly_five_attempts() -> None:
    assert MAX_ATTEMPTS == 5
    assert RETRY_DELAYS == (
        timedelta(seconds=30),
        timedelta(minutes=2),
        timedelta(minutes=10),
        timedelta(minutes=30),
    )


def test_create_success_uses_stable_id_and_bounded_timeout() -> None:
    order_id = uuid4()
    session = Mock()
    session.post.return_value = _Response(200, _owned(order_id))
    adapter = _adapter(session)

    result = adapter._ensure_event_sync(order_id, {"summary": "synthetic"})

    assert result.event_id == event_id_for_order(order_id)
    kwargs = session.post.call_args.kwargs
    assert kwargs["json"]["id"] == event_id_for_order(order_id)
    assert kwargs["timeout"] == 7
    assert kwargs["params"] == {"sendUpdates": "none"}


@pytest.mark.parametrize("create_result", [_Response(409), Timeout("synthetic")])
def test_conflict_or_ambiguous_timeout_recovers_owned_event(
    create_result,
) -> None:
    order_id = uuid4()
    session = Mock()
    if isinstance(create_result, Exception):
        session.post.side_effect = create_result
    else:
        session.post.return_value = create_result
    session.get.return_value = _Response(200, _owned(order_id))

    result = _adapter(session)._ensure_event_sync(order_id, {})

    assert result.event_id == event_id_for_order(order_id)
    session.get.assert_called_once()


def test_timeout_without_event_retries_same_stable_id() -> None:
    order_id = uuid4()
    session = Mock()
    session.post.side_effect = [Timeout("synthetic"), _Response(200, _owned(order_id))]
    session.get.return_value = _Response(404)

    result = _adapter(session)._ensure_event_sync(order_id, {})

    assert result.event_id == event_id_for_order(order_id)
    assert session.post.call_count == 2
    assert {call.kwargs["json"]["id"] for call in session.post.call_args_list} == {
        event_id_for_order(order_id)
    }


def test_existing_foreign_event_is_not_overwritten() -> None:
    order_id = uuid4()
    session = Mock()
    session.post.return_value = _Response(409)
    session.get.return_value = _Response(
        200,
        {"extendedProperties": {"private": {ORDER_PROPERTY: str(uuid4())}}},
    )

    with pytest.raises(CalendarOwnershipError):
        _adapter(session)._ensure_event_sync(order_id, {})
    assert session.post.call_count == 1


@pytest.mark.parametrize(
    ("status", "body", "code", "transient"),
    [
        (500, {}, "google_http_500", True),
        (429, {}, "google_http_429", True),
        (
            403,
            {"error": {"errors": [{"reason": "rateLimitExceeded"}]}},
            "google_rate_limited",
            True,
        ),
        (403, {}, "google_permission_denied", False),
        (400, {}, "google_http_400", False),
    ],
)
def test_google_errors_are_safely_classified(
    status: int, body: dict, code: str, transient: bool
) -> None:
    session = Mock()
    session.post.return_value = _Response(status, body)

    with pytest.raises(CalendarError) as caught:
        _adapter(session)._ensure_event_sync(uuid4(), {})

    assert caught.value.code == code
    assert caught.value.transient is transient
    assert "synthetic" not in str(caught.value)


def test_google_error_body_and_credentials_are_not_logged(caplog) -> None:
    session = Mock()
    session.post.return_value = _Response(
        400,
        {
            "error": {
                "message": "Synthetic Customer +34000000000 secret-credential",
            }
        },
    )
    adapter = GoogleCalendarAdapter(
        "/synthetic/secret-credential.json",
        "synthetic@example.test",
        session=session,
    )

    with pytest.raises(CalendarError):
        adapter._ensure_event_sync(uuid4(), {"description": "Synthetic Customer"})

    output = caplog.text
    assert "Synthetic Customer" not in output
    assert "+34000000000" not in output
    assert "secret-credential" not in output
