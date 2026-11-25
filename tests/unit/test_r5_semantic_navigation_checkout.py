from contextlib import asynccontextmanager
from unittest.mock import AsyncMock
from uuid import UUID

import pytest
from langgraph.checkpoint.memory import InMemorySaver

from app.agent.graph import build_agent_graph
from app.agent.service import AgentResponse, AgentService
from app.bot.handlers import _response_markup, global_navigation_markup
from app.menu.contracts import DishDetail, DishSummary, MenuSearchResult
from app.orders.contracts import ActionOutcome
from app.orders.dialog import OrderDialog
from app.orders.intent import INTENT_SYSTEM_PROMPT


DISH_ID = UUID("11111111-1111-1111-1111-111111111111")
DISH = DishDetail(
    dish_id=DISH_ID,
    name="Панна-котта",
    category="Десерты",
    dietary_tags=[],
    price_minor=700,
    currency="EUR",
    description="Сливочный десерт",
    ingredients=["сливки", "ваниль", "сахар"],
    allergens=["молоко"],
    available=True,
    image_path="dishes/panna_cotta.jpg",
)


class Menu:
    async def search_menu(self, query=None, category=None, dietary_tags=None):
        del category, dietary_tags
        items = []
        if query and ("панна" in query.casefold() or "котта" in query.casefold()):
            items = [
                DishSummary(
                    **DISH.model_dump(
                        exclude={
                            "description",
                            "ingredients",
                            "allergens",
                            "available",
                            "image_path",
                        }
                    )
                )
            ]
        return MenuSearchResult(items=items)

    async def get_dish(self, dish_id):
        assert dish_id == DISH_ID
        return DISH


@asynccontextmanager
async def menu_factory():
    yield Menu()


class Settings:
    pass


class SemanticExtractor:
    def __init__(self, mode: str, *, ingredient: str | None = None) -> None:
        self.mode = mode
        self.ingredient = ingredient
        self.messages: list[str] = []

    async def extract(self, message, context):
        self.messages.append(message)
        assert "dish_info" in context.allowed_actions
        return ActionOutcome(
            action="dish_info",
            items=[{"name": "панна-котта", "lookup_query": "панна-котта"}],
            dish_info_mode=self.mode,
            ingredient_query=self.ingredient,
        )


class RecordingExtractor:
    def __init__(self, outcome: ActionOutcome) -> None:
        self.outcome = outcome
        self.messages: list[str] = []
        self.contexts = []

    async def extract(self, message, context):
        self.messages.append(message)
        self.contexts.append(context)
        return self.outcome


def dialog(extractor) -> OrderDialog:
    return OrderDialog(menu_factory, Settings(), extractor)


@pytest.mark.parametrize(
    "message",
    [
        "Покажи панна-котту",
        "Плкажи панна-котту",
        "Покажи мне панна-котту",
        "Можно посмотреть карточку панна-котты?",
        "Хотел бы посмотреть, как выглядит панна-котта",
    ],
)
@pytest.mark.asyncio
async def test_semantic_card_formulations_use_authoritative_dish_without_cart_mutation(
    message: str,
) -> None:
    extractor = SemanticExtractor("card")
    service = AgentService(
        build_agent_graph(
            None, checkpointer=InMemorySaver(), order_dialog=dialog(extractor)
        ),
        persistence_required=True,
    )
    response = await service.handle_message_result(
        message, "semantic-card", update_id=1
    )
    assert response.catalog_open_dish_id == str(DISH_ID)
    assert response.last_referenced_dish_id == str(DISH_ID)
    assert response.error_code is None
    state = await service._graph.aget_state(  # type: ignore[attr-defined]
        {"configurable": {"thread_id": "semantic-card"}}
    )
    assert state.values.get("cart", []) == []
    assert extractor.messages == [message]


@pytest.mark.parametrize(
    ("mode", "ingredient", "expected"),
    [
        ("price", None, "7,00 EUR"),
        ("ingredients", None, "сливки, ваниль, сахар"),
        ("allergens", None, "молоко"),
        ("ingredient_presence", "чеснок", "не указан"),
    ],
)
@pytest.mark.asyncio
async def test_targeted_dish_answers_are_grounded_and_do_not_open_card(
    mode: str, ingredient: str | None, expected: str
) -> None:
    service = AgentService(
        build_agent_graph(
            None,
            checkpointer=InMemorySaver(),
            order_dialog=dialog(SemanticExtractor(mode, ingredient=ingredient)),
        ),
        persistence_required=True,
    )
    response = await service.handle_message_result(
        "Синтетический вопрос", f"info-{mode}", 1
    )
    assert expected in response.text
    assert response.catalog_open_dish_id is None
    assert response.error_code is None


