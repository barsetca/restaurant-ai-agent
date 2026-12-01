import asyncio
from datetime import date, datetime
import logging
import re
from contextlib import suppress
from hashlib import sha256
from hmac import new as new_hmac
from time import perf_counter
from typing import Any
from uuid import UUID

import httpx
from telegram import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    KeyboardButton,
    ReplyKeyboardMarkup,
    Update,
)
from telegram.constants import ChatAction
from telegram.ext import ContextTypes

from app.agent.service import AgentResponse, AgentService
from app.bot.catalog_runtime import run_catalog_update
from app.catalog_ui.callbacks import decode_callback
from app.catalog_ui.models import CatalogScreen
from app.rag.answer_service import FALLBACK_MESSAGE

logger = logging.getLogger(__name__)
_CONNECT_RETRY_ATTEMPTS = 2
_CONNECT_RETRY_DELAY_SECONDS = 0.1
_MONTHS = (
    "",
    "января",
    "февраля",
    "марта",
    "апреля",
    "мая",
    "июня",
    "июля",
    "августа",
    "сентября",
    "октября",
    "ноября",
    "декабря",
)
_WEEKDAYS = ("пн", "вт", "ср", "чт", "пт", "сб", "вс")
_TYPING_REFRESH_SECONDS = 4.0
_EXTERNAL_ORDER_CALLBACK_ACTIONS = {
    "confirm",
    "edit",
    "cancel",
    "edit_cart",
    "edit_name",
    "edit_phone",
    "edit_address",
    "edit_time",
    "return_summary",
    "cancel_yes",
    "cancel_back",
    "time_asap",
    "time_manual",
    "confirm_time",
    "choose_other_time",
    "time_dates_next",
    "time_dates_previous",
    "time_slots_next",
    "time_slots_previous",
    "time_picker_back",
    "time_picker_cancel",
    "cancel_checkout",
    "confirm_cancel_checkout",
    "keep_checkout",
    "post_cancel_menu",
    "post_cancel_cart",
    "suspend_menu",
    "suspend_cart",
    "enter_faq",
    "resume_checkout",
    "open_summary",
    "confirm_new_order",
    "start_new_order",
    "confirm_clear",
    "keep_current_order",
    "clarify_view_cart",
    "clarify_checkout",
}


class _TypingIndicator:
    """Own one bounded chat-action task for a single FAQ response lifecycle."""

    def __init__(self, bot: Any, chat_id: int, *, interval: float = 4.0) -> None:
        self._bot = bot
        self._chat_id = chat_id
        self._interval = interval
        self._task: asyncio.Task[None] | None = None
        self._first_attempt = asyncio.Event()

    async def start(self) -> None:
        if self._task is None:
            self._task = asyncio.create_task(self._run())
        await self._first_attempt.wait()

    async def stop(self) -> None:
        task, self._task = self._task, None
        if task is None:
            return
        task.cancel()
        with suppress(asyncio.CancelledError):
            await task

    async def _run(self) -> None:
        try:
            while True:
                try:
                    await self._bot.send_chat_action(
                        chat_id=self._chat_id, action=ChatAction.TYPING
                    )
                except asyncio.CancelledError:
                    raise
                except Exception as exc:
                    logger.warning(
                        "Telegram typing action failed",
                        extra={"exception_type": type(exc).__name__},
                    )
                finally:
                    self._first_attempt.set()
                await asyncio.sleep(self._interval)
        finally:
            self._first_attempt.set()


def _button(
    text: str,
    action: str,
    revision: int,
    confirmation_id: str | None = None,
) -> InlineKeyboardButton:
    callback_data = f"order:{action}:{revision}"
    if confirmation_id is not None:
        callback_data = f"{callback_data}:{confirmation_id}"
    return InlineKeyboardButton(text, callback_data=callback_data)


def global_navigation_markup() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        [[KeyboardButton("🍽 Меню"), KeyboardButton("🛒 Корзина")]],
        resize_keyboard=True,
        is_persistent=True,
    )


