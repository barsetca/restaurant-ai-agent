import asyncio
import re
from unittest.mock import AsyncMock, Mock

import httpx
import pytest
from fastapi import HTTPException
from starlette.requests import Request

from app.admin.router import _parse_token
from app.admin.security import create_csrf_token, verify_csrf_token
from app.admin.sync import (
    AdminSyncGate,
    AdminSyncOrchestrator,
    AdminSyncResult,
    run_gated_sync,
)
from app.core.config import Settings
from app.main import create_app
from app.rag.sync_service import SyncResult

USERNAME = "admin_test"
PASSWORD = "synthetic-password"
CSRF_SECRET = "synthetic-csrf-secret-at-least-32-characters"


def _settings(**changes):
    values = {
        "_env_file": None,
        "admin_enabled": True,
        "admin_username": USERNAME,
        "admin_password": PASSWORD,
        "admin_csrf_secret": CSRF_SECRET,
        "google_sheets_spreadsheet_id": "synthetic-sheet-id",
        "google_credentials_path": "/synthetic/credentials.json",
    }
    values.update(changes)
    return Settings(**values)


def _client(app):
    return httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    )


async def _panel(client):
    return await client.get("/admin", auth=(USERNAME, PASSWORD))


def _streaming_form_request(chunks: list[bytes]) -> Request:
    iterator = iter(chunks)

    async def receive():
        try:
            return {
                "type": "http.request",
                "body": next(iterator),
                "more_body": True,
            }
        except StopIteration:
            return {"type": "http.request", "body": b"", "more_body": False}

    return Request(
        {
            "type": "http",
            "method": "POST",
            "path": "/admin/sync/faq",
            "headers": [
                (b"content-type", b"application/x-www-form-urlencoded"),
            ],
        },
        receive,
    )


def _token(html: str, action: str) -> str:
    match = re.search(
        rf'action="/admin/sync/{action}".*?name="csrf_token" value="([^"]+)"',
        html,
    )
    assert match is not None
    return match.group(1)


async def test_admin_disabled_routes_are_not_registered():
    app = create_app(Settings(_env_file=None))
    async with _client(app) as client:
        for method, path in (
            ("GET", "/admin"),
            ("GET", "/admin/unanswered"),
            ("POST", "/admin/sync/faq"),
        ):
            assert (await client.request(method, path)).status_code == 404
        assert (await client.get("/health/live")).status_code == 200


async def test_all_admin_routes_require_valid_basic_authentication():
    app = create_app(_settings())
    async with _client(app) as client:
        for path in ("/admin", "/admin/unanswered", "/admin/sync/menu"):
            method = "POST" if "/sync/" in path else "GET"
            missing = await client.request(method, path)
            invalid = await client.request(
                method, path, auth=(USERNAME, "wrong-password")
            )
            assert missing.status_code == invalid.status_code == 401
            assert missing.headers["www-authenticate"].startswith("Basic")


async def test_authorized_panel_is_html_safe_and_has_three_post_forms():
    app = create_app(_settings())
    async with _client(app) as client:
        response = await _panel(client)
    assert response.status_code == 200
    assert "Restaurant Administration" in response.text
    assert "synthetic-sheet-id" in response.text
    assert 'target="_blank" rel="noopener noreferrer"' in response.text
    assert response.text.count('method="post"') == 3
    assert "complete snapshot" in response.text
    assert response.headers["cache-control"] == "no-store"
    assert response.headers["x-frame-options"] == "DENY"
    assert PASSWORD not in response.text and CSRF_SECRET not in response.text


async def test_sync_progress_markup_and_nonce_protected_script_are_present():
    app = create_app(_settings())
    async with _client(app) as client:
        response = await _panel(client)
    assert response.status_code == 200
    assert response.text.count('<form method="post" action="/admin/sync/') == 3
    assert response.text.count('data-label="Synchronize ') == 3
    assert response.text.count('data-progress-label="Synchronizing ') == 3
    assert 'id="sync-progress"' in response.text
    assert 'aria-live="polite"' in response.text
    assert "Synchronization in progress. Please wait..." in response.text
    assert "disabled" not in re.search(
        r'<button type="submit"[^>]*>', response.text
    ).group(0)
    nonce = re.search(r'<script nonce="([^"]+)">', response.text)
    assert nonce is not None
    assert (
        f"script-src 'nonce-{nonce.group(1)}'"
        in response.headers["content-security-policy"]
    )
    assert (
        "unsafe-inline"
        not in response.headers["content-security-policy"].split("script-src", 1)[1]
    )


