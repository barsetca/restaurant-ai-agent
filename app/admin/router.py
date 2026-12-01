from html import escape
import logging
import secrets
from urllib.parse import parse_qs, quote

from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.responses import HTMLResponse
from fastapi.security import HTTPBasic, HTTPBasicCredentials

from app.admin.security import create_csrf_token, credentials_match, verify_csrf_token
from app.admin.sync import (
    AdminSyncBusy,
    AdminSyncGate,
    AdminSyncOrchestrator,
    AdminSyncResult,
    run_gated_sync,
    safe_sync_failure,
)
from app.admin.unanswered import UNANSWERED_LIMIT, UnansweredQuestionRepository
from app.core.config import Settings

logger = logging.getLogger(__name__)
_basic = HTTPBasic(auto_error=False)
_MAX_FORM_BYTES = 4096


def _headers(response: HTMLResponse, nonce: str) -> HTMLResponse:
    response.headers["Cache-Control"] = "no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Content-Security-Policy"] = (
        "default-src 'none'; style-src 'unsafe-inline'; "
        f"script-src 'nonce-{nonce}'; form-action 'self'; "
        "base-uri 'none'; frame-ancestors 'none'"
    )
    response.headers["Referrer-Policy"] = "no-referrer"
    return response


def _page(title: str, body: str, nonce: str) -> str:
    safe_title = escape(title)
    return (
        '<!doctype html><html lang="en"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1">'
        f"<title>{safe_title}</title><style>"
        "body{font:16px system-ui;max-width:920px;margin:2rem auto;"
        "padding:0 1rem;color:#17212b}nav a{margin-right:1rem}"
        "section{border:1px solid #ccd5df;border-radius:8px;padding:1rem;"
        "margin:1rem 0}button{padding:.55rem .9rem}.success{color:#176b31}"
        ".error{color:#9b1c1c}table{border-collapse:collapse;width:100%}"
        "th,td{border-bottom:1px solid #ddd;text-align:left;padding:.6rem;"
        "vertical-align:top}.sync-progress[hidden]{display:none}.spinner{display:"
        "inline-block;width:1em;height:1em;border:2px solid #718096;border-right-"
        "color:transparent;border-radius:50%;vertical-align:-.15em;animation:spin "
        ".8s linear infinite}@keyframes spin{to{transform:rotate(360deg)}}</style>"
        "</head><body><nav>"
        '<a href="/admin">Administration</a>'
        '<a href="/admin/unanswered">Unanswered questions</a></nav>'
        f'{body}<script nonce="{nonce}">'
        "(()=>{const forms=[...document.querySelectorAll('[data-sync-form]')];"
        "const progress=document.getElementById('sync-progress');let submitting=false;"
        "const reset=()=>{submitting=false;forms.forEach(form=>{const button="
        "form.querySelector('button[type=submit]');button.disabled=false;button.textContent="
        "button.dataset.label;});if(progress)progress.hidden=true;};"
        "forms.forEach(form=>form.addEventListener('submit',event=>{if(submitting){"
        "event.preventDefault();return;}submitting=true;forms.forEach(item=>{const button="
        "item.querySelector('button[type=submit]');button.disabled=true;});const active="
        "form.querySelector('button[type=submit]');active.textContent=active.dataset.progressLabel;"
        "if(progress)progress.hidden=false;}));window.addEventListener('pageshow',reset);})();"
        "</script></body></html>"
    )


def _result_html(result: AdminSyncResult | None) -> str:
    if result is None:
        return ""
    css = "success" if result.status == "success" else "error"
    counters = "".join(
        f"<li>{escape(str(key))}: {escape(str(value))}</li>"
        for key, value in sorted(result.counters.items())
    )
    timing = ""
    if result.status == "success" and result.completed_at is not None:
        completed_at = result.completed_at.strftime("%Y-%m-%d %H:%M:%S %Z")
        duration = result.duration_seconds or 0.0
        timing = (
            f"<p>Completed at: {escape(completed_at)}</p>"
            f"<p>Duration: {duration:.1f} s</p>"
        )
    return (
        f'<section class="{css}"><strong>{escape(result.status)}</strong>'
        f"<p>{escape(result.message)}</p><ul>{counters}</ul>{timing}</section>"
    )


