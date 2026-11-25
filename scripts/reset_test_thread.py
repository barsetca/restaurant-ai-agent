"""Manual DEV-only reset of one exact Telegram LangGraph checkpoint thread."""

import argparse
import asyncio
from dataclasses import dataclass
from getpass import getpass
import json
import logging
import os
import re
from typing import Any

from psycopg import AsyncConnection

from app.agent.checkpoint import checkpoint_connection_uri, open_checkpoint_saver
from app.bot.handlers import conversation_id_for_chat_id
from app.core.config import get_settings

_THREAD = re.compile(r"telegram:[A-Za-z0-9_-]{1,32}:[0-9a-f]{64}\Z")
_TABLES = ("checkpoints", "checkpoint_blobs", "checkpoint_writes")


@dataclass(frozen=True)
class CliError(Exception):
    code: str
    message: str
    retry_status: bool = False


def _error(code: str, message: str, *, retry_status: bool = False) -> CliError:
    return CliError(code, message, retry_status)


def require_development() -> None:
    if os.environ.get("APP_ENV") != "development":
        raise _error(
            "INVALID_ENVIRONMENT",
            "APP_ENV=development must be set explicitly.",
        )


def validate_thread_id(thread_id: str) -> str:
    if not _THREAD.fullmatch(thread_id):
        raise _error(
            "INVALID_THREAD_ID",
            "An exact Telegram HMAC thread ID is required.",
        )
    return thread_id


def validate_chat_id(value: str) -> int:
    if not re.fullmatch(r"-?[1-9][0-9]{0,19}", value):
        raise _error(
            "INVALID_CHAT_ID", "An exact numeric Telegram chat ID is required."
        )
    chat_id = int(value)
    if not -(2**63) <= chat_id < 2**63:
        raise _error(
            "INVALID_CHAT_ID", "Telegram chat ID is outside the supported range."
        )
    return chat_id


def resolve_thread(
    chat_id: str, hmac_secret: str | None, key_id: str
) -> dict[str, object]:
    require_development()
    if not hmac_secret or len(hmac_secret) < 32:
        raise _error("HMAC_CONFIGURATION_ERROR", "Thread identity is not configured.")
    return {
        "thread_id": conversation_id_for_chat_id(
            validate_chat_id(chat_id), hmac_secret, key_id
        )
    }


def _snapshot_count(checkpoint: object) -> int | str:
    if checkpoint is None:
        return "unavailable"
    data = getattr(checkpoint, "checkpoint", None)
    if not isinstance(data, dict):
        return "unknown"
    values = data.get("channel_values")
    if not isinstance(values, dict):
        return "unknown"
    current = 1 if isinstance(values.get("confirmed_order"), dict) else 0
    archive = values.get("confirmed_order_archive", [])
    if not isinstance(archive, list):
        return "unknown"
    return current + sum(isinstance(item, dict) for item in archive)


async def status(database_url: str, thread_id: str) -> dict[str, object]:
    require_development()
    thread_id = validate_thread_id(thread_id)
    try:
        async with await AsyncConnection.connect(
            checkpoint_connection_uri(database_url)
        ) as conn:
            result = await conn.execute("SELECT current_database()")
            database = (await result.fetchone())[0]
            counts: dict[str, int] = {}
            for table in _TABLES:
                result = await conn.execute(
                    f"SELECT count(*) FROM {table} WHERE thread_id = %s", (thread_id,)
                )
                counts[table] = (await result.fetchone())[0]
    except CliError:
        raise
    except Exception:
        raise _error(
            "STATUS_FAILED", "Unable to inspect checkpoint state safely."
        ) from None
    snapshot_count: int | str = "unknown"
    if counts["checkpoints"] == 0:
        snapshot_count = "unavailable"
    else:
        try:
            async with open_checkpoint_saver(database_url, pool_max_size=1) as saver:
                checkpoint = await saver.aget_tuple(
                    {"configurable": {"thread_id": thread_id}}
                )
            snapshot_count = _snapshot_count(checkpoint)
        except Exception:
            snapshot_count = "unknown"
    return {
        "database": database,
        "thread_id_valid": True,
        "found": any(counts.values()),
        "records": counts,
        "confirmed_snapshots": snapshot_count,
        "reset_allowed": True,
    }


