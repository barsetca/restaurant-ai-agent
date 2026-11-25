import io
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import pytest
from PIL import Image
from telegram.error import BadRequest, TimedOut

from app.bot.catalog_delivery import (
    CatalogDeliveryOutcome,
    deliver_catalog_screen,
)
from app.catalog_ui.models import CatalogMessageKind, CatalogUiState
from app.catalog_ui.rendering import RenderData, prepare_render, render_screen


@pytest.fixture(autouse=True)
def synchronous_worker_in_sandbox(monkeypatch):
    async def run(function, *args):
        return function(*args)

    monkeypatch.setattr("app.bot.catalog_media.asyncio.to_thread", run)


def pending():
    state = CatalogUiState()
    return prepare_render(
        state, render_screen(state, RenderData()), token="token001"
    ).pending_render


async def test_edit_success_uses_confirmed_message_id() -> None:
    bot = SimpleNamespace(
        edit_message_text=AsyncMock(return_value=SimpleNamespace(message_id=42)),
        send_message=AsyncMock(),
    )
    result = await deliver_catalog_screen(
        bot, chat_id=1, pending=pending(), active_message_id=42
    )
    assert result.outcome is CatalogDeliveryOutcome.SUCCESS
    assert result.message_id == 42
    bot.send_message.assert_not_awaited()


async def test_definitive_edit_rejection_allows_one_send_fallback() -> None:
    bot = SimpleNamespace(
        edit_message_text=AsyncMock(
            side_effect=BadRequest("Message to edit not found")
        ),
        send_message=AsyncMock(return_value=SimpleNamespace(message_id=99)),
    )
    result = await deliver_catalog_screen(
        bot, chat_id=1, pending=pending(), active_message_id=42
    )
    assert result.outcome is CatalogDeliveryOutcome.SUCCESS
    assert (result.operation, result.message_id) == ("send", 99)


async def test_not_modified_and_timeout_are_unknown_without_fallback() -> None:
    for error in (BadRequest("Message is not modified"), TimedOut("synthetic")):
        bot = SimpleNamespace(
            edit_message_text=AsyncMock(side_effect=error), send_message=AsyncMock()
        )
        result = await deliver_catalog_screen(
            bot, chat_id=1, pending=pending(), active_message_id=42
        )
        assert result.outcome is CatalogDeliveryOutcome.UNKNOWN
        bot.send_message.assert_not_awaited()


async def test_send_requires_actual_message_id() -> None:
    bot = SimpleNamespace(
        edit_message_text=AsyncMock(), send_message=AsyncMock(return_value=True)
    )
    result = await deliver_catalog_screen(
        bot, chat_id=1, pending=pending(), active_message_id=None
    )
    assert result.outcome is CatalogDeliveryOutcome.UNKNOWN


async def test_text_send_bad_request_is_confirmed_failure_without_retry() -> None:
    bot = SimpleNamespace(
        send_message=AsyncMock(side_effect=BadRequest("can't parse entities"))
    )
    result = await deliver_catalog_screen(
        bot, chat_id=1, pending=pending(), active_message_id=None
    )
    assert result.outcome is CatalogDeliveryOutcome.DEFINITIVE_REJECTION
    assert bot.send_message.await_count == 1


def _photo_pending(media_path: str = "dishes/dish.jpg"):
    value = pending()
    return value.model_copy(
        update={
            "rendered": value.rendered.model_copy(update={"media_path": media_path})
        }
    )


def _write_photo(root: Path) -> None:
    (root / "dishes").mkdir()
    output = io.BytesIO()
    Image.new("RGB", (16, 12), "red").save(output, "JPEG")
    (root / "dishes" / "dish.jpg").write_bytes(output.getvalue())


async def test_text_to_photo_sends_new_photo_with_actual_metadata(
    tmp_path: Path,
) -> None:
    _write_photo(tmp_path)
    bot = SimpleNamespace(
        send_photo=AsyncMock(return_value=SimpleNamespace(message_id=99))
    )
    result = await deliver_catalog_screen(
        bot,
        chat_id=1,
        pending=_photo_pending(),
        active_message_id=42,
        active_message_kind=CatalogMessageKind.TEXT,
        media_root=tmp_path,
    )
    assert result.outcome is CatalogDeliveryOutcome.SUCCESS
    assert (
        result.message_id,
        result.message_kind,
        result.media_path,
        result.replaced_message,
    ) == (
        99,
        CatalogMessageKind.PHOTO,
        "dishes/dish.jpg",
        True,
    )