@pytest.mark.parametrize("action", ["faq", "menu", "settings"])
async def test_successful_sync_shows_completion_metadata_and_restores_panel(
    monkeypatch, action
):
    operation = AsyncMock(
        return_value=AdminSyncResult("success", f"{action} completed.", {"updated": 1})
    )
    monkeypatch.setattr(AdminSyncOrchestrator, action, operation)
    app = create_app(_settings())
    app.state.db_engine = object()
    async with _client(app) as client:
        panel = await _panel(client)
        response = await client.post(
            f"/admin/sync/{action}",
            auth=(USERNAME, PASSWORD),
            data={"csrf_token": _token(panel.text, action)},
        )
    assert response.status_code == 200
    assert f"{action} completed." in response.text
    assert "Completed at:" in response.text
    assert "UTC" in response.text
    assert re.search(r"Duration: [0-9]+\.[0-9] s", response.text)
    assert 'id="sync-progress"' in response.text
    assert (
        'id="sync-progress" class="sync-progress" role="status" aria-live="polite" hidden'
        in response.text
    )
    buttons = re.findall(r'<button type="submit"[^>]*>', response.text)
    assert len(buttons) == 3
    assert all("disabled" not in button for button in buttons)


async def test_get_sync_path_never_executes_operation(monkeypatch):
    operation = AsyncMock()
    monkeypatch.setattr(AdminSyncOrchestrator, "faq", operation)
    app = create_app(_settings())
    async with _client(app) as client:
        response = await client.get("/admin/sync/faq", auth=(USERNAME, PASSWORD))
    assert response.status_code == 405
    operation.assert_not_awaited()


@pytest.mark.parametrize("action", ["faq", "menu", "settings"])
async def test_valid_csrf_executes_exactly_one_sync(monkeypatch, action):
    operation = AsyncMock(
        return_value=AdminSyncResult("success", "completed", {"updated": 1})
    )
    monkeypatch.setattr(AdminSyncOrchestrator, action, operation)
    app = create_app(_settings())
    app.state.db_engine = object()
    async with _client(app) as client:
        panel = await _panel(client)
        response = await client.post(
            f"/admin/sync/{action}",
            auth=(USERNAME, PASSWORD),
            data={"csrf_token": _token(panel.text, action)},
        )
    assert response.status_code == 200
    assert "updated: 1" in response.text
    operation.assert_awaited_once_with()


async def test_missing_invalid_and_wrong_action_csrf_execute_no_sync(monkeypatch):
    operation = AsyncMock()
    monkeypatch.setattr(AdminSyncOrchestrator, "menu", operation)
    app = create_app(_settings())
    app.state.db_engine = object()
    async with _client(app) as client:
        panel = await _panel(client)
        submissions = (
            {},
            {"csrf_token": "invalid"},
            {"csrf_token": _token(panel.text, "faq")},
        )
        for data in submissions:
            response = await client.post(
                "/admin/sync/menu", auth=(USERNAME, PASSWORD), data=data
            )
            assert response.status_code in {400, 403}
    operation.assert_not_awaited()


async def test_csrf_rejections_render_safe_admin_html_and_do_not_sync(monkeypatch):
    operation = AsyncMock()
    monkeypatch.setattr(AdminSyncOrchestrator, "faq", operation)
    app = create_app(_settings())
    app.state.db_engine = object()
    expired = create_csrf_token(CSRF_SECRET, USERNAME, "faq", now=0)
    async with _client(app) as client:
        for token in (None, "invalid", expired):
            data = {} if token is None else {"csrf_token": token}
            response = await client.post(
                "/admin/sync/faq", auth=(USERNAME, PASSWORD), data=data
            )
            assert response.status_code in {400, 403}
            assert "The request could not be verified." in response.text
            assert 'href="/admin">Return to Admin</a>' in response.text
            assert response.headers["cache-control"] == "no-store"
            assert "script-src 'nonce-" in response.headers["content-security-policy"]
            assert CSRF_SECRET not in response.text
            if token:
                assert token not in response.text
    operation.assert_not_awaited()