@pytest.mark.asyncio
async def test_contextual_card_referent_is_backend_validated() -> None:
    class ReferentExtractor:
        async def extract(self, message, context):
            del message, context
            return ActionOutcome(action="referenced_dish_info", dish_info_mode="card")

    order = dialog(ReferentExtractor())
    route, proposal = await order.classify(
        {
            "user_message": "Покажи это блюдо",
            "order_stage": "idle",
            "last_referenced_dish_id": str(DISH_ID),
            "last_referenced_dish_name": DISH.name,
        }
    )
    result = await order.handle(
        {
            "user_message": "Покажи это блюдо",
            "order_stage": "idle",
            "last_referenced_dish_id": str(DISH_ID),
            "last_referenced_dish_name": DISH.name,
            "action_proposal": proposal,
        }
    )
    assert route == "order"
    assert result["catalog_open_dish_id"] == str(DISH_ID)


@pytest.mark.parametrize(
    ("stage", "value"),
    [
        ("collecting_name", "Иван Тестов"),
        ("collecting_phone", "+34 600 000 001"),
        ("collecting_address", "Calle Sintetica 10"),
        ("collecting_time", "30.11.2026 19:00"),
        ("collecting_edit_name", "Иван Тестов"),
        ("collecting_edit_phone", "+34 600 000 001"),
        ("collecting_edit_address", "Calle Sintetica 10"),
        ("collecting_edit_time", "30.11.2026 19:00"),
    ],
)
@pytest.mark.asyncio
async def test_suspended_contact_like_text_never_calls_llm_or_changes_checkout(
    stage: str, value: str
) -> None:
    extractor = AsyncMock()
    order = dialog(extractor)
    state = {
        "user_message": value,
        "order_stage": stage,
        "checkout_suspended": True,
        "checkout_return_stage": stage,
        "checkout_suspend_mode": "catalog",
        "contacts": {"customer_name": "Сохранено"},
    }
    route, proposal = await order.classify(state)
    result = await order.handle({**state, "action_proposal": proposal})
    assert route == "order"
    assert result["error_code"] == "order_clarification"
    assert "contacts" not in result
    assert "order_stage" not in result
    extractor.extract.assert_not_awaited()


@pytest.mark.asyncio
async def test_suspended_semantic_question_keeps_stage_contacts_and_suspension() -> (
    None
):
    extractor = SemanticExtractor("price")
    service = AgentService(
        build_agent_graph(
            None, checkpointer=InMemorySaver(), order_dialog=dialog(extractor)
        ),
        persistence_required=True,
    )
    config = {"configurable": {"thread_id": "suspended-semantic"}}
    await service._graph.aupdate_state(  # type: ignore[attr-defined]
        config,
        {
            "order_stage": "collecting_address",
            "checkout_suspended": True,
            "checkout_return_stage": "collecting_address",
            "checkout_suspend_mode": "catalog",
            "checkout_navigation_id": "session00001",
            "contacts": {"customer_name": "Тест", "phone": "+34600000001"},
            "draft_revision": 2,
        },
    )
    response = await service.handle_message_result(
        "Сколько стоит панна-котта?", "suspended-semantic", 10
    )
    state = await service._graph.aget_state(config)  # type: ignore[attr-defined]
    assert "7,00 EUR" in response.text
    assert state.values["order_stage"] == "collecting_address"
    assert state.values["checkout_suspended"] is True
    assert state.values["contacts"]["phone"] == "+34600000001"


@pytest.mark.parametrize(
    "message",
    [
        "Какие есть десерты?",
        "Хочу греческий салат.",
        "Посоветуй что-нибудь вкусное.",
        "Что у вас есть из горячего?",
        "Добавь две брускетты.",
        "Добавь 2 тирамису.",
        "Уберите тирамису из корзины.",
        "Убери 1 брускетту.",
        "Есть ли у вас блюда без мяса?",
        "Как выглядит панна-котта?",
        "Можно посмотреть карточку тирамису?",
        "Плкажи брускетту с томатами.",
        "Сколько стоит греческий салат?",
        "До скольких работает ресторан?",
    ],
)
@pytest.mark.asyncio
async def test_suspended_ordinary_restaurant_text_reaches_semantic_extractor(
    message: str,
) -> None:
    extractor = RecordingExtractor(ActionOutcome(action="browse_menu"))
    order = dialog(extractor)
    route, _ = await order.classify(
        {
            "user_message": message,
            "order_stage": "collecting_address",
            "checkout_suspended": True,
            "checkout_return_stage": "collecting_address",
            "checkout_suspend_mode": "catalog",
            "contacts": {"customer_name": "Сохранено"},
        }
    )
    assert route == "order"
    assert extractor.messages == [message]
    assert extractor.contexts[0].order_stage == "idle"


