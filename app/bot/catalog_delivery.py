import logging
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from typing import Any

from telegram import InlineKeyboardButton, InlineKeyboardMarkup, InputMediaPhoto
from telegram.error import BadRequest

from app.bot.catalog_media import caption_fits, resolve_catalog_media
from app.catalog_ui.models import CatalogMessageKind, PendingRender, RenderedScreen

logger = logging.getLogger(__name__)


class CatalogDeliveryOutcome(StrEnum):
    SUCCESS = "success"
    DEFINITIVE_REJECTION = "definitive_rejection"
    UNKNOWN = "unknown"


@dataclass(frozen=True)
class CatalogDeliveryResult:
    outcome: CatalogDeliveryOutcome
    message_id: int | None = None
    operation: str | None = None
    message_kind: CatalogMessageKind = CatalogMessageKind.TEXT
    media_path: str | None = None
    replaced_message: bool = False


def catalog_markup(screen: RenderedScreen) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        [
            [
                InlineKeyboardButton(button.label, callback_data=button.callback_data)
                for button in row
            ]
            for row in screen.rows
        ]
    )


def _definitive_edit_rejection(exc: BadRequest) -> bool:
    text = str(exc).casefold()
    if "message is not modified" in text:
        return False
    return any(
        marker in text
        for marker in (
            "message to edit not found",
            "message can't be edited",
            "message can not be edited",
            "message identifier is not specified",
        )
    )


def _definitive_media_rejection(exc: BadRequest) -> bool:
    """Return true only for Telegram errors that prove media was rejected."""
    text = str(exc).casefold().replace(" ", "_")
    return any(
        marker in text
        for marker in (
            "image_process_failed",
            "media_empty",
            "photo_content_type_invalid",
            "photo_ext_invalid",
            "photo_invalid_dimensions",
        )
    )


def _message_id(result: object, fallback: int | None = None) -> int | None:
    value = getattr(result, "message_id", None)
    return value if isinstance(value, int) else fallback


async def _send_text(
    bot: Any, chat_id: int, screen: RenderedScreen, markup: InlineKeyboardMarkup
) -> CatalogDeliveryResult:
    try:
        sent = await bot.send_message(
            chat_id=chat_id,
            text=screen.text,
            parse_mode=screen.parse_mode,
            reply_markup=markup,
        )
    except BadRequest as exc:
        logger.warning(
            "Catalog text send was rejected",
            extra={"exception_type": type(exc).__name__, "operation": "catalog_send"},
        )
        return CatalogDeliveryResult(
            CatalogDeliveryOutcome.DEFINITIVE_REJECTION, operation="send"
        )
    except Exception as exc:
        logger.warning(
            "Catalog send outcome is unknown",
            extra={"exception_type": type(exc).__name__, "operation": "catalog_send"},
        )
        return CatalogDeliveryResult(CatalogDeliveryOutcome.UNKNOWN, operation="send")
    message_id = _message_id(sent)
    if message_id is None:
        return CatalogDeliveryResult(CatalogDeliveryOutcome.UNKNOWN, operation="send")
    return CatalogDeliveryResult(CatalogDeliveryOutcome.SUCCESS, message_id, "send")