def _response_markup(result: AgentResponse) -> InlineKeyboardMarkup | None:
    revision = result.draft_revision
    if revision is None:
        return None
    if result.order_stage == "confirmed":
        if result.can_start_new_order:
            return InlineKeyboardMarkup(
                [[_button("Новый заказ", "start_new_order", revision)]]
            )
        return None
    if result.stale_summary_navigation_id is not None:
        recovery_id = result.stale_summary_navigation_id
        return InlineKeyboardMarkup(
            [
                [_button("Открыть итог заказа", "open_summary", revision, recovery_id)],
                [
                    _button("Меню", "suspend_menu", revision, recovery_id),
                    _button("Корзина", "suspend_cart", revision, recovery_id),
                ],
                [_button("Задать вопрос", "enter_faq", revision, recovery_id)],
            ]
        )
    if (
        result.checkout_suspended
        and result.checkout_navigation_id is not None
        and result.order_stage
        not in {"awaiting_clear_confirmation", "awaiting_checkout_cancel_confirmation"}
    ):
        rows = [
            [
                _button(
                    "Вернуться к оформлению",
                    "resume_checkout",
                    revision,
                    result.checkout_navigation_id,
                )
            ]
        ]
        rows.append(
            [
                _button(
                    "Меню", "suspend_menu", revision, result.checkout_navigation_id
                ),
                _button(
                    "Корзина",
                    "suspend_cart",
                    revision,
                    result.checkout_navigation_id,
                ),
            ]
        )
        rows.append(
            [
                _button(
                    "Отменить оформление",
                    "cancel_checkout",
                    revision,
                    result.checkout_navigation_id,
                )
            ]
        )
        return InlineKeyboardMarkup(rows)
    if result.post_cancel_navigation_id is not None:
        return InlineKeyboardMarkup(
            [
                [
                    _button(
                        "Меню",
                        "post_cancel_menu",
                        revision,
                        result.post_cancel_navigation_id,
                    ),
                    _button(
                        "Корзина",
                        "post_cancel_cart",
                        revision,
                        result.post_cancel_navigation_id,
                    ),
                ]
            ]
        )
    if result.clarification_id is not None:
        return InlineKeyboardMarkup(
            [
                [
                    _button(
                        "Показать корзину",
                        "clarify_view_cart",
                        revision,
                        result.clarification_id,
                    ),
                    _button(
                        "Перейти к оформлению",
                        "clarify_checkout",
                        revision,
                        result.clarification_id,
                    ),
                ]
            ]
        )
    checkout_session_id = result.checkout_session_id
    if (
        result.order_stage in {"collecting_time", "collecting_edit_time"}
        and checkout_session_id is not None
    ):
        return InlineKeyboardMarkup(
            [
                [
                    _button(
                        "Как можно скорее", "time_asap", revision, checkout_session_id
                    ),
                    _button(
                        "Дата и время",
                        "time_manual",
                        revision,
                        checkout_session_id,
                    ),
                ],
                [
                    _button("Меню", "suspend_menu", revision, checkout_session_id),
                    _button("Корзина", "suspend_cart", revision, checkout_session_id),
                ],
                [_button("Задать вопрос", "enter_faq", revision, checkout_session_id)],
                [
                    _button(
                        "Отменить оформление",
                        "cancel_checkout",
                        revision,
                        checkout_session_id,
                    )
                ],
            ]
        )
    if (
        result.order_stage
        in {"awaiting_date_selection", "awaiting_edit_date_selection"}
        and checkout_session_id is not None
        and isinstance(result.delivery_picker, dict)
    ):
        dates = result.delivery_picker.get("dates")
        page = result.delivery_picker.get("date_page", 0)
        if not isinstance(dates, list) or not isinstance(page, int):
            return None
        rows = []
        rows.append(
            [
                _button(
                    "Как можно скорее",
                    "time_asap",
                    revision,
                    checkout_session_id,
                )
            ]
        )
        today = date.fromisoformat(str(result.delivery_picker.get("today")))
        for index in range(page, min(page + 5, len(dates))):
            selected = date.fromisoformat(str(dates[index]))
            prefix = "Сегодня, " if selected == today else ""
            rows.append(
                [
                    _button(
                        f"{prefix}{selected.day} {_MONTHS[selected.month]}, "
                        f"{_WEEKDAYS[selected.weekday()]}",
                        f"time_date_{index}",
                        revision,
                        checkout_session_id,
                    )
                ]
            )
        navigation = []
        if page > 0:
            navigation.append(
                _button(
                    "Предыдущие даты",
                    "time_dates_previous",
                    revision,
                    checkout_session_id,
                )
            )
        if page + 5 < len(dates):
            navigation.append(
                _button(
                    "Следующие даты",
                    "time_dates_next",
                    revision,
                    checkout_session_id,
                )
            )
        if navigation:
            rows.append(navigation)
        rows.append(
            [_button("Назад", "time_picker_cancel", revision, checkout_session_id)]
        )
        return InlineKeyboardMarkup(rows)
    if (
        result.order_stage
        in {"awaiting_slot_selection", "awaiting_edit_slot_selection"}
        and checkout_session_id is not None
        and isinstance(result.delivery_picker, dict)
    ):
        slots = result.delivery_picker.get("slots")
        page = result.delivery_picker.get("slot_page", 0)
        if not isinstance(slots, list) or not isinstance(page, int):
            return None
        rows = []
        visible = range(page, min(page + 12, len(slots)))
        slot_buttons = [
            _button(
                datetime.fromisoformat(str(slots[index])).strftime("%H:%M"),
                f"time_slot_{index}",
                revision,
                checkout_session_id,
            )
            for index in visible
        ]
        rows.extend(
            slot_buttons[index : index + 3] for index in range(0, len(slot_buttons), 3)
        )
        navigation = []
        if page > 0:
            navigation.append(
                _button("Раньше", "time_slots_previous", revision, checkout_session_id)
            )
        if page + 12 < len(slots):
            navigation.append(
                _button("Позже", "time_slots_next", revision, checkout_session_id)
            )
        if navigation:
            rows.append(navigation)
        rows.append(
            [_button("Другая дата", "time_picker_back", revision, checkout_session_id)]
        )
        rows.append(
            [_button("Назад", "time_picker_cancel", revision, checkout_session_id)]
        )
        return InlineKeyboardMarkup(rows)
    if (
        result.order_stage
        in {"awaiting_time_confirmation", "awaiting_edit_time_confirmation"}
        and checkout_session_id is not None
    ):
        return InlineKeyboardMarkup(
            [
                [
                    _button(
                        "Подтвердить",
                        "confirm_time",
                        revision,
                        checkout_session_id,
                    ),
                    _button(
                        "Изменить",
                        "choose_other_time",
                        revision,
                        checkout_session_id,
                    ),
                ],
                [
                    _button("Меню", "suspend_menu", revision, checkout_session_id),
                    _button("Корзина", "suspend_cart", revision, checkout_session_id),
                ],
                [_button("Задать вопрос", "enter_faq", revision, checkout_session_id)],
                [
                    _button(
                        "Отменить оформление",
                        "cancel_checkout",
                        revision,
                        checkout_session_id,
                    )
                ],
            ]
        )
    if (
        result.order_stage
        in {
            "collecting_name",
            "collecting_phone",
            "collecting_address",
            "collecting_edit_name",
            "collecting_edit_phone",
            "collecting_edit_address",
        }
        and checkout_session_id is not None
    ):
        return InlineKeyboardMarkup(
            [
                [
                    _button("Меню", "suspend_menu", revision, checkout_session_id),
                    _button("Корзина", "suspend_cart", revision, checkout_session_id),
                ],
                [_button("Задать вопрос", "enter_faq", revision, checkout_session_id)],
                [
                    _button(
                        "Отменить оформление",
                        "cancel_checkout",
                        revision,
                        checkout_session_id,
                    )
                ],
            ]
        )
    if result.order_stage == "awaiting_confirmation":
        summary_session_id = result.summary_session_id
        if summary_session_id is None:
            return None
        return InlineKeyboardMarkup(
            [
                [
                    _button("Подтвердить", "confirm", revision, summary_session_id),
                    _button("Изменить", "edit", revision, summary_session_id),
                    _button("Отменить заказ", "cancel", revision, summary_session_id),
                ],
                [
                    _button("Меню", "suspend_menu", revision, summary_session_id),
                    _button("Корзина", "suspend_cart", revision, summary_session_id),
                ],
                [_button("Задать вопрос", "enter_faq", revision, summary_session_id)],
            ]
        )
    if result.order_stage == "awaiting_edit_choice":
        return InlineKeyboardMarkup(
            [
                [
                    _button("Корзина", "edit_cart", revision),
                    _button("Имя", "edit_name", revision),
                ],
                [
                    _button("Телефон", "edit_phone", revision),
                    _button("Адрес", "edit_address", revision),
                ],
                [_button("Время", "edit_time", revision)],
                [_button("Вернуться к итогу", "return_summary", revision)],
            ]
        )
    if result.order_stage == "editing_cart":
        checkout_session_id = result.checkout_session_id
        rows = [[_button("Вернуться к итогу", "return_summary", revision)]]
        if checkout_session_id is not None:
            rows.extend(
                [
                    [
                        _button("Меню", "suspend_menu", revision, checkout_session_id),
                        _button(
                            "Корзина", "suspend_cart", revision, checkout_session_id
                        ),
                    ],
                    [
                        _button(
                            "Отменить оформление",
                            "cancel_checkout",
                            revision,
                            checkout_session_id,
                        )
                    ],
                ]
            )
        return InlineKeyboardMarkup(
            rows
        )
    if result.order_stage == "awaiting_cancel_confirmation":
        confirmation_id = result.destructive_confirmation_id
        if confirmation_id is None:
            return None
        return InlineKeyboardMarkup(
            [
                [
                    _button(
                        "Да, отменить заказ",
                        "cancel_yes",
                        revision,
                        confirmation_id,
                    ),
                    _button("Вернуться", "cancel_back", revision, confirmation_id),
                ]
            ]
        )
    if result.order_stage == "awaiting_checkout_cancel_confirmation":
        confirmation_id = result.destructive_confirmation_id
        if confirmation_id is None:
            return None
        return InlineKeyboardMarkup(
            [
                [
                    _button(
                        "Да, отменить оформление",
                        "confirm_cancel_checkout",
                        revision,
                        confirmation_id,
                    ),
                    _button(
                        "Продолжить оформление",
                        "keep_checkout",
                        revision,
                        confirmation_id,
                    ),
                ]
            ]
        )
    if result.order_stage == "awaiting_new_order_confirmation":
        confirmation_id = result.destructive_confirmation_id
        if confirmation_id is None:
            return None
        return InlineKeyboardMarkup(
            [
                [
                    _button(
                        "Начать новый заказ",
                        "confirm_new_order",
                        revision,
                        confirmation_id,
                    ),
                    _button(
                        "Оставить текущий",
                        "keep_current_order",
                        revision,
                        confirmation_id,
                    ),
                ]
            ]
        )
    if result.order_stage == "awaiting_clear_confirmation":
        confirmation_id = result.destructive_confirmation_id
        if confirmation_id is None:
            return None
        return InlineKeyboardMarkup(
            [
                [
                    _button(
                        "Очистить корзину", "confirm_clear", revision, confirmation_id
                    ),
                    _button(
                        "Оставить текущий",
                        "keep_current_order",
                        revision,
                        confirmation_id,
                    ),
                ]
            ]
        )
    return None


