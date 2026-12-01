import hashlib
import json
import logging
import re
import unicodedata
from html import escape
from secrets import token_urlsafe
from collections.abc import Callable
from contextlib import AbstractAsyncContextManager
from datetime import date, datetime, time, timedelta
from difflib import SequenceMatcher
from typing import Any, Protocol
from uuid import UUID, uuid4
from zoneinfo import ZoneInfo

from pydantic import ValidationError

from app.menu.contracts import (
    CartInspection,
    CartItemInput,
    CartQuote,
    DishDetail,
    MenuSearchResult,
)
from app.mcp.client import MenuMcpToolError
from app.orders.cart import (
    CartOperationError,
    add_items,
    decrement,
    remove_item,
    set_quantity,
)
from app.orders.context import ContextBuilder, ContextSource
from app.orders.delivery_slots import (
    DeliverySettings,
    available_delivery_dates,
    delivery_slot_unavailability_reason,
    delivery_slots_for_date,
    is_delivery_slot_available,
    nearest_delivery_slot,
)
from app.orders.contracts import (
    CartStateItem,
    ConfirmedOrder,
    ContactData,
    DeliveryPickerState,
    OrderActionPlan,
    OrderIntentProposal,
    PendingClarification,
    PendingActionPlan,
    PendingAction,
    PendingBatch,
    PendingCandidate,
    PendingDestructiveAction,
    QuoteSnapshot,
)
from app.orders.intent import (
    OrderIntentExtractor,
    contains_obvious_sensitive_data,
    deterministic_intent,
    safe_extract,
)
from app.orders.placement import OrderPlacementService
from app.orders.settings import OrderSettingsError, OrderSettingsRepository

logger = logging.getLogger(__name__)

MADRID = ZoneInfo("Europe/Madrid")
SAFE_ORDER_ERROR = "Не удалось обработать заказ. Попробуйте еще раз."
CONFIRMED_MESSAGE = "Данные заказа подтверждены. Заказ еще не размещен."
CHECKOUT_NOTICE = (
    "Переходим к оформлению заказа.\n\n"
    "Сейчас я попрошу вас указать имя, телефон, адрес и время доставки.\n\n"
    "Не переживайте, если допустите ошибку: перед подтверждением заказа "
    "вы сможете проверить и изменить все введенные данные."
)
DELIVERY_TIME_PROMPT = "Выберите дату и время доставки:"
RECONFIRMATION_WARNING = (
    "<b>Данные изменились — подтвердите еще раз.</b> Стоимость заказа изменилась. "
    "Проверьте обновлённый расчёт и подтвердите заказ ещё раз."
)
MAX_CONFIRMED_SNAPSHOTS = 5
FUZZY_MATCH_THRESHOLD = 0.86
FUZZY_SEPARATION_MARGIN = 0.08
DATE_PICKER_PAGE_SIZE = 5
SLOT_PICKER_PAGE_SIZE = 12

_CALLBACK_ACTIONS = {
    "confirm": "confirm",
    "edit": "edit",
    "cancel": "cancel",
    "edit_cart": "edit_cart",
    "edit_name": "edit_name",
    "edit_phone": "edit_phone",
    "edit_address": "edit_address",
    "edit_time": "edit_time",
    "return_summary": "return_summary",
    "cancel_yes": "cancel_yes",
    "cancel_back": "cancel_back",
    "time_asap": "time_asap",
    "time_manual": "time_manual",
    "confirm_time": "confirm_time",
    "choose_other_time": "choose_other_time",
    "time_dates_next": "time_dates_next",
    "time_dates_previous": "time_dates_previous",
    "time_slots_next": "time_slots_next",
    "time_slots_previous": "time_slots_previous",
    "time_picker_back": "time_picker_back",
    "time_picker_cancel": "time_picker_cancel",
    "cancel_checkout": "cancel_checkout",
    "confirm_cancel_checkout": "confirm_cancel_checkout",
    "keep_checkout": "keep_checkout",
    "post_cancel_menu": "post_cancel_menu",
    "post_cancel_cart": "post_cancel_cart",
    "suspend_menu": "suspend_menu",
    "suspend_cart": "suspend_cart",
    "enter_faq": "enter_faq",
    "resume_checkout": "resume_checkout",
    "open_summary": "open_summary",
    "recover_stale_summary": "recover_stale_summary",
    "confirm_new_order": "confirm_new_order",
    "start_new_order": "new_order",
    "confirm_clear": "confirm_clear",
    "keep_current_order": "keep_current_order",
    "clarify_view_cart": "clarify_view_cart",
    "clarify_checkout": "clarify_checkout",
}

_CLARIFICATION_CALLBACK_ACTIONS = {"clarify_view_cart", "clarify_checkout"}
_CONTACT_STAGES = {
    "collecting_name",
    "collecting_phone",
    "collecting_address",
    "collecting_time",
    "collecting_edit_name",
    "collecting_edit_phone",
    "collecting_edit_address",
    "collecting_edit_time",
}
_TIME_CONFIRMATION_STAGES = {
    "awaiting_time_confirmation",
    "awaiting_edit_time_confirmation",
}
_DATE_PICKER_STAGES = {"awaiting_date_selection", "awaiting_edit_date_selection"}
_SLOT_PICKER_STAGES = {"awaiting_slot_selection", "awaiting_edit_slot_selection"}
_TIME_PICKER_STAGES = _DATE_PICKER_STAGES | _SLOT_PICKER_STAGES
_CHECKOUT_CALLBACK_ACTIONS = {
    "time_asap",
    "time_manual",
    "confirm_time",
    "choose_other_time",
    "select_time_date",
    "select_time_slot",
    "time_dates_next",
    "time_dates_previous",
    "time_slots_next",
    "time_slots_previous",
    "time_picker_back",
    "time_picker_cancel",
    "cancel_checkout",
}
_SUSPENDABLE_STAGES = _CONTACT_STAGES | {
    *_TIME_CONFIRMATION_STAGES,
    *_TIME_PICKER_STAGES,
    "awaiting_confirmation",
    "awaiting_edit_choice",
    "editing_cart",
}
_SUMMARY_CALLBACK_ACTIONS = {"confirm", "edit", "cancel"}

_CALLBACK_STAGES = {
    "confirm": {"awaiting_confirmation"},
    "edit": {"awaiting_confirmation"},
    "cancel": {"awaiting_confirmation"},
    "edit_cart": {"awaiting_edit_choice"},
    "edit_name": {"awaiting_edit_choice"},
    "edit_phone": {"awaiting_edit_choice"},
    "edit_address": {"awaiting_edit_choice"},
    "edit_time": {"awaiting_edit_choice"},
    "return_summary": {"awaiting_edit_choice", "editing_cart"},
    "cancel_yes": {"awaiting_cancel_confirmation"},
    "cancel_back": {"awaiting_cancel_confirmation"},
    "time_asap": {
        "collecting_time",
        "collecting_edit_time",
        "awaiting_date_selection",
        "awaiting_edit_date_selection",
    },
    "time_manual": {"collecting_time", "collecting_edit_time"},
    "confirm_time": _TIME_CONFIRMATION_STAGES,
    "choose_other_time": _TIME_CONFIRMATION_STAGES,
    "select_time_date": _DATE_PICKER_STAGES,
    "select_time_slot": _SLOT_PICKER_STAGES,
    "time_dates_next": _DATE_PICKER_STAGES,
    "time_dates_previous": _DATE_PICKER_STAGES,
    "time_slots_next": _SLOT_PICKER_STAGES,
    "time_slots_previous": _SLOT_PICKER_STAGES,
    "time_picker_back": _TIME_PICKER_STAGES,
    "time_picker_cancel": _TIME_PICKER_STAGES,
    "cancel_checkout": _SUSPENDABLE_STAGES,
    "confirm_cancel_checkout": {"awaiting_checkout_cancel_confirmation"},
    "keep_checkout": {"awaiting_checkout_cancel_confirmation"},
    "post_cancel_menu": {"idle"},
    "post_cancel_cart": {"idle"},
    "suspend_menu": _SUSPENDABLE_STAGES,
    "suspend_cart": _SUSPENDABLE_STAGES,
    "enter_faq": _SUSPENDABLE_STAGES,
    "resume_checkout": _SUSPENDABLE_STAGES,
    "open_summary": {"awaiting_confirmation"},
    "recover_stale_summary": {"awaiting_confirmation"},
    "confirm_new_order": {"awaiting_new_order_confirmation"},
    "new_order": {"confirmed"},
    "confirm_clear": {"awaiting_clear_confirmation"},
    "keep_current_order": {
        "awaiting_new_order_confirmation",
        "awaiting_clear_confirmation",
    },
}

_DESTRUCTIVE_CALLBACK_ACTIONS = {
    "confirm_new_order",
    "confirm_clear",
    "keep_current_order",
    "cancel_yes",
    "cancel_back",
    "confirm_cancel_checkout",
    "keep_checkout",
}


def _callback_semantic(action: object) -> str:
    if isinstance(action, str) and re.fullmatch(r"time_date_\d+", action):
        return "select_time_date"
    if isinstance(action, str) and re.fullmatch(r"time_slot_\d+", action):
        return "select_time_slot"
    return (
        _CALLBACK_ACTIONS.get(action, "unknown")
        if isinstance(action, str)
        else "unknown"
    )


class MenuGateway(Protocol):
    async def search_menu(
        self,
        query: str | None = None,
        category: str | None = None,
        dietary_tags: list[str] | None = None,
    ) -> MenuSearchResult: ...

    async def get_dish(self, dish_id: UUID) -> DishDetail: ...

    async def calculate_cart(self, items: list[CartItemInput]) -> CartQuote: ...

    async def inspect_cart(self, items: list[CartItemInput]) -> CartInspection: ...


MenuGatewayFactory = Callable[[], AbstractAsyncContextManager[MenuGateway]]


def _money(value: int) -> str:
    return f"{value // 100},{value % 100:02d} EUR"


_WEEKDAY_NAMES = (
    "понедельник",
    "вторник",
    "среда",
    "четверг",
    "пятница",
    "суббота",
    "воскресенье",
)
_WEEKDAY_KEYS = (
    "monday",
    "tuesday",
    "wednesday",
    "thursday",
    "friday",
    "saturday",
    "sunday",
)
_WEEKDAY_LOCATIVE = (
    "понедельникам",
    "вторникам",
    "средам",
    "четвергам",
    "пятницам",
    "субботам",
    "воскресеньям",
)


def _format_schedule_intervals(intervals: tuple[tuple[time, time], ...]) -> str:
    if not intervals:
        return "доставка недоступна"
    return ", ".join(f"{start:%H:%M}–{end:%H:%M}" for start, end in intervals)


def _format_regular_schedule(intervals: tuple[tuple[time, time], ...]) -> str:
    if not intervals:
        return ""
    return " и ".join(f"с {start:%H:%M} до {end:%H:%M}" for start, end in intervals)


def _with_reconfirmation_warning(summary: str) -> str:
    return f"{RECONFIRMATION_WARNING}\n\n{summary}"


def _display_name(value: str) -> str:
    return value if len(value) <= 80 else value[:77] + "..."


def _display_requested_at(value: str | None, timezone: ZoneInfo | None = None) -> str:
    """Keep ISO/Madrid storage semantics, but never expose them in Telegram UI."""
    if value is None:
        return "Как можно скорее"
    try:
        parsed = datetime.fromisoformat(value)
        if parsed.tzinfo is None:
            raise ValueError("timezone is required")
    except (TypeError, ValueError):
        # Invalid checkpoint content must not become a technical timestamp in UI.
        return "Время уточняется"
    displayed = parsed.astimezone(timezone) if timezone is not None else parsed
    return displayed.strftime("%d.%m.%Y, %H:%M")


def _display_slot_choice(value: datetime, now: datetime) -> str:
    local_now = now.astimezone(value.tzinfo)
    if value.date() == local_now.date():
        day = "сегодня"
    elif value.date() == local_now.date() + timedelta(days=1):
        day = "завтра"
    else:
        day = value.strftime("%d.%m.%Y")
    return f"{day}, {value:%H:%M}"


def _cart_from_state(state: dict[str, Any]) -> list[CartStateItem]:
    try:
        return [CartStateItem.model_validate(item) for item in state.get("cart", [])]
    except ValidationError:
        return []


def _contacts_from_state(state: dict[str, Any]) -> ContactData:
    try:
        return ContactData.model_validate(state.get("contacts") or {})
    except ValidationError:
        return ContactData()


def _dump_cart(items: list[CartStateItem]) -> list[dict[str, object]]:
    return [item.model_dump(mode="json") for item in items]


def _invalidated(state: dict[str, Any]) -> dict[str, Any]:
    return {
        "quote_snapshot": None,
        "confirmed_order": None,
        "draft_revision": int(state.get("draft_revision", 0)) + 1,
    }


def _looks_like_faq(message: str) -> bool:
    normalized = message.casefold()
    explicit_question = any(
        phrase in normalized
        for phrase in (
            "до скольких",
            "когда вы",
            "во сколько",
            "вы работаете",
            "есть ли доставка",
        )
    )
    return explicit_question or (
        "?" in message and any(character.isalpha() for character in normalized)
    )


def _format_delivery_datetime(value: datetime) -> str:
    return f"{value:%d.%m.%Y} в {value:%H:%M}"


def _unavailable_slot_response(
    requested_at: datetime,
    settings: DeliverySettings,
    reason: str | None,
) -> str:
    if reason == "closed":
        intervals = _format_schedule_intervals(
            settings.schedule[requested_at.weekday()]
        )
        return (
            f"Нет. В этот день доставка осуществляется {intervals}."
            if intervals != "нет"
            else "Нет. В этот день доставка не осуществляется."
        )
    if reason == "lead":
        return f"Нет. Минимальное время до доставки: {settings.min_lead_minutes} мин."
    if reason == "horizon":
        return (
            "Нет. Доставку можно запланировать в пределах "
            f"{settings.booking_horizon_days} дн."
        )
    if reason == "step":
        return (
            "Нет. Время доставки должно соответствовать шагу "
            f"{settings.slot_step_minutes} мин."
        )
    if reason == "past":
        return "Нет. Указанное время уже прошло."
    return "Нет. Указанное время доставки недоступно."


def _format_menu(result: MenuSearchResult) -> str:
    if not result.items:
        return "По вашему запросу доступных блюд не найдено."
    lines = ["Доступные блюда:"]
    visible = result.items[:10]
    lines.extend(
        f"{index}. {_display_name(item.name)} — {_money(item.price_minor)}"
        for index, item in enumerate(visible, 1)
    )
    if len(result.items) > len(visible):
        lines.append("Уточните запрос, чтобы увидеть остальные блюда.")
    return "\n".join(lines)


def _format_dish(dish: DishDetail) -> str:
    ingredients = ", ".join(dish.ingredients) or "не указаны"
    allergens = ", ".join(dish.allergens) or "не указаны"
    availability = "доступно" if dish.available else "сейчас недоступно"
    return (
        f"{_display_name(dish.name)} — {_money(dish.price_minor)}\n"
        f"Состав: {ingredients}\nАллергены: {allergens}\nСтатус: {availability}."
    )


