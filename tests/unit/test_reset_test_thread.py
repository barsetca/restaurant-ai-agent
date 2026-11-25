import argparse
import json
import logging
import sys
from types import SimpleNamespace

import pytest

import scripts.reset_test_thread as cli
from app.bot.handlers import conversation_id_for_chat_id


THREAD = "telegram:v1:" + "a" * 64
OTHER = "telegram:v1:" + "b" * 64
SECRET = "synthetic-hmac-secret-at-least-32-characters"


def _args(mode: str, **values: object) -> argparse.Namespace:
    defaults = {
        "mode": mode,
        "thread_id": THREAD,
        "confirm_thread_id": THREAD,
        "chat_id": None,
    }
    defaults.update(values)
    return argparse.Namespace(**defaults)


def _settings(**values: object) -> SimpleNamespace:
    defaults = {
        "database_url": "postgresql+asyncpg://u:secret@localhost/test_reset",
        "thread_id_hmac_secret": SECRET,
        "thread_id_hmac_key_id": "v1",
    }
    defaults.update(values)
    return SimpleNamespace(**defaults)


def test_thread_and_chat_identifiers_are_exact() -> None:
    assert cli.validate_thread_id(THREAD) == THREAD
    for invalid in (
        "",
        "*",
        "telegram:v1:short",
        "telegram:v1:" + "A" * 64,
        THREAD + "*",
        "telegram:v1:" + "a" * 63 + "%",
    ):
        with pytest.raises(cli.CliError) as caught:
            cli.validate_thread_id(invalid)
        assert caught.value.code == "INVALID_THREAD_ID"
    assert cli.validate_chat_id("-100123456789") == -100123456789
    for invalid in ("", "0", "+12", "1.5", "*", "123x"):
        with pytest.raises(cli.CliError):
            cli.validate_chat_id(invalid)