def _is_pre_delivery_connect_error(exc: BaseException) -> bool:
    current: BaseException | None = exc
    seen: set[int] = set()
    while current is not None and id(current) not in seen:
        seen.add(id(current))
        if isinstance(current, httpx.ConnectError):
            return True
        current = current.__cause__ or current.__context__
    return False


async def safe_send_reply(
    target: Any,
    text: str,
    *,
    reply_markup: InlineKeyboardMarkup | ReplyKeyboardMarkup | None = None,
    parse_mode: str | None = None,
    operation: str,
) -> bool:
    for attempt in range(1, _CONNECT_RETRY_ATTEMPTS + 1):
        started = perf_counter()
        try:
            kwargs: dict[str, object] = {}
            if parse_mode is not None:
                kwargs["parse_mode"] = parse_mode
            if reply_markup is not None:
                kwargs["reply_markup"] = reply_markup
            if reply_markup is None:
                await target.reply_text(text, **kwargs)
            else:
                await target.reply_text(text, **kwargs)
        except Exception as exc:
            retry = (
                _is_pre_delivery_connect_error(exc)
                and attempt < _CONNECT_RETRY_ATTEMPTS
            )
            logger.warning(
                "Telegram response delivery failed",
                extra={
                    "exception_type": type(exc).__name__,
                    "operation": operation,
                    "attempt": attempt,
                    "outcome": "retrying" if retry else "failed",
                    "duration_ms": round((perf_counter() - started) * 1000, 2),
                },
            )
            if not retry:
                return False
            await asyncio.sleep(_CONNECT_RETRY_DELAY_SECONDS)
            continue
        logger.info(
            "Telegram response delivered",
            extra={
                "operation": operation,
                "attempt": attempt,
                "outcome": "delivered",
                "duration_ms": round((perf_counter() - started) * 1000, 2),
            },
        )
        return True
    return False