def _format_dish_answer(
    dish: DishDetail,
    mode: str,
    ingredient_query: str | None = None,
) -> str:
    name = _display_name(dish.name)
    if mode in {"full", "card"}:
        return _format_dish(dish)
    if mode == "price":
        return f"{name} стоит {_money(dish.price_minor)}."
    if mode == "ingredients":
        if not dish.ingredients:
            return f"Для блюда «{name}» состав не указан."
        return f"В состав блюда «{name}» входят: {', '.join(dish.ingredients)}."
    if mode == "allergens":
        if not dish.allergens:
            return f"Для блюда «{name}» данные об аллергенах не указаны."
        return f"Указанные аллергены блюда «{name}»: {', '.join(dish.allergens)}."
    if mode == "availability":
        return f"{name} {'доступно для заказа' if dish.available else 'сейчас недоступно для заказа'}."
    if mode == "ingredient_presence" and ingredient_query:
        needle = " ".join(ingredient_query.casefold().split())
        if not dish.ingredients:
            return (
                f"Для блюда «{name}» состав не указан, поэтому наличие "
                f"ингредиента «{ingredient_query}» подтвердить нельзя."
            )
        present = any(needle in item.casefold() for item in dish.ingredients)
        if present:
            return f"Да, в указанном составе блюда «{name}» есть {ingredient_query}."
        return (
            f"В доступном составе блюда «{name}» ингредиент «{ingredient_query}» "
            "не указан. Это не является гарантией его отсутствия; при аллергии "
            "уточните информацию у ресторана."
        )
    return "Не удалось определить запрошенное свойство блюда."


_ADDRESS_MARKER_PATTERN = re.compile(
    r"(?i)\b(?:ул(?:ица|\.)?|пр(?:оспект|-т)?|переулок|наб(?:ережная)?|"
    r"бульвар|шоссе|площадь|calle|avenida|av\.?|street|st\.?|road|rd\.?)\b"
)
_DATE_OR_TIME_PATTERN = re.compile(
    r"\b(?:\d{1,2}[.:]\d{2}(?:\s|$)|\d{1,2}\.\d{1,2}\.\d{2,4}\b)"
)


def _looks_like_person_name(value: str) -> bool:
    """Conservatively recognise a full name without treating dish wording as intent."""
    valid = _validate_name(value)
    if valid is None:
        return False
    parts = valid.split()
    # A bare word (including a dish name) cannot be distinguished locally from a
    # first name.  Only a conventional two-to-four-token, title-cased full name
    # is blocked here; the remaining ambiguity is deliberately not sent to an
    # external classifier as PII classification.
    return 2 <= len(parts) <= 4 and all(part[0].isupper() for part in parts)


def _suspended_contact_like(state: dict[str, Any], message: str) -> bool:
    """Fail closed for detectable PII across every suspended checkout stage.

    This is intentionally independent of the field expected before suspension:
    a phone submitted while the address field is paused is still private.  It is
    a data-shape guard, not a restaurant-intent keyword classifier.
    """
    del state
    normalized = message.strip()
    return (
        contains_obvious_sensitive_data(normalized)
        or _validate_phone(normalized) is not None
        or _DATE_OR_TIME_PATTERN.search(normalized) is not None
        or (
            _validate_address(normalized) is not None
            and _ADDRESS_MARKER_PATTERN.search(normalized) is not None
        )
        or _looks_like_person_name(normalized)
    )


def _quote_fingerprint(quote: CartQuote, delivery_fee: int, revision: int) -> str:
    payload = {
        "items": [item.model_dump(mode="json") for item in quote.items],
        "subtotal_minor": quote.subtotal_minor,
        "delivery_fee_minor": delivery_fee,
        "currency": quote.currency,
        "draft_revision": revision,
    }
    encoded = json.dumps(
        payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")
    )
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


def _format_summary(snapshot: QuoteSnapshot, contacts: ContactData) -> str:
    lines = ["<b>📋 Проверьте заказ</b>", "<b>🍽 Блюда</b>"]
    for item in snapshot.items:
        lines.append(
            f"{escape(_display_name(str(item['name'])), quote=False)}\n"
            f"{item['quantity']} × {_money(int(item['unit_price_minor']))} = "
            f"{_money(int(item['line_total_minor']))}"
        )
    requested = _display_requested_at(contacts.requested_at)
    lines.extend(
        [
            "<b>💶 Стоимость</b>",
            f"Блюда: {_money(snapshot.subtotal_minor)}",
            f"Доставка: {_money(snapshot.delivery_fee_minor)}",
            f"<b>Итого: {_money(snapshot.total_minor)}</b>",
            "<b>👤 Получатель</b>",
            escape(contacts.customer_name or "—", quote=False),
            escape(contacts.phone or "—", quote=False),
            "<b>📍 Доставка</b>",
            escape(contacts.address or "—", quote=False),
            requested,
            "Подтвердите заказ кнопкой «Подтвердить» ниже или отправьте «Подтверждаю».",
        ]
    )
    return "\n\n".join(lines)


def _validate_name(value: str) -> str | None:
    normalized = unicodedata.normalize("NFC", value)
    if any(
        unicodedata.category(char).startswith("C")
        or unicodedata.category(char) in {"Zl", "Zp"}
        for char in normalized
    ):
        return None
    normalized = "".join(
        " " if unicodedata.category(char) == "Zs" else char for char in normalized
    )
    normalized = normalized.translate(str.maketrans("‐‑‒–", "----"))
    cleaned = " ".join(normalized.strip().split())
    if not 2 <= len(cleaned) <= 100:
        return None
    separators = {" ", "-", "'", "’", "·"}
    letters = 0
    previous_was_separator = True
    previous_was_letter_or_mark = False
    for char in cleaned:
        category = unicodedata.category(char)
        if category.startswith("L"):
            letters += 1
            previous_was_separator = False
            previous_was_letter_or_mark = True
        elif category.startswith("M") and previous_was_letter_or_mark:
            previous_was_separator = False
            previous_was_letter_or_mark = True
        elif char in separators and not previous_was_separator:
            previous_was_separator = True
            previous_was_letter_or_mark = False
        else:
            return None
    return cleaned if letters >= 2 and not previous_was_separator else None


def _validate_phone(value: str) -> str | None:
    if any(
        unicodedata.category(char).startswith("C")
        or unicodedata.category(char) in {"Zl", "Zp"}
        for char in value
    ):
        return None
    cleaned = re.sub(r"[\s()\-]", "", value.strip())
    if not re.fullmatch(r"\+?[0-9]{7,15}", cleaned):
        return None
    return cleaned


def _validate_address(value: str) -> str | None:
    normalized = unicodedata.normalize("NFC", value)
    if any(
        unicodedata.category(char).startswith("C")
        or unicodedata.category(char) in {"Zl", "Zp"}
        for char in normalized
    ):
        return None
    normalized = "".join(
        " " if unicodedata.category(char) == "Zs" else char for char in normalized
    )
    cleaned = " ".join(normalized.strip().split())
    if not 5 <= len(cleaned) <= 300:
        return None
    punctuation = {" ", ".", ",", "'", "’", "-", "/", "№", "#", "(", ")"}
    has_letter = False
    for char in cleaned:
        category = unicodedata.category(char)
        if category.startswith("L"):
            has_letter = True
        elif category.startswith(("M", "N")) or char in punctuation:
            continue
        else:
            return None
    return cleaned if has_letter else None


def _parse_requested_at(
    value: str, now: datetime, timezone: ZoneInfo = MADRID
) -> tuple[bool, str | None]:
    normalized = " ".join(value.casefold().strip().split())
    if normalized in {"как можно скорее", "как можно быстрей", "asap", "скорее"}:
        return True, None
    if any(
        word in normalized for word in ("утром", "днем", "днём", "вечером", "ночью")
    ):
        return False, None
    if not re.fullmatch(r"\d{2}\.\d{2}\.\d{4} \d{2}:\d{2}", normalized):
        return False, None
    try:
        parsed = datetime.strptime(normalized, "%d.%m.%Y %H:%M").replace(
            tzinfo=timezone
        )
    except ValueError:
        return False, None
    if parsed <= now.astimezone(timezone):
        return False, None
    return True, parsed.isoformat()


def _empty_draft_changes(state: dict[str, Any]) -> dict[str, Any]:
    return {
        "cart": [],
        "contacts": {},
        "quote_snapshot": None,
        "pending_action": None,
        "pending_destructive_action": None,
        "pending_clarification": None,
        "checkout_session_id": None,
        "checkout_owner_user_id": None,
        "checkout_suspended": False,
        "checkout_return_stage": None,
        "checkout_suspend_mode": None,
        "checkout_navigation_id": None,
        "summary_session_id": None,
        "delivery_picker": None,
        "post_cancel_navigation_id": None,
        "catalog_recovery_screen": None,
        "stale_summary_navigation_id": None,
        "pending_batch": None,
        "candidates": [],
        "draft_revision": int(state.get("draft_revision", 0)) + 1,
        "order_stage": "idle",
        "placement_reconciliation_pending": False,
        "last_referenced_dish_id": None,
        "last_referenced_dish_name": None,
    }


def _normalized_action_text(value: str) -> str:
    return re.sub(r"\s+", " ", value.casefold().strip().rstrip(".!?"))


def _confirmation_text_intent(value: str) -> str | None:
    return {
        "подтверждаю": "confirm",
        "подтвердить": "confirm",
        "нет": "edit",
        "изменить заказ": "edit",
        "отмена": "cancel",
        "отменить": "cancel",
    }.get(_normalized_action_text(value))


def _has_active_draft(state: dict[str, Any]) -> bool:
    return bool(_cart_from_state(state)) and not (
        state.get("order_stage") == "confirmed" and state.get("confirmed_order")
    )


def _context_source(state: dict[str, Any]) -> ContextSource:
    cart = state.get("cart")
    quantities = (
        tuple(item.get("quantity") for item in cart if isinstance(item, dict))
        if isinstance(cart, list)
        else ()
    )
    archive = state.get("confirmed_order_archive")
    archive_count = len(archive) if isinstance(archive, list) else 0
    has_current = isinstance(state.get("confirmed_order"), dict)
    pending_actions: tuple[object, ...] = ()
    try:
        pending = PendingClarification.model_validate(
            state.get("pending_clarification")
        )
        pending_actions = tuple(choice.action for choice in pending.choices)
    except ValidationError:
        pass
    return ContextSource(
        order_stage=state.get("order_stage", "idle"),
        cart_quantities=quantities,
        recent_interactions=state.get("recent_interactions", []),
        last_action=state.get("last_action"),
        last_referenced_dish_name=state.get("last_referenced_dish_name"),
        has_confirmed_snapshot=has_current,
        confirmed_snapshot_count=archive_count + (1 if has_current else 0),
        pending_allowed_actions=pending_actions,
    )


def _pending_clarification(state: dict[str, Any]) -> PendingClarification | None:
    try:
        return PendingClarification.model_validate(state.get("pending_clarification"))
    except ValidationError:
        return None


def _new_pending_clarification(reason: str, stage: str) -> PendingClarification:
    choices = (
        [
            {"action": "view_cart", "label": "Показать корзину"},
            {"action": "checkout", "label": "Перейти к оформлению"},
        ]
        if reason == "order_intent"
        else [{"action": "dish_info", "label": "Указать блюдо"}]
    )
    return PendingClarification(
        reason=reason,
        choices=choices,
        return_stage=stage,
        clarification_id=token_urlsafe(9),
    )


def _text_similarity(query: str, candidate: str) -> float:
    query_parts = re.findall(r"[\w]+", query.casefold(), flags=re.UNICODE)
    candidate_parts = re.findall(r"[\w]+", candidate.casefold(), flags=re.UNICODE)
    if not query_parts or not candidate_parts:
        return 0.0
    comparisons = [
        SequenceMatcher(None, " ".join(query_parts), " ".join(candidate_parts)).ratio()
    ]
    comparisons.extend(
        SequenceMatcher(None, query_part, candidate_part).ratio()
        for query_part in query_parts
        for candidate_part in candidate_parts
    )
    return max(comparisons)


