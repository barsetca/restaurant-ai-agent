from contextlib import asynccontextmanager
from datetime import datetime, time
from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import UUID
from zoneinfo import ZoneInfo

import pytest
from langgraph.checkpoint.memory import InMemorySaver
from telegram import CallbackQuery, Update, User

from app.agent.graph import build_agent_graph
from app.agent.service import AgentService
from app.bot.bootstrap import build_telegram_application
from app.bot.catalog_runtime import run_catalog_update
from app.bot.handlers import _response_markup, conversation_id_for_update
from app.catalog_ui.models import CatalogScreen
from app.menu.contracts import (
    BrowseMenuItem,
    BrowseMenuResult,
    CartInspection,
    CartLine,
    CartQuote,
    CategoryList,
    CategorySummary,
    DishDetail,
    InspectedCartItem,
)
from app.orders.delivery_slots import DeliverySettings
from app.orders.dialog import OrderDialog

_HMAC_SECRET = "synthetic-hmac-secret-at-least-32-characters"
_CHAT_ID = 111
_DISH_A = UUID("11111111-1111-1111-1111-111111111111")
_DISH_B = UUID("22222222-2222-2222-2222-222222222222")


class Menu:
    dishes = {
        _DISH_A: DishDetail(
            dish_id=_DISH_A,
            name="Тирамису",
            category="Десерты",
            dietary_tags=[],
            price_minor=700,
            currency="EUR",
            description="Синтетический десерт",
            ingredients=["тест"],
            allergens=[],
            available=True,
        ),
        _DISH_B: DishDetail(
            dish_id=_DISH_B,
            name="Лимонад",
            category="Напитки",
            dietary_tags=[],
            price_minor=400,
            currency="EUR",
            description="Синтетический напиток",
            ingredients=["тест"],
            allergens=[],
            available=True,
        ),
    }

    async def list_categories(self):
        return CategoryList(
            categories=[
                CategorySummary(id="Десерты", name="Десерты", available_dish_count=1)
            ]
        )

    async def browse_menu(self, category, offset=0, limit=5):
        items = [
            BrowseMenuItem(
                dish_id=dish.dish_id,
                name=dish.name,
                price_minor=dish.price_minor,
                currency=dish.currency,
            )
            for dish in self.dishes.values()
            if dish.category == category
        ]
        return BrowseMenuResult(
            category=category,
            items=items[offset : offset + limit],
            offset=offset,
            limit=limit,
            has_more=False,
        )

    async def get_dish(self, dish_id):
        return self.dishes[dish_id]

    async def inspect_cart(self, items):
        inspected = []
        for item in items:
            dish = self.dishes[item.dish_id]
            inspected.append(
                InspectedCartItem(
                    dish_id=dish.dish_id,
                    name=dish.name,
                    quantity=item.quantity,
                    unit_price_minor=dish.price_minor,
                    line_total_minor=dish.price_minor * item.quantity,
                    available=True,
                    missing=False,
                )
            )
        return CartInspection(
            items=inspected,
            available_subtotal_minor=sum(
                item.line_total_minor or 0 for item in inspected
            ),
            has_unavailable_items=False,
        )

    async def calculate_cart(self, items):
        lines = []
        for item in items:
            dish = self.dishes[item.dish_id]
            lines.append(
                CartLine(
                    dish_id=dish.dish_id,
                    name=dish.name,
                    quantity=item.quantity,
                    unit_price_minor=dish.price_minor,
                    line_total_minor=dish.price_minor * item.quantity,
                )
            )
        return CartQuote(
            items=lines,
            subtotal_minor=sum(item.line_total_minor for item in lines),
        )


@asynccontextmanager
async def menu_factory():
    yield Menu()


class Settings:
    delivery = DeliverySettings(
        timezone=ZoneInfo("Europe/Madrid"),
        schedule=tuple(((time(12), time(22)),) for _ in range(7)),
        slot_step_minutes=30,
        min_lead_minutes=60,
        booking_horizon_days=7,
    )

    def __init__(self):
        self.fee = 350

    async def get_delivery_fee_minor(self):
        return self.fee

    async def get_delivery_settings(self):
        return self.delivery


