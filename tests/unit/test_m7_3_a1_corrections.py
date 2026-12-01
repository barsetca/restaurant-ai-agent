from contextlib import asynccontextmanager
from dataclasses import replace
from datetime import datetime, time
from uuid import UUID
from zoneinfo import ZoneInfo

import pytest

from app.mcp.client import MenuMcpToolError
from app.menu.contracts import (
    CartInspection,
    CartLine,
    CartQuote,
    InspectedCartItem,
)
from app.orders.contracts import ActionOutcome, ClarifyOutcome, UnsupportedOutcome
from app.orders.delivery_slots import DeliverySettings
from app.orders.dialog import OrderDialog
from app.orders.settings import OrderSettingsError

_DISH_ID = UUID("11111111-1111-1111-1111-111111111111")
_NOW = datetime(2026, 11, 30, 10, 0, tzinfo=ZoneInfo("Europe/Madrid"))


class Menu:
    def __init__(self) -> None:
        self.fail_calculation = False

    async def calculate_cart(self, items):
        if self.fail_calculation:
            raise MenuMcpToolError("synthetic tool rejection")
        return CartQuote(
            items=[
                CartLine(
                    dish_id=_DISH_ID,
                    name="Домашний лимонад",
                    quantity=items[0].quantity,
                    unit_price_minor=450,
                    line_total_minor=450 * items[0].quantity,
                )
            ],
            subtotal_minor=450 * items[0].quantity,
        )

    async def inspect_cart(self, items):
        return CartInspection(
            items=[
                InspectedCartItem(
                    dish_id=_DISH_ID,
                    name="Домашний лимонад",
                    quantity=items[0].quantity,
                    unit_price_minor=450,
                    line_total_minor=450 * items[0].quantity,
                    available=False,
                    missing=False,
                )
            ],
            available_subtotal_minor=0,
            has_unavailable_items=True,
        )


class Settings:
    def __init__(self) -> None:
        self.fee = 350
        self.fail = False
        self.delivery = DeliverySettings(
            timezone=ZoneInfo("Europe/Madrid"),
            schedule=(
                ((time(12), time(16)), (time(18), time(22))),
                ((time(12), time(16)), (time(18), time(22))),
                ((time(12), time(16)), (time(18), time(22))),
                ((time(12), time(16)), (time(18), time(22))),
                ((time(12), time(16)), (time(18), time(23))),
                ((time(13), time(23)),),
                (),
            ),
            slot_step_minutes=30,
            min_lead_minutes=60,
            booking_horizon_days=7,
        )

    async def get_delivery_fee_minor(self):
        if self.fail:
            raise OrderSettingsError
        return self.fee

    async def get_delivery_settings(self):
        if self.fail:
            raise OrderSettingsError
        return self.delivery


class Extractor:
    def __init__(self, outcomes):
        self.outcomes = iter(outcomes)

    async def extract(self, message, context):
        del message, context
        return next(self.outcomes)


def dialog(menu=None, settings=None, extractor=None, placement=None):
    menu = menu or Menu()

    @asynccontextmanager
    async def factory():
        yield menu

    return OrderDialog(
        factory,
        settings or Settings(),
        extractor,
        now=lambda: _NOW,
        placement_service=placement,
    )