class OrderDialog:
    def __init__(
        self,
        menu_factory: MenuGatewayFactory,
        settings_repository: OrderSettingsRepository,
        intent_extractor: OrderIntentExtractor | None,
        *,
        now: Callable[[], datetime] | None = None,
        placement_service: OrderPlacementService | None = None,
    ) -> None:
        self._menu_factory = menu_factory
        self._settings = settings_repository
        self._intent_extractor = intent_extractor
        self._context_builder = ContextBuilder()
        self._now = now or (lambda: datetime.now(MADRID))
        self._placement = placement_service

    async def classify(
        self, state: dict[str, Any]
    ) -> tuple[str, dict[str, Any] | None]:
        def classified(
            route: str,
            proposal: dict[str, Any] | None,
            *,
            llm_called: bool,
        ) -> tuple[str, dict[str, Any] | None]:
            logger.info(
                "Order routing diagnostic",
                extra={"llm_called": llm_called, "final_route": route},
            )
            return route, proposal

        message = state.get("user_message", "")
        stage = state.get("order_stage", "idle")
        callback_action = state.get("callback_action")
        if callback_action is not None:
            action = _callback_semantic(callback_action)
            return classified(
                "order",
                OrderIntentProposal(action=action).model_dump(mode="json"),
                llm_called=False,
            )
        if _normalized_action_text(message) == "/start":
            return classified(
                "order",
                OrderIntentProposal(action="start").model_dump(mode="json"),
                llm_called=False,
            )
        global_action = {
            "меню": "suspend_menu",
            "🍽 меню": "suspend_menu",
            "корзина": "suspend_cart",
            "🛒 корзина": "suspend_cart",
        }.get(_normalized_action_text(message))
        if global_action is not None:
            active_checkout = stage in (
                _CONTACT_STAGES
                | _TIME_CONFIRMATION_STAGES
                | _TIME_PICKER_STAGES
                | {"awaiting_confirmation", "awaiting_edit_choice", "editing_cart"}
            )
            action = (
                global_action
                if active_checkout or state.get("checkout_suspended") is True
                else "browse_menu"
                if global_action == "suspend_menu"
                else "view_cart"
            )
            return classified(
                "order",
                OrderIntentProposal(action=action).model_dump(mode="json"),
                llm_called=False,
            )
        if state.get("checkout_suspended") is True and _suspended_contact_like(
            state, message
        ):
            return classified(
                "order",
                OrderIntentProposal(
                    action="unknown",
                    confidence="low",
                    clarification=(
                        "Оформление приостановлено. Используйте кнопку "
                        "«Вернуться к оформлению», прежде чем вводить данные доставки."
                    ),
                ).model_dump(mode="json"),
                llm_called=False,
            )
        if stage in _CONTACT_STAGES and state.get("checkout_suspended") is not True:
            return classified("order", None, llm_called=False)
        if (
            stage in _TIME_CONFIRMATION_STAGES | _TIME_PICKER_STAGES
            and state.get("checkout_suspended") is not True
        ):
            return classified(
                "order",
                OrderIntentProposal(
                    action="unknown",
                    confidence="low",
                    clarification="Пожалуйста, подтвердите или измените.",
                ).model_dump(mode="json"),
                llm_called=False,
            )
        if (
            stage == "awaiting_confirmation"
            and state.get("checkout_suspended") is not True
        ):
            confirmation_action = _confirmation_text_intent(message)
            if confirmation_action is not None:
                return classified(
                    "order",
                    OrderIntentProposal(action=confirmation_action).model_dump(
                        mode="json"
                    ),
                    llm_called=False,
                )
        if stage == "awaiting_new_order_confirmation":
            return classified(
                "order",
                OrderIntentProposal(
                    action="unknown",
                    confidence="low",
                    clarification=(
                        "Выберите: начать новый заказ или оставить текущий. "
                        "Корзина пока не изменена."
                    ),
                ).model_dump(mode="json"),
                llm_called=False,
            )
        if stage == "awaiting_clear_confirmation":
            return classified(
                "order",
                OrderIntentProposal(
                    action="unknown",
                    confidence="low",
                    clarification=(
                        "Выберите: очистить корзину или оставить текущий заказ. "
                        "Корзина пока не изменена."
                    ),
                ).model_dump(mode="json"),
                llm_called=False,
            )
        if stage == "awaiting_cancel_confirmation":
            return classified(
                "order",
                OrderIntentProposal(
                    action="unknown",
                    confidence="low",
                    clarification=(
                        "Выберите: отменить оформление или вернуться. "
                        "Текущий черновик пока не изменен."
                    ),
                ).model_dump(mode="json"),
                llm_called=False,
            )
        pending = _pending_clarification(state)
        if pending is not None:
            normalized_pending_answer = _normalized_action_text(message)
            if pending.reason == "order_intent":
                resolved_action = None
                if normalized_pending_answer in {
                    "корзина",
                    "показать корзину",
                    "покажи корзину",
                    "текущая корзина",
                }:
                    resolved_action = "view_cart"
                elif normalized_pending_answer in {
                    "оформление",
                    "оформить",
                    "перейти к оформлению",
                    "оформить заказ",
                }:
                    resolved_action = "checkout"
                if resolved_action is not None:
                    return classified(
                        "order",
                        OrderIntentProposal(action=resolved_action).model_dump(
                            mode="json"
                        ),
                        llm_called=False,
                    )
            guarded = deterministic_intent(message)
            if guarded is not None and not (
                guarded.action == "unknown" and guarded.clarification
            ):
                return classified(
                    "order",
                    guarded.model_dump(mode="json"),
                    llm_called=False,
                )
            if _looks_like_faq(message) and not contains_obvious_sensitive_data(
                message
            ):
                return classified("faq", None, llm_called=False)
            if pending.reason == "dish_referent":
                if contains_obvious_sensitive_data(message) or not message.strip():
                    return classified(
                        "order",
                        OrderIntentProposal(
                            action="unknown",
                            confidence="low",
                            clarification="Укажите название блюда без контактных данных.",
                        ).model_dump(mode="json"),
                        llm_called=False,
                    )
                return classified(
                    "order",
                    OrderIntentProposal(
                        action="dish_info",
                        items=[{"name": message[:200]}],
                    ).model_dump(mode="json"),
                    llm_called=False,
                )
            context_source = _context_source(state)
            if state.get("checkout_suspended") is True:
                context_source = context_source.model_copy(
                    update={"order_stage": "idle"}
                )
            context = self._context_builder.build(context_source).model_copy(
                update={"current_local_datetime": self._now().astimezone(MADRID)}
            )
            llm_called = (
                self._intent_extractor is not None
                and not contains_obvious_sensitive_data(message)
            )
            continuation = await safe_extract(self._intent_extractor, message, context)
            if isinstance(continuation, OrderActionPlan):
                continuation = OrderIntentProposal(
                    action="unknown",
                    confidence="low",
                    clarification=(
                        "Выберите: показать текущую корзину или перейти к оформлению."
                    ),
                )
            if continuation.action == "unknown" and not continuation.clarification:
                continuation = OrderIntentProposal(
                    action="unknown",
                    confidence="low",
                    clarification=(
                        "Выберите: показать текущую корзину или перейти к оформлению."
                    ),
                )
            return classified(
                "order",
                continuation.model_dump(mode="json"),
                llm_called=llm_called,
            )
        guarded = deterministic_intent(message)
        if guarded is not None:
            return classified(
                "order",
                guarded.model_dump(mode="json"),
                llm_called=False,
            )
        if stage == "awaiting_disambiguation" and message.strip().isdigit():
            return classified("order", None, llm_called=False)
        context_source = _context_source(state)
        if state.get("checkout_suspended") is True:
            # Suspension is an execution boundary, not an LLM-visible contact stage.
            # The projection exposes only the general allowlist and never contacts.
            context_source = context_source.model_copy(update={"order_stage": "idle"})
        context = self._context_builder.build(context_source).model_copy(
            update={"current_local_datetime": self._now().astimezone(MADRID)}
        )
        llm_called = (
            self._intent_extractor is not None
            and not contains_obvious_sensitive_data(message)
        )
        proposal = await safe_extract(self._intent_extractor, message, context)
        if isinstance(proposal, OrderActionPlan):
            return classified(
                "order",
                proposal.model_dump(mode="json"),
                llm_called=llm_called,
            )
        if proposal.action == "faq":
            return classified(
                "faq",
                proposal.model_dump(mode="json"),
                llm_called=llm_called,
            )
        if proposal.action == "unknown":
            if proposal.clarification:
                return classified(
                    "order",
                    proposal.model_dump(mode="json"),
                    llm_called=llm_called,
                )
            return classified(
                "unknown",
                proposal.model_dump(mode="json"),
                llm_called=llm_called,
            )
        return classified(
            "order",
            proposal.model_dump(mode="json"),
            llm_called=llm_called,
        )

    async def handle(self, state: dict[str, Any]) -> dict[str, Any]:
        try:
            changes = await self._handle(state)
            next_stage = changes.get("order_stage", state.get("order_stage", "idle"))
            if (
                next_stage
                in _CONTACT_STAGES | _TIME_CONFIRMATION_STAGES | _TIME_PICKER_STAGES
                and not changes.get("checkout_session_id")
            ):
                current_session = state.get("checkout_session_id")
                changes["checkout_session_id"] = (
                    current_session
                    if isinstance(current_session, str)
                    and re.fullmatch(r"[A-Za-z0-9_-]{12}", current_session)
                    else token_urlsafe(9)
                )
            return changes
        except OrderSettingsError as exc:
            return {
                "response": exc.public_message,
                "error_code": "order_settings_unavailable",
            }
        except CartOperationError as exc:
            return {"response": str(exc), "error_code": "cart_validation"}
        except Exception as exc:
            logger.error(
                "Order dialog execution failed",
                extra={"exception_type": type(exc).__name__},
            )
            return {"response": SAFE_ORDER_ERROR, "error_code": "order_error"}

    async def _handle(self, state: dict[str, Any]) -> dict[str, Any]:
        stage = state.get("order_stage", "idle")
        callback_error = self._validate_callback(state)
        if callback_error is not None:
            return callback_error
        proposal_data = state.get("action_proposal")
        plan = (
            OrderActionPlan.model_validate(proposal_data)
            if isinstance(proposal_data, dict) and "operations" in proposal_data
            else None
        )
        proposal = (
            OrderIntentProposal.model_validate(proposal_data)
            if proposal_data and plan is None
            else OrderIntentProposal(action="unknown", confidence="low")
        )
        if (
            proposal.action == "unknown"
            and proposal.clarification
            == "Уточните: показать текущую корзину или перейти к оформлению?"
            and _cart_from_state(state)
        ):
            pending = _new_pending_clarification("order_intent", stage)
            return {
                "pending_clarification": pending.model_dump(mode="json"),
                "response": proposal.clarification,
                "error_code": "order_clarification",
            }
        contact_guards = {
            "start",
            "new_order",
            "cancel",
            "clear",
            "view_cart",
            "browse_menu",
            "search_menu",
            "referenced_dish_info",
            "previous_order",
            "clarify_view_cart",
            "clarify_checkout",
            "cancel_checkout",
            "suspend_menu",
            "suspend_cart",
            "enter_faq",
            "resume_checkout",
            "time_asap",
            "time_manual",
            "confirm_time",
            "choose_other_time",
            "select_time_date",
            "select_time_slot",
            "time_dates_next",
            "time_dates_previous",
            "time_slots_next",
            "time_slots_previous",
            "time_picker_back",
            "time_picker_cancel",
        }
        if (
            stage.startswith("collecting_")
            and state.get("checkout_suspended") is not True
            and proposal.action not in contact_guards
        ):
            if plan is not None:
                return {
                    "response": ("Сначала завершите ввод данных. Корзина не изменена."),
                    "error_code": "batch_action_not_allowed",
                }
            return await self._handle_contact(state)
        if (
            stage == "awaiting_disambiguation"
            and state.get("user_message", "").strip().isdigit()
        ):
            return await self._handle_candidate_choice(state)

        action = proposal.action
        if (
            state.get("placement_reconciliation_pending") is True
            and action != "confirm"
        ):
            return {
                "response": (
                    "Результат сохранения заказа ещё проверяется. Повторите "
                    "подтверждение; новый заказ и изменения пока недоступны."
                ),
                "error_code": "placement_reconciliation_pending",
            }
        if action == "start":
            return self._start_response(state)
        if action in _CLARIFICATION_CALLBACK_ACTIONS:
            return await self._resolve_clarification_callback(state, action)
        if action == "cancel_checkout":
            return self._request_destructive_confirmation(
                "cancel_checkout",
                stage,
                "awaiting_checkout_cancel_confirmation",
                "Отменить оформление? Введённые контакты будут удалены, корзина сохранится.",
            )
        if action == "confirm_cancel_checkout":
            return self._confirm_cancel_checkout(state)
        if action == "keep_checkout":
            return self._keep_current_order(state)
        if action in {"post_cancel_menu", "post_cancel_cart"}:
            return {
                "post_cancel_navigation_id": None,
                "catalog_recovery_screen": (
                    "cart" if action == "post_cancel_cart" else "categories"
                ),
                "response": (
                    "Открываю корзину."
                    if action == "post_cancel_cart"
                    else "Открываю меню."
                ),
                "error_code": None,
            }
        if action == "time_asap":
            return await self._select_asap(state)
        if action == "time_manual":
            return await self._open_time_picker(
                state, editing=stage == "collecting_edit_time"
            )
        if action == "confirm_time":
            return await self._confirm_selected_time(state)
        if action == "choose_other_time":
            return await self._open_time_picker(
                state, editing=stage == "awaiting_edit_time_confirmation"
            )
        if action == "select_time_date":
            return await self._select_picker_date(state)
        if action == "select_time_slot":
            return await self._select_picker_slot(state)
        if action in {
            "time_dates_next",
            "time_dates_previous",
            "time_slots_next",
            "time_slots_previous",
            "time_picker_back",
            "time_picker_cancel",
        }:
            return self._navigate_time_picker(state, action)
        if action in {"suspend_menu", "suspend_cart", "enter_faq"}:
            return self._suspend_checkout(state, action)
        if action == "resume_checkout":
            return await self._resume_checkout(state)
        if action == "open_summary":
            if not _cart_from_state(state):
                return {
                    "stale_summary_navigation_id": None,
                    "catalog_recovery_screen": "cart",
                    "response": "Корзина пуста. Добавьте блюда, чтобы продолжить оформление.",
                    "error_code": "empty_cart",
                }
            contacts = _contacts_from_state(state)
            next_stage, prompt = self._next_contact_prompt(contacts)
            if next_stage is not None:
                return {
                    "stale_summary_navigation_id": None,
                    "order_stage": next_stage,
                    "checkout_session_id": token_urlsafe(9),
                    "response": prompt,
                    "error_code": None,
                }
            delivery = await self._settings.get_delivery_settings()
            if not is_delivery_slot_available(
                contacts.requested_at, self._now(), delivery
            ):
                changes = self._replacement_time_changes(state, delivery)
                changes["stale_summary_navigation_id"] = None
                return changes
            return await self._prepare_quote(state, contacts)
        if action == "recover_stale_summary":
            return self._stale_summary_callback()
        if action == "referenced_dish_info":
            return await self._show_referenced_dish(state, proposal)
        if action == "previous_order":
            result = self._show_previous_order(state)
            result.update(last_referenced_dish_id=None, last_referenced_dish_name=None)
            return result
        if action == "new_order":
            if _has_active_draft(state):
                return self._request_destructive_confirmation(
                    "new_order",
                    stage,
                    "awaiting_new_order_confirmation",
                    "Текущий черновик и корзина будут очищены. Начать новый заказ?",
                )
            return self._start_new_order(state)
        if action == "confirm_new_order":
            return self._confirm_new_order(state)
        if action == "confirm_clear":
            return self._confirm_clear(state)
        if action == "keep_current_order":
            return self._keep_current_order(state)
        if (
            action == "confirm"
            and state.get("callback_action") != "confirm"
            and state.get("user_message", "").casefold().strip()
            not in {"подтверждаю", "подтвердить"}
        ):
            return {
                "response": "Для явного подтверждения отправьте ровно: «Подтверждаю».",
                "error_code": "explicit_confirmation_required",
            }
        if state.get("order_stage") == "confirmed" and state.get("confirmed_order"):
            if action == "confirm":
                return {"response": CONFIRMED_MESSAGE, "error_code": None}
            if action == "cancel":
                return {
                    "response": "Подтвержденный заказ сохранен. Активного черновика для отмены нет.",
                    "error_code": None,
                }
            if action not in {
                "browse_menu",
                "search_menu",
                "dish_info",
                "view_cart",
                "delivery_info",
            }:
                return {
                    "response": "Подтвержденный заказ сохранен. Чтобы продолжить, выберите «Новый заказ».",
                    "error_code": "confirmed_order_immutable",
                }
        if plan is not None:
            return await self._execute_action_plan(state, plan)
        if action == "unknown":
            changes = {
                "response": proposal.clarification
                or "Уточните, пожалуйста, что вы хотите сделать с меню или корзиной.",
                "error_code": "order_clarification",
            }
            if _pending_clarification(state) is not None:
                changes["pending_clarification"] = state["pending_clarification"]
            return changes
        if action == "browse_menu" or action == "search_menu":
            async with self._menu_factory() as menu:
                result = await menu.search_menu(
                    proposal.query, proposal.category, proposal.dietary_tags
                )
            return {
                "response": _format_menu(result),
                "error_code": None,
                "last_referenced_dish_id": None,
                "last_referenced_dish_name": None,
            }
        if action == "delivery_info":
            return await self._delivery_info(proposal)
        if action == "clear":
            if _has_active_draft(state):
                return self._request_destructive_confirmation(
                    "clear",
                    stage,
                    "awaiting_clear_confirmation",
                    "Текущая корзина будет очищена. Продолжить?",
                )
            return self._clear_cart(state, stage)
        if action == "cancel":
            if _has_active_draft(state):
                changes = self._request_destructive_confirmation(
                    "cancel",
                    stage,
                    "awaiting_cancel_confirmation",
                    "Отменить заказ? Все выбранные блюда и введённые контакты будут удалены.",
                )
                changes["summary_session_id"] = None
                return changes
            changes = _empty_draft_changes(state)
            changes.update(
                confirmed_order=state.get("confirmed_order"),
                response="Оформление отменено, черновик очищен.",
                error_code=None,
            )
            return changes
        if action == "edit":
            return {
                "order_stage": "awaiting_edit_choice",
                "summary_session_id": None,
                "response": "Что вы хотите изменить?",
                "error_code": None,
            }
        if action == "edit_cart":
            return {
                "order_stage": "editing_cart",
                "response": "Измените корзину обычной командой, затем выберите «Вернуться к итогу».",
                "error_code": None,
            }
        if action == "edit_time":
            return await self._open_time_picker(state, editing=True)
        if action in {"edit_name", "edit_phone", "edit_address"}:
            prompts = {
                "edit_name": ("collecting_edit_name", "Укажите новое имя получателя."),
                "edit_phone": (
                    "collecting_edit_phone",
                    "Укажите новый номер телефона.",
                ),
                "edit_address": (
                    "collecting_edit_address",
                    "Укажите новый адрес доставки.",
                ),
            }
            next_stage, prompt = prompts[action]
            return {
                "order_stage": next_stage,
                "checkout_session_id": token_urlsafe(9),
                "response": prompt,
                "error_code": None,
            }
        if action == "return_summary":
            if not _cart_from_state(state):
                return {
                    "order_stage": "editing_cart",
                    "response": "Корзина пуста. Добавьте хотя бы одно блюдо.",
                    "error_code": "empty_cart",
                }
            contacts = _contacts_from_state(state)
            delivery = await self._settings.get_delivery_settings()
            if not is_delivery_slot_available(
                contacts.requested_at, self._now(), delivery
            ):
                return self._replacement_time_changes(state, delivery)
            return await self._prepare_quote_or_recover_unavailable(state, contacts)
        if action == "cancel_yes":
            pending_data = state.get("pending_destructive_action")
            pending = None
            if pending_data is not None:
                try:
                    pending = PendingDestructiveAction.model_validate(pending_data)
                except ValidationError:
                    return {
                        "response": "Подтверждение отмены устарело. Текущий черновик сохранен.",
                        "error_code": "pending_destructive_action_missing",
                    }
                if pending.action != "cancel":
                    return {
                        "response": "Это действие больше недоступно. Текущий черновик сохранен.",
                        "error_code": "pending_destructive_action_invalid",
                    }
            changes = _empty_draft_changes(state)
            changes.update(
                confirmed_order=state.get("confirmed_order"),
                post_cancel_navigation_id=(
                    pending.confirmation_id if pending is not None else token_urlsafe(9)
                ),
                response="Заказ отменён. Блюда и введённые контакты удалены.",
                error_code=None,
            )
            return changes
        if action == "cancel_back":
            pending_data = state.get("pending_destructive_action")
            if pending_data is not None:
                try:
                    pending = PendingDestructiveAction.model_validate(pending_data)
                except ValidationError:
                    return {
                        "response": "Это действие устарело. Текущий черновик сохранен.",
                        "error_code": "pending_destructive_action_missing",
                    }
                if pending.return_stage != "awaiting_confirmation":
                    return {
                        "order_stage": pending.return_stage,
                        "pending_destructive_action": None,
                        "response": "Текущий заказ сохранен. Можно продолжить оформление.",
                        "error_code": None,
                    }
            changes = await self._prepare_quote(state, _contacts_from_state(state))
            changes["pending_destructive_action"] = None
            return changes
        if action == "checkout":
            if not _cart_from_state(state):
                return {
                    "response": "Корзина пуста. Сначала добавьте блюда.",
                    "error_code": "empty_cart",
                }
            contacts = _contacts_from_state(state)
            next_stage, prompt = self._next_contact_prompt(contacts)
            if next_stage is None:
                delivery = await self._settings.get_delivery_settings()
                if not is_delivery_slot_available(
                    contacts.requested_at, self._now(), delivery
                ):
                    return self._replacement_time_changes(state, delivery)
                return await self._prepare_quote(state, contacts)
            return {
                "order_stage": next_stage,
                "checkout_session_id": token_urlsafe(9),
                "checkout_suspended": False,
                "checkout_return_stage": None,
                "checkout_suspend_mode": None,
                "checkout_navigation_id": None,
                "summary_session_id": None,
                "post_cancel_navigation_id": None,
                "catalog_recovery_screen": None,
                "response": f"{CHECKOUT_NOTICE}\n\n{prompt}",
                "error_code": None,
            }
        if action == "view_cart":
            cart = _cart_from_state(state)
            if not cart:
                return {"response": "Корзина пуста.", "error_code": None}
            async with self._menu_factory() as menu:
                quote = await menu.calculate_cart(
                    [
                        CartItemInput(dish_id=item.dish_id, quantity=item.quantity)
                        for item in cart
                    ]
                )
            lines = (
                ["Корзина:"]
                + [
                    f"• {_display_name(line.name)} × {line.quantity} — {_money(line.line_total_minor)}"
                    for line in quote.items
                ]
                + [f"Сумма блюд: {_money(quote.subtotal_minor)}"]
            )
            return {"response": "\n".join(lines), "error_code": None}
        if action == "confirm":
            return await self._confirm(state)
        if action in {"dish_info", "add", "set_quantity", "decrement", "remove"}:
            return await self._execute_item_action(state, proposal)
        return {"response": "Уточните запрос.", "error_code": "order_clarification"}

    @staticmethod
    def _validate_callback(state: dict[str, Any]) -> dict[str, Any] | None:
        raw_action = state.get("callback_action")
        if raw_action is None:
            return None
        action = _callback_semantic(raw_action)
        if action in _CLARIFICATION_CALLBACK_ACTIONS:
            try:
                pending = PendingClarification.model_validate(
                    state.get("pending_clarification")
                )
            except ValidationError:
                return OrderDialog._stale_callback()
            expected_action = {
                "clarify_view_cart": "view_cart",
                "clarify_checkout": "checkout",
            }[action]
            allowed = {choice.action for choice in pending.choices}
            if (
                state.get("callback_revision") != int(state.get("draft_revision", 0))
                or state.get("callback_confirmation_id") != pending.clarification_id
                or expected_action not in allowed
            ):
                return OrderDialog._stale_callback()
            return None
        if action not in _CALLBACK_STAGES:
            return {
                "response": "Эта кнопка не поддерживается.",
                "error_code": "invalid_callback",
            }
        expected_revision = state.get("callback_revision")
        current_revision = int(state.get("draft_revision", 0))
        if (
            not (
                action in {"resume_checkout", "cancel_checkout"}
                and state.get("checkout_suspended") is True
            )
            and expected_revision != current_revision
        ) or state.get("order_stage", "idle") not in _CALLBACK_STAGES[action]:
            if (
                action in _SUMMARY_CALLBACK_ACTIONS
                and state.get("order_stage") == "awaiting_confirmation"
            ):
                return OrderDialog._stale_summary_callback()
            return OrderDialog._stale_callback()
        if action in _DESTRUCTIVE_CALLBACK_ACTIONS:
            try:
                pending = PendingDestructiveAction.model_validate(
                    state.get("pending_destructive_action")
                )
            except ValidationError:
                return OrderDialog._stale_callback()
            if state.get("callback_confirmation_id") != pending.confirmation_id:
                return OrderDialog._stale_callback()
        if action in _SUMMARY_CALLBACK_ACTIONS:
            summary_session_id = state.get("summary_session_id")
            if (
                not isinstance(summary_session_id, str)
                or state.get("callback_confirmation_id") != summary_session_id
            ):
                return OrderDialog._stale_summary_callback()
        if action == "open_summary":
            navigation_id = state.get("stale_summary_navigation_id")
            if (
                not isinstance(navigation_id, str)
                or state.get("callback_confirmation_id") != navigation_id
            ):
                return OrderDialog._stale_callback()
        if action in {"post_cancel_menu", "post_cancel_cart"}:
            navigation_id = state.get("post_cancel_navigation_id")
            if (
                not isinstance(navigation_id, str)
                or state.get("callback_confirmation_id") != navigation_id
            ):
                return OrderDialog._stale_callback()
        if action in {"suspend_menu", "suspend_cart", "enter_faq"}:
            authority = (
                state.get("checkout_navigation_id")
                if state.get("checkout_suspended") is True
                else state.get("stale_summary_navigation_id")
                if isinstance(state.get("stale_summary_navigation_id"), str)
                else state.get("summary_session_id")
                if state.get("order_stage") == "awaiting_confirmation"
                else state.get("checkout_session_id")
            )
            if (
                not isinstance(authority, str)
                or state.get("callback_confirmation_id") != authority
            ):
                return OrderDialog._stale_callback()
        if action == "resume_checkout":
            navigation_id = state.get("checkout_navigation_id")
            if (
                state.get("checkout_suspended") is not True
                or not isinstance(navigation_id, str)
                or state.get("callback_confirmation_id") != navigation_id
            ):
                return OrderDialog._stale_callback()
        if action in _CHECKOUT_CALLBACK_ACTIONS:
            checkout_session_id = (
                state.get("checkout_navigation_id")
                if action == "cancel_checkout"
                and state.get("checkout_suspended") is True
                else state.get("checkout_session_id")
            )
            if (
                not isinstance(checkout_session_id, str)
                or state.get("callback_confirmation_id") != checkout_session_id
            ):
                return OrderDialog._stale_callback()
        return None

    @staticmethod
    def _cancel_checkout(state: dict[str, Any]) -> dict[str, Any]:
        contacts = _contacts_from_state(state)
        has_contact_data = any(
            value is not None
            for value in (
                contacts.customer_name,
                contacts.phone,
                contacts.address,
                contacts.requested_at,
            )
        )
        changes = (
            _invalidated(state)
            if has_contact_data or state.get("quote_snapshot") is not None
            else {}
        )
        changes.update(
            contacts={},
            quote_snapshot=None,
            pending_clarification=None,
            checkout_session_id=None,
            checkout_suspended=False,
            checkout_return_stage=None,
            checkout_suspend_mode=None,
            checkout_navigation_id=None,
            summary_session_id=None,
            delivery_picker=None,
            post_cancel_navigation_id=None,
            stale_summary_navigation_id=None,
            catalog_recovery_screen=None,
            order_stage="idle",
            response="Оформление отменено. Корзина сохранена.",
            error_code=None,
        )
        return changes

    @staticmethod
    def _confirm_cancel_checkout(state: dict[str, Any]) -> dict[str, Any]:
        try:
            pending = PendingDestructiveAction.model_validate(
                state.get("pending_destructive_action")
            )
        except ValidationError:
            return OrderDialog._stale_callback()
        if pending.action != "cancel_checkout":
            return OrderDialog._stale_callback()
        changes = OrderDialog._cancel_checkout(state)
        changes["post_cancel_navigation_id"] = token_urlsafe(9)
        return changes

    @staticmethod
    def _suspend_checkout(state: dict[str, Any], action: str) -> dict[str, Any]:
        mode = {
            "suspend_menu": "catalog",
            "suspend_cart": "cart",
            "enter_faq": "faq",
        }[action]
        if state.get("checkout_suspended") is True:
            return {
                "checkout_just_suspended": False,
                "checkout_suspend_mode": mode,
                "response": "Открываю меню."
                if mode == "catalog"
                else "Открываю корзину.",
                "error_code": None,
            }
        return {
            "checkout_suspended": True,
            "checkout_just_suspended": True,
            "checkout_return_stage": state.get("order_stage", "idle"),
            "checkout_suspend_mode": mode,
            "checkout_navigation_id": token_urlsafe(9),
            "summary_session_id": None,
            "stale_summary_navigation_id": None,
            "quote_snapshot": (
                None
                if state.get("order_stage") == "awaiting_confirmation"
                else state.get("quote_snapshot")
            ),
            "response": (
                "Оформление заказа приостановлено. Введённые данные сохранены. "
                "Вы можете продолжить просмотр меню или задать вопрос. Для ввода "
                "контактных данных сначала продолжите оформление."
            ),
            "error_code": None,
        }

    async def _select_asap(self, state: dict[str, Any]) -> dict[str, Any]:
        delivery = await self._settings.get_delivery_settings()
        slot = nearest_delivery_slot(self._now(), delivery)
        if slot is None:
            return {
                "response": "К сожалению, на ближайшие дни свободного времени доставки нет.",
                "error_code": "delivery_slot_unavailable",
            }
        editing = state.get("order_stage") in {
            "collecting_edit_time",
            "awaiting_edit_date_selection",
        }
        return self._time_candidate_changes(
            state,
            slot,
            editing=editing,
            prefix="Ближайшее доступное время доставки",
        )

    async def _open_time_picker(
        self,
        state: dict[str, Any],
        *,
        editing: bool,
        explanation: str | None = None,
    ) -> dict[str, Any]:
        delivery = await self._settings.get_delivery_settings()
        dates = available_delivery_dates(self._now(), delivery)
        if not dates:
            return {
                "delivery_picker": None,
                "response": "К сожалению, на ближайшие дни свободного времени доставки нет.",
                "error_code": "delivery_slot_unavailable",
            }
        session_id = token_urlsafe(9)
        picker = DeliveryPickerState(
            session_id=session_id,
            editing=editing,
            today=self._now().astimezone(delivery.timezone).date().isoformat(),
            dates=[item.isoformat() for item in dates],
        )
        response = "Выберите дату доставки"
        if explanation:
            response = f"{explanation}\n\n{response}"
        return {
            "delivery_picker": picker.model_dump(mode="json"),
            "order_stage": (
                "awaiting_edit_date_selection" if editing else "awaiting_date_selection"
            ),
            "checkout_session_id": session_id,
            "summary_session_id": None,
            "response": response,
            "error_code": None,
        }

    async def _select_picker_date(self, state: dict[str, Any]) -> dict[str, Any]:
        picker = self._picker_from_state(state)
        raw_action = str(state.get("callback_action") or "")
        index = int(raw_action.rsplit("_", 1)[-1])
        if index >= len(picker.dates):
            return self._stale_callback()
        selected = date.fromisoformat(picker.dates[index])
        delivery = await self._settings.get_delivery_settings()
        slots = delivery_slots_for_date(selected, self._now(), delivery)
        if not slots:
            return await self._open_time_picker(
                state,
                editing=picker.editing,
                explanation="Эта дата больше недоступна. Доступные даты обновлены.",
            )
        updated = picker.model_copy(
            update={
                "view": "slots",
                "slots": [slot.isoformat() for slot in slots],
                "selected_date": selected.isoformat(),
                "slot_page": 0,
            }
        )
        return {
            "delivery_picker": updated.model_dump(mode="json"),
            "order_stage": (
                "awaiting_edit_slot_selection"
                if picker.editing
                else "awaiting_slot_selection"
            ),
            "response": f"Выберите время доставки на {selected:%d.%m.%Y}",
            "error_code": None,
        }

    async def _select_picker_slot(self, state: dict[str, Any]) -> dict[str, Any]:
        picker = self._picker_from_state(state)
        raw_action = str(state.get("callback_action") or "")
        index = int(raw_action.rsplit("_", 1)[-1])
        if index >= len(picker.slots):
            return self._stale_callback()
        value = picker.slots[index]
        delivery = await self._settings.get_delivery_settings()
        if not is_delivery_slot_available(value, self._now(), delivery):
            return self._replacement_time_changes(state, delivery)
        return self._time_candidate_changes(
            state,
            datetime.fromisoformat(value),
            editing=picker.editing,
            prefix="Вы выбрали доставку",
        )

    def _navigate_time_picker(
        self, state: dict[str, Any], action: str
    ) -> dict[str, Any]:
        picker = self._picker_from_state(state)
        if action == "time_picker_cancel":
            return {
                "delivery_picker": None,
                "order_stage": (
                    "collecting_edit_time" if picker.editing else "collecting_time"
                ),
                "response": "Выберите время доставки.",
                "error_code": None,
            }
        if action == "time_picker_back":
            if picker.view == "slots":
                updated = picker.model_copy(
                    update={
                        "view": "dates",
                        "slots": [],
                        "selected_date": None,
                        "slot_page": 0,
                    }
                )
                return {
                    "delivery_picker": updated.model_dump(mode="json"),
                    "order_stage": (
                        "awaiting_edit_date_selection"
                        if picker.editing
                        else "awaiting_date_selection"
                    ),
                    "response": "Выберите дату доставки",
                    "error_code": None,
                }
            return {
                "delivery_picker": None,
                "order_stage": (
                    "collecting_edit_time" if picker.editing else "collecting_time"
                ),
                "response": "Выберите время доставки.",
                "error_code": None,
            }
        if action in {"time_dates_next", "time_dates_previous"}:
            delta = (
                DATE_PICKER_PAGE_SIZE
                if action.endswith("next")
                else -DATE_PICKER_PAGE_SIZE
            )
            maximum = max(
                0,
                ((len(picker.dates) - 1) // DATE_PICKER_PAGE_SIZE)
                * DATE_PICKER_PAGE_SIZE,
            )
            updated = picker.model_copy(
                update={"date_page": min(max(0, picker.date_page + delta), maximum)}
            )
        else:
            delta = (
                SLOT_PICKER_PAGE_SIZE
                if action.endswith("next")
                else -SLOT_PICKER_PAGE_SIZE
            )
            maximum = max(
                0,
                ((len(picker.slots) - 1) // SLOT_PICKER_PAGE_SIZE)
                * SLOT_PICKER_PAGE_SIZE,
            )
            updated = picker.model_copy(
                update={"slot_page": min(max(0, picker.slot_page + delta), maximum)}
            )
        return {
            "delivery_picker": updated.model_dump(mode="json"),
            "response": (
                "Выберите дату доставки"
                if action in {"time_dates_next", "time_dates_previous"}
                else f"Выберите время доставки на {picker.selected_date}"
            ),
            "error_code": None,
        }

    @staticmethod
    def _picker_from_state(state: dict[str, Any]) -> DeliveryPickerState:
        try:
            return DeliveryPickerState.model_validate(state.get("delivery_picker"))
        except ValidationError:
            raise CartOperationError(
                "Выбор времени устарел. Начните выбор заново."
            ) from None

    @staticmethod
    def _stale_callback() -> dict[str, Any]:
        return {
            "response": "Эта кнопка больше не актуальна. Чтобы продолжить, воспользуйтесь кнопкой «Меню».",
            "error_code": "stale_callback",
        }

    @staticmethod
    def _stale_summary_callback() -> dict[str, Any]:
        return {
            "stale_summary_navigation_id": token_urlsafe(9),
            "response": (
                "Этот итог заказа устарел. Пожалуйста, откройте актуальный итог заказа."
            ),
            "error_code": "stale_callback",
        }

    def _time_candidate_changes(
        self,
        state: dict[str, Any],
        slot: datetime,
        *,
        editing: bool,
        prefix: str,
    ) -> dict[str, Any]:
        contacts = _contacts_from_state(state)
        value = slot.isoformat()
        changed = contacts.requested_at != value
        contacts.requested_at = value
        changes = _invalidated(state) if changed else {}
        displayed_slot = (
            _display_requested_at(value)
            if prefix == "Вы выбрали доставку"
            else _display_slot_choice(slot, self._now())
        )
        changes.update(
            contacts=contacts.model_dump(mode="json"),
            order_stage=(
                "awaiting_edit_time_confirmation"
                if editing
                else "awaiting_time_confirmation"
            ),
            checkout_session_id=token_urlsafe(9),
            summary_session_id=None,
            stale_summary_navigation_id=None,
            delivery_picker=None,
            response=(
                f"{prefix}: {displayed_slot}.\n\nПожалуйста, подтвердите или измените."
            ),
            error_code=None,
        )
        return changes

    async def _confirm_selected_time(self, state: dict[str, Any]) -> dict[str, Any]:
        contacts = _contacts_from_state(state)
        delivery = await self._settings.get_delivery_settings()
        if not is_delivery_slot_available(contacts.requested_at, self._now(), delivery):
            return self._replacement_time_changes(state, delivery)
        return await self._prepare_quote(state, contacts)

    def _replacement_time_changes(
        self, state: dict[str, Any], delivery: DeliverySettings
    ) -> dict[str, Any]:
        editing = state.get("order_stage") in {
            "collecting_edit_time",
            "awaiting_edit_time_confirmation",
            "awaiting_edit_date_selection",
            "awaiting_edit_slot_selection",
        }
        replacement = nearest_delivery_slot(self._now(), delivery)
        if replacement is None:
            return {
                "order_stage": (
                    "collecting_edit_time" if editing else "collecting_time"
                ),
                "checkout_session_id": token_urlsafe(9),
                "summary_session_id": None,
                "response": (
                    "Ранее выбранное время доставки больше недоступно. "
                    "К сожалению, на ближайшие дни свободного времени доставки нет."
                ),
                "error_code": "delivery_slot_unavailable",
            }
        return self._time_candidate_changes(
            state,
            replacement,
            editing=editing,
            prefix=(
                "Ранее выбранное время доставки больше недоступно. "
                "Ближайшее новое время доставки"
            ),
        )

    async def _resume_checkout(self, state: dict[str, Any]) -> dict[str, Any]:
        if not _cart_from_state(state):
            return {
                "response": "Корзина пуста. Добавьте хотя бы одно блюдо, затем продолжите оформление.",
                "error_code": "empty_cart",
            }
        base = {
            "checkout_suspended": False,
            "checkout_return_stage": None,
            "checkout_suspend_mode": None,
            "checkout_navigation_id": None,
            "summary_session_id": None,
        }
        return_stage = state.get("checkout_return_stage")
        if return_stage in _TIME_PICKER_STAGES:
            picker = self._picker_from_state(state)
            session_id = token_urlsafe(9)
            picker = picker.model_copy(update={"session_id": session_id})
            base.update(
                order_stage=return_stage,
                checkout_session_id=session_id,
                delivery_picker=picker.model_dump(mode="json"),
                response=(
                    "Выберите дату доставки"
                    if picker.view == "dates"
                    else f"Выберите время доставки на {picker.selected_date}"
                ),
                error_code=None,
            )
            return base
        if isinstance(return_stage, str) and return_stage.startswith(
            "collecting_edit_"
        ):
            prompts = {
                "collecting_edit_name": "Укажите новое имя получателя.",
                "collecting_edit_phone": "Укажите новый номер телефона.",
                "collecting_edit_address": "Укажите новый адрес доставки.",
                "collecting_edit_time": DELIVERY_TIME_PROMPT,
            }
            base.update(
                order_stage=return_stage,
                checkout_session_id=token_urlsafe(9),
                response=prompts[return_stage],
                error_code=None,
            )
            return base
        contacts = _contacts_from_state(state)
        if return_stage in _TIME_CONFIRMATION_STAGES:
            delivery = await self._settings.get_delivery_settings()
            if not is_delivery_slot_available(
                contacts.requested_at, self._now(), delivery
            ):
                replacement_state = dict(state)
                replacement_state["order_stage"] = return_stage
                replacement = self._replacement_time_changes(
                    replacement_state, delivery
                )
                base.update(replacement)
                return base
            selected = datetime.fromisoformat(contacts.requested_at or "")
            base.update(
                order_stage=return_stage,
                checkout_session_id=token_urlsafe(9),
                response=(
                    "Вы выбрали доставку: "
                    f"{_display_requested_at(selected.isoformat())}.\n\n"
                    "Пожалуйста, подтвердите или измените."
                ),
                error_code=None,
            )
            return base
        next_stage, prompt = self._next_contact_prompt(contacts)
        if next_stage is not None:
            base.update(
                order_stage=next_stage,
                checkout_session_id=token_urlsafe(9),
                response=prompt,
                error_code=None,
            )
            return base
        delivery = await self._settings.get_delivery_settings()
        if not is_delivery_slot_available(contacts.requested_at, self._now(), delivery):
            replacement = self._replacement_time_changes(state, delivery)
            base.update(replacement)
            return base
        quote_state = dict(state)
        quote_state.update(base)
        # Resume is a quote refresh just like return-to-summary and confirmation.
        # It must therefore reuse the confirmed-unavailable recovery boundary rather
        # than turning an authoritative menu error into the generic dialog fallback.
        refreshed = await self._prepare_quote_or_recover_unavailable(
            quote_state, contacts
        )
        base.update(refreshed)
        return base

    async def _resolve_clarification_callback(
        self, state: dict[str, Any], action: str
    ) -> dict[str, Any]:
        resolved = "view_cart" if action == "clarify_view_cart" else "checkout"
        continued = dict(state)
        continued["callback_action"] = None
        continued["action_proposal"] = OrderIntentProposal(action=resolved).model_dump(
            mode="json"
        )
        continued["pending_clarification"] = None
        result = await self._handle(continued)
        result["pending_clarification"] = None
        return result

    async def _show_referenced_dish(
        self, state: dict[str, Any], proposal: OrderIntentProposal
    ) -> dict[str, Any]:
        raw_id = state.get("last_referenced_dish_id")
        try:
            dish_id = UUID(raw_id) if isinstance(raw_id, str) else None
        except ValueError:
            dish_id = None
        if dish_id is None:
            pending = _new_pending_clarification(
                "dish_referent", state.get("order_stage", "idle")
            )
            return {
                "pending_clarification": pending.model_dump(mode="json"),
                "response": "Уточните, о каком блюде идет речь.",
                "error_code": "order_clarification",
            }
        async with self._menu_factory() as menu:
            dish = await menu.get_dish(dish_id)
        if not dish.available:
            return {
                "response": f"{dish.name} сейчас недоступно.",
                "error_code": "dish_unavailable",
                "catalog_open_dish_id": None,
            }
        return {
            "last_referenced_dish_id": str(dish.dish_id),
            "last_referenced_dish_name": _display_name(dish.name),
            "response": _format_dish_answer(
                dish, proposal.dish_info_mode, proposal.ingredient_query
            ),
            "catalog_open_dish_id": (
                str(dish.dish_id) if proposal.dish_info_mode == "card" else None
            ),
            "error_code": None,
        }

    @staticmethod
    def _show_previous_order(state: dict[str, Any]) -> dict[str, Any]:
        snapshot_data = state.get("confirmed_order")
        if not isinstance(snapshot_data, dict):
            archive = state.get("confirmed_order_archive")
            snapshot_data = (
                archive[-1] if isinstance(archive, list) and archive else None
            )
        try:
            snapshot = ConfirmedOrder.model_validate(snapshot_data)
        except ValidationError:
            return {
                "response": (
                    "В этом диалоге нет сохраненного подтвержденного снимка заказа. "
                    "Я не могу подтвердить размещение или статус доставки."
                ),
                "error_code": None,
            }
        lines = ["Есть сохраненный подтвержденный снимок заказа:"]
        lines.extend(
            f"• {_display_name(str(item['name']))} × {item['quantity']}"
            for item in snapshot.items
        )
        lines.extend(
            [
                f"Итого: {_money(snapshot.total_minor)}",
                "Это checkpoint-снимок: заказ еще не размещен, статус приготовления или доставки недоступен.",
            ]
        )
        return {"response": "\n".join(lines), "error_code": None}

    @staticmethod
    def _start_response(state: dict[str, Any]) -> dict[str, Any]:
        if state.get("order_stage") == "confirmed" and state.get("confirmed_order"):
            response = (
                "Подтвержденный заказ сохранен и еще не размещен. "
                "Чтобы оформить следующий, отправьте «Новый заказ»."
            )
        elif state.get("order_stage", "idle") != "idle":
            stage = state.get("order_stage", "idle")
            navigation_id = token_urlsafe(9)
            return {
                "checkout_suspended": True,
                "checkout_return_stage": (
                    state.get("checkout_return_stage")
                    if state.get("checkout_suspended") is True
                    else stage
                ),
                "checkout_suspend_mode": "recovery",
                "checkout_navigation_id": navigation_id,
                "summary_session_id": None,
                "quote_snapshot": (
                    None
                    if stage == "awaiting_confirmation"
                    else state.get("quote_snapshot")
                ),
                "response": (
                    "У вас есть незавершённый заказ.\n\n"
                    "Все выбранные блюда и данные доставки сохранены.\n\n"
                    "Вы можете продолжить оформление или вернуться в меню."
                ),
                "error_code": None,
            }
        elif _cart_from_state(state):
            response = (
                "Корзина сохранена. Можно продолжить выбор или начать оформление."
            )
        else:
            response = (
                "👋 Добро пожаловать!\n\n"
                "Я — ваш AI-ассистент ресторана. Помогу познакомиться с нашим меню, "
                "выбрать блюда и оформить заказ с доставкой.\n\n"
                "✨ Чем я могу вам помочь?\n\n"
                "🍽 Познакомиться с меню\n\n"
                "Покажу категории, фотографии блюд, их состав, цены и информацию "
                "об аллергенах.\n\n"
                "💬 Ответить на ваши вопросы\n\n"
                "Расскажу о ресторане, условиях доставки и помогу найти подходящие "
                "блюда.\n\n"
                "🛒 Собрать заказ\n\n"
                "Добавляйте блюда с помощью кнопок или просто напишите, что хотите "
                "заказать. Я помогу изменить заказ и рассчитать его стоимость.\n\n"
                "🚚 Оформить доставку\n\n"
                "Предложу доступное время доставки, уточню необходимые данные и "
                "передам подтверждённый заказ ресторану.\n\n"
                "Общайтесь со мной обычным языком или воспользуйтесь кнопкой "
                "«Меню»!\n\n"
                "С чего начнём? 😊"
            )
        return {"response": response, "error_code": None}

    @staticmethod
    def _start_new_order(state: dict[str, Any]) -> dict[str, Any]:
        if state.get("placement_reconciliation_pending") is True:
            return {
                "response": (
                    "Результат сохранения заказа ещё проверяется. Повторите "
                    "подтверждение; новый заказ пока недоступен."
                ),
                "error_code": "placement_reconciliation_pending",
            }
        archive = [
            ConfirmedOrder.model_validate(item).model_dump(mode="json")
            for item in state.get("confirmed_order_archive", [])
        ]
        current_data = state.get("confirmed_order")
        if current_data is not None:
            current = ConfirmedOrder.model_validate(current_data).model_dump(
                mode="json"
            )
            if (
                not archive
                or archive[-1]["confirmation_key"] != current["confirmation_key"]
            ):
                archive.append(current)
        archive = archive[-MAX_CONFIRMED_SNAPSHOTS:]
        changes = _empty_draft_changes(state)
        changes.update(
            confirmed_order=None,
            confirmed_order_archive=archive,
            recent_interactions=[],
            last_action=None,
            last_referenced_dish_name=None,
            response="Новый заказ начат. Корзина пуста — выберите блюда.",
            error_code=None,
        )
        return changes

    @staticmethod
    def _confirm_new_order(state: dict[str, Any]) -> dict[str, Any]:
        pending_data = state.get("pending_destructive_action")
        try:
            pending = PendingDestructiveAction.model_validate(pending_data)
        except ValidationError:
            return {
                "response": "Подтверждение нового заказа устарело. Текущий черновик сохранен.",
                "error_code": "pending_destructive_action_missing",
            }
        if pending.action != "new_order":
            return {
                "response": "Это действие больше недоступно. Текущий черновик сохранен.",
                "error_code": "pending_destructive_action_invalid",
            }
        return OrderDialog._start_new_order(state)

    @staticmethod
    def _confirm_clear(state: dict[str, Any]) -> dict[str, Any]:
        pending_data = state.get("pending_destructive_action")
        try:
            pending = PendingDestructiveAction.model_validate(pending_data)
        except ValidationError:
            return {
                "response": "Подтверждение очистки устарело. Текущая корзина сохранена.",
                "error_code": "pending_destructive_action_missing",
            }
        if pending.action != "clear":
            return {
                "response": "Это действие больше недоступно. Текущая корзина сохранена.",
                "error_code": "pending_destructive_action_invalid",
            }
        return OrderDialog._clear_cart(state, pending.return_stage)

    @staticmethod
    def _keep_current_order(state: dict[str, Any]) -> dict[str, Any]:
        pending_data = state.get("pending_destructive_action")
        try:
            pending = PendingDestructiveAction.model_validate(pending_data)
        except ValidationError:
            return {
                "response": "Это действие устарело. Текущий черновик сохранен.",
                "error_code": "pending_destructive_action_missing",
            }
        return {
            "order_stage": pending.return_stage,
            "pending_destructive_action": None,
            "response": "Текущий заказ сохранен. Можно продолжить работу с корзиной.",
            "error_code": None,
        }

    @staticmethod
    def _request_destructive_confirmation(
        action: str,
        return_stage: str,
        confirmation_stage: str,
        response: str,
    ) -> dict[str, Any]:
        pending = PendingDestructiveAction.model_validate(
            {
                "action": action,
                "return_stage": return_stage,
                "confirmation_id": token_urlsafe(9),
            }
        )
        return {
            "order_stage": confirmation_stage,
            "pending_destructive_action": pending.model_dump(mode="json"),
            "response": response,
            "error_code": None,
        }

    @staticmethod
    def _clear_cart(state: dict[str, Any], return_stage: str) -> dict[str, Any]:
        changes = _invalidated(state)
        editing_cart = return_stage == "editing_cart"
        suspended = state.get("checkout_suspended") is True
        changes.update(
            cart=[],
            contacts=(state.get("contacts", {}) if editing_cart or suspended else {}),
            order_stage=(
                return_stage
                if suspended
                else "editing_cart"
                if editing_cart
                else "idle"
            ),
            pending_action=None,
            pending_destructive_action=None,
            pending_batch=None,
            candidates=[],
            response=(
                "Корзина очищена. Контакты и приостановленное оформление сохранены; "
                "добавьте блюда и продолжите оформление."
                if suspended
                else "Корзина очищена."
                + (" Добавьте блюда или вернитесь к итогу." if editing_cart else "")
            ),
            error_code=None,
        )
        return changes

    async def _resolve_menu_item(
        self, menu: MenuGateway, queries: list[str]
    ) -> tuple[DishDetail | None, list[PendingCandidate]]:
        by_id = {}
        for query in dict.fromkeys(item for item in queries if item):
            result = await menu.search_menu(query)
            for item in result.items:
                by_id[item.dish_id] = item
        exact = [
            item
            for item in by_id.values()
            if any(item.name.casefold() == query.casefold() for query in queries)
        ]
        candidates = exact or list(by_id.values())
        if len(candidates) == 1:
            return await menu.get_dish(candidates[0].dish_id), []
        return None, [
            PendingCandidate(dish_id=item.dish_id, name=item.name)
            for item in candidates
        ]

    async def _resolve_cart_item(
        self, menu: MenuGateway, cart: list[CartStateItem], queries: list[str]
    ) -> tuple[DishDetail | None, list[PendingCandidate]]:
        cart_ids = {item.dish_id for item in cart}
        by_id: dict[UUID, DishDetail] = {}
        for query in dict.fromkeys(item for item in queries if item):
            result = await menu.search_menu(query)
            for item in result.items:
                if item.dish_id in cart_ids:
                    by_id[item.dish_id] = await menu.get_dish(item.dish_id)
        # A dish may become unavailable after it was added. It must still be
        # removable from the cart even though search_menu returns available rows only.
        cart_dishes: list[DishDetail] = []
        for item in cart:
            dish = await menu.get_dish(item.dish_id)
            cart_dishes.append(dish)
            if any(query.casefold() in dish.name.casefold() for query in queries):
                by_id[dish.dish_id] = dish
        exact = [
            dish
            for dish in by_id.values()
            if any(dish.name.casefold() == query.casefold() for query in queries)
        ]
        matches = exact or list(by_id.values())
        if len(matches) == 1:
            return matches[0], []
        if not matches:
            scored = [
                (
                    max(_text_similarity(query, dish.name) for query in queries),
                    dish,
                )
                for dish in cart_dishes
            ]
            scored.sort(key=lambda entry: entry[0], reverse=True)
            if scored and scored[0][0] >= FUZZY_MATCH_THRESHOLD:
                runner_up = scored[1][0] if len(scored) > 1 else 0.0
                if scored[0][0] - runner_up >= FUZZY_SEPARATION_MARGIN:
                    closest = scored[0][1]
                    return None, [
                        PendingCandidate(dish_id=closest.dish_id, name=closest.name)
                    ]
        return None, [
            PendingCandidate(dish_id=dish.dish_id, name=dish.name) for dish in matches
        ]

    async def _execute_item_action(
        self,
        state: dict[str, Any],
        proposal: OrderIntentProposal,
        resolved_dish_ids: list[UUID | None] | None = None,
    ) -> dict[str, Any]:
        cart = _cart_from_state(state)
        resolved: list[tuple[DishDetail, int]] = []
        resolved_ids = list(resolved_dish_ids or [None] * len(proposal.items))
        async with self._menu_factory() as menu:
            for index, proposed in enumerate(proposal.items):
                if resolved_ids[index] is not None:
                    dish = await menu.get_dish(resolved_ids[index])
                    candidates = []
                else:
                    queries = [proposed.name]
                    if (
                        proposed.lookup_query
                        and proposed.lookup_query.casefold() != proposed.name.casefold()
                    ):
                        queries.append(proposed.lookup_query)
                    if proposal.action in {"set_quantity", "decrement", "remove"}:
                        dish, candidates = await self._resolve_cart_item(
                            menu, cart, queries
                        )
                    else:
                        dish, candidates = await self._resolve_menu_item(menu, queries)
                if dish is None:
                    if not candidates:
                        return {
                            "response": f"Не удалось однозначно найти «{proposed.name}».",
                            "error_code": "dish_not_found",
                        }
                    pending = PendingAction(
                        action=proposal.action, quantity=proposed.quantity
                    )
                    batch = PendingBatch(
                        proposal=proposal,
                        resolved_dish_ids=resolved_ids,
                        unresolved_index=index,
                        return_stage=(
                            "editing_cart"
                            if state.get("order_stage") == "editing_cart"
                            else "idle"
                        ),
                    )
                    choices = "\n".join(
                        f"{i}. {_display_name(item.name)}"
                        for i, item in enumerate(candidates, 1)
                    )
                    return {
                        "order_stage": "awaiting_disambiguation",
                        "pending_action": pending.model_dump(mode="json"),
                        "pending_batch": batch.model_dump(mode="json"),
                        "candidates": [
                            item.model_dump(mode="json") for item in candidates
                        ],
                        "response": f"Уточните блюдо номером:\n{choices}",
                        "error_code": "dish_ambiguous",
                    }
                if not dish.available and proposal.action in {"add", "dish_info"}:
                    return {
                        "response": f"{dish.name} сейчас недоступно.",
                        "error_code": "dish_unavailable",
                    }
                resolved_ids[index] = dish.dish_id
                resolved.append((dish, proposed.quantity or 1))

        if proposal.action == "dish_info":
            if len(resolved) != 1:
                return {
                    "response": "Уточните одно блюдо для подробной информации.",
                    "error_code": "order_clarification",
                }
            return {
                "last_referenced_dish_id": str(resolved[0][0].dish_id),
                "last_referenced_dish_name": _display_name(resolved[0][0].name),
                "response": _format_dish_answer(
                    resolved[0][0],
                    proposal.dish_info_mode,
                    proposal.ingredient_query,
                ),
                "catalog_open_dish_id": (
                    str(resolved[0][0].dish_id)
                    if proposal.dish_info_mode == "card"
                    else None
                ),
                "error_code": None,
            }
        if proposal.action == "add":
            new_cart = add_items(
                cart,
                [
                    CartStateItem(dish_id=dish.dish_id, quantity=quantity)
                    for dish, quantity in resolved
                ],
            )
            response = (
                "Добавлено: "
                + ", ".join(f"{dish.name} × {quantity}" for dish, quantity in resolved)
                + "."
            )
        else:
            if len(resolved) != 1:
                return {
                    "response": "Изменяйте одно блюдо за раз.",
                    "error_code": "order_clarification",
                }
            dish, quantity = resolved[0]
            if proposal.action == "set_quantity":
                if proposal.items[0].quantity is None:
                    return {
                        "response": "Укажите новое количество блюда.",
                        "error_code": "order_clarification",
                    }
                new_cart = set_quantity(cart, dish.dish_id, quantity)
                response = f"Количество «{dish.name}» изменено: {quantity}."
            elif proposal.action == "decrement":
                new_cart = decrement(cart, dish.dish_id)
                response = f"Количество «{dish.name}» уменьшено на один."
            else:
                new_cart = remove_item(cart, dish.dish_id)
                response = f"«{dish.name}» удалено из корзины."
        changes = _invalidated(state)
        suspended = state.get("checkout_suspended") is True
        suspended_return_stage = state.get("checkout_return_stage")
        return_stage = (
            suspended_return_stage
            if suspended and isinstance(suspended_return_stage, str)
            else state.get("order_stage", "idle")
        )
        editing_cart = not suspended and return_stage == "editing_cart"
        if editing_cart:
            response += " Когда закончите, выберите «Вернуться к итогу»."
        changes.update(
            cart=_dump_cart(new_cart),
            # A suspended cart mutation invalidates the quote/revision but is not
            # a checkout transition: preserve the exact field/edit stage so its
            # navigation authority remains usable for explicit resume/cancel.
            order_stage=return_stage
            if suspended
            else "editing_cart"
            if editing_cart
            else "idle",
            last_referenced_dish_id=str(resolved[-1][0].dish_id),
            last_referenced_dish_name=_display_name(resolved[-1][0].name),
            pending_action=None,
            pending_batch=None,
            candidates=[],
            response=response,
            error_code=None,
        )
        return changes

    async def _execute_action_plan(
        self,
        state: dict[str, Any],
        plan: OrderActionPlan,
        resolved_dish_ids: list[list[UUID | None]] | None = None,
    ) -> dict[str, Any]:
        cart = _cart_from_state(state)
        resolved_ids = (
            [list(operation_ids) for operation_ids in resolved_dish_ids]
            if resolved_dish_ids is not None
            else [[None] * len(operation.items) for operation in plan.operations]
        )
        resolved: list[list[tuple[DishDetail, int]]] = []
        async with self._menu_factory() as menu:
            for operation_index, operation in enumerate(plan.operations):
                operation_resolved: list[tuple[DishDetail, int]] = []
                for item_index, proposed in enumerate(operation.items):
                    selected_id = resolved_ids[operation_index][item_index]
                    if selected_id is not None:
                        dish = await menu.get_dish(selected_id)
                        candidates: list[PendingCandidate] = []
                    else:
                        queries = [proposed.name]
                        if (
                            proposed.lookup_query
                            and proposed.lookup_query.casefold()
                            != proposed.name.casefold()
                        ):
                            queries.append(proposed.lookup_query)
                        if operation.action in {
                            "set_quantity",
                            "decrement",
                            "remove",
                        }:
                            dish, candidates = await self._resolve_cart_item(
                                menu, cart, queries
                            )
                        else:
                            dish, candidates = await self._resolve_menu_item(
                                menu, queries
                            )
                    if dish is None:
                        if not candidates:
                            return {
                                "response": (
                                    f"Не удалось однозначно найти «{proposed.name}». "
                                    "Корзина не изменена. Уточните название блюда."
                                ),
                                "error_code": "batch_dish_not_found",
                            }
                        pending = PendingAction(
                            action=operation.action,
                            quantity=proposed.quantity,
                        )
                        pending_plan = PendingActionPlan(
                            plan=plan,
                            resolved_dish_ids=resolved_ids,
                            unresolved_operation_index=operation_index,
                            unresolved_item_index=item_index,
                            return_stage=(
                                "editing_cart"
                                if state.get("order_stage") == "editing_cart"
                                else "idle"
                            ),
                        )
                        choices = "\n".join(
                            f"{index}. {_display_name(candidate.name)}"
                            for index, candidate in enumerate(candidates, 1)
                        )
                        return {
                            "order_stage": "awaiting_disambiguation",
                            "pending_action": pending.model_dump(mode="json"),
                            "pending_batch": pending_plan.model_dump(mode="json"),
                            "candidates": [
                                candidate.model_dump(mode="json")
                                for candidate in candidates
                            ],
                            "response": (
                                "Корзина не изменена. Уточните блюдо номером:\n"
                                f"{choices}"
                            ),
                            "error_code": "batch_dish_ambiguous",
                        }
                    if not dish.available and operation.action == "add":
                        return {
                            "response": (
                                f"{dish.name} сейчас недоступно. Корзина не изменена."
                            ),
                            "error_code": "batch_dish_unavailable",
                        }
                    resolved_ids[operation_index][item_index] = dish.dish_id
                    operation_resolved.append((dish, proposed.quantity or 1))
                resolved.append(operation_resolved)

        first_operation_by_dish: dict[UUID, int] = {}
        for operation_index, operation_resolved in enumerate(resolved):
            for dish, _ in operation_resolved:
                previous = first_operation_by_dish.setdefault(
                    dish.dish_id, operation_index
                )
                if previous != operation_index:
                    return {
                        "response": (
                            f"Для «{dish.name}» указано несколько изменений. "
                            "Корзина не изменена. Уточните итоговое действие."
                        ),
                        "error_code": "batch_conflict",
                    }

        candidate_cart = list(cart)
        descriptions: list[str] = []
        try:
            for operation, operation_resolved in zip(
                plan.operations, resolved, strict=True
            ):
                if operation.action == "add":
                    candidate_cart = add_items(
                        candidate_cart,
                        [
                            CartStateItem(
                                dish_id=dish.dish_id,
                                quantity=quantity,
                            )
                            for dish, quantity in operation_resolved
                        ],
                    )
                    descriptions.extend(
                        f"добавлено «{dish.name}» × {quantity}"
                        for dish, quantity in operation_resolved
                    )
                    continue
                dish, quantity = operation_resolved[0]
                if operation.action == "set_quantity":
                    candidate_cart = set_quantity(
                        candidate_cart, dish.dish_id, quantity
                    )
                    descriptions.append(
                        f"«{dish.name}» — итоговое количество {quantity}"
                    )
                elif operation.action == "decrement":
                    candidate_cart = decrement(candidate_cart, dish.dish_id)
                    descriptions.append(f"«{dish.name}» уменьшено на один")
                else:
                    candidate_cart = remove_item(candidate_cart, dish.dish_id)
                    descriptions.append(f"«{dish.name}» удалено")
        except CartOperationError as exc:
            return {
                "response": (
                    f"Корзина не изменена. {exc} Уточните изменения и повторите запрос."
                ),
                "error_code": "batch_cart_validation",
            }

        changes = _invalidated(state)
        suspended = state.get("checkout_suspended") is True
        suspended_return_stage = state.get("checkout_return_stage")
        return_stage = (
            suspended_return_stage
            if suspended and isinstance(suspended_return_stage, str)
            else state.get("order_stage", "idle")
        )
        editing_cart = not suspended and return_stage == "editing_cart"
        response = "Изменения применены: " + "; ".join(descriptions) + "."
        if editing_cart:
            response += " Когда закончите, выберите «Вернуться к итогу»."
        last_dish = resolved[-1][-1][0]
        changes.update(
            cart=_dump_cart(candidate_cart),
            order_stage=return_stage
            if suspended
            else "editing_cart"
            if editing_cart
            else "idle",
            last_referenced_dish_id=str(last_dish.dish_id),
            last_referenced_dish_name=_display_name(last_dish.name),
            pending_action=None,
            pending_batch=None,
            candidates=[],
            response=response,
            error_code=None,
        )
        return changes

    async def _handle_candidate_choice(self, state: dict[str, Any]) -> dict[str, Any]:
        candidates = [
            PendingCandidate.model_validate(item)
            for item in state.get("candidates", [])
        ]
        choice = int(state["user_message"].strip())
        if choice < 1 or choice > len(candidates):
            return {
                "response": f"Выберите номер от 1 до {len(candidates)}.",
                "error_code": "dish_ambiguous",
            }
        selected = candidates[choice - 1]
        batch_data = state.get("pending_batch")
        if batch_data is None:
            return {
                "order_stage": "idle",
                "pending_action": None,
                "candidates": [],
                "response": "Запрос устарел. Повторите изменение корзины целиком.",
                "error_code": "pending_batch_missing",
            }
        if isinstance(batch_data, dict) and "plan" in batch_data:
            pending_plan = PendingActionPlan.model_validate(batch_data)
            resolved_plan_ids = [
                list(operation_ids) for operation_ids in pending_plan.resolved_dish_ids
            ]
            resolved_plan_ids[pending_plan.unresolved_operation_index][
                pending_plan.unresolved_item_index
            ] = selected.dish_id
            clean_state = dict(state)
            clean_state["order_stage"] = pending_plan.return_stage
            clean_state["action_proposal"] = pending_plan.plan.model_dump(mode="json")
            return await self._execute_action_plan(
                clean_state,
                pending_plan.plan,
                resolved_plan_ids,
            )
        batch = PendingBatch.model_validate(batch_data)
        resolved_ids = list(batch.resolved_dish_ids)
        resolved_ids[batch.unresolved_index] = selected.dish_id
        proposal = batch.proposal
        clean_state = dict(state)
        clean_state["order_stage"] = batch.return_stage
        clean_state["action_proposal"] = proposal.model_dump(mode="json")
        return await self._execute_item_action(clean_state, proposal, resolved_ids)

    @staticmethod
    def _next_contact_prompt(contacts: ContactData) -> tuple[str | None, str]:
        if contacts.customer_name is None:
            return "collecting_name", "Как вас зовут?"
        if contacts.phone is None:
            return "collecting_phone", "Укажите номер телефона."
        if contacts.address is None:
            return "collecting_address", "Укажите адрес доставки."
        if contacts.requested_at is not None:
            return None, ""
        return (
            "collecting_time",
            DELIVERY_TIME_PROMPT,
        )

    async def _handle_contact(self, state: dict[str, Any]) -> dict[str, Any]:
        stage = state.get("order_stage")
        value = state.get("user_message", "")
        contacts = _contacts_from_state(state)
        editing = isinstance(stage, str) and stage.startswith("collecting_edit_")
        if stage in {"collecting_name", "collecting_edit_name"}:
            validated = _validate_name(value)
            if validated is None:
                return {
                    "response": "Укажите имя буквами (от 2 до 100 символов).",
                    "error_code": "invalid_contact",
                }
            contacts.customer_name = validated
            if editing:
                return await self._finish_contact_edit(
                    state, contacts, "customer_name", validated
                )
            next_stage, prompt = "collecting_phone", "Укажите номер телефона."
        elif stage in {"collecting_phone", "collecting_edit_phone"}:
            validated = _validate_phone(value)
            if validated is None:
                return {
                    "response": "Укажите корректный номер телефона (7–15 цифр).",
                    "error_code": "invalid_contact",
                }
            contacts.phone = validated
            if editing:
                return await self._finish_contact_edit(
                    state, contacts, "phone", validated
                )
            next_stage, prompt = "collecting_address", "Укажите адрес доставки."
        elif stage in {"collecting_address", "collecting_edit_address"}:
            validated = _validate_address(value)
            if validated is None:
                return {
                    "response": "Укажите полный адрес доставки.",
                    "error_code": "invalid_contact",
                }
            contacts.address = validated
            if editing:
                return await self._finish_contact_edit(
                    state, contacts, "address", validated
                )
            next_stage, prompt = (
                "collecting_time",
                DELIVERY_TIME_PROMPT,
            )
        else:
            if value.casefold().strip() == "выбрать дату и время":
                return await self._open_time_picker(state, editing=editing)
            if value.casefold().strip() in {
                "как можно скорее",
                "как можно быстрей",
                "asap",
                "скорее",
            }:
                return await self._select_asap(state)
            delivery = await self._settings.get_delivery_settings()
            valid, requested_at = _parse_requested_at(
                value, self._now(), delivery.timezone
            )
            if not valid:
                try:
                    parsed_manual = datetime.strptime(
                        value.strip(), "%d.%m.%Y %H:%M"
                    ).replace(tzinfo=delivery.timezone)
                except ValueError:
                    parsed_manual = None
                return {
                    "response": (
                        "Это время уже прошло. Выберите будущее время."
                        if parsed_manual is not None
                        and parsed_manual <= self._now().astimezone(delivery.timezone)
                        else "Введите дату и время в формате ДД.ММ.ГГГГ ЧЧ:ММ или используйте кнопки выбора."
                    ),
                    "error_code": "invalid_requested_at",
                }
            if not is_delivery_slot_available(requested_at, self._now(), delivery):
                reason = delivery_slot_unavailability_reason(
                    requested_at, self._now(), delivery
                )
                messages = {
                    "lead": "До этого времени недостаточно минимального времени на подготовку.",
                    "horizon": "Эта дата слишком далеко. Выберите более раннюю дату.",
                    "step": "Время не совпадает с допустимым шагом слотов.",
                    "closed": "В выбранный день или время доставка закрыта.",
                    "past": "Это время уже прошло.",
                    "invalid": "Не удалось распознать timezone-aware время.",
                }
                return {
                    "response": messages.get(reason, "Это время доставки недоступно."),
                    "error_code": "delivery_slot_unavailable",
                }
            return self._time_candidate_changes(
                state,
                datetime.fromisoformat(requested_at or ""),
                editing=editing,
                prefix="Вы выбрали доставку",
            )
        changes = _invalidated(state)
        changes.update(
            contacts=contacts.model_dump(mode="json"),
            order_stage=next_stage,
            response=prompt,
            error_code=None,
        )
        return changes

    async def _finish_contact_edit(
        self,
        state: dict[str, Any],
        contacts: ContactData,
        field: str,
        value: str | None,
    ) -> dict[str, Any]:
        previous_contacts = _contacts_from_state(state)
        changed = getattr(previous_contacts, field) != value
        changes = _invalidated(state) if changed else {}
        if contacts.requested_at is None:
            changes.update(
                contacts=contacts.model_dump(mode="json"),
                quote_snapshot=None,
                order_stage="collecting_time",
                checkout_session_id=token_urlsafe(9),
                summary_session_id=None,
                response=(
                    "Сохранён старый checkout без конкретного времени. "
                    "Выберите время доставки."
                ),
                error_code=None,
            )
            return changes
        quote_state = dict(state)
        quote_state.update(changes)
        quote_state["contacts"] = contacts.model_dump(mode="json")
        quote_changes = await self._prepare_quote(quote_state, contacts)
        changes.update(quote_changes, contacts=contacts.model_dump(mode="json"))
        return changes

    async def _prepare_quote(
        self, state: dict[str, Any], contacts: ContactData
    ) -> dict[str, Any]:
        cart = _cart_from_state(state)
        async with self._menu_factory() as menu:
            quote = await menu.calculate_cart(
                [
                    CartItemInput(dish_id=item.dish_id, quantity=item.quantity)
                    for item in cart
                ]
            )
        delivery_fee = await self._settings.get_delivery_fee_minor()
        revision = int(state.get("draft_revision", 0))
        snapshot = QuoteSnapshot(
            items=[line.model_dump(mode="json") for line in quote.items],
            subtotal_minor=quote.subtotal_minor,
            delivery_fee_minor=delivery_fee,
            total_minor=quote.subtotal_minor + delivery_fee,
            draft_revision=revision,
            fingerprint=_quote_fingerprint(quote, delivery_fee, revision),
        )
        previous_snapshot = state.get("quote_snapshot")
        previous_key = state.get("placement_confirmation_key")
        keep_key = False
        if isinstance(previous_snapshot, dict) and isinstance(previous_key, str):
            try:
                prior = QuoteSnapshot.model_validate(previous_snapshot)
                keep_key = (
                    prior.fingerprint == snapshot.fingerprint
                    and prior.draft_revision == snapshot.draft_revision
                    and bool(re.fullmatch(r"[0-9a-f]{32}", previous_key))
                )
            except ValidationError:
                pass
        return {
            "quote_snapshot": snapshot.model_dump(mode="json"),
            "placement_confirmation_key": previous_key if keep_key else uuid4().hex,
            "placement_reconciliation_pending": False,
            "checkout_owner_user_id": state.get("checkout_owner_user_id")
            if isinstance(state.get("checkout_owner_user_id"), int)
            else state.get("telegram_user_id"),
            "checkout_session_id": None,
            "checkout_suspended": False,
            "checkout_return_stage": None,
            "checkout_suspend_mode": None,
            "checkout_navigation_id": None,
            "summary_session_id": token_urlsafe(9),
            "stale_summary_navigation_id": None,
            "order_stage": "awaiting_confirmation",
            "response": _format_summary(snapshot, contacts),
            "error_code": None,
        }

    async def _delivery_info(self, proposal: OrderIntentProposal) -> dict[str, Any]:
        topic = proposal.delivery_info_topic
        if topic == "fee":
            fee = await self._settings.get_delivery_fee_minor()
            response = f"Актуальная стоимость доставки: {_money(fee)}."
        else:
            settings = await self._settings.get_delivery_settings()
            if topic == "schedule":
                lines = ["Актуальное расписание доставки:"]
                lines.extend(
                    f"• {_WEEKDAY_NAMES[index].capitalize()}: "
                    f"{_format_schedule_intervals(intervals)}"
                    for index, intervals in enumerate(settings.schedule)
                )
                response = "\n".join(lines)
            elif topic == "weekday_schedule":
                weekday = proposal.delivery_weekday
                if weekday not in _WEEKDAY_KEYS:
                    return {
                        "response": "Уточните, для какого дня нужно расписание доставки.",
                        "error_code": "order_clarification",
                    }
                index = _WEEKDAY_KEYS.index(weekday)
                response = (
                    f"Доставка в {_WEEKDAY_NAMES[index]}: "
                    f"{_format_schedule_intervals(settings.schedule[index])}."
                )
            elif topic == "minimum_lead_time":
                response = (
                    f"Минимальное время до доставки: {settings.min_lead_minutes} мин."
                )
            elif topic == "booking_horizon":
                response = (
                    "Доставку можно запланировать в пределах "
                    f"{settings.booking_horizon_days} дн."
                )
            elif topic == "available_slots":
                now = self._now()
                dates = available_delivery_dates(now, settings)
                if proposal.delivery_date is not None:
                    dates = tuple(day for day in dates if day == proposal.delivery_date)
                weekday = proposal.delivery_weekday
                if weekday in _WEEKDAY_KEYS:
                    index = _WEEKDAY_KEYS.index(weekday)
                    dates = tuple(day for day in dates if day.weekday() == index)
                if not dates:
                    response = (
                        "В пределах доступного горизонта свободных интервалов нет."
                    )
                else:
                    lines = ["Фактически доступные интервалы доставки:"]
                    for day in dates[:3]:
                        slots = delivery_slots_for_date(day, now, settings)
                        break_starts = tuple(
                            slot
                            for previous, slot in zip(slots, slots[1:])
                            if slot - previous
                            > timedelta(minutes=settings.slot_step_minutes)
                        )
                        visible = (
                            slots
                            if len(slots) <= 12
                            else tuple(
                                dict.fromkeys((*slots[:5], *break_starts, *slots[-5:]))
                            )
                        )
                        rendered_slots = [slot.strftime("%H:%M") for slot in visible]
                        if len(slots) > len(visible):
                            rendered_slots.insert(5, "…")
                        lines.append(f"• {day:%d.%m.%Y}: " + ", ".join(rendered_slots))
                    response = "\n".join(lines)
            elif topic == "nearest_slot":
                nearest = nearest_delivery_slot(self._now(), settings)
                if nearest is None:
                    response = (
                        "В пределах доступного горизонта свободных интервалов нет."
                    )
                else:
                    response = (
                        "Ближайшее доступное время доставки: "
                        f"{_format_delivery_datetime(nearest)}."
                    )
            elif topic == "slot_availability":
                requested_time = proposal.delivery_time
                requested_date = proposal.delivery_date
                if requested_time is None:
                    return {
                        "response": "Уточните, на какое время нужна доставка.",
                        "error_code": "order_clarification",
                    }
                if requested_date is not None:
                    requested_at = datetime.combine(
                        requested_date, requested_time, settings.timezone
                    )
                    if is_delivery_slot_available(requested_at, self._now(), settings):
                        response = (
                            "Да, доставка доступна на "
                            f"{_format_delivery_datetime(requested_at)}."
                        )
                    else:
                        response = _unavailable_slot_response(
                            requested_at,
                            settings,
                            delivery_slot_unavailability_reason(
                                requested_at, self._now(), settings
                            ),
                        )
                elif proposal.delivery_weekday in _WEEKDAY_KEYS:
                    index = _WEEKDAY_KEYS.index(proposal.delivery_weekday)
                    if any(
                        start <= requested_time < end
                        for start, end in settings.schedule[index]
                    ):
                        response = (
                            f"Да. По {_WEEKDAY_LOCATIVE[index]} доставка возможна "
                            f"в {requested_time:%H:%M} по регулярному расписанию."
                        )
                    else:
                        response = (
                            f"Нет. По {_WEEKDAY_LOCATIVE[index]} доставка осуществляется "
                            f"{_format_regular_schedule(settings.schedule[index])}."
                        )
                else:
                    return {
                        "response": "Уточните день доставки.",
                        "error_code": "order_clarification",
                    }
            else:
                return {
                    "response": "Уточните, какие актуальные условия доставки вас интересуют.",
                    "error_code": "order_clarification",
                }
        return {"response": response, "error_code": None}

    async def _recover_unavailable_cart(
        self, state: dict[str, Any]
    ) -> dict[str, Any] | None:
        cart = _cart_from_state(state)
        async with self._menu_factory() as menu:
            inspection = await menu.inspect_cart(
                [
                    CartItemInput(dish_id=item.dish_id, quantity=item.quantity)
                    for item in cart
                ]
            )
        unavailable = [
            item for item in inspection.items if item.missing or not item.available
        ]
        if not inspection.has_unavailable_items or not unavailable:
            return None
        names = [
            _display_name(item.name)
            for item in unavailable
            if isinstance(item.name, str) and item.name.strip()
        ]
        detail = " Недоступные позиции: " + ", ".join(names) + "." if names else ""
        changes = _invalidated(state)
        changes.update(
            placement_confirmation_key=None,
            placement_reconciliation_pending=False,
            checkout_session_id=token_urlsafe(9),
            checkout_suspended=False,
            checkout_return_stage=None,
            checkout_suspend_mode=None,
            checkout_navigation_id=None,
            summary_session_id=None,
            stale_summary_navigation_id=None,
            order_stage="editing_cart",
            response=(
                "Одна или несколько позиций больше недоступны."
                f"{detail} Исправьте корзину, затем снова откройте итог заказа."
            ),
            error_code="item_unavailable",
        )
        return changes

    async def _prepare_quote_or_recover_unavailable(
        self, state: dict[str, Any], contacts: ContactData
    ) -> dict[str, Any]:
        try:
            return await self._prepare_quote(state, contacts)
        except MenuMcpToolError:
            recovered = await self._recover_unavailable_cart(state)
            if recovered is not None:
                return recovered
            raise

    async def _confirm(self, state: dict[str, Any]) -> dict[str, Any]:
        if state.get("order_stage") == "confirmed" and state.get("confirmed_order"):
            return {"response": CONFIRMED_MESSAGE, "error_code": None}
        if state.get("order_stage") != "awaiting_confirmation":
            return {
                "response": "Сначала завершите оформление и проверьте итоговую сводку.",
                "error_code": "confirmation_not_ready",
            }
        if state.get("placement_reconciliation_pending") is True:
            return await self._reconcile_pending_placement(state)
        contacts = _contacts_from_state(state)
        if (
            contacts.customer_name is None
            or _validate_name(contacts.customer_name) != contacts.customer_name
        ):
            return {
                "order_stage": "collecting_name",
                "quote_snapshot": None,
                "summary_session_id": None,
                "response": "Укажите имя получателя ещё раз.",
                "error_code": "invalid_contact",
            }
        if contacts.phone is None or _validate_phone(contacts.phone) != contacts.phone:
            return {
                "order_stage": "collecting_phone",
                "quote_snapshot": None,
                "summary_session_id": None,
                "response": "Укажите номер телефона ещё раз.",
                "error_code": "invalid_contact",
            }
        if (
            contacts.address is None
            or _validate_address(contacts.address) != contacts.address
        ):
            return {
                "order_stage": "collecting_address",
                "quote_snapshot": None,
                "summary_session_id": None,
                "response": "Укажите адрес доставки ещё раз.",
                "error_code": "invalid_contact",
            }
        delivery = await self._settings.get_delivery_settings()
        if not is_delivery_slot_available(contacts.requested_at, self._now(), delivery):
            return self._replacement_time_changes(state, delivery)
        previous = QuoteSnapshot.model_validate(state.get("quote_snapshot"))
        refreshed = await self._prepare_quote_or_recover_unavailable(state, contacts)
        if refreshed.get("order_stage") == "editing_cart":
            return refreshed
        current = QuoteSnapshot.model_validate(refreshed["quote_snapshot"])
        if (
            current.fingerprint != previous.fingerprint
            or current.draft_revision != previous.draft_revision
        ):
            revised_state = dict(state)
            revised_state["draft_revision"] = int(state.get("draft_revision", 0)) + 1
            revised = await self._prepare_quote(revised_state, contacts)
            revised["draft_revision"] = revised_state["draft_revision"]
            revised["response"] = _with_reconfirmation_warning(revised["response"])
            return revised
        confirmation_key = state.get("placement_confirmation_key")
        if not isinstance(confirmation_key, str) or not re.fullmatch(
            r"[0-9a-f]{32}", confirmation_key
        ):
            refreshed["response"] += (
                "\nПодтверждение обновлено — проверьте итог и подтвердите ещё раз."
            )
            return refreshed
        confirmed = ConfirmedOrder(
            **current.model_dump(),
            customer_name=contacts.customer_name or "",
            phone=contacts.phone or "",
            address=contacts.address or "",
            requested_at=contacts.requested_at,
            confirmation_key=confirmation_key,
            confirmed_at=datetime.now(ZoneInfo("UTC")).isoformat(),
        )
        if self._placement is not None:
            telegram_user_id = state.get("telegram_user_id")
            if not isinstance(telegram_user_id, int):
                return {
                    "response": "Не удалось подтвердить владельца заказа. Оформление не выполнено.",
                    "error_code": "placement_owner_missing",
                }
            checkout_owner_user_id = state.get("checkout_owner_user_id")
            if not isinstance(checkout_owner_user_id, int):
                refreshed["response"] += (
                    "\nПодтверждение владельца обновлено — подтвердите заказ ещё раз."
                )
                return refreshed
            if checkout_owner_user_id != telegram_user_id:
                return {
                    "response": "Эта кнопка принадлежит другому пользователю.",
                    "error_code": "foreign_checkout_callback",
                }
            placement = await self._placement.place(
                confirmed,
                telegram_user_id=telegram_user_id,
                now=self._now(),
            )
            if placement.outcome == "reconfirmation_required":
                revised_state = dict(state)
                revised_state["draft_revision"] = (
                    int(state.get("draft_revision", 0)) + 1
                )
                revised = await self._prepare_quote(revised_state, contacts)
                revised["draft_revision"] = revised_state["draft_revision"]
                revised["response"] = _with_reconfirmation_warning(revised["response"])
                return revised
            if placement.outcome == "item_unavailable":
                recovered = await self._recover_unavailable_cart(state)
                if recovered is not None:
                    return recovered
                return {
                    "response": SAFE_ORDER_ERROR,
                    "error_code": "placement_error",
                }
            if placement.outcome == "delivery_slot_invalid":
                return self._replacement_time_changes(state, delivery)
            if placement.outcome == "retryable_failure":
                return {
                    "response": (
                        "Заказ не сохранён. Данные и корзина сохранены — можно "
                        "безопасно повторить подтверждение."
                    ),
                    "error_code": "placement_failed",
                }
            if placement.outcome == "unknown":
                return {
                    "placement_reconciliation_pending": True,
                    "response": (
                        "Результат сохранения заказа пока не удалось определить. "
                        "Не оформляйте заказ заново; повторите это подтверждение для проверки."
                    ),
                    "error_code": "placement_outcome_unknown",
                }
            if placement.outcome in {"ownership_mismatch", "snapshot_mismatch"}:
                return {
                    "response": "Подтверждение заказа не прошло проверку. Новый заказ не создан.",
                    "error_code": "placement_reconciliation_mismatch",
                }
            if placement.order_id is None:
                return {"response": SAFE_ORDER_ERROR, "error_code": "placement_error"}
            changes = _empty_draft_changes(state)
            changes.update(
                confirmed_order=None,
                durable_order_reference={
                    "order_id": str(placement.order_id),
                    "confirmation_key": confirmation_key,
                },
                placement_confirmation_key=None,
                placement_reconciliation_pending=False,
                recent_interactions=[],
                last_action=None,
                response=(
                    f"Заказ № {placement.order_id} сохранён. Передача заказа ресторану "
                    "ожидает завершения. Повторно оформлять заказ не нужно."
                ),
                error_code=None,
            )
            return changes
        archive = state.get("confirmed_order_archive")
        confirmed_count = (len(archive) if isinstance(archive, list) else 0) + 1
        response = CONFIRMED_MESSAGE
        if confirmed_count >= MAX_CONFIRMED_SNAPSHOTS:
            response += (
                " Достигнут лимит пяти сохранённых подтверждений; начать новый "
                "заказ в этом диалоге пока нельзя. Меню и корзина остаются доступны."
            )
        return {
            "confirmed_order": confirmed.model_dump(mode="json"),
            "summary_session_id": None,
            "order_stage": "confirmed",
            "response": response,
            "error_code": None,
        }

    async def _reconcile_pending_placement(
        self, state: dict[str, Any]
    ) -> dict[str, Any]:
        """Retry the durable key before recalculating a current checkout quote."""
        if self._placement is None:
            return {"response": SAFE_ORDER_ERROR, "error_code": "placement_error"}
        try:
            quote = QuoteSnapshot.model_validate(state.get("quote_snapshot"))
            contacts = _contacts_from_state(state)
        except ValidationError:
            return {
                "response": SAFE_ORDER_ERROR,
                "error_code": "placement_reconciliation_invalid",
            }
        confirmation_key = state.get("placement_confirmation_key")
        telegram_user_id = state.get("telegram_user_id")
        checkout_owner_user_id = state.get("checkout_owner_user_id")
        if (
            not isinstance(confirmation_key, str)
            or not re.fullmatch(r"[0-9a-f]{32}", confirmation_key)
            or not isinstance(telegram_user_id, int)
            or checkout_owner_user_id != telegram_user_id
        ):
            return {
                "response": "Подтверждение заказа не прошло проверку. Новый заказ не создан.",
                "error_code": "placement_reconciliation_mismatch",
            }
        confirmed = ConfirmedOrder(
            **quote.model_dump(),
            customer_name=contacts.customer_name or "",
            phone=contacts.phone or "",
            address=contacts.address or "",
            requested_at=contacts.requested_at,
            confirmation_key=confirmation_key,
            confirmed_at=datetime.now(ZoneInfo("UTC")).isoformat(),
        )
        placement = await self._placement.place(
            confirmed, telegram_user_id=telegram_user_id, now=self._now()
        )
        if placement.outcome == "unknown":
            return {
                "placement_reconciliation_pending": True,
                "response": (
                    "Результат сохранения заказа пока не удалось определить. "
                    "Не оформляйте заказ заново; повторите это подтверждение для проверки."
                ),
                "error_code": "placement_outcome_unknown",
            }
        if placement.outcome == "placed" and placement.order_id is not None:
            changes = _empty_draft_changes(state)
            changes.update(
                confirmed_order=None,
                durable_order_reference={
                    "order_id": str(placement.order_id),
                    "confirmation_key": confirmation_key,
                },
                placement_confirmation_key=None,
                placement_reconciliation_pending=False,
                recent_interactions=[],
                last_action=None,
                response=(
                    f"Заказ № {placement.order_id} сохранён. Передача заказа ресторану "
                    "ожидает завершения. Повторно оформлять заказ не нужно."
                ),
                error_code=None,
            )
            return changes
        if placement.outcome == "reconfirmation_required":
            revised_state = dict(state)
            revised_state["placement_reconciliation_pending"] = False
            revised_state["draft_revision"] = int(state.get("draft_revision", 0)) + 1
            revised = await self._prepare_quote(revised_state, contacts)
            revised["draft_revision"] = revised_state["draft_revision"]
            revised["response"] = _with_reconfirmation_warning(revised["response"])
            return revised
        if placement.outcome == "item_unavailable":
            recovered = await self._recover_unavailable_cart(state)
            if recovered is not None:
                return recovered
            return {
                "placement_reconciliation_pending": False,
                "response": SAFE_ORDER_ERROR,
                "error_code": "placement_error",
            }
        if placement.outcome == "delivery_slot_invalid":
            delivery = await self._settings.get_delivery_settings()
            replacement = self._replacement_time_changes(state, delivery)
            replacement["placement_reconciliation_pending"] = False
            return replacement
        if placement.outcome == "retryable_failure":
            return {
                "placement_reconciliation_pending": False,
                "response": (
                    "Заказ не сохранён. Данные и корзина сохранены — можно "
                    "безопасно повторить подтверждение."
                ),
                "error_code": "placement_failed",
            }
        return {
            "placement_reconciliation_pending": False,
            "response": "Подтверждение заказа не прошло проверку. Новый заказ не создан.",
            "error_code": "placement_reconciliation_mismatch",
        }