def _telegram_identity(
    update: Update, context: ContextTypes.DEFAULT_TYPE
) -> tuple[AgentService, str] | None:
    service = context.application.bot_data.get("agent_service")
    secret = context.application.bot_data.get("thread_id_hmac_secret")
    key_id = context.application.bot_data.get("thread_id_hmac_key_id", "v1")
    if (
        not isinstance(service, AgentService)
        or not isinstance(secret, str)
        or not secret
    ):
        return None
    conversation_id = conversation_id_for_update(update, secret, str(key_id))
    if conversation_id is None:
        return None
    return service, conversation_id


async def _serialized_agent_delivery(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
    target: Any,
    message: str,
    *,
    operation: str,
    callback_action: str | None = None,
    callback_revision: int | None = None,
    callback_confirmation_id: str | None = None,
    suppress_response: Any = None,
) -> AgentResponse:
    identity = _telegram_identity(update, context)
    if identity is None:
        result = AgentResponse(FALLBACK_MESSAGE, None, None, "agent_unavailable")
        await safe_send_reply(target, result.text, operation=operation)
        return result
    service, conversation_id = identity
    effective_user = getattr(update, "effective_user", None)
    telegram_user_id = getattr(effective_user, "id", None)
    bot = getattr(context, "bot", None) or getattr(context.application, "bot", None)
    chat_id = getattr(getattr(update, "effective_chat", None), "id", None)
    typing = (
        _TypingIndicator(bot, chat_id, interval=_TYPING_REFRESH_SECONDS)
        if bot is not None and isinstance(chat_id, int)
        else None
    )

    async def deliver(result: AgentResponse) -> object:
        if callable(suppress_response) and suppress_response(result):
            return object()
        contextual_markup = _response_markup(result)
        delivered = await safe_send_reply(
            target,
            result.text,
            reply_markup=contextual_markup or global_navigation_markup(),
            parse_mode="HTML"
            if result.order_stage == "awaiting_confirmation"
            else None,
            operation=operation,
        )
        if (
            delivered
            and result.error_code == "item_unavailable"
            and result.order_stage == "editing_cart"
        ):
            await safe_send_reply(
                target,
                "Для редактирования корзины также доступны кнопки «🍽 Меню» и «🛒 Корзина».",
                reply_markup=global_navigation_markup(),
                operation="checkout_recovery_keyboard",
            )
        return delivered

    try:
        return await service.handle_message_result_and_deliver(
            message,
            conversation_id,
            getattr(update, "update_id", None),
            deliver,
            telegram_user_id=(
                telegram_user_id if isinstance(telegram_user_id, int) else None
            ),
            callback_action=callback_action,
            callback_revision=callback_revision,
            callback_confirmation_id=callback_confirmation_id,
            faq_start_hook=typing.start if typing is not None else None,
        )
    finally:
        if typing is not None:
            await typing.stop()