def runtime(*, settings: Settings | None = None):
    settings = settings or Settings()
    dialog = OrderDialog(
        menu_factory,
        settings,
        None,
        now=lambda: datetime(2026, 11, 24, 10, 0, tzinfo=ZoneInfo("Europe/Madrid")),
    )
    graph = build_agent_graph(None, checkpointer=InMemorySaver(), order_dialog=dialog)
    service = AgentService(graph, persistence_required=True)
    application = build_telegram_application(
        "123456:synthetic-token",
        service,
        thread_id_hmac_secret=_HMAC_SECRET,
        catalog_menu_factory=menu_factory,
    )
    bot = SimpleNamespace(
        send_message=AsyncMock(return_value=SimpleNamespace(message_id=42)),
        edit_message_text=AsyncMock(return_value=SimpleNamespace(message_id=42)),
        send_chat_action=AsyncMock(),
    )
    context = SimpleNamespace(application=application, bot=bot)
    identity_update = SimpleNamespace(
        effective_chat=SimpleNamespace(id=_CHAT_ID), message=None
    )
    conversation_id = conversation_id_for_update(identity_update, _HMAC_SECRET)
    assert conversation_id is not None
    return graph, service, application, bot, context, conversation_id


def callback_update(
    payload: str, *, update_id: int, chat_id: int = _CHAT_ID, message_id: int = 42
):
    message = SimpleNamespace(
        message_id=message_id,
        chat=SimpleNamespace(id=chat_id),
        reply_text=AsyncMock(),
    )

    class Query(CallbackQuery):
        async def answer(self, *args, **kwargs):
            del args, kwargs
            return True

    query = Query(
        id=f"query-{update_id}",
        from_user=User(id=chat_id, first_name="Synthetic", is_bot=False),
        chat_instance="synthetic-chat-instance",
        data=payload,
        message=message,
    )
    return Update(update_id=update_id, callback_query=query), message


async def dispatch_registered_callback(application, context, update):
    matches = [
        handler for handler in application.handlers[0] if handler.check_update(update)
    ]
    assert len(matches) == 1
    await matches[0].callback(update, context)
    return matches[0]


async def create_summary(graph, service, conversation_id, *, update_id: int = 100):
    config = {"configurable": {"thread_id": conversation_id}}
    await graph.aupdate_state(
        config,
        {
            "order_stage": "idle",
            "cart": [{"dish_id": str(_DISH_A), "quantity": 1}],
            "contacts": {
                "customer_name": "Иван Тестов",
                "phone": "+34600000001",
                "address": "Calle Sintética 10",
                "requested_at": "2026-11-25T16:00:00+01:00",
            },
            "draft_revision": 3,
        },
    )
    summary = await service.handle_message_result(
        "Оформить заказ", conversation_id, update_id=update_id
    )
    markup = _response_markup(summary)
    assert markup is not None
    return {
        button.text: button.callback_data
        for row in markup.inline_keyboard
        for button in row
    }


