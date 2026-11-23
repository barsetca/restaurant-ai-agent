import asyncio
import logging
from collections.abc import Callable
from contextlib import asynccontextmanager
from time import perf_counter
from typing import AsyncIterator

from app.mcp.client import (
    MenuMcpClient,
    MenuMcpProtocolError,
    MenuMcpTimeoutError,
)

logger = logging.getLogger(__name__)


class MenuMcpManagerClosedError(RuntimeError):
    """Raised when a lease is requested after application shutdown begins."""


class PersistentMenuMcpManager:
    """Own one stdio MCP process and serialize bounded access to its session."""

    def __init__(self, client_factory: Callable[[], MenuMcpClient]) -> None:
        self._client_factory = client_factory
        self._lock = asyncio.Lock()
        self._client: MenuMcpClient | None = None
        self._accepting = True
        self._ever_started = False
        self._recovery_count = 0

    async def start(self) -> None:
        """Fail startup closed before Telegram polling can receive updates."""
        async with self._lock:
            if not self._accepting:
                raise MenuMcpManagerClosedError("Menu MCP manager is closed")
            await self._start_locked(recovery=False)

    def __call__(self):
        """Keep the existing async-context-manager dependency injection contract."""
        return self.lease()

    @asynccontextmanager
    async def lease(self) -> AsyncIterator[MenuMcpClient]:
        wait_started = perf_counter()
        async with self._lock:
            wait_seconds = perf_counter() - wait_started
            if not self._accepting:
                raise MenuMcpManagerClosedError("Menu MCP manager is closed")
            reused = self._client is not None
            if self._client is None:
                await self._start_locked(recovery=self._ever_started)
            client = self._client
            if client is None:  # pragma: no cover - _start_locked invariant
                raise RuntimeError("Menu MCP session is unavailable")
            logger.info(
                "Menu MCP session acquired",
                extra={
                    "mcp_session_reused": reused,
                    "mcp_session_recovery_count": self._recovery_count,
                    "mcp_session_acquisition_wait_ms": round(wait_seconds * 1000, 2),
                },
            )
            try:
                yield client
            except asyncio.CancelledError:
                await self._invalidate_locked("cancelled")
                raise
            except (MenuMcpTimeoutError, MenuMcpProtocolError):
                # The request may have reached the child. Restore only the session
                # for a future request; never replay this operation automatically.
                await self._invalidate_locked("transport_failure")
                raise

    async def close(self) -> None:
        """Stop accepting leases, wait for active MCP work, then close the child."""
        self._accepting = False
        async with self._lock:
            await self._close_client_locked(operation="shutdown")

    async def _start_locked(self, *, recovery: bool) -> None:
        if self._client is not None:
            return
        started = perf_counter()
        client = self._client_factory()
        try:
            await client.__aenter__()
        except BaseException:
            # MenuMcpClient already bounds startup and closes its partial stack.
            logger.error(
                "Menu MCP persistent session startup failed",
                extra={
                    "operation": "mcp_recovery" if recovery else "mcp_startup",
                    "duration_ms": round((perf_counter() - started) * 1000, 2),
                    "mcp_session_recovery_count": self._recovery_count,
                },
            )
            raise
        self._client = client
        self._ever_started = True
        if recovery:
            self._recovery_count += 1
        duration_ms = round((perf_counter() - started) * 1000, 2)
        logger.info(
            "Menu MCP persistent session started",
            extra={
                "operation": "mcp_recovery" if recovery else "mcp_startup",
                "mcp_process_startup_ms": duration_ms,
                "mcp_recovery_duration_ms": duration_ms if recovery else None,
                "mcp_session_recovery_count": self._recovery_count,
            },
        )

    async def _invalidate_locked(self, reason: str) -> None:
        logger.warning(
            "Menu MCP persistent session invalidated",
            extra={
                "operation": "mcp_invalidate",
                "outcome": reason,
                "mcp_session_recovery_count": self._recovery_count,
            },
        )
        await self._close_client_locked(operation="mcp_invalidate")

    async def _close_client_locked(self, *, operation: str) -> None:
        client, self._client = self._client, None
        if client is None:
            return
        started = perf_counter()
        try:
            await client.__aexit__(None, None, None)
        except Exception as exc:
            logger.warning(
                "Menu MCP persistent session close failed",
                extra={
                    "operation": operation,
                    "exception_type": type(exc).__name__,
                },
            )
        finally:
            logger.info(
                "Menu MCP persistent session closed",
                extra={
                    "operation": operation,
                    "mcp_process_shutdown_ms": round(
                        (perf_counter() - started) * 1000, 2
                    ),
                    "mcp_session_recovery_count": self._recovery_count,
                },
            )