def conversation_id_for_update(
    update: Update,
    hmac_secret: str,
    key_id: str = "v1",
) -> str | None:
    chat = getattr(update, "effective_chat", None)
    chat_id = getattr(chat, "id", None)
    if chat_id is None and update.message is not None:
        chat_id = getattr(update.message, "chat_id", None)
    if chat_id is None:
        return None
    return conversation_id_for_chat_id(chat_id, hmac_secret, key_id)


def conversation_id_for_chat_id(
    chat_id: int,
    hmac_secret: str,
    key_id: str = "v1",
) -> str:
    """Derive the production Telegram thread identity from one exact chat ID."""
    digest = new_hmac(
        hmac_secret.encode("utf-8"),
        f"telegram-chat:{chat_id}".encode("utf-8"),
        sha256,
    ).hexdigest()
    return f"telegram:{key_id}:{digest}"


async def agent_response(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
    message: str,
    *,
    callback_action: str | None = None,
    callback_revision: int | None = None,
    callback_confirmation_id: str | None = None,
) -> AgentResponse:
    agent_service = context.application.bot_data.get("agent_service")
    if not isinstance(agent_service, AgentService):
        return AgentResponse(FALLBACK_MESSAGE, None, None, "agent_unavailable")
    try:
        hmac_secret = context.application.bot_data.get("thread_id_hmac_secret")
        key_id = context.application.bot_data.get("thread_id_hmac_key_id", "v1")
        if not isinstance(hmac_secret, str) or not hmac_secret:
            raise RuntimeError("Telegram thread identity is not configured")
        return await agent_service.handle_message_result(
            message,
            conversation_id=conversation_id_for_update(
                update, hmac_secret, str(key_id)
            ),
            update_id=getattr(update, "update_id", None),
            telegram_user_id=(
                getattr(getattr(update, "effective_user", None), "id", None)
                if isinstance(
                    getattr(getattr(update, "effective_user", None), "id", None),
                    int,
                )
                else None
            ),
            callback_action=callback_action,
            callback_revision=callback_revision,
            callback_confirmation_id=callback_confirmation_id,
        )
    except Exception as exc:
        logger.error(
            "Unhandled Telegram agent error",
            extra={"exception_type": type(exc).__name__},
        )
        return AgentResponse(FALLBACK_MESSAGE, None, None, "agent_error")


async def agent_answer(
    update: Update, context: ContextTypes.DEFAULT_TYPE, message: str
) -> str:
    return (await agent_response(update, context, message)).text