def _panel(
    settings: Settings,
    username: str,
    result: AdminSyncResult | None = None,
) -> tuple[str, str]:
    nonce = secrets.token_urlsafe(24)
    spreadsheet_id = settings.google_sheets_spreadsheet_id or ""
    sheets_url = "https://docs.google.com/spreadsheets/d/" + quote(
        spreadsheet_id, safe=""
    )
    sections = []
    for action, label, note in (
        ("faq", "FAQ synchronization", "Empty active FAQ source is rejected."),
        (
            "menu",
            "Menu synchronization",
            "Menu is a complete snapshot; omitted rows become unavailable and "
            "an empty source is rejected.",
        ),
        (
            "settings",
            "Settings synchronization",
            "All six approved Settings keys are required.",
        ),
    ):
        token = create_csrf_token(settings.admin_csrf_secret or "", username, action)
        sections.append(
            f"<section><h2>{escape(label)}</h2><p>{escape(note)}</p>"
            f'<form method="post" action="/admin/sync/{action}" data-sync-form>'
            '<input type="hidden" name="csrf_token" '
            f'value="{escape(token, quote=True)}"><button type="submit" '
            f'data-label="Synchronize {escape(action.title())}" '
            f'data-progress-label="Synchronizing {escape(action.title())}...">'
            f"Synchronize {escape(action.title())}</button></form></section>"
        )
    body = (
        "<h1>Restaurant Administration</h1>"
        "<p>Google Sheets is the editing interface. Synchronization is manual; "
        "successful changes are available without backend restart.</p>"
        f'<p><a href="{escape(sheets_url, quote=True)}" target="_blank" '
        'rel="noopener noreferrer">'
        "Open configured Google Sheets document</a></p>"
        f'{_result_html(result)}<section id="sync-progress" class="sync-progress" '
        'role="status" aria-live="polite" hidden><span class="spinner" '
        'aria-hidden="true"></span> Synchronization in progress. Please wait...</section>'
        f"{''.join(sections)}"
    )
    return _page("Restaurant Administration", body, nonce), nonce


def _panel_response(
    settings: Settings,
    username: str,
    result: AdminSyncResult | None = None,
    *,
    status_code: int = 200,
) -> HTMLResponse:
    page, nonce = _panel(settings, username, result)
    return _headers(HTMLResponse(page, status_code=status_code), nonce)


def _csrf_error_response(settings: Settings, status_code: int) -> HTMLResponse:
    body = (
        '<h1>Restaurant Administration</h1><section class="error">'
        "<h2>The request could not be verified.</h2>"
        "<p>Return to the Admin page and try again.</p>"
        '<p><a href="/admin">Return to Admin</a></p></section>'
    )
    nonce = secrets.token_urlsafe(24)
    return _headers(
        HTMLResponse(
            _page("Admin request rejected", body, nonce), status_code=status_code
        ),
        nonce,
    )


async def _parse_token(request: Request) -> str:
    content_type = request.headers.get("content-type", "").split(";", 1)[0].strip()
    if content_type != "application/x-www-form-urlencoded":
        raise HTTPException(status_code=400, detail="Malformed form submission")
    body = bytearray()
    async for chunk in request.stream():
        if len(body) + len(chunk) > _MAX_FORM_BYTES:
            raise HTTPException(status_code=413, detail="Form submission is too large")
        body.extend(chunk)
    try:
        fields = parse_qs(body.decode("ascii"), strict_parsing=True, max_num_fields=2)
    except (UnicodeDecodeError, ValueError):
        raise HTTPException(
            status_code=400, detail="Malformed form submission"
        ) from None
    if set(fields) != {"csrf_token"} or len(fields["csrf_token"]) != 1:
        raise HTTPException(status_code=400, detail="Malformed form submission")
    return fields["csrf_token"][0]