def test_csrf_expiry_and_action_binding():
    token = create_csrf_token(CSRF_SECRET, USERNAME, "faq", now=100)
    assert verify_csrf_token(token, CSRF_SECRET, USERNAME, "faq", now=100)
    assert not verify_csrf_token(token, CSRF_SECRET, USERNAME, "menu", now=100)
    assert not verify_csrf_token(token, CSRF_SECRET, USERNAME, "faq", now=1001)


async def test_oversized_and_malformed_forms_are_rejected(monkeypatch):
    operation = AsyncMock()
    monkeypatch.setattr(AdminSyncOrchestrator, "faq", operation)
    app = create_app(_settings())
    app.state.db_engine = object()
    async with _client(app) as client:
        oversized = await client.post(
            "/admin/sync/faq",
            auth=(USERNAME, PASSWORD),
            content=b"csrf_token=" + b"x" * 5000,
            headers={"content-type": "application/x-www-form-urlencoded"},
        )
        malformed = await client.post(
            "/admin/sync/faq",
            auth=(USERNAME, PASSWORD),
            content=b"csrf_token",
            headers={"content-type": "application/x-www-form-urlencoded"},
        )
    assert oversized.status_code == 413
    assert malformed.status_code == 400
    operation.assert_not_awaited()


async def test_streamed_form_without_content_length_stops_at_size_limit():
    request = _streaming_form_request([b"csrf_token=", b"x" * 4096])
    with pytest.raises(HTTPException) as captured:
        await _parse_token(request)
    assert captured.value.status_code == 413


async def test_streamed_form_within_limit_parses_without_content_length():
    request = _streaming_form_request([b"csrf_", b"token=valid-token"])
    assert await _parse_token(request) == "valid-token"


async def test_oversized_chunked_form_without_content_length_skips_sync(monkeypatch):
    operation = AsyncMock()
    monkeypatch.setattr(AdminSyncOrchestrator, "faq", operation)
    app = create_app(_settings())
    app.state.db_engine = object()

    async def body_chunks():
        yield b"csrf_token="
        yield b"x" * 4096

    async with _client(app) as client:
        response = await client.post(
            "/admin/sync/faq",
            auth=(USERNAME, PASSWORD),
            content=body_chunks(),
            headers={"content-type": "application/x-www-form-urlencoded"},
        )
    assert response.status_code == 413
    operation.assert_not_awaited()


async def test_gate_is_race_safe_and_released_after_failure():
    gate = AdminSyncGate()
    assert await gate.acquire()
    assert not await gate.acquire()
    await gate.release()
    assert await gate.acquire()
    await gate.release()


async def test_concurrent_admin_sync_is_busy_and_gate_releases(monkeypatch):
    started = asyncio.Event()
    finish = asyncio.Event()

    async def slow(_self):
        started.set()
        await finish.wait()
        return AdminSyncResult("success", "completed", {})

    monkeypatch.setattr(AdminSyncOrchestrator, "menu", slow)
    app = create_app(_settings())
    app.state.db_engine = object()
    async with _client(app) as client:
        panel = await _panel(client)
        token = _token(panel.text, "menu")
        first = asyncio.create_task(
            client.post(
                "/admin/sync/menu",
                auth=(USERNAME, PASSWORD),
                data={"csrf_token": token},
            )
        )
        await asyncio.wait_for(started.wait(), timeout=1)
        second = await client.post(
            "/admin/sync/menu",
            auth=(USERNAME, PASSWORD),
            data={"csrf_token": token},
        )
        assert second.status_code == 409
        finish.set()
        assert (await asyncio.wait_for(first, timeout=1)).status_code == 200


async def test_gate_releases_after_sync_failure(monkeypatch):
    operation = AsyncMock(
        side_effect=[
            RuntimeError("private external body"),
            AdminSyncResult("success", "completed", {}),
        ]
    )
    monkeypatch.setattr(AdminSyncOrchestrator, "settings", operation)
    app = create_app(_settings())
    app.state.db_engine = object()
    async with _client(app) as client:
        panel = await _panel(client)
        token = _token(panel.text, "settings")
        failed = await client.post(
            "/admin/sync/settings",
            auth=(USERNAME, PASSWORD),
            data={"csrf_token": token},
        )
        succeeded = await client.post(
            "/admin/sync/settings",
            auth=(USERNAME, PASSWORD),
            data={"csrf_token": token},
        )
    assert failed.status_code == 503
    assert "private external body" not in failed.text
    assert succeeded.status_code == 200