async def text_message_handler(
    update: Update, context: ContextTypes.DEFAULT_TYPE
) -> None:
    if update.message is None or update.message.text is None:
        return
    message = update.message.text
    command = _normalize_standalone_command(message)
    if command in {"меню", "🍽 меню", "корзина", "🛒 корзина"}:
        await global_navigation_message_handler(
            update,
            context,
            screen=(
                CatalogScreen.CART
                if command in {"корзина", "🛒 корзина"}
                else CatalogScreen.CATEGORIES
            ),
        )
        return
    result = await _serialized_agent_delivery(
        update,
        context,
        update.message,
        message,
        operation="text_response",
        suppress_response=lambda response: (
            response.catalog_open_dish_id is not None and response.error_code is None
        ),
    )
    if result.catalog_open_dish_id is None or result.error_code is not None:
        return
    raw_dish_id = result.catalog_open_dish_id
    try:
        dish_id = UUID(raw_dish_id) if raw_dish_id is not None else None
    except ValueError:
        dish_id = None
    if dish_id is None:
        return
    delivered = await _deliver_text_dish_followup(
        update,
        context,
        dish_id=dish_id,
    )
    if not delivered:
        await safe_send_reply(
            update.message,
            result.text,
            operation="dish_card_fallback",
        )


def _normalize_standalone_command(message: str) -> str:
    return " ".join(message.split()).casefold()


async def _deliver_text_dish_followup(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
    *,
    dish_id: UUID | None,
) -> bool:
    identity = _telegram_identity(update, context)
    menu_factory = context.application.bot_data.get("catalog_menu_factory")
    bot = getattr(context, "bot", None) or getattr(context.application, "bot", None)
    chat_id = getattr(getattr(update, "effective_chat", None), "id", None)
    if (
        identity is None
        or not callable(menu_factory)
        or bot is None
        or not isinstance(chat_id, int)
    ):
        return False
    service, conversation_id = identity
    try:
        outcome = await run_catalog_update(
            service=service,
            menu_factory=menu_factory,
            bot=bot,
            media_root=context.application.bot_data.get("menu_media_root"),
            chat_id=chat_id,
            conversation_id=conversation_id,
            update_id=None,
            recovery=True,
            recovery_screen=(
                CatalogScreen.DISH_DETAIL if dish_id is not None else CatalogScreen.HOME
            ),
            recovery_dish_id=dish_id,
        )
    except Exception as exc:
        logger.error(
            "Catalog text follow-up failed",
            extra={
                "exception_type": type(exc).__name__,
                "operation": "catalog_text_followup",
            },
        )
        return False
    return outcome == "delivered"


async def menu_message_handler(
    update: Update, context: ContextTypes.DEFAULT_TYPE
) -> None:
    if update.message is None:
        return
    identity = _telegram_identity(update, context)
    menu_factory = context.application.bot_data.get("catalog_menu_factory")
    bot = getattr(context, "bot", None) or getattr(context.application, "bot", None)
    chat_id = getattr(getattr(update, "effective_chat", None), "id", None)
    if (
        identity is None
        or not callable(menu_factory)
        or bot is None
        or not isinstance(chat_id, int)
    ):
        return
    service, conversation_id = identity
    await _offer_global_keyboard_before_catalog(
        service, conversation_id, update.message
    )
    try:
        await run_catalog_update(
            service=service,
            menu_factory=menu_factory,
            bot=bot,
            media_root=context.application.bot_data.get("menu_media_root"),
            chat_id=chat_id,
            conversation_id=conversation_id,
            telegram_user_id=(
                getattr(getattr(update, "effective_user", None), "id", None)
                if isinstance(
                    getattr(getattr(update, "effective_user", None), "id", None),
                    int,
                )
                else None
            ),
            update_id=getattr(update, "update_id", None),
            recovery=True,
            recovery_screen=CatalogScreen.CATEGORIES,
        )
    except Exception as exc:
        logger.error(
            "Catalog update failed",
            extra={"exception_type": type(exc).__name__, "operation": "catalog_menu"},
        )


async def global_navigation_message_handler(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
    *,
    screen: CatalogScreen,
) -> None:
    if update.message is None or update.message.text is None:
        return
    result = await _serialized_agent_delivery(
        update,
        context,
        update.message,
        update.message.text,
        operation="global_navigation",
        suppress_response=lambda response: not response.checkout_just_suspended,
    )
    if result.error_code is not None and not result.checkout_suspended:
        return
    identity = _telegram_identity(update, context)
    menu_factory = context.application.bot_data.get("catalog_menu_factory")
    bot = getattr(context, "bot", None) or getattr(context.application, "bot", None)
    chat_id = getattr(getattr(update, "effective_chat", None), "id", None)
    if (
        identity is None
        or not callable(menu_factory)
        or bot is None
        or not isinstance(chat_id, int)
    ):
        return
    service, conversation_id = identity
    await _offer_global_keyboard_before_catalog(
        service, conversation_id, update.message
    )
    try:
        await run_catalog_update(
            service=service,
            menu_factory=menu_factory,
            bot=bot,
            media_root=context.application.bot_data.get("menu_media_root"),
            chat_id=chat_id,
            conversation_id=conversation_id,
            update_id=None,
            recovery=True,
            recovery_screen=screen,
        )
    except Exception as exc:
        logger.error(
            "Global catalog navigation failed",
            extra={
                "exception_type": type(exc).__name__,
                "operation": "global_navigation",
            },
        )