@pytest.mark.parametrize(
    "value",
    [
        "Иван Тестов",
        "+34 600 000 001",
        "600-000-001",
        "Calle Sintetica 10",
        "Calle Sintetica",
        "30.11.2026",
        "19:00",
        "test@example.invalid",
        "Добавьте тирамису, мой телефон +34 600 000 001",
    ],
)
@pytest.mark.parametrize(
    "stage",
    [
        "collecting_name",
        "collecting_phone",
        "collecting_address",
        "collecting_time",
        "collecting_edit_name",
        "collecting_edit_phone",
        "collecting_edit_address",
        "collecting_edit_time",
    ],
)
@pytest.mark.asyncio
async def test_suspended_detectable_pii_is_stage_independent_and_never_reaches_extractor(
    stage: str, value: str
) -> None:
    extractor = AsyncMock()
    order = dialog(extractor)
    route, proposal = await order.classify(
        {
            "user_message": value,
            "order_stage": stage,
            "checkout_suspended": True,
            "checkout_return_stage": stage,
            "contacts": {"customer_name": "Сохранено", "phone": "+34600000001"},
        }
    )
    assert route == "order"
    assert proposal is not None
    extractor.extract.assert_not_awaited()


@pytest.mark.asyncio
async def test_legacy_faq_suspend_mode_still_uses_semantic_routing() -> None:
    extractor = RecordingExtractor(
        ActionOutcome(
            action="dish_info",
            items=[{"name": "панна-котта", "lookup_query": "панна-котта"}],
            dish_info_mode="card",
        )
    )
    order = dialog(extractor)
    route, proposal = await order.classify(
        {
            "user_message": "Открой карточку панна-котты",
            "order_stage": "collecting_address",
            "checkout_suspended": True,
            "checkout_return_stage": "collecting_address",
            "checkout_suspend_mode": "faq",
        }
    )
    result = await order.handle(
        {
            "user_message": "Открой карточку панна-котты",
            "order_stage": "collecting_address",
            "checkout_suspended": True,
            "checkout_return_stage": "collecting_address",
            "checkout_suspend_mode": "faq",
            "action_proposal": proposal,
        }
    )
    assert route == "order"
    assert result["catalog_open_dish_id"] == str(DISH_ID)
    assert extractor.messages == ["Открой карточку панна-котты"]


@pytest.mark.asyncio
async def test_faq_suspension_question_uses_shared_semantic_extractor() -> None:
    extractor = RecordingExtractor(ActionOutcome(action="faq"))
    order = dialog(extractor)
    route, proposal = await order.classify(
        {
            "user_message": "До скольких работает ресторан?",
            "order_stage": "collecting_address",
            "checkout_suspended": True,
            "checkout_return_stage": "collecting_address",
            "checkout_suspend_mode": "faq",
        }
    )
    assert route == "faq"
    assert proposal is not None
    assert extractor.messages == ["До скольких работает ресторан?"]


@pytest.mark.asyncio
async def test_global_navigation_suspends_once_and_preserves_return_stage() -> None:
    order = dialog(None)
    active = {
        "user_message": "🍽 Меню",
        "order_stage": "collecting_address",
        "contacts": {"customer_name": "Тест", "phone": "+34600000001"},
    }
    _, proposal = await order.classify(active)
    first = await order.handle({**active, "action_proposal": proposal})
    assert first["checkout_just_suspended"] is True
    assert first["checkout_return_stage"] == "collecting_address"
    assert "приостановлено" in first["response"]
    suspended = {**active, **first, "user_message": "🛒 Корзина"}
    _, proposal = await order.classify(suspended)
    second = await order.handle({**suspended, "action_proposal": proposal})
    assert second["checkout_just_suspended"] is False
    assert "checkout_return_stage" not in second


def test_global_keyboard_has_two_persistent_commands() -> None:
    markup = global_navigation_markup()
    assert markup.is_persistent is True
    assert [button.text for button in markup.keyboard[0]] == ["🍽 Меню", "🛒 Корзина"]