async def test_cancellation_keeps_gate_until_underlying_sync_finishes():
    started = asyncio.Event()
    finish = asyncio.Event()

    async def slow():
        started.set()
        await finish.wait()
        return AdminSyncResult("success", "completed", {})

    gate = AdminSyncGate()
    request = asyncio.create_task(run_gated_sync(gate, slow))
    await asyncio.wait_for(started.wait(), timeout=1)
    request.cancel()
    await asyncio.sleep(0)
    assert not await gate.acquire()
    finish.set()
    with pytest.raises(asyncio.CancelledError):
        await asyncio.wait_for(request, timeout=1)
    for _ in range(20):
        if await gate.acquire():
            await gate.release()
            break
        await asyncio.sleep(0.01)
    else:
        pytest.fail("gate was not released after the underlying operation completed")


async def test_printable_ascii_password_authenticates_successfully():
    password = "Safe!Ascii#12"
    app = create_app(_settings(admin_password=password))
    async with _client(app) as client:
        response = await client.get("/admin", auth=(USERNAME, password))
    assert response.status_code == 200


async def test_repeated_cancellation_does_not_release_gate_early():
    started = asyncio.Event()
    finish = asyncio.Event()

    async def slow():
        started.set()
        await finish.wait()
        return AdminSyncResult("success", "completed", {})

    gate = AdminSyncGate()
    request = asyncio.create_task(run_gated_sync(gate, slow))
    await asyncio.wait_for(started.wait(), timeout=1)
    request.cancel()
    request.cancel()
    with pytest.raises(asyncio.CancelledError):
        await asyncio.wait_for(request, timeout=1)
    assert not await gate.acquire()
    finish.set()
    for _ in range(20):
        if await gate.acquire():
            await gate.release()
            break
        await asyncio.sleep(0.01)
    else:
        pytest.fail("gate was not released after the underlying operation completed")


async def test_cancelled_waiter_consumes_underlying_failure_and_releases_gate():
    started = asyncio.Event()
    finish = asyncio.Event()

    async def failing():
        started.set()
        await finish.wait()
        raise RuntimeError("synthetic operation failure")

    gate = AdminSyncGate()
    request = asyncio.create_task(run_gated_sync(gate, failing))
    await asyncio.wait_for(started.wait(), timeout=1)
    request.cancel()
    with pytest.raises(asyncio.CancelledError):
        await asyncio.wait_for(request, timeout=1)
    assert not await gate.acquire()
    finish.set()
    for _ in range(20):
        if await gate.acquire():
            await gate.release()
            break
        await asyncio.sleep(0.01)
    else:
        pytest.fail("gate was not released after underlying failure")


async def test_faq_orchestrator_always_closes_its_private_store(monkeypatch):
    store = Mock()
    store.close = AsyncMock()
    service = Mock()
    service.sync = AsyncMock(side_effect=RuntimeError("synthetic external body"))
    monkeypatch.setattr(
        "app.admin.sync.build_faq_sync_service", Mock(return_value=(service, store))
    )
    with pytest.raises(RuntimeError):
        await AdminSyncOrchestrator(_settings(), object()).faq()
    store.close.assert_awaited_once_with()


async def test_faq_orchestrator_closes_private_store_after_success(monkeypatch):
    store = Mock()
    store.close = AsyncMock()
    service = Mock()
    service.sync = AsyncMock(
        return_value=SyncResult(
            added=1,
            updated=0,
            removed=0,
            skipped_unchanged=0,
            skipped_inactive=0,
            skipped_empty=0,
            errors=0,
        )
    )
    monkeypatch.setattr(
        "app.admin.sync.build_faq_sync_service", Mock(return_value=(service, store))
    )
    result = await AdminSyncOrchestrator(_settings(), object()).faq()
    assert result.counters["added"] == 1
    service.sync.assert_awaited_once_with(allow_empty_source=False)
    store.close.assert_awaited_once_with()