async def _offer_global_keyboard_before_catalog(
    service: AgentService, conversation_id: str, target: Any
) -> None:
    """Offer the reply keyboard once on catalog-only paths for legacy threads."""
    try:
        values = await service.checkpoint_values_unlocked(conversation_id)
    except Exception as exc:
        logger.warning(
            "Global keyboard offer state unavailable",
            extra={"exception_type": type(exc).__name__, "operation": "keyboard_offer"},
        )
        return
    if values.get("global_keyboard_offered") is True:
        return
    delivered = await safe_send_reply(
        target,
        "Для быстрой навигации используйте кнопки «🍽 Меню» и «🛒 Корзина».",
        reply_markup=global_navigation_markup(),
        operation="keyboard_offer",
    )
    if delivered:
        try:
            await service.mark_global_keyboard_offered(conversation_id)
        except Exception as exc:
            # The keyboard has already been handed to Telegram.  Metadata is a
            # best-effort hint and must not prevent the requested catalog path.
            logger.warning(
                "Global keyboard offer marker failed",
                extra={
                    "exception_type": type(exc).__name__,
                    "operation": "keyboard_offer_marker",
                },
            )


async def catalog_callback_handler(
    update: Update, context: ContextTypes.DEFAULT_TYPE
) -> None:
    query = update.callback_query
    if query is None:
        return
    received_at = perf_counter()
    valid = decode_callback(getattr(query, "data", None)) is not None
    try:
        await query.answer(None if valid else "Кнопка устарела. Откройте «Меню» снова.")
    except Exception as exc:
        logger.warning(
            "Telegram callback acknowledgement failed",
            extra={
                "exception_type": type(exc).__name__,
                "operation": "catalog_callback_ack",
            },
        )
    else:
        logger.info(
            "Telegram catalog callback acknowledged",
            extra={
                "operation": "catalog_callback_ack",
                "valid": valid,
                "duration_ms": round((perf_counter() - received_at) * 1000, 2),
            },
        )
    if not valid or query.message is None:
        return
    identity = _telegram_identity(update, context)
    menu_factory = context.application.bot_data.get("catalog_menu_factory")
    bot = getattr(context, "bot", None) or getattr(context.application, "bot", None)
    chat_id = getattr(getattr(update, "effective_chat", None), "id", None)
    if (
        identity is None
        or not callable(menu_factory)
        or bot is None
        or not isinstance(chat_id, int)
    ):
        return
    service, conversation_id = identity
    await _offer_global_keyboard_before_catalog(service, conversation_id, query.message)

    async def deliver_checkout(result: AgentResponse) -> object:
        return await safe_send_reply(
            query.message,
            result.text,
            reply_markup=_response_markup(result),
            parse_mode="HTML"
            if result.order_stage == "awaiting_confirmation"
            else None,
            operation="catalog_checkout",
        )

    try:
        outcome = await run_catalog_update(
            service=service,
            menu_factory=menu_factory,
            bot=bot,
            media_root=context.application.bot_data.get("menu_media_root"),
            chat_id=chat_id,
            conversation_id=conversation_id,
            update_id=getattr(update, "update_id", None),
            payload=query.data,
            telegram_user_id=(
                getattr(getattr(update, "effective_user", None), "id", None)
                if isinstance(
                    getattr(getattr(update, "effective_user", None), "id", None),
                    int,
                )
                else None
            ),
            callback_message_id=getattr(query.message, "message_id", None),
            checkout_delivery=deliver_checkout,
        )
        logger.info(
            "Telegram catalog callback completed",
            extra={
                "operation": "catalog_callback",
                "outcome": outcome,
                "duration_ms": round((perf_counter() - received_at) * 1000, 2),
            },
        )
    except Exception as exc:
        logger.error(
            "Catalog callback failed",
            extra={
                "exception_type": type(exc).__name__,
                "operation": "catalog_callback",
            },
        )