def build_admin_router(settings: Settings) -> APIRouter:
    router = APIRouter(prefix="/admin", tags=["admin"])
    gate = AdminSyncGate()

    async def authenticate(
        credentials: HTTPBasicCredentials | None = Depends(_basic),
    ) -> str:
        supplied_user = credentials.username if credentials else ""
        supplied_password = credentials.password if credentials else ""
        if not credentials_match(
            supplied_user,
            supplied_password,
            settings.admin_username or "",
            settings.admin_password or "",
        ):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Authentication required",
                headers={"WWW-Authenticate": 'Basic realm="Restaurant Admin"'},
            )
        return supplied_user

    @router.get("", response_class=HTMLResponse)
    async def panel(username: str = Depends(authenticate)) -> HTMLResponse:
        return _panel_response(settings, username)

    @router.get("/unanswered", response_class=HTMLResponse)
    async def unanswered(
        request: Request,
        _username: str = Depends(authenticate),
    ) -> HTMLResponse:
        try:
            repository = UnansweredQuestionRepository(request.app.state.db_engine)
            rows = await repository.latest()
            if rows:
                rendered = "".join(
                    f"<tr><td>{escape(row.created_at.isoformat())}</td>"
                    f"<td>{escape(row.sanitized_question)}</td>"
                    f"<td>{escape(row.escalation_status)}</td></tr>"
                    for row in rows
                )
                content = (
                    "<table><thead><tr><th>Created</th><th>Question</th>"
                    f"<th>Status</th></tr></thead><tbody>{rendered}</tbody></table>"
                )
            else:
                content = "<p>No unanswered questions.</p>"
            body = (
                "<h1>Unanswered questions</h1>"
                f"<p>Latest {UNANSWERED_LIMIT} safe records, newest first.</p>"
                f"{content}"
            )
            nonce = secrets.token_urlsafe(24)
            return _headers(
                HTMLResponse(_page("Unanswered questions", body, nonce)), nonce
            )
        except Exception as exc:
            logger.error(
                "Admin unanswered view failed",
                extra={"exception_type": type(exc).__name__},
            )
            body = (
                '<h1>Unanswered questions</h1><p class="error">'
                "Records are temporarily unavailable.</p>"
            )
            nonce = secrets.token_urlsafe(24)
            return _headers(
                HTMLResponse(
                    _page("Unanswered questions", body, nonce), status_code=503
                ),
                nonce,
            )

    async def run_sync(action: str, request: Request, username: str) -> HTMLResponse:
        try:
            token = await _parse_token(request)
        except HTTPException as exc:
            return _csrf_error_response(settings, exc.status_code)
        if not verify_csrf_token(
            token,
            settings.admin_csrf_secret or "",
            username,
            action,
        ):
            return _csrf_error_response(settings, status.HTTP_403_FORBIDDEN)
        orchestrator = AdminSyncOrchestrator(settings, request.app.state.db_engine)
        operation = getattr(orchestrator, action)
        try:
            result = await run_gated_sync(gate, operation)
            code = 200
        except AdminSyncBusy:
            result = AdminSyncResult(
                "busy",
                "Another synchronization is already running.",
                {},
            )
            return _panel_response(settings, username, result, status_code=409)
        except Exception as exc:
            logger.error(
                "Admin synchronization failed",
                extra={
                    "operation": action,
                    "exception_type": type(exc).__name__,
                },
            )
            result = safe_sync_failure(exc)
            code = 400 if result.status == "validation_failure" else 503
        return _panel_response(settings, username, result, status_code=code)

    @router.post("/sync/faq", response_class=HTMLResponse)
    async def sync_faq(
        request: Request, username: str = Depends(authenticate)
    ) -> HTMLResponse:
        return await run_sync("faq", request, username)

    @router.post("/sync/menu", response_class=HTMLResponse)
    async def sync_menu(
        request: Request, username: str = Depends(authenticate)
    ) -> HTMLResponse:
        return await run_sync("menu", request, username)

    @router.post("/sync/settings", response_class=HTMLResponse)
    async def sync_settings(
        request: Request, username: str = Depends(authenticate)
    ) -> HTMLResponse:
        return await run_sync("settings", request, username)

    return router