@pytest.mark.asyncio
async def test_restaurant_information_is_routed_to_faq_without_claiming_coverage():
    order = dialog(
        extractor=Extractor(
            [
                ActionOutcome(action="faq"),
                ActionOutcome(action="faq"),
                ActionOutcome(action="faq"),
                ActionOutcome(action="faq"),
                ActionOutcome(action="faq"),
                UnsupportedOutcome(
                    reason="restaurant_information_request",
                    information_domain="restaurant_information",
                ),
                UnsupportedOutcome(reason="restaurant_information_request"),
                UnsupportedOutcome(reason="not_supported"),
            ]
        )
    )
    faq_questions = (
        "Какой код тестовой акции?",
        "Расскажите о тестовой акции ресторана.",
        "Подскажите, пожалуйста, какой код тестовой акции действует в вашем ресторане?",
        "Есть ли в вашем ресторане тестовая акция и какой у неё промокод?",
        "Есть ли программа лояльности?",
    )
    faq_routes = [
        await order.classify({"user_message": question, "order_stage": "idle"})
        for question in faq_questions
    ]
    second = await order.classify(
        {
            "user_message": "Есть ли у вас детские стульчики?",
            "order_stage": "idle",
        }
    )
    legacy_restaurant_request = await order.classify(
        {
            "user_message": "Есть ли у вас детские стульчики?",
            "order_stage": "idle",
        }
    )
    python = await order.classify(
        {"user_message": "Напиши программу на Python", "order_stage": "idle"}
    )
    australia = await order.classify(
        {"user_message": "Какая столица Австралии?", "order_stage": "idle"}
    )
    assert all(route[0] == "faq" for route in faq_routes)
    assert second[0] == "faq"
    # A legacy UnsupportedOutcome defaults to uncertain and cannot authorize FAQ.
    assert legacy_restaurant_request[0] == "unknown"
    assert python[0] == "unknown"
    assert australia[0] == "unknown"


@pytest.mark.asyncio
async def test_operational_intent_is_typed_but_hall_hours_remain_faq():
    order = dialog(
        extractor=Extractor(
            [
                ActionOutcome(action="delivery_info", delivery_info_topic="fee"),
                ActionOutcome(action="faq"),
                ClarifyOutcome(
                    clarification_type="ambiguous_intent",
                    question="Уточните, расписание доставки или часы работы зала?",
                ),
            ]
        )
    )
    delivery = await order.classify(
        {"user_message": "Сколько сейчас стоит доставка?", "order_stage": "idle"}
    )
    hall = await order.classify(
        {"user_message": "До скольких работает зал?", "order_stage": "idle"}
    )
    ambiguous = await order.classify(
        {"user_message": "Какое у вас расписание?", "order_stage": "idle"}
    )
    assert delivery[0] == "order"
    assert delivery[1]["delivery_info_topic"] == "fee"
    assert hall[0] == "faq"
    assert ambiguous[0] == "order"
    assert "Уточните" in ambiguous[1]["clarification"]


@pytest.mark.asyncio
async def test_delivery_fee_reads_current_settings_on_every_request():
    settings = Settings()
    order = dialog(settings=settings)
    state = {
        "action_proposal": {
            "action": "delivery_info",
            "delivery_info_topic": "fee",
        }
    }
    first = await order.handle(state)
    settings.fee = 375
    second = await order.handle(state)
    assert "3,50 EUR" in first["response"]
    assert "3,75 EUR" in second["response"]


@pytest.mark.asyncio
async def test_delivery_schedule_preserves_break_and_closed_sunday():
    settings = Settings()
    order = dialog(settings=settings)
    monday = await order.handle(
        {
            "action_proposal": {
                "action": "delivery_info",
                "delivery_info_topic": "weekday_schedule",
                "delivery_weekday": "monday",
            }
        }
    )
    sunday = await order.handle(
        {
            "action_proposal": {
                "action": "delivery_info",
                "delivery_info_topic": "weekday_schedule",
                "delivery_weekday": "sunday",
            }
        }
    )
    assert "12:00–16:00, 18:00–22:00" in monday["response"]
    assert "доставка недоступна" in sunday["response"]
    settings.delivery = replace(
        settings.delivery,
        schedule=(
            ((time(12), time(16)), (time(19), time(22))),
            *settings.delivery.schedule[1:],
        ),
    )
    changed = await order.handle(
        {
            "action_proposal": {
                "action": "delivery_info",
                "delivery_info_topic": "weekday_schedule",
                "delivery_weekday": "monday",
            }
        }
    )
    assert "12:00–16:00, 19:00–22:00" in changed["response"]


@pytest.mark.asyncio
async def test_delivery_lead_time_and_booking_horizon_are_current_settings():
    order = dialog()
    lead = await order.handle(
        {
            "action_proposal": {
                "action": "delivery_info",
                "delivery_info_topic": "minimum_lead_time",
            }
        }
    )
    horizon = await order.handle(
        {
            "action_proposal": {
                "action": "delivery_info",
                "delivery_info_topic": "booking_horizon",
            }
        }
    )
    assert "60 мин" in lead["response"]
    assert "7 дн" in horizon["response"]