async def order_callback_handler(
    update: Update, context: ContextTypes.DEFAULT_TYPE
) -> None:
    query = update.callback_query
    if query is None or query.message is None or not isinstance(query.data, str):
        return
    try:
        parts = query.data.split(":")
        if len(parts) not in {3, 4}:
            return
        prefix, action, raw_revision = parts[:3]
        if prefix != "order":
            return
        if action not in _EXTERNAL_ORDER_CALLBACK_ACTIONS and not re.fullmatch(
            r"time_(?:date|slot)_\d+", action
        ):
            return
        revision = int(raw_revision)
        confirmation_id = parts[3] if len(parts) == 4 else None
        if confirmation_id is not None and not re.fullmatch(
            r"[A-Za-z0-9_-]{12}", confirmation_id
        ):
            return
    except (TypeError, ValueError):
        return
    try:
        await query.answer()
    except Exception as exc:
        logger.warning(
            "Telegram callback acknowledgement failed",
            extra={
                "exception_type": type(exc).__name__,
                "operation": "callback_ack",
                "attempt": 1,
                "outcome": "failed",
                "duration_ms": 0.0,
            },
        )
    message = {
        "confirm": "Подтверждаю",
        "edit": "Изменить заказ",
        "cancel": "Отмена",
        "time_asap": "Как можно скорее",
        "time_manual": "Выбрать дату и время",
        "confirm_time": "Подтвердить время",
        "choose_other_time": "Выбрать другое время",
        "confirm_cancel_checkout": "Да, отменить оформление",
        "keep_checkout": "Продолжить оформление",
        "post_cancel_menu": "Меню",
        "post_cancel_cart": "Корзина",
        "time_dates_next": "Следующие даты",
        "time_dates_previous": "Предыдущие даты",
        "time_slots_next": "Позже",
        "time_slots_previous": "Раньше",
        "time_picker_back": "Назад",
        "time_picker_cancel": "Назад",
        "confirm_new_order": "Начать новый заказ",
        "start_new_order": "Новый заказ",
        "confirm_clear": "Очистить корзину",
        "keep_current_order": "Оставить текущий",
        "clarify_view_cart": "Показать корзину",
        "clarify_checkout": "Перейти к оформлению",
        "cancel_checkout": "Отменить оформление",
        "suspend_menu": "Меню",
        "suspend_cart": "Корзина",
        "enter_faq": "Задать вопрос",
        "resume_checkout": "Вернуться к оформлению",
        "open_summary": "Открыть итог заказа",
    }.get(
        action,
        "Выбрать дату"
        if action.startswith("time_date_")
        else "Выбрать время"
        if action.startswith("time_slot_")
        else "",
    )
    result = await _serialized_agent_delivery(
        update,
        context,
        query.message,
        message,
        operation="callback_response",
        callback_action=action,
        callback_revision=revision,
        callback_confirmation_id=confirmation_id,
    )
    if action in {"suspend_menu", "suspend_cart"} and result.checkout_suspended:
        identity = _telegram_identity(update, context)
        menu_factory = context.application.bot_data.get("catalog_menu_factory")
        bot = getattr(context, "bot", None) or getattr(context.application, "bot", None)
        chat_id = getattr(getattr(update, "effective_chat", None), "id", None)
        if (
            identity is not None
            and callable(menu_factory)
            and bot is not None
            and isinstance(chat_id, int)
        ):
            service, conversation_id = identity
            await run_catalog_update(
                service=service,
                menu_factory=menu_factory,
                bot=bot,
                media_root=context.application.bot_data.get("menu_media_root"),
                chat_id=chat_id,
                conversation_id=conversation_id,
                update_id=None,
                recovery=True,
                recovery_screen=(
                    CatalogScreen.CART
                    if action == "suspend_cart"
                    else CatalogScreen.CATEGORIES
                ),
            )
    if result.catalog_recovery_screen in {"categories", "cart"}:
        identity = _telegram_identity(update, context)
        menu_factory = context.application.bot_data.get("catalog_menu_factory")
        bot = getattr(context, "bot", None) or getattr(context.application, "bot", None)
        chat_id = getattr(getattr(update, "effective_chat", None), "id", None)
        if (
            identity is not None
            and callable(menu_factory)
            and bot is not None
            and isinstance(chat_id, int)
        ):
            service, conversation_id = identity
            await run_catalog_update(
                service=service,
                menu_factory=menu_factory,
                bot=bot,
                media_root=context.application.bot_data.get("menu_media_root"),
                chat_id=chat_id,
                conversation_id=conversation_id,
                update_id=None,
                recovery=True,
                recovery_screen=(
                    CatalogScreen.CART
                    if result.catalog_recovery_screen == "cart"
                    else CatalogScreen.CATEGORIES
                ),
            )


# Backward-compatible import name used by existing tests.
time_choice_callback_handler = order_callback_handler


async def telegram_error_handler(
    update: object, context: ContextTypes.DEFAULT_TYPE
) -> None:
    del update
    error = getattr(context, "error", None)
    logger.error(
        "Unhandled Telegram application error",
        extra={
            "exception_type": type(error).__name__
            if error is not None
            else "UnknownError",
            "operation": "application_update",
            "attempt": 1,
            "outcome": "failed",
            "duration_ms": 0.0,
        },
    )