async def test_same_photo_edits_caption_without_reupload(tmp_path: Path) -> None:
    bot = SimpleNamespace(edit_message_caption=AsyncMock(return_value=True))
    with patch(
        "app.bot.catalog_delivery.resolve_catalog_media", new_callable=AsyncMock
    ) as resolver:
        result = await deliver_catalog_screen(
            bot,
            chat_id=1,
            pending=_photo_pending(),
            active_message_id=42,
            active_message_kind=CatalogMessageKind.PHOTO,
            active_media_path="dishes/dish.jpg",
            media_root=tmp_path,
        )
    assert (result.operation, result.message_id) == ("edit_caption", 42)
    bot.edit_message_caption.assert_awaited_once()
    resolver.assert_not_awaited()


@pytest.mark.parametrize("local_state", ["missing", "corrupt"])
async def test_same_photo_caption_edit_ignores_changed_local_file(
    tmp_path: Path, local_state: str
) -> None:
    dishes = tmp_path / "dishes"
    dishes.mkdir()
    if local_state == "corrupt":
        (dishes / "dish.jpg").write_bytes(b"corrupt")
    bot = SimpleNamespace(edit_message_caption=AsyncMock(return_value=True))
    with patch(
        "app.bot.catalog_delivery.resolve_catalog_media", new_callable=AsyncMock
    ) as resolver:
        result = await deliver_catalog_screen(
            bot,
            chat_id=1,
            pending=_photo_pending(),
            active_message_id=42,
            active_message_kind=CatalogMessageKind.PHOTO,
            active_media_path="dishes/dish.jpg",
            media_root=tmp_path,
        )
    assert result.outcome is CatalogDeliveryOutcome.SUCCESS
    resolver.assert_not_awaited()


async def test_different_photo_edits_media(tmp_path: Path) -> None:
    _write_photo(tmp_path)
    bot = SimpleNamespace(edit_message_media=AsyncMock(return_value=True))
    result = await deliver_catalog_screen(
        bot,
        chat_id=1,
        pending=_photo_pending(),
        active_message_id=42,
        active_message_kind=CatalogMessageKind.PHOTO,
        active_media_path="dishes/old.jpg",
        media_root=tmp_path,
    )
    assert (result.operation, result.message_id, result.media_path) == (
        "edit_media",
        42,
        "dishes/dish.jpg",
    )
    bot.edit_message_media.assert_awaited_once()


async def test_photo_to_text_sends_replacement_without_editing_photo() -> None:
    bot = SimpleNamespace(
        send_message=AsyncMock(return_value=SimpleNamespace(message_id=77))
    )
    result = await deliver_catalog_screen(
        bot,
        chat_id=1,
        pending=pending(),
        active_message_id=42,
        active_message_kind=CatalogMessageKind.PHOTO,
        active_media_path="dishes/old.jpg",
    )
    assert (
        result.message_id,
        result.message_kind,
        result.media_path,
        result.replaced_message,
    ) == (77, CatalogMessageKind.TEXT, None, True)


async def test_invalid_photo_and_caption_overflow_use_unchanged_text(
    tmp_path: Path,
) -> None:
    bot = SimpleNamespace(
        edit_message_text=AsyncMock(return_value=True), send_message=AsyncMock()
    )
    invalid = await deliver_catalog_screen(
        bot,
        chat_id=1,
        pending=_photo_pending("../secret.jpg"),
        active_message_id=42,
        media_root=tmp_path,
    )
    assert (invalid.message_kind, invalid.operation) == (
        CatalogMessageKind.TEXT,
        "edit",
    )

    _write_photo(tmp_path)
    value = _photo_pending().model_copy(
        update={
            "rendered": _photo_pending().rendered.model_copy(
                update={"text": "x" * 1025}
            )
        }
    )
    overflow = await deliver_catalog_screen(
        bot, chat_id=1, pending=value, active_message_id=42, media_root=tmp_path
    )
    assert overflow.message_kind is CatalogMessageKind.TEXT
    assert bot.edit_message_text.call_args.kwargs["text"] == "x" * 1025