@pytest.mark.asyncio
async def test_unavailable_return_to_summary_offers_editing_cart_and_real_catalog_callback(
    monkeypatch,
):
    graph, service, application, _, context, conversation_id = runtime()
    payloads = await create_summary(graph, service, conversation_id)

    edit_update, edit_message = callback_update(payloads["Изменить"], update_id=201)
    await dispatch_registered_callback(application, context, edit_update)
    edit_payload = next(
        button.callback_data
        for row in edit_message.reply_text.await_args.kwargs[
            "reply_markup"
        ].inline_keyboard
        for button in row
        if button.text == "Корзина"
    )
    cart_edit_update, cart_edit_message = callback_update(edit_payload, update_id=202)
    await dispatch_registered_callback(application, context, cart_edit_update)
    return_payload = next(
        button.callback_data
        for row in cart_edit_message.reply_text.await_args.kwargs[
            "reply_markup"
        ].inline_keyboard
        for button in row
        if button.text == "Вернуться к итогу"
    )

    async def unavailable_calculation(self, items):
        del self, items
        from app.mcp.client import MenuMcpToolError

        raise MenuMcpToolError("synthetic unavailable")

    async def unavailable_inspection(self, items):
        return CartInspection(
            items=[
                InspectedCartItem(
                    dish_id=item.dish_id,
                    name="Тирамису",
                    quantity=item.quantity,
                    unit_price_minor=700,
                    line_total_minor=700 * item.quantity,
                    available=False,
                    missing=False,
                )
                for item in items
            ],
            available_subtotal_minor=0,
            has_unavailable_items=True,
        )

    monkeypatch.setattr(Menu, "calculate_cart", unavailable_calculation)
    monkeypatch.setattr(Menu, "inspect_cart", unavailable_inspection)
    return_update, return_message = callback_update(return_payload, update_id=203)
    await dispatch_registered_callback(application, context, return_update)

    recovery_markup = return_message.reply_text.await_args_list[0].kwargs[
        "reply_markup"
    ]
    labels = [button.text for row in recovery_markup.inline_keyboard for button in row]
    assert labels == ["Вернуться к итогу", "Меню", "Корзина", "Отменить оформление"]
    global_keyboard = return_message.reply_text.await_args_list[1].kwargs[
        "reply_markup"
    ]
    assert global_keyboard.keyboard[0][1].text == "🛒 Корзина"
    values = (
        await graph.aget_state({"configurable": {"thread_id": conversation_id}})
    ).values
    assert values["order_stage"] == "editing_cart"
    assert values["checkout_session_id"] is not None
    assert values["summary_session_id"] is None
    assert values["cart"] == [{"dish_id": str(_DISH_A), "quantity": 1}]

    cart_payload = next(
        button.callback_data
        for row in recovery_markup.inline_keyboard
        for button in row
        if button.text == "Корзина"
    )
    catalog_update, _ = callback_update(cart_payload, update_id=204)
    matched = await dispatch_registered_callback(application, context, catalog_update)
    assert matched.callback.__name__ == "order_callback_handler"
    values = (
        await graph.aget_state({"configurable": {"thread_id": conversation_id}})
    ).values
    assert values["checkout_suspended"] is True
    assert values["checkout_return_stage"] == "editing_cart"


@pytest.mark.asyncio
async def test_price_reconfirmation_warning_is_rendered_before_updated_summary():
    original_price = Menu.dishes[_DISH_A].price_minor
    try:
        graph, service, application, bot, context, conversation_id = runtime()
        buttons = await create_summary(graph, service, conversation_id)
        Menu.dishes[_DISH_A].price_minor = original_price + 25
        update, message = callback_update(buttons["Подтвердить"], update_id=101)
        await dispatch_registered_callback(application, context, update)
        rendered = message.reply_text.await_args.args[0]
        assert rendered.startswith("<b>Данные изменились")
        assert "Стоимость заказа изменилась" in rendered
        assert "Проверьте заказ" in rendered
        assert message.reply_text.await_args.kwargs["parse_mode"] == "HTML"
    finally:
        Menu.dishes[_DISH_A].price_minor = original_price


@pytest.mark.asyncio
async def test_delivery_fee_reconfirmation_warning_is_rendered_with_new_total():
    settings = Settings()
    graph, service, application, bot, context, conversation_id = runtime(
        settings=settings
    )
    buttons = await create_summary(graph, service, conversation_id)
    settings.fee = 375
    update, message = callback_update(buttons["Подтвердить"], update_id=101)
    await dispatch_registered_callback(application, context, update)
    rendered = message.reply_text.await_args.args[0]
    assert rendered.startswith("<b>Данные изменились")
    assert "3,75 EUR" in rendered
    assert message.reply_text.await_args.kwargs["parse_mode"] == "HTML"