async def reset(
    database_url: str, thread_id: str, confirmation: str
) -> dict[str, object]:
    require_development()
    thread_id = validate_thread_id(thread_id)
    if confirmation != thread_id:
        raise _error(
            "CONFIRMATION_MISMATCH",
            "The confirmation must exactly match the target thread ID.",
        )
    operation_started = False
    try:
        async with open_checkpoint_saver(database_url, pool_max_size=1) as saver:
            operation_started = True
            try:
                await saver.aprune([thread_id], strategy="delete")
            except Exception:
                raise _error(
                    "RESET_OUTCOME_UNKNOWN",
                    "Reset did not complete; do not retry it automatically. Run status.",
                    retry_status=True,
                ) from None
    except CliError:
        raise
    except Exception:
        if operation_started:
            raise _error(
                "RESET_OUTCOME_UNKNOWN",
                "Reset did not complete; do not retry it automatically. Run status.",
                retry_status=True,
            ) from None
        raise _error(
            "DATABASE_CONNECTION_FAILED",
            "Unable to connect to the checkpoint database.",
        ) from None
    try:
        result = await status(database_url, thread_id)
    except Exception:
        raise _error(
            "VERIFICATION_FAILED",
            "Reset may have committed, but verification failed. Run status.",
            retry_status=True,
        ) from None
    if result["found"]:
        raise _error(
            "VERIFICATION_FAILED",
            "Checkpoint records remain after reset. Run status; do not retry automatically.",
            retry_status=True,
        )
    return result


async def _run(args: argparse.Namespace) -> int:
    try:
        require_development()
        if args.mode in {"status", "reset"}:
            validate_thread_id(args.thread_id)
            if args.mode == "reset" and args.confirm_thread_id != args.thread_id:
                raise _error(
                    "CONFIRMATION_MISMATCH",
                    "The confirmation must exactly match the target thread ID.",
                )
        try:
            settings = get_settings()
        except Exception:
            raise _error(
                "CONFIGURATION_ERROR", "Application settings are invalid."
            ) from None
        if args.mode == "resolve-thread":
            raw_chat_id = args.chat_id
            if raw_chat_id is None:
                raw_chat_id = getpass("Telegram chat ID: ")
            result = resolve_thread(
                raw_chat_id,
                settings.thread_id_hmac_secret,
                settings.thread_id_hmac_key_id,
            )
        else:
            database_url = settings.database_url
            if not database_url:
                raise _error("CONFIGURATION_ERROR", "Database is not configured.")
            result = await (
                status(database_url, args.thread_id)
                if args.mode == "status"
                else reset(database_url, args.thread_id, args.confirm_thread_id)
            )
        print(json.dumps(result, sort_keys=True))
        return 0
    except CliError as exc:
        payload: dict[str, Any] = {
            "status": "error",
            "code": exc.code,
            "message": exc.message,
        }
        if exc.retry_status:
            payload["next_action"] = "run_status"
        print(json.dumps(payload, sort_keys=True))
        return 1
    except Exception:
        print(
            json.dumps(
                {
                    "status": "error",
                    "code": "INTERNAL_ERROR",
                    "message": "The operation failed safely.",
                },
                sort_keys=True,
            )
        )
        return 1


def main() -> int:
    # The standalone destructive CLI never emits third-party exception details.
    logging.disable(logging.CRITICAL)
    parser = argparse.ArgumentParser(
        description="DEV-only exact checkpoint-thread reset"
    )
    sub = parser.add_subparsers(dest="mode", required=True)
    for mode in ("status", "reset"):
        item = sub.add_parser(mode)
        item.add_argument("--thread-id", required=True)
        if mode == "reset":
            item.add_argument("--confirm-thread-id", required=True)
    resolver = sub.add_parser("resolve-thread")
    resolver.add_argument(
        "--chat-id",
        help="Exact chat ID (less safe: may be retained in shell history/process list)",
    )
    return asyncio.run(_run(parser.parse_args()))


if __name__ == "__main__":
    raise SystemExit(main())
