from datetime import date, datetime, time
from types import SimpleNamespace
from unittest.mock import AsyncMock
from zoneinfo import ZoneInfo

import pytest

from app.orders.contracts import (
    ActionOutcome,
    ApiContextualIntentResult,
    ClarifyOutcome,
    OrderContext,
    UnsupportedOutcome,
)
from app.orders.delivery_slots import DeliverySettings
from app.orders.dialog import OrderDialog
from app.orders.intent import LlmOrderIntentExtractor, safe_extract


def context() -> OrderContext:
    return OrderContext(
        order_stage="idle",
        expected_input="free_text",
        has_active_cart=False,
        cart_line_count=0,
        cart_unit_count=0,
        allowed_actions=["faq", "delivery_info"],
        has_confirmed_snapshot=False,
        confirmed_snapshot_count=0,
    )


def api_delivery(topic: str | None) -> ApiContextualIntentResult:
    return ApiContextualIntentResult(
        kind="action",
        action="delivery_info",
        items=[],
        query=None,
        category=None,
        dietary_tags=[],
        operations=[],
        clarification_type=None,
        question=None,
        reason=None,
        dish_info_mode="full",
        ingredient_query=None,
        delivery_info_topic=topic,
        delivery_weekday=None,
        delivery_date=None,
        delivery_time=None,
        information_domain="restaurant_information",
    )


class ClarifyingRestaurantExtractor:
    async def extract(self, message, order_context):
        del message, order_context
        return ClarifyOutcome(
            clarification_type="missing_information",
            question="Какая именно акция вас интересует?",
            information_domain="restaurant_information",
        )


class OutsideFaqExtractor:
    async def extract(self, message, order_context):
        del message, order_context
        return ActionOutcome(action="faq", information_domain="outside_domain")


class UnknownRestaurantExtractor:
    async def extract(self, message, order_context):
        del message, order_context
        return UnsupportedOutcome(
            reason="restaurant_information_request",
            information_domain="restaurant_information",
        )


@pytest.mark.asyncio
async def test_real_ambiguity_remains_a_clarification_not_an_automatic_faq_route():
    proposal = await safe_extract(
        ClarifyingRestaurantExtractor(), "Какие у вас правила программы лояльности?", context()
    )
    assert proposal.action == "unknown"
    assert proposal.clarification == "Какая именно акция вас интересует?"


@pytest.mark.asyncio
async def test_unknown_restaurant_question_can_enter_faq_only_with_primary_domain_confirmation():
    proposal = await safe_extract(
        UnknownRestaurantExtractor(), "Есть ли у вас программа лояльности?", context()
    )
    assert proposal.action == "faq"


@pytest.mark.asyncio
async def test_external_question_cannot_reach_faq_even_when_primary_classifier_says_faq():
    proposal = await safe_extract(
        OutsideFaqExtractor(), "Какая столица Австралии?", context()
    )
    assert proposal.action == "unknown"


@pytest.mark.asyncio
async def test_invalid_delivery_payload_is_repaired_once_then_becomes_typed_delivery_action():
    extractor = object.__new__(LlmOrderIntentExtractor)
    extractor._structured = SimpleNamespace(
        ainvoke=AsyncMock(side_effect=[api_delivery(None), api_delivery("fee")])
    )
    extractor._debug_response_json = False

    outcome = await extractor.extract("Сколько стоит доставка?", context())

    assert isinstance(outcome, ActionOutcome)
    assert outcome.action == "delivery_info"
    assert outcome.delivery_info_topic == "fee"
    assert extractor._structured.ainvoke.await_count == 2


@pytest.mark.asyncio
async def test_second_invalid_delivery_payload_falls_back_without_faq_or_cart_mutation():
    extractor = object.__new__(LlmOrderIntentExtractor)
    extractor._structured = SimpleNamespace(
        ainvoke=AsyncMock(side_effect=[api_delivery(None), api_delivery(None)])
    )
    extractor._debug_response_json = False

    proposal = await safe_extract(extractor, "Сколько стоит доставка?", context())

    assert proposal.action == "unknown"
    assert proposal.items == []
    assert extractor._structured.ainvoke.await_count == 2


def test_delivery_availability_contract_requires_both_day_and_time():
    with pytest.raises(ValueError):
        ActionOutcome(
            action="delivery_info",
            delivery_info_topic="slot_availability",
            delivery_weekday="monday",
        )
    proposal = ActionOutcome(
        action="delivery_info",
        delivery_info_topic="slot_availability",
        delivery_date=date(2026, 11, 30),
        delivery_time=time(19, 0),
        information_domain="restaurant_information",
    )
    assert proposal.delivery_time == time(19, 0)


class DeliverySettingsSource:
    async def get_delivery_fee_minor(self):
        return 350

    async def get_delivery_settings(self):
        return DeliverySettings(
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


@pytest.mark.asyncio
async def test_delivery_info_answers_regular_gap_and_nearest_slot_directly():
    dialog = object.__new__(OrderDialog)
    dialog._settings = DeliverySettingsSource()
    dialog._now = lambda: datetime(2026, 11, 30, 10, 0, tzinfo=ZoneInfo("Europe/Madrid"))

    gap = await dialog._delivery_info(
        ActionOutcome(
            action="delivery_info",
            delivery_info_topic="slot_availability",
            delivery_weekday="monday",
            delivery_time=time(17),
        )
    )
    nearest = await dialog._delivery_info(
        ActionOutcome(action="delivery_info", delivery_info_topic="nearest_slot")
    )

    assert gap["response"] == (
        "Нет. По понедельникам доставка осуществляется с 12:00 до 16:00 и с 18:00 до 22:00."
    )
    assert nearest["response"] == "Ближайшее доступное время доставки: 30.11.2026 в 12:00."


@pytest.mark.asyncio
async def test_delivery_slots_for_relative_date_are_limited_to_that_date():
    dialog = object.__new__(OrderDialog)
    dialog._settings = DeliverySettingsSource()
    dialog._now = lambda: datetime(2026, 11, 30, 10, 0, tzinfo=ZoneInfo("Europe/Madrid"))
    result = await dialog._delivery_info(
        ActionOutcome(
            action="delivery_info",
            delivery_info_topic="available_slots",
            delivery_date=date(2026, 12, 1),
        )
    )
    assert "01.12.2026" in result["response"]
    assert "30.11.2026" not in result["response"]