@pytest.mark.parametrize(
    ("case", "cart", "suspended", "expected_count"),
    [
        ("ordinary_empty", [], False, None),
        ("ordinary_one", [{"dish_id": str(_DISH_A), "quantity": 1}], False, 1),
        ("ordinary_units", [{"dish_id": str(_DISH_A), "quantity": 3}], False, 3),
        (
            "ordinary_multiple",
            [
                {"dish_id": str(_DISH_A), "quantity": 2},
                {"dish_id": str(_DISH_B), "quantity": 1},
            ],
            False,
            3,
        ),
        ("suspended_empty", [], True, None),
        (
            "suspended_nonempty",
            [{"dish_id": str(_DISH_A), "quantity": 1}],
            True,
            1,
        ),
        (
            "checkout_cancel_return",
            [{"dish_id": str(_DISH_A), "quantity": 2}],
            False,
            2,
        ),
        ("full_cancel_return", [], False, None),
    ],
)
async def test_root_cart_payload_routes_through_registered_catalog_handler(
    case, cart, suspended, expected_count
):
    graph, service, application, bot, context, conversation_id = runtime()
    config = {"configurable": {"thread_id": conversation_id}}
    state = {
        "cart": cart,
        "contacts": {"customer_name": "Иван Тестов"} if suspended else {},
        "draft_revision": 7,
        "order_stage": "collecting_phone" if suspended else "idle",
        "checkout_suspended": suspended,
        "checkout_return_stage": "collecting_phone" if suspended else None,
        "checkout_suspend_mode": "catalog" if suspended else None,
        "checkout_navigation_id": "session00001" if suspended else None,
        "post_cancel_navigation_id": (
            "postcancel01" if case == "checkout_cancel_return" else None
        ),
    }
    await graph.aupdate_state(config, state)
    outcome = await run_catalog_update(
        service=service,
        menu_factory=menu_factory,
        bot=bot,
        chat_id=_CHAT_ID,
        conversation_id=conversation_id,
        update_id=10,
        recovery=True,
        recovery_screen=CatalogScreen.CATEGORIES,
    )
    assert outcome == "delivered"
    root_markup = bot.send_message.await_args.kwargs["reply_markup"]
    cart_button = next(
        button
        for row in root_markup.inline_keyboard
        for button in row
        if button.text.startswith("🛒 Корзина")
    )
    expected_label = (
        f"🛒 Корзина ({expected_count})" if expected_count else "🛒 Корзина"
    )
    assert cart_button.text == expected_label

    update, _ = callback_update(cart_button.callback_data, update_id=11)
    matched = await dispatch_registered_callback(application, context, update)
    assert matched.callback.__name__ == "catalog_callback_handler"
    assert bot.edit_message_text.await_count == 1
    assert "<b>🛒 Корзина</b>" in bot.edit_message_text.await_args.kwargs["text"]
    values = (await graph.aget_state(config)).values
    assert values["catalog_ui"]["active_screen"] == "cart"
    assert values["cart"] == cart
    assert values["draft_revision"] == 7