def test_confirmed_new_order_button_respects_snapshot_limit() -> None:
    allowed = AgentResponse(
        text="ok",
        draft_revision=4,
        order_stage="confirmed",
        error_code=None,
        can_start_new_order=True,
    )
    blocked = AgentResponse(
        text="ok",
        draft_revision=4,
        order_stage="confirmed",
        error_code=None,
        can_start_new_order=False,
    )
    allowed_markup = _response_markup(allowed)
    assert allowed_markup.inline_keyboard[0][0].text == "Новый заказ"
    assert (
        allowed_markup.inline_keyboard[0][0].callback_data == "order:start_new_order:4"
    )
    assert _response_markup(blocked) is None


def test_new_order_callback_is_revision_and_stage_bound() -> None:
    order = dialog(None)
    current = {
        "callback_action": "start_new_order",
        "callback_revision": 4,
        "draft_revision": 4,
        "order_stage": "confirmed",
    }
    assert order._validate_callback(current) is None
    stale = order._validate_callback({**current, "callback_revision": 3})
    assert stale is not None
    assert stale["error_code"] == "stale_callback"


def test_production_semantic_prompt_declares_card_and_targeted_attributes() -> None:
    for token in ("card", "price", "ingredients", "allergens", "ingredient_presence"):
        assert token in INTENT_SYSTEM_PROMPT
    assert "конкретно названное блюдо" in INTENT_SYSTEM_PROMPT


@pytest.mark.asyncio
@pytest.mark.parametrize("callback_action", ["resume_checkout", "cancel_checkout"])
async def test_suspended_controls_remain_authoritative_after_privacy_guard_and_cart_mutation(
    callback_action: str,
) -> None:
    class MutationExtractor:
        def __init__(self) -> None:
            self.messages: list[str] = []

        async def extract(self, message, context):
            self.messages.append(message)
            assert context.order_stage == "idle"
            return ActionOutcome(
                action="add",
                items=[
                    {
                        "name": "панна-котта",
                        "lookup_query": "панна-котта",
                        "quantity": 2,
                    }
                ],
            )

    extractor = MutationExtractor()
    service = AgentService(
        build_agent_graph(
            None, checkpointer=InMemorySaver(), order_dialog=dialog(extractor)
        ),
        persistence_required=True,
    )
    conversation_id = f"suspended-controls-{callback_action}"
    config = {"configurable": {"thread_id": conversation_id}}
    await service._graph.aupdate_state(  # type: ignore[attr-defined]
        config,
        {
            "order_stage": "collecting_phone",
            "checkout_suspended": True,
            "checkout_return_stage": "collecting_phone",
            "checkout_navigation_id": "session00001",
            "contacts": {"customer_name": "Иван Тестов"},
            "cart": [{"dish_id": str(DISH_ID), "quantity": 1}],
            "draft_revision": 2,
        },
    )

    guarded = await service.handle_message_result(
        "+34 600 000 001", conversation_id, update_id=1
    )
    assert guarded.error_code == "order_clarification"
    mutated = await service.handle_message_result(
        "Добавь две панна-котты", conversation_id, update_id=2
    )
    replayed = await service.handle_message_result(
        "Добавь две панна-котты", conversation_id, update_id=2
    )
    assert mutated.draft_revision == 3
    assert replayed.draft_revision == 3
    assert extractor.messages == ["Добавь две панна-котты"]

    control = await service.handle_message_result(
        "",
        conversation_id,
        update_id=3,
        callback_action=callback_action,
        # Deliberately retain the pre-mutation UI revision: resume/cancel has
        # separate navigation authority and must not become stale from cart data.
        callback_revision=2,
        callback_confirmation_id="session00001",
    )
    state = await service._graph.aget_state(config)  # type: ignore[attr-defined]
    if callback_action == "resume_checkout":
        assert control.checkout_suspended is False
        assert control.order_stage == "collecting_phone"
        assert state.values["contacts"]["customer_name"] == "Иван Тестов"
    else:
        assert control.order_stage == "awaiting_checkout_cancel_confirmation"
        assert control.destructive_confirmation_id is not None
        assert state.values["checkout_suspended"] is True
    assert state.values["cart"] == [{"dish_id": str(DISH_ID), "quantity": 3}]


@pytest.mark.asyncio
async def test_stale_suspended_control_navigation_id_cannot_mutate_checkout() -> None:
    order = dialog(None)
    stale = order._validate_callback(
        {
            "callback_action": "resume_checkout",
            "callback_revision": 2,
            "callback_confirmation_id": "oldsession000",
            "draft_revision": 3,
            "order_stage": "collecting_phone",
            "checkout_suspended": True,
            "checkout_navigation_id": "session00001",
        }
    )
    assert stale is not None
    assert stale["error_code"] == "stale_callback"