@pytest.mark.parametrize(
    "reason",
    [
        "IMAGE_PROCESS_FAILED",
        "PHOTO_INVALID_DIMENSIONS",
        "PHOTO_EXT_INVALID",
    ],
)
async def test_known_media_rejection_allows_text_fallback(
    tmp_path: Path, reason: str
) -> None:
    _write_photo(tmp_path)
    bot = SimpleNamespace(
        send_photo=AsyncMock(side_effect=BadRequest(reason)),
        send_message=AsyncMock(return_value=SimpleNamespace(message_id=77)),
    )
    result = await deliver_catalog_screen(
        bot,
        chat_id=1,
        pending=_photo_pending(),
        active_message_id=None,
        media_root=tmp_path,
    )
    assert (result.outcome, result.operation, result.message_id) == (
        CatalogDeliveryOutcome.SUCCESS,
        "send",
        77,
    )
    bot.send_photo.assert_awaited_once()
    bot.send_message.assert_awaited_once()


@pytest.mark.parametrize(
    "reason", ["can't parse entities", "BUTTON_DATA_INVALID", "synthetic unknown"]
)
async def test_unknown_photo_bad_request_does_not_fallback(
    tmp_path: Path, reason: str
) -> None:
    _write_photo(tmp_path)
    bot = SimpleNamespace(
        send_photo=AsyncMock(side_effect=BadRequest(reason)),
        send_message=AsyncMock(),
    )
    result = await deliver_catalog_screen(
        bot,
        chat_id=1,
        pending=_photo_pending(),
        active_message_id=None,
        media_root=tmp_path,
    )
    assert result.outcome is CatalogDeliveryOutcome.DEFINITIVE_REJECTION
    bot.send_message.assert_not_awaited()


async def test_missing_same_photo_edit_target_revalidates_before_resend(
    tmp_path: Path,
) -> None:
    _write_photo(tmp_path)
    bot = SimpleNamespace(
        edit_message_caption=AsyncMock(
            side_effect=BadRequest("Message to edit not found")
        ),
        send_photo=AsyncMock(return_value=SimpleNamespace(message_id=88)),
    )
    with patch(
        "app.bot.catalog_delivery.resolve_catalog_media",
        wraps=__import__(
            "app.bot.catalog_delivery", fromlist=["resolve_catalog_media"]
        ).resolve_catalog_media,
    ) as resolver:
        result = await deliver_catalog_screen(
            bot,
            chat_id=1,
            pending=_photo_pending(),
            active_message_id=42,
            active_message_kind=CatalogMessageKind.PHOTO,
            active_media_path="dishes/dish.jpg",
            media_root=tmp_path,
        )
    assert (result.outcome, result.message_id, result.replaced_message) == (
        CatalogDeliveryOutcome.SUCCESS,
        88,
        True,
    )
    assert resolver.await_count == 1


async def test_missing_same_photo_edit_target_with_missing_file_sends_text(
    tmp_path: Path,
) -> None:
    bot = SimpleNamespace(
        edit_message_caption=AsyncMock(
            side_effect=BadRequest("Message to edit not found")
        ),
        send_message=AsyncMock(return_value=SimpleNamespace(message_id=89)),
    )
    result = await deliver_catalog_screen(
        bot,
        chat_id=1,
        pending=_photo_pending(),
        active_message_id=42,
        active_message_kind=CatalogMessageKind.PHOTO,
        active_media_path="dishes/dish.jpg",
        media_root=tmp_path,
    )
    assert (result.outcome, result.message_kind, result.message_id) == (
        CatalogDeliveryOutcome.SUCCESS,
        CatalogMessageKind.TEXT,
        89,
    )
    bot.send_message.assert_awaited_once()


async def test_same_photo_unknown_bad_request_has_no_resend(tmp_path: Path) -> None:
    bot = SimpleNamespace(
        edit_message_caption=AsyncMock(side_effect=BadRequest("can't parse entities")),
        send_photo=AsyncMock(),
        send_message=AsyncMock(),
    )
    result = await deliver_catalog_screen(
        bot,
        chat_id=1,
        pending=_photo_pending(),
        active_message_id=42,
        active_message_kind=CatalogMessageKind.PHOTO,
        active_media_path="dishes/dish.jpg",
        media_root=tmp_path,
    )
    assert result.outcome is CatalogDeliveryOutcome.DEFINITIVE_REJECTION
    bot.send_photo.assert_not_awaited()
    bot.send_message.assert_not_awaited()