async def test_old_summary_callbacks_route_to_recovery_after_new_summary():
    graph, service, application, _, context, conversation_id = runtime()
    config = {"configurable": {"thread_id": conversation_id}}
    await graph.aupdate_state(
        config,
        {
            "order_stage": "idle",
            "cart": [{"dish_id": str(_DISH_A), "quantity": 2}],
            "contacts": {
                "customer_name": "Иван Тестов",
                "phone": "+34600000001",
                "address": "Calle Sintética 10",
                "requested_at": "2026-11-25T16:00:00+01:00",
            },
            "draft_revision": 3,
        },
    )
    summary_a = await service.handle_message_result(
        "Оформить заказ", conversation_id, update_id=20
    )
    markup_a = _response_markup(summary_a)
    assert markup_a is not None
    old_payloads = {
        button.text: button.callback_data
        for row in markup_a.inline_keyboard
        for button in row
    }

    edit_update, edit_message = callback_update(old_payloads["Изменить"], update_id=21)
    await dispatch_registered_callback(application, context, edit_update)
    edit_markup = edit_message.reply_text.await_args.kwargs["reply_markup"]
    time_payload = next(
        button.callback_data
        for row in edit_markup.inline_keyboard
        for button in row
        if button.text == "Время"
    )
    time_update, time_message = callback_update(time_payload, update_id=22)
    await dispatch_registered_callback(application, context, time_update)
    date_markup = time_message.reply_text.await_args.kwargs["reply_markup"]
    date_payload = date_markup.inline_keyboard[1][0].callback_data
    date_update, date_message = callback_update(date_payload, update_id=23)
    await dispatch_registered_callback(application, context, date_update)
    slot_markup = date_message.reply_text.await_args.kwargs["reply_markup"]
    slot_payload = slot_markup.inline_keyboard[0][0].callback_data
    slot_update, slot_message = callback_update(slot_payload, update_id=24)
    await dispatch_registered_callback(application, context, slot_update)
    confirm_time_markup = slot_message.reply_text.await_args.kwargs["reply_markup"]
    confirm_time_payload = confirm_time_markup.inline_keyboard[0][0].callback_data
    confirm_time_update, confirm_time_message = callback_update(
        confirm_time_payload, update_id=25
    )
    await dispatch_registered_callback(application, context, confirm_time_update)
    summary_b_markup = confirm_time_message.reply_text.await_args.kwargs["reply_markup"]
    assert summary_b_markup.inline_keyboard[0][0].text == "Подтвердить"
    summary_b = (await graph.aget_state(config)).values
    summary_b_session = summary_b["summary_session_id"]
    summary_b_quote = summary_b["quote_snapshot"]
    summary_b_time = summary_b["contacts"]["requested_at"]

    recovery_markup = None
    for offset, label in enumerate(("Подтвердить", "Изменить", "Отменить заказ"), 26):
        old_update, old_message = callback_update(
            old_payloads[label], update_id=offset, message_id=100 + offset
        )
        matched = await dispatch_registered_callback(application, context, old_update)
        assert matched.callback.__name__ == "order_callback_handler"
        assert old_message.reply_text.await_args.args[0] == (
            "Этот итог заказа устарел. Пожалуйста, откройте актуальный итог заказа."
        )
        recovery_markup = old_message.reply_text.await_args.kwargs["reply_markup"]
        assert [
            button.text for row in recovery_markup.inline_keyboard for button in row
        ] == ["Открыть итог заказа", "Меню", "Корзина", "Задать вопрос"]

    values = (await graph.aget_state(config)).values
    assert values["order_stage"] == "awaiting_confirmation"
    assert values.get("confirmed_order") is None
    assert values["cart"] == [{"dish_id": str(_DISH_A), "quantity": 2}]
    assert values["draft_revision"] == summary_b["draft_revision"]
    assert recovery_markup is not None

    open_payload = recovery_markup.inline_keyboard[0][0].callback_data
    open_update, open_message = callback_update(
        open_payload, update_id=30, message_id=130
    )
    await dispatch_registered_callback(application, context, open_update)
    assert "Проверьте заказ</b>" in open_message.reply_text.await_args.args[0]
    summary_c_markup = open_message.reply_text.await_args.kwargs["reply_markup"]
    assert [button.text for row in summary_c_markup.inline_keyboard for button in row][
        :3
    ] == [
        "Подтвердить",
        "Изменить",
        "Отменить заказ",
    ]
    summary_c = (await graph.aget_state(config)).values
    assert summary_c["summary_session_id"] != summary_b_session
    assert summary_c["quote_snapshot"] == summary_b_quote
    assert summary_c["contacts"]["requested_at"] == summary_b_time
    assert summary_c["quote_snapshot"]["total_minor"] == 1750
    assert summary_c["cart"] == [{"dish_id": str(_DISH_A), "quantity": 2}]
    assert summary_c.get("confirmed_order") is None

    repeated_update, repeated_message = callback_update(
        old_payloads["Подтвердить"], update_id=31, message_id=131
    )
    await dispatch_registered_callback(application, context, repeated_update)
    assert repeated_message.reply_text.await_args.args[0].startswith(
        "Этот итог заказа устарел."
    )
    repeated = (await graph.aget_state(config)).values
    assert repeated.get("confirmed_order") is None
    assert repeated["summary_session_id"] == summary_c["summary_session_id"]


