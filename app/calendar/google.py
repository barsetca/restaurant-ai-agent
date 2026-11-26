import asyncio
from dataclasses import dataclass
from typing import Any
from urllib.parse import quote
from uuid import UUID

from google.auth.exceptions import TransportError
from google.auth.transport.requests import AuthorizedSession
from google.oauth2 import service_account
from requests import RequestException

CALENDAR_SCOPE = "https://www.googleapis.com/auth/calendar.events"
CALENDAR_API_ROOT = "https://www.googleapis.com/calendar/v3"
ORDER_PROPERTY = "durableOrderId"


class CalendarError(Exception):
    def __init__(self, code: str, *, transient: bool) -> None:
        super().__init__(code)
        self.code = code
        self.transient = transient


class CalendarOwnershipError(CalendarError):
    def __init__(self) -> None:
        super().__init__("event_ownership_mismatch", transient=False)


@dataclass(frozen=True)
class CalendarEventResult:
    event_id: str


def event_id_for_order(order_id: UUID) -> str:
    # Google accepts base32hex characters (0-9, a-v). UUID hex is a stable subset.
    return f"ord{order_id.hex}"


class GoogleCalendarAdapter:
    """Small REST adapter; all blocking auth/HTTP work is moved off the event loop."""

    def __init__(
        self,
        credentials_path: str,
        calendar_id: str,
        *,
        timeout_seconds: float = 15.0,
        session: AuthorizedSession | None = None,
    ) -> None:
        self._calendar_id = calendar_id
        self._timeout_seconds = timeout_seconds
        self._session = session or self._build_session(credentials_path)

    @staticmethod
    def _build_session(credentials_path: str) -> AuthorizedSession:
        credentials = service_account.Credentials.from_service_account_file(
            credentials_path, scopes=[CALENDAR_SCOPE]
        )
        return AuthorizedSession(credentials)

    async def ensure_event(
        self, order_id: UUID, event: dict[str, Any]
    ) -> CalendarEventResult:
        return await asyncio.to_thread(self._ensure_event_sync, order_id, event)

    def close(self) -> None:
        self._session.close()

    def _ensure_event_sync(
        self, order_id: UUID, event: dict[str, Any]
    ) -> CalendarEventResult:
        event_id = event_id_for_order(order_id)
        payload = {**event, "id": event_id}
        url = self._events_url()
        try:
            response = self._session.post(
                url,
                params={"sendUpdates": "none"},
                json=payload,
                timeout=self._timeout_seconds,
            )
        except (RequestException, TransportError):
            return self._resolve_ambiguous_create(order_id, payload)

        if response.status_code in {200, 201}:
            self._verify_ownership(response.json(), order_id)
            return CalendarEventResult(event_id)
        if response.status_code == 409:
            return self._get_existing(order_id)
        raise self._response_error(response)

    def _resolve_ambiguous_create(
        self, order_id: UUID, payload: dict[str, Any]
    ) -> CalendarEventResult:
        try:
            return self._get_existing(order_id)
        except CalendarError as exc:
            if exc.code != "event_not_found":
                raise
        try:
            response = self._session.post(
                self._events_url(),
                params={"sendUpdates": "none"},
                json=payload,
                timeout=self._timeout_seconds,
            )
        except (RequestException, TransportError) as exc:
            raise CalendarError("network_error", transient=True) from exc
        if response.status_code in {200, 201}:
            self._verify_ownership(response.json(), order_id)
            return CalendarEventResult(event_id_for_order(order_id))
        if response.status_code == 409:
            return self._get_existing(order_id)
        raise self._response_error(response)

    def _get_existing(self, order_id: UUID) -> CalendarEventResult:
        event_id = event_id_for_order(order_id)
        try:
            response = self._session.get(
                f"{self._events_url()}/{event_id}", timeout=self._timeout_seconds
            )
        except (RequestException, TransportError) as exc:
            raise CalendarError("network_error", transient=True) from exc
        if response.status_code == 200:
            self._verify_ownership(response.json(), order_id)
            return CalendarEventResult(event_id)
        if response.status_code == 404:
            raise CalendarError("event_not_found", transient=True)
        raise self._response_error(response)

    @staticmethod
    def _verify_ownership(body: dict[str, Any], order_id: UUID) -> None:
        owner = (
            body.get("extendedProperties", {}).get("private", {}).get(ORDER_PROPERTY)
        )
        if owner != str(order_id):
            raise CalendarOwnershipError

    @staticmethod
    def _response_error(response: Any) -> CalendarError:
        status = int(response.status_code)
        if status == 429 or status >= 500:
            return CalendarError(f"google_http_{status}", transient=True)
        if status == 403:
            reasons: set[str] = set()
            try:
                body = response.json()
                reasons = {
                    str(item.get("reason", ""))
                    for item in body.get("error", {}).get("errors", [])
                }
            except (TypeError, ValueError, AttributeError):
                pass
            rate_reasons = {
                "rateLimitExceeded",
                "userRateLimitExceeded",
                "quotaExceeded",
            }
            return CalendarError(
                "google_rate_limited"
                if reasons & rate_reasons
                else "google_permission_denied",
                transient=bool(reasons & rate_reasons),
            )
        if status in {401}:
            return CalendarError("google_authentication_failed", transient=False)
        if status == 404:
            return CalendarError("calendar_not_found", transient=False)
        return CalendarError(f"google_http_{status}", transient=False)

    def _events_url(self) -> str:
        calendar_id = quote(self._calendar_id, safe="")
        return f"{CALENDAR_API_ROOT}/calendars/{calendar_id}/events"