def test_every_command_requires_explicit_development(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    for value in (None, "production", "dev", "Development"):
        if value is None:
            monkeypatch.delenv("APP_ENV", raising=False)
        else:
            monkeypatch.setenv("APP_ENV", value)
        with pytest.raises(cli.CliError) as caught:
            cli.require_development()
        assert caught.value.code == "INVALID_ENVIRONMENT"


def test_confirmation_is_exact_and_checked_before_settings(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("APP_ENV", "development")
    called = False

    def settings() -> object:
        nonlocal called
        called = True
        raise AssertionError

    monkeypatch.setattr(cli, "get_settings", settings)
    result = cli.asyncio.run(cli._run(_args("reset", confirm_thread_id=OTHER)))
    assert result == 1
    assert called is False


@pytest.mark.parametrize(
    "argv",
    [
        ["reset_test_thread", "status"],
        ["reset_test_thread", "reset", "--thread-id", THREAD],
    ],
)
def test_parser_rejects_missing_thread_or_confirmation(
    monkeypatch: pytest.MonkeyPatch, argv: list[str]
) -> None:
    monkeypatch.setattr(sys, "argv", argv)
    try:
        with pytest.raises(SystemExit) as caught:
            cli.main()
        assert caught.value.code == 2
    finally:
        logging.disable(logging.NOTSET)


def test_resolve_thread_uses_production_helper_without_echoing_chat_id(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("APP_ENV", "development")
    chat_id = "-100123456789"
    result = cli.resolve_thread(chat_id, SECRET, "current-key")
    assert result == {
        "thread_id": conversation_id_for_chat_id(int(chat_id), SECRET, "current-key")
    }
    rendered = json.dumps(result)
    assert chat_id not in rendered
    assert SECRET not in rendered


@pytest.mark.asyncio
async def test_status_is_read_only_and_reports_database_and_snapshot_count(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("APP_ENV", "development")
    statements: list[str] = []
    rows = iter([("reset_test",), (3,), (2,), (1,)])

    class Cursor:
        async def fetchone(self) -> tuple[object]:
            return next(rows)

    class Connection:
        async def execute(self, statement: str, _params: object = None) -> Cursor:
            statements.append(statement)
            return Cursor()

        async def __aenter__(self) -> "Connection":
            return self

        async def __aexit__(self, *_: object) -> None:
            return None

    async def connect(_: str) -> Connection:
        return Connection()

    checkpoint = SimpleNamespace(
        checkpoint={
            "channel_values": {
                "confirmed_order": {"synthetic": True},
                "confirmed_order_archive": [{}, {}, {}, {}],
            }
        }
    )

    class Saver:
        async def aget_tuple(self, _: object) -> object:
            return checkpoint

    class SaverContext:
        async def __aenter__(self) -> Saver:
            return Saver()

        async def __aexit__(self, *_: object) -> None:
            return None

    monkeypatch.setattr(cli.AsyncConnection, "connect", connect)
    monkeypatch.setattr(cli, "open_checkpoint_saver", lambda *_a, **_k: SaverContext())
    result = await cli.status("postgresql://safe", THREAD)
    assert result["database"] == "reset_test"
    assert result["confirmed_snapshots"] == 5
    assert result["records"] == {
        "checkpoints": 3,
        "checkpoint_blobs": 2,
        "checkpoint_writes": 1,
    }
    assert all(
        statement.lstrip().upper().startswith("SELECT") for statement in statements
    )


@pytest.mark.asyncio
async def test_settings_and_database_errors_are_redacted(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("APP_ENV", "development")
    pii = "Synthetic Person +34999999999"
    credential = "postgresql://admin:synthetic-password@secret-host/private"

    def broken_settings() -> object:
        raise RuntimeError(f"{pii} {credential}")

    monkeypatch.setattr(cli, "get_settings", broken_settings)
    assert await cli._run(_args("status")) == 1
    output = capsys.readouterr()
    assert "CONFIGURATION_ERROR" in output.out
    assert pii not in output.out + output.err
    assert credential not in output.out + output.err

    monkeypatch.setattr(cli, "get_settings", lambda: _settings())

    async def broken_status(*_: object) -> object:
        raise RuntimeError(f"{pii} {credential}")

    monkeypatch.setattr(cli, "status", broken_status)
    assert await cli._run(_args("status")) == 1
    output = capsys.readouterr()
    assert "INTERNAL_ERROR" in output.out
    assert pii not in output.out + output.err
    assert credential not in output.out + output.err


@pytest.mark.asyncio
async def test_reset_failure_is_unknown_and_never_retried(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("APP_ENV", "development")
    calls = 0

    class Saver:
        async def aprune(self, *_: object, **__: object) -> None:
            nonlocal calls
            calls += 1
            raise RuntimeError("synthetic-password Synthetic Person")

    class Context:
        async def __aenter__(self) -> Saver:
            return Saver()

        async def __aexit__(self, *_: object) -> None:
            return None

    monkeypatch.setattr(cli, "open_checkpoint_saver", lambda *_a, **_k: Context())
    with pytest.raises(cli.CliError) as caught:
        await cli.reset("postgresql://safe", THREAD, THREAD)
    assert caught.value.code == "RESET_OUTCOME_UNKNOWN"
    assert caught.value.retry_status is True
    assert calls == 1


@pytest.mark.asyncio
async def test_post_reset_verification_failure_is_not_success(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("APP_ENV", "development")

    class Saver:
        async def aprune(self, *_: object, **__: object) -> None:
            return None

    class Context:
        async def __aenter__(self) -> Saver:
            return Saver()

        async def __aexit__(self, *_: object) -> None:
            return None

    monkeypatch.setattr(cli, "open_checkpoint_saver", lambda *_a, **_k: Context())

    async def broken(*_: object) -> object:
        raise RuntimeError("credential")

    monkeypatch.setattr(cli, "status", broken)
    with pytest.raises(cli.CliError) as caught:
        await cli.reset("postgresql://safe", THREAD, THREAD)
    assert caught.value.code == "VERIFICATION_FAILED"
    assert caught.value.retry_status is True


def test_snapshot_count_never_treats_unknown_as_zero() -> None:
    assert cli._snapshot_count(None) == "unavailable"
    assert cli._snapshot_count(object()) == "unknown"
    assert cli._snapshot_count(SimpleNamespace(checkpoint={"channel_values": {}})) == 0
    assert (
        cli._snapshot_count(
            SimpleNamespace(
                checkpoint={"channel_values": {"confirmed_order_archive": "bad"}}
            )
        )
        == "unknown"
    )