@pytest.mark.parametrize(
    ("button_text", "expected_stage"),
    [
        ("Как можно скорее", "awaiting_time_confirmation"),
        ("Дата и время", "awaiting_date_selection"),
    ],
)
async def test_initial_delivery_time_screen_uses_unified_copy_and_routes_buttons(
    button_text, expected_stage
):
    graph, service, application, _, context, conversation_id = runtime()
    config = {"configurable": {"thread_id": conversation_id}}
    await graph.aupdate_state(
        config,
        {
            "order_stage": "collecting_address",
            "cart": [{"dish_id": str(_DISH_A), "quantity": 1}],
            "contacts": {
                "customer_name": "Иван Тестов",
                "phone": "+34600000001",
            },
            "checkout_session_id": "address00001",
            "draft_revision": 2,
        },
    )
    response = await service.handle_message_result(
        "Calle Sintética 10", conversation_id, update_id=40
    )
    assert response.text == "Выберите дату и время доставки:"
    markup = _response_markup(response)
    assert markup is not None
    assert [button.text for button in markup.inline_keyboard[0]] == [
        "Как можно скорее",
        "Дата и время",
    ]
    payload = next(
        button.callback_data
        for button in markup.inline_keyboard[0]
        if button.text == button_text
    )
    update, message = callback_update(payload, update_id=41)
    await dispatch_registered_callback(application, context, update)
    values = (await graph.aget_state(config)).values
    assert values["order_stage"] == expected_stage
    if button_text == "Дата и время":
        assert message.reply_text.await_args.args[0] == "Выберите дату доставки"
    else:
        assert (
            "Пожалуйста, подтвердите или измените"
            in (message.reply_text.await_args.args[0])
        )


@pytest.mark.parametrize(
    ("cart", "contacts", "case"),
    [
        (
            [{"dish_id": str(_DISH_A), "quantity": 1}],
            {
                "customer_name": "Иван Тестов",
                "phone": "+34600000001",
                "address": "Calle Sintética 10",
                "requested_at": "2026-11-25T16:00:00+01:00",
            },
            "checkout_cancelled",
        ),
        ([], {}, "order_fully_cancelled"),
    ],
)
async def test_old_summary_does_not_restore_cancelled_checkout(cart, contacts, case):
    graph, service, application, _, context, conversation_id = runtime()
    payloads = await create_summary(graph, service, conversation_id)
    config = {"configurable": {"thread_id": conversation_id}}
    await graph.aupdate_state(
        config,
        {
            "order_stage": "idle",
            "cart": cart,
            "contacts": contacts,
            "quote_snapshot": None,
            "summary_session_id": None,
            "checkout_session_id": None,
            "post_cancel_navigation_id": None,
            "error_code": None,
        },
    )
    update, message = callback_update(payloads["Подтвердить"], update_id=101)
    await dispatch_registered_callback(application, context, update)
    assert message.reply_text.await_args.args[0] == (
        "Эта кнопка больше не актуальна. Чтобы продолжить, воспользуйтесь кнопкой «Меню»."
    ), case
    values = (await graph.aget_state(config)).values
    assert values["order_stage"] == "idle"
    assert values["cart"] == cart
    assert values.get("confirmed_order") is None


