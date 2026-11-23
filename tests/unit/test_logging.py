import json
import logging
import sys
from time import perf_counter

import httpx
import pytest

from app.bot.bootstrap import _telegram_request_started, _telegram_response_received
from app.bot.catalog_runtime import CatalogReadTimings, _timing
from app.core.logging import JsonFormatter, SecretRedactor

TELEGRAM_TOKEN = "123456789:synthetic_telegram_token_value_12345"
OPENAI_KEY = "sk-proj-synthetic_openai_key_value_12345"
CUSTOM_SECRET = "synthetic-database-password"


def _format(
    record: logging.LogRecord, redactor: SecretRedactor | None = None
) -> dict[str, object]:
    (redactor or SecretRedactor()).redact_record(record)
    return json.loads(JsonFormatter().format(record))


def test_redacts_plain_message_and_keeps_diagnostics() -> None:
    record = logging.LogRecord(
        "httpx",
        logging.INFO,
        __file__,
        1,
        (
            "POST https://api.telegram.org/bot"
            f"{TELEGRAM_TOKEN}/getUpdates status=200 duration_ms=42 "
            f"Authorization: Bearer {OPENAI_KEY}"
        ),
        (),
        None,
    )
    record.http_method = "POST"
    record.endpoint = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/getUpdates"
    record.status_code = 200
    record.duration_ms = 42

    payload = _format(record)
    rendered = json.dumps(payload)

    assert TELEGRAM_TOKEN not in rendered
    assert OPENAI_KEY not in rendered
    assert "https://api.telegram.org/bot[REDACTED]/getUpdates" in payload["message"]
    assert payload["http_method"] == "POST"
    assert payload["endpoint"] == "https://api.telegram.org/bot[REDACTED]/getUpdates"
    assert payload["status_code"] == 200
    assert payload["duration_ms"] == 42


def test_redacts_parameterized_message_args_and_known_secret() -> None:
    record = logging.LogRecord(
        "httpx",
        logging.INFO,
        __file__,
        1,
        'HTTP Request: %s %s "%s %d %s" api_key=%s',
        (
            "POST",
            httpx.URL(f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage"),
            "HTTP/1.1",
            200,
            "OK",
            CUSTOM_SECRET,
        ),
        None,
    )

    payload = _format(record, SecretRedactor((CUSTOM_SECRET,)))
    message = str(payload["message"])

    assert TELEGRAM_TOKEN not in message
    assert CUSTOM_SECRET not in message
    assert "POST" in message
    assert "/sendMessage" in message
    assert "200 OK" in message


def test_redacts_exception_message_and_traceback() -> None:
    try:
        raise RuntimeError(
            "request failed for "
            f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/getMe "
            f"with Authorization=Bearer {OPENAI_KEY}"
        )
    except RuntimeError:
        record = logging.LogRecord(
            "telegram.ext.Updater",
            logging.ERROR,
            __file__,
            1,
            "Polling request failed",
            (),
            exc_info=sys.exc_info(),
        )

    payload = _format(record)
    rendered = json.dumps(payload)
    exception = str(payload["exception"])

    assert TELEGRAM_TOKEN not in rendered
    assert OPENAI_KEY not in rendered
    assert "RuntimeError" in exception
    assert "/getMe" in exception
    assert "[REDACTED]" in exception
    assert record.exc_info is None


def test_redacts_authorization_mapping_and_url_password() -> None:
    record = logging.LogRecord(
        "client",
        logging.DEBUG,
        __file__,
        1,
        "headers=%r database=%s",
        (
            {"Authorization": f"Bearer {OPENAI_KEY}", "X-Api-Key": OPENAI_KEY},
            f"postgresql://restaurant:{CUSTOM_SECRET}@postgres:5432/restaurant",
        ),
        None,
    )

    payload = _format(record, SecretRedactor((CUSTOM_SECRET,)))
    message = str(payload["message"])

    assert OPENAI_KEY not in message
    assert CUSTOM_SECRET not in message
    assert "postgres:5432/restaurant" in message
    assert message.count("[REDACTED]") >= 3


@pytest.mark.anyio
async def test_telegram_http_timing_log_has_safe_diagnostics(
    caplog: pytest.LogCaptureFixture,
) -> None:
    request = httpx.Request(
        "POST",
        f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/getUpdates",
    )
    await _telegram_request_started(request)
    response = httpx.Response(200, request=request)

    with caplog.at_level(logging.INFO, logger="app.bot.bootstrap"):
        await _telegram_response_received(response)

    record = caplog.records[-1]
    assert record.getMessage() == "Telegram HTTP request completed"
    assert record.http_method == "POST"
    assert record.endpoint == "/getUpdates"
    assert record.status_code == 200
    assert isinstance(record.duration_ms, float)
    assert record.duration_ms >= 0
    assert TELEGRAM_TOKEN not in str(record.__dict__)


def test_catalog_timing_phases_are_preserved_by_json_formatter(
    caplog: pytest.LogCaptureFixture,
) -> None:
    reads = CatalogReadTimings(
        session_setup=0.004,
        session_shutdown=0.001,
        get_dish=0.002,
        inspect_cart=0.001,
        get_dish_calls=1,
        inspect_cart_calls=1,
    )
    with caplog.at_level(logging.INFO, logger="app.bot.catalog_runtime"):
        _timing(
            "catalog_mutation",
            perf_counter() - 0.01,
            lock_wait=0.001,
            checkpoint_load=0.002,
            mcp_mutation=0.003,
            graph_checkpoint=0.002,
            telegram_delivery=0.001,
            acknowledgement=0.001,
            ui_render=0.0005,
            reads=reads,
        )

    payload = _format(caplog.records[-1])
    expected = {
        "lock_wait_ms",
        "checkpoint_load_ms",
        "mcp_mutation_ms",
        "graph_checkpoint_ms",
        "telegram_delivery_ms",
        "acknowledgement_ms",
        "total_ms",
        "catalog_io_ms",
        "mcp_session_setup_ms",
        "mcp_session_shutdown_ms",
        "mcp_tool_calls_ms",
        "get_dish_ms",
        "inspect_cart_ms",
        "ui_render_ms",
        "runtime_overhead_ms",
    }
    assert expected <= payload.keys()
    assert payload["operation"] == "catalog_mutation"
    assert all(isinstance(payload[field], float) for field in expected)
    assert payload["total_ms"] >= 0
    assert payload["get_dish_calls"] == 1
    assert payload["inspect_cart_calls"] == 1
    assert payload["catalog_io_ms"] == 8.0
    assert "payload" not in payload and "token" not in payload
