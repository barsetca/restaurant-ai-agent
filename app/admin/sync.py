import asyncio
from collections.abc import Awaitable, Callable
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from time import monotonic

from app.core.config import Settings
from app.rag.runtime import build_faq_sync_service
from app.rag.sheets_source import FaqSourceValidationError
from app.rag.sync_service import EmptyFaqSourceError
from app.synchronization.menu import MenuSourceValidationError, MenuSyncService
from app.synchronization.settings import (
    SettingsSourceValidationError,
    SettingsSyncService,
)
from app.synchronization.sources import GoogleSheetsRowsSource, RowsSourceError


@dataclass(frozen=True)
class AdminSyncResult:
    status: str
    message: str
    counters: dict[str, int]
    completed_at: datetime | None = None
    duration_seconds: float | None = None

    def completed(
        self, *, completed_at: datetime, duration_seconds: float
    ) -> "AdminSyncResult":
        return AdminSyncResult(
            self.status,
            self.message,
            self.counters,
            completed_at,
            duration_seconds,
        )


class AdminSyncGate:
    def __init__(self) -> None:
        self._guard = asyncio.Lock()
        self._running = False

    async def acquire(self) -> bool:
        async with self._guard:
            if self._running:
                return False
            self._running = True
            return True

    async def release(self) -> None:
        async with self._guard:
            self._running = False


class AdminSyncBusy(RuntimeError):
    pass


async def run_gated_sync(
    gate: AdminSyncGate,
    operation: Callable[[], Awaitable[AdminSyncResult]],
) -> AdminSyncResult:
    if not await gate.acquire():
        raise AdminSyncBusy

    async def run_and_release() -> AdminSyncResult:
        try:
            return await operation()
        finally:
            # The underlying mutation, rather than a cancellable HTTP waiter,
            # owns release of the process-local gate.
            await gate.release()

    def consume_background_exception(task: asyncio.Task[AdminSyncResult]) -> None:
        if not task.cancelled():
            try:
                task.exception()
            except asyncio.CancelledError:
                pass

    started_at = monotonic()
    task = asyncio.create_task(run_and_release())
    task.add_done_callback(consume_background_exception)
    result = await asyncio.shield(task)
    return result.completed(
        # The admin request has no safely available restaurant-timezone setting.
        # UTC keeps the displayed completion time explicit and unambiguous.
        completed_at=datetime.now(timezone.utc),
        duration_seconds=monotonic() - started_at,
    )


class AdminSyncOrchestrator:
    def __init__(self, settings: Settings, engine) -> None:
        self._settings = settings
        self._engine = engine

    def _google_source(self, worksheet: str) -> GoogleSheetsRowsSource:
        if (
            not self._settings.google_sheets_spreadsheet_id
            or not self._settings.google_credentials_path
        ):
            raise ValueError("Google Sheets configuration is unavailable")
        return GoogleSheetsRowsSource(
            self._settings.google_sheets_spreadsheet_id,
            self._settings.google_credentials_path,
            worksheet,
        )

    async def faq(self) -> AdminSyncResult:
        store = None
        try:
            service, store = build_faq_sync_service(self._settings, fixture=None)
            result = await service.sync(allow_empty_source=False)
            return AdminSyncResult(
                "success",
                "FAQ synchronization completed.",
                asdict(result),
            )
        finally:
            if store is not None:
                await store.close()

    async def menu(self) -> AdminSyncResult:
        result = await MenuSyncService(self._engine, self._google_source("Menu")).sync()
        return AdminSyncResult(
            "success",
            "Menu synchronization completed.",
            asdict(result),
        )

    async def settings(self) -> AdminSyncResult:
        result = await SettingsSyncService(
            self._engine, self._google_source("Settings")
        ).sync()
        return AdminSyncResult(
            "success", "Settings synchronization completed.", asdict(result)
        )


def safe_sync_failure(exc: Exception) -> AdminSyncResult:
    if isinstance(
        exc,
        (
            MenuSourceValidationError,
            SettingsSourceValidationError,
            FaqSourceValidationError,
            EmptyFaqSourceError,
        ),
    ):
        return AdminSyncResult(
            "validation_failure",
            "Source validation failed; review worksheet headers and values.",
            {},
        )
    if isinstance(exc, (RowsSourceError, ValueError)):
        return AdminSyncResult(
            "configuration_unavailable",
            "Synchronization source or configuration is unavailable.",
            {},
        )
    return AdminSyncResult(
        "synchronization_failure",
        "Synchronization failed; review safe server metadata before retrying.",
        {},
    )