async def test_stale_summary_recovery_with_empty_cart_routes_to_cart():
    graph, service, application, bot, context, conversation_id = runtime()
    payloads = await create_summary(graph, service, conversation_id)
    config = {"configurable": {"thread_id": conversation_id}}
    await graph.aupdate_state(
        config,
        {
            "cart": [],
            "summary_session_id": "sessionB0001",
            "quote_snapshot": None,
        },
    )
    stale_update, stale_message = callback_update(
        payloads["Подтвердить"], update_id=102
    )
    await dispatch_registered_callback(application, context, stale_update)
    recovery_markup = stale_message.reply_text.await_args.kwargs["reply_markup"]
    open_update, open_message = callback_update(
        recovery_markup.inline_keyboard[0][0].callback_data, update_id=103
    )
    await dispatch_registered_callback(application, context, open_update)
    assert open_message.reply_text.await_args.args[0].startswith("Корзина пуста.")
    assert bot.send_message.await_count == 1
    assert "<b>🛒 Корзина</b>" in bot.send_message.await_args.kwargs["text"]
    assert (await graph.aget_state(config)).values.get("confirmed_order") is None


@pytest.mark.parametrize("no_slots", [False, True])
async def test_stale_summary_recovery_revalidates_unavailable_delivery_slot(no_slots):
    settings = Settings()
    graph, service, application, _, context, conversation_id = runtime(
        settings=settings
    )
    payloads = await create_summary(graph, service, conversation_id)
    if no_slots:
        settings.delivery = DeliverySettings(
            timezone=ZoneInfo("Europe/Madrid"),
            schedule=tuple(() for _ in range(7)),
            slot_step_minutes=30,
            min_lead_minutes=60,
            booking_horizon_days=7,
        )
    config = {"configurable": {"thread_id": conversation_id}}
    state = (await graph.aget_state(config)).values
    contacts = dict(state["contacts"])
    contacts["requested_at"] = "2026-11-24T09:00:00+01:00"
    await graph.aupdate_state(
        config,
        {"contacts": contacts, "summary_session_id": "sessionB0001"},
    )
    stale_update, stale_message = callback_update(
        payloads["Подтвердить"], update_id=104
    )
    await dispatch_registered_callback(application, context, stale_update)
    recovery_markup = stale_message.reply_text.await_args.kwargs["reply_markup"]
    open_update, open_message = callback_update(
        recovery_markup.inline_keyboard[0][0].callback_data, update_id=105
    )
    await dispatch_registered_callback(application, context, open_update)
    text = open_message.reply_text.await_args.args[0]
    values = (await graph.aget_state(config)).values
    assert text.startswith("Ранее выбранное время доставки больше недоступно.")
    if no_slots:
        assert "свободного времени доставки нет" in text
        assert values["order_stage"] == "collecting_time"
    else:
        assert "Ближайшее новое время доставки" in text
        assert values["order_stage"] == "awaiting_time_confirmation"
    assert values.get("confirmed_order") is None


async def test_foreign_chat_and_malformed_summary_callbacks_are_not_authorized():
    graph, service, application, _, context, conversation_id = runtime()
    payloads = await create_summary(graph, service, conversation_id)

    foreign_update, foreign_message = callback_update(
        payloads["Подтвердить"], update_id=106, chat_id=222
    )
    await dispatch_registered_callback(application, context, foreign_update)
    assert foreign_message.reply_text.await_args.args[0] == (
        "Эта кнопка больше не актуальна. Чтобы продолжить, воспользуйтесь кнопкой «Меню»."
    )
    foreign_markup = foreign_message.reply_text.await_args.kwargs["reply_markup"]
    assert [button.text for button in foreign_markup.keyboard[0]] == [
        "🍽 Меню",
        "🛒 Корзина",
    ]

    forged_update, forged_message = callback_update(
        "order:recover_stale_summary:3:sessionA0001", update_id=107
    )
    await dispatch_registered_callback(application, context, forged_update)
    forged_message.reply_text.assert_not_awaited()

    malformed_update, _ = callback_update(
        "order:confirm:not-a-revision:sessionA0001", update_id=108
    )
    assert not any(
        handler.check_update(malformed_update) for handler in application.handlers[0]
    )
    values = (
        await graph.aget_state({"configurable": {"thread_id": conversation_id}})
    ).values
    assert values.get("confirmed_order") is None