@pytest.mark.asyncio
async def test_available_slots_use_calculator_lead_step_and_horizon():
    order = dialog()
    result = await order.handle(
        {
            "action_proposal": {
                "action": "delivery_info",
                "delivery_info_topic": "available_slots",
                "delivery_weekday": "monday",
            }
        }
    )
    assert "30.11.2026" in result["response"]
    assert "12:00" in result["response"]
    assert "16:00" not in result["response"]
    assert "18:00" in result["response"]


@pytest.mark.asyncio
async def test_settings_failure_never_falls_back_to_faq_values():
    settings = Settings()
    settings.fail = True
    result = await dialog(settings=settings).handle(
        {
            "action_proposal": {
                "action": "delivery_info",
                "delivery_info_topic": "fee",
            }
        }
    )
    assert result["error_code"] == "order_settings_unavailable"
    assert "3,50" not in result["response"]


@pytest.mark.asyncio
async def test_calculation_tool_error_recovers_only_after_inspection_confirms_item():
    class Placement:
        calls = 0

        async def place(self, *args, **kwargs):
            del args, kwargs
            self.calls += 1
            raise AssertionError("placement must not run")

    menu = Menu()
    placement = Placement()
    order = dialog(menu=menu, placement=placement)
    contacts = {
        "customer_name": "Иван Тестов",
        "phone": "+34600000000",
        "address": "Calle Sintética 73",
        "requested_at": "2026-12-01T13:30:00+01:00",
    }
    state = {
        "cart": [{"dish_id": str(_DISH_ID), "quantity": 1}],
        "contacts": contacts,
        "draft_revision": 4,
        "telegram_user_id": 777,
    }
    state.update(await order._prepare_quote(state, type("Contacts", (), contacts)()))
    old_revision = state["draft_revision"]
    old_summary = state["summary_session_id"]
    menu.fail_calculation = True
    state.update(
        user_message="Подтверждаю",
        action_proposal={"action": "confirm"},
    )
    recovered = {**state, **(await order.handle(state))}
    assert recovered["order_stage"] == "editing_cart"
    assert recovered["contacts"] == contacts
    assert recovered["cart"] == state["cart"]
    assert recovered["summary_session_id"] is None
    assert recovered["placement_confirmation_key"] is None
    assert "Домашний лимонад" in recovered["response"]
    assert placement.calls == 0

    stale = await order.handle(
        {
            **recovered,
            "callback_action": "confirm",
            "callback_revision": old_revision,
            "callback_confirmation_id": old_summary,
            "action_proposal": {"action": "confirm"},
        }
    )
    assert stale["error_code"] == "stale_callback"


@pytest.mark.asyncio
async def test_unconfirmed_calculation_error_remains_a_safe_technical_failure():
    class UnconfirmedMenu(Menu):
        async def inspect_cart(self, items):
            return CartInspection(
                items=[
                    InspectedCartItem(
                        dish_id=_DISH_ID,
                        name="Домашний лимонад",
                        quantity=items[0].quantity,
                        unit_price_minor=450,
                        line_total_minor=450,
                        available=True,
                        missing=False,
                    )
                ],
                available_subtotal_minor=450,
                has_unavailable_items=False,
            )

    menu = UnconfirmedMenu()
    order = dialog(menu=menu)
    contacts = {
        "customer_name": "Иван Тестов",
        "phone": "+34600000000",
        "address": "Calle Sintética 73",
        "requested_at": "2026-12-01T13:30:00+01:00",
    }
    state = {
        "cart": [{"dish_id": str(_DISH_ID), "quantity": 1}],
        "contacts": contacts,
        "draft_revision": 1,
    }
    state.update(await order._prepare_quote(state, type("Contacts", (), contacts)()))
    menu.fail_calculation = True
    result = await order.handle(
        {**state, "user_message": "Подтверждаю", "action_proposal": {"action": "confirm"}}
    )
    assert result["error_code"] == "order_error"
    assert "недоступ" not in result["response"].casefold()