async def deliver_catalog_screen(
    bot: Any,
    *,
    chat_id: int,
    pending: PendingRender,
    active_message_id: int | None,
    active_message_kind: CatalogMessageKind = CatalogMessageKind.TEXT,
    active_media_path: str | None = None,
    media_root: Path | None = None,
) -> CatalogDeliveryResult:
    """Deliver once; ambiguous Telegram outcomes never trigger a fallback."""
    screen = pending.rendered
    markup = catalog_markup(screen)
    same_photo_caption_edit = (
        active_message_id is not None
        and active_message_kind is CatalogMessageKind.PHOTO
        and active_media_path is not None
        and screen.media_path == active_media_path
        and caption_fits(screen.text, screen.parse_mode)
    )
    if same_photo_caption_edit:
        try:
            edited = await bot.edit_message_caption(
                chat_id=chat_id,
                message_id=active_message_id,
                caption=screen.text,
                parse_mode=screen.parse_mode,
                reply_markup=markup,
            )
        except BadRequest as exc:
            if _definitive_edit_rejection(exc):
                result = await deliver_catalog_screen(
                    bot,
                    chat_id=chat_id,
                    pending=pending,
                    active_message_id=None,
                    media_root=media_root,
                )
                return CatalogDeliveryResult(
                    result.outcome,
                    result.message_id,
                    result.operation,
                    result.message_kind,
                    result.media_path,
                    replaced_message=result.outcome is CatalogDeliveryOutcome.SUCCESS,
                )
            if "message is not modified" in str(exc).casefold():
                return CatalogDeliveryResult(
                    CatalogDeliveryOutcome.UNKNOWN, operation="edit_caption"
                )
            return CatalogDeliveryResult(
                CatalogDeliveryOutcome.DEFINITIVE_REJECTION,
                operation="edit_caption",
            )
        except Exception as exc:
            logger.warning(
                "Catalog caption edit outcome is unknown",
                extra={
                    "exception_type": type(exc).__name__,
                    "operation": "catalog_edit_caption",
                },
            )
            return CatalogDeliveryResult(
                CatalogDeliveryOutcome.UNKNOWN, operation="edit_caption"
            )
        return CatalogDeliveryResult(
            CatalogDeliveryOutcome.SUCCESS,
            _message_id(edited, active_message_id),
            "edit_caption",
            CatalogMessageKind.PHOTO,
            active_media_path,
        )

    media = None
    if screen.media_path and caption_fits(screen.text, screen.parse_mode):
        media = await resolve_catalog_media(media_root, screen.media_path)
    desired_kind = CatalogMessageKind.PHOTO if media else CatalogMessageKind.TEXT

    if active_message_id is None:
        if media is None:
            return await _send_text(bot, chat_id, screen, markup)
        try:
            sent = await bot.send_photo(
                chat_id=chat_id,
                photo=media.content,
                caption=screen.text,
                parse_mode=screen.parse_mode,
                reply_markup=markup,
            )
        except BadRequest as exc:
            if _definitive_media_rejection(exc):
                return await _send_text(bot, chat_id, screen, markup)
            logger.warning(
                "Catalog photo send was rejected for an unknown reason",
                extra={
                    "exception_type": type(exc).__name__,
                    "operation": "catalog_send_photo",
                },
            )
            return CatalogDeliveryResult(
                CatalogDeliveryOutcome.DEFINITIVE_REJECTION, operation="send_photo"
            )
        except Exception as exc:
            logger.warning(
                "Catalog photo send outcome is unknown",
                extra={
                    "exception_type": type(exc).__name__,
                    "operation": "catalog_send_photo",
                },
            )
            return CatalogDeliveryResult(
                CatalogDeliveryOutcome.UNKNOWN, operation="send_photo"
            )
        message_id = _message_id(sent)
        if message_id is None:
            return CatalogDeliveryResult(
                CatalogDeliveryOutcome.UNKNOWN, operation="send_photo"
            )
        return CatalogDeliveryResult(
            CatalogDeliveryOutcome.SUCCESS,
            message_id,
            "send_photo",
            CatalogMessageKind.PHOTO,
            media.reference,
        )

    if active_message_kind is not desired_kind:
        if media is None:
            result = await _send_text(bot, chat_id, screen, markup)
        else:
            try:
                sent = await bot.send_photo(
                    chat_id=chat_id,
                    photo=media.content,
                    caption=screen.text,
                    parse_mode=screen.parse_mode,
                    reply_markup=markup,
                )
            except BadRequest as exc:
                if _definitive_media_rejection(exc):
                    result = await _send_text(bot, chat_id, screen, markup)
                else:
                    logger.warning(
                        "Catalog replacement was rejected for an unknown reason",
                        extra={
                            "exception_type": type(exc).__name__,
                            "operation": "catalog_send_photo",
                        },
                    )
                    return CatalogDeliveryResult(
                        CatalogDeliveryOutcome.DEFINITIVE_REJECTION,
                        operation="send_photo",
                    )
            except Exception as exc:
                logger.warning(
                    "Catalog replacement outcome is unknown",
                    extra={
                        "exception_type": type(exc).__name__,
                        "operation": "catalog_send_photo",
                    },
                )
                return CatalogDeliveryResult(
                    CatalogDeliveryOutcome.UNKNOWN, operation="send_photo"
                )
            else:
                message_id = _message_id(sent)
                result = CatalogDeliveryResult(
                    CatalogDeliveryOutcome.SUCCESS
                    if message_id is not None
                    else CatalogDeliveryOutcome.UNKNOWN,
                    message_id,
                    "send_photo",
                    CatalogMessageKind.PHOTO,
                    media.reference,
                )
        return CatalogDeliveryResult(
            result.outcome,
            result.message_id,
            result.operation,
            result.message_kind,
            result.media_path,
            replaced_message=result.outcome is CatalogDeliveryOutcome.SUCCESS,
        )

    try:
        if desired_kind is CatalogMessageKind.TEXT:
            edited = await bot.edit_message_text(
                chat_id=chat_id,
                message_id=active_message_id,
                text=screen.text,
                parse_mode=screen.parse_mode,
                reply_markup=markup,
            )
            operation = "edit"
        elif active_media_path == media.reference:
            edited = await bot.edit_message_caption(
                chat_id=chat_id,
                message_id=active_message_id,
                caption=screen.text,
                parse_mode=screen.parse_mode,
                reply_markup=markup,
            )
            operation = "edit_caption"
        else:
            edited = await bot.edit_message_media(
                chat_id=chat_id,
                message_id=active_message_id,
                media=InputMediaPhoto(
                    media=media.content,
                    caption=screen.text,
                    parse_mode=screen.parse_mode,
                ),
                reply_markup=markup,
            )
            operation = "edit_media"
    except BadRequest as exc:
        if _definitive_edit_rejection(exc):
            result = await deliver_catalog_screen(
                bot,
                chat_id=chat_id,
                pending=pending,
                active_message_id=None,
                media_root=media_root,
            )
            return CatalogDeliveryResult(
                result.outcome,
                result.message_id,
                result.operation,
                result.message_kind,
                result.media_path,
                replaced_message=result.outcome is CatalogDeliveryOutcome.SUCCESS,
            )
        if "message is not modified" in str(exc).casefold():
            return CatalogDeliveryResult(
                CatalogDeliveryOutcome.UNKNOWN, operation="edit"
            )
        if (
            desired_kind is CatalogMessageKind.PHOTO
            and active_media_path != media.reference
            and _definitive_media_rejection(exc)
        ):
            result = await _send_text(bot, chat_id, screen, markup)
            return CatalogDeliveryResult(
                result.outcome,
                result.message_id,
                result.operation,
                replaced_message=result.outcome is CatalogDeliveryOutcome.SUCCESS,
            )
        logger.warning(
            "Catalog edit was rejected for an unknown reason",
            extra={"exception_type": type(exc).__name__, "operation": "catalog_edit"},
        )
        return CatalogDeliveryResult(
            CatalogDeliveryOutcome.DEFINITIVE_REJECTION, operation="edit"
        )
    except Exception as exc:
        logger.warning(
            "Catalog edit outcome is unknown",
            extra={"exception_type": type(exc).__name__, "operation": "catalog_edit"},
        )
        return CatalogDeliveryResult(CatalogDeliveryOutcome.UNKNOWN, operation="edit")

    return CatalogDeliveryResult(
        CatalogDeliveryOutcome.SUCCESS,
        _message_id(edited, active_message_id),
        operation,
        desired_kind,
        media.reference if media else None,
    )
