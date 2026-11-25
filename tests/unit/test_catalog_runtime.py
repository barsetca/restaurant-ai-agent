import asyncio
import logging
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch
from uuid import UUID

import pytest
from langgraph.checkpoint.memory import InMemorySaver
from telegram.error import TimedOut

from app.agent.graph import build_agent_graph
from app.agent.service import AgentService
from app.bot.catalog_runtime import _mutate_cart, run_catalog_update
from app.bot.catalog_delivery import (
    CatalogDeliveryOutcome,
    CatalogDeliveryResult,
)
from app.catalog_ui.callbacks import encode_callback
from app.catalog_ui.models import (
    CatalogAction,
    CatalogActionKind,
    CatalogMessageKind,
    CatalogScreen,
    CatalogUiState,
)
from app.catalog_ui.rendering import (
    RenderData,
    acknowledge_render,
    prepare_render,
    render_screen,
)
from app.menu.contracts import (
    BrowseMenuItem,
    BrowseMenuResult,
    CartInspection,
    CartLine,
    CartQuote,
    CategoryList,
    CategorySummary,
    DishDetail,
    DishSummary,
    InspectedCartItem,
    MenuSearchResult,
)
from app.orders.contracts import ActionOutcome
from app.orders.dialog import OrderDialog

DISH_ID = UUID("11111111-1111-1111-1111-111111111111")


@pytest.mark.asyncio
async def test_suspended_checkout_cart_mutation_preserves_contacts_and_stage() -> None:
    values = {
        "order_stage": "collecting_address",
        "checkout_suspended": True,
        "checkout_return_stage": "collecting_address",
        "checkout_suspend_mode": "catalog",
        "checkout_navigation_id": "session00001",
        "cart": [{"dish_id": str(DISH_ID), "quantity": 1}],
        "contacts": {
            "customer_name": "Иван Тестов",
            "phone": "+34600000001",
        },
        "quote_snapshot": {"fingerprint": "stale"},
        "draft_revision": 7,
    }
    updated, business, _ = await _mutate_cart(
        FakeMenu(),
        values,
        CatalogAction(kind=CatalogActionKind.INCREMENT, target=str(DISH_ID)),
    )
    assert updated["cart"][0]["quantity"] == 2
    assert business["draft_revision"] == 8
    assert business["quote_snapshot"] is None
    assert business["order_stage"] == "collecting_address"
    assert updated["contacts"] == values["contacts"]
    assert updated["checkout_navigation_id"] == "session00001"


class FakeMenu:
    available = True

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        return None

    async def inspect_cart(self, items):
        return CartInspection(
            items=[
                InspectedCartItem(
                    dish_id=item.dish_id,
                    name="Суп",
                    quantity=item.quantity,
                    unit_price_minor=1000,
                    line_total_minor=1000 * item.quantity,
                    available=self.available,
                    missing=False,
                )
                for item in items
            ],
            available_subtotal_minor=sum(1000 * item.quantity for item in items),
            has_unavailable_items=bool(items) and not self.available,
        )

    async def list_categories(self):
        return CategoryList(
            categories=[
                CategorySummary(id="soups", name="Супы", available_dish_count=1)
            ]
        )

    async def search_menu(self, query=None, category=None, dietary_tags=None):
        del query, category, dietary_tags
        return MenuSearchResult(
            items=[
                DishSummary(
                    dish_id=DISH_ID,
                    name="Суп",
                    category="Супы",
                    dietary_tags=[],
                    price_minor=1000,
                    currency="EUR",
                )
            ]
        )

    async def browse_menu(self, category, offset=0, limit=5):
        return BrowseMenuResult(
            category=category,
            items=[
                BrowseMenuItem(
                    dish_id=DISH_ID,
                    name="Суп",
                    price_minor=1000,
                    currency="EUR",
                )
            ][offset : offset + limit],
            offset=offset,
            limit=limit,
            has_more=False,
        )

    async def get_dish(self, dish_id):
        return DishDetail(
            dish_id=dish_id,
            name="Суп",
            category="Супы",
            dietary_tags=[],
            price_minor=1000,
            currency="EUR",
            description="Описание",
            ingredients=["вода"],
            allergens=[],
            available=self.available,
        )

    async def calculate_cart(self, items):
        lines = [
            CartLine(
                dish_id=item.dish_id,
                name="Суп",
                quantity=item.quantity,
                unit_price_minor=1000,
                line_total_minor=1000 * item.quantity,
            )
            for item in items
        ]
        return CartQuote(
            items=lines,
            subtotal_minor=sum(line.line_total_minor for line in lines),
        )


def active_detail(*, revision: int = 7, message_id: int = 42):
    state = CatalogUiState(
        active_screen=CatalogScreen.DISH_DETAIL,
        requested_screen=CatalogScreen.DISH_DETAIL,
        category_id="Супы",
        selected_dish_id=str(DISH_ID),
    )
    rendered = render_screen(
        state,
        RenderData(
            dish=DishDetail(
                dish_id=DISH_ID,
                name="Суп",
                category="Супы",
                dietary_tags=[],
                price_minor=1000,
                currency="EUR",
                description="Описание",
                ingredients=[],
                allergens=[],
                available=True,
            )
        ),
    )
    return acknowledge_render(
        prepare_render(state, rendered, token="token001", draft_revision=revision),
        token="token001",
        message_id=message_id,
    )


def active_cart(*, revision: int = 7, message_id: int = 42):
    state = CatalogUiState(
        active_screen=CatalogScreen.CART,
        requested_screen=CatalogScreen.CART,
    )
    cart = CartInspection(
        items=[
            InspectedCartItem(
                dish_id=DISH_ID,
                name="Суп",
                quantity=2,
                unit_price_minor=1000,
                line_total_minor=2000,
                available=True,
                missing=False,
            )
        ],
        available_subtotal_minor=2000,
        has_unavailable_items=False,
    )
    quote = CartQuote(
        items=[
            CartLine(
                dish_id=DISH_ID,
                name="Суп",
                quantity=2,
                unit_price_minor=1000,
                line_total_minor=2000,
            )
        ],
        subtotal_minor=2000,
    )
    rendered = render_screen(state, RenderData(cart=cart, cart_quote=quote))
    return acknowledge_render(
        prepare_render(state, rendered, token="token010", draft_revision=revision),
        token="token010",
        message_id=message_id,
    )


def payload_for(state: CatalogUiState, kind: CatalogActionKind) -> str:
    index = next(
        i for i, action in enumerate(state.active_actions) if action.kind is kind
    )
    return encode_callback(state.active_token or "", index)


def runtime():
    graph = build_agent_graph(None, checkpointer=InMemorySaver())
    return graph, AgentService(graph, persistence_required=True)


async def test_fresh_thread_first_catalog_mutation_works_without_text_warmup() -> None:
    graph, service = runtime()
    thread_id = "fresh-thread-without-checkpoint"
    config = {"configurable": {"thread_id": thread_id}}
    bot = SimpleNamespace(
        send_message=AsyncMock(return_value=SimpleNamespace(message_id=42)),
        edit_message_text=AsyncMock(return_value=SimpleNamespace(message_id=42)),
    )

    assert (
        await run_catalog_update(
            service=service,
            menu_factory=FakeMenu,
            bot=bot,
            chat_id=1,
            conversation_id=thread_id,
            update_id=1,
            recovery=True,
        )
        == "delivered"
    )
    assert (await graph.aget_state(config)).values["draft_revision"] == 0
    for update_id, action_kind in enumerate(
        (
            CatalogActionKind.OPEN_CATEGORIES,
            CatalogActionKind.OPEN_CATEGORY,
            CatalogActionKind.OPEN_DISH,
        ),
        start=2,
    ):
        ui = CatalogUiState.from_checkpoint(
            (await graph.aget_state(config)).values["catalog_ui"]
        )
        assert (
            await run_catalog_update(
                service=service,
                menu_factory=FakeMenu,
                bot=bot,
                chat_id=1,
                conversation_id=thread_id,
                update_id=update_id,
                payload=payload_for(ui, action_kind),
                callback_message_id=42,
            )
            == "delivered"
        )
        assert (await graph.aget_state(config)).values["draft_revision"] == 0

    detail = CatalogUiState.from_checkpoint(
        (await graph.aget_state(config)).values["catalog_ui"]
    )
    assert (
        await run_catalog_update(
            service=service,
            menu_factory=FakeMenu,
            bot=bot,
            chat_id=1,
            conversation_id=thread_id,
            update_id=5,
            payload=payload_for(detail, CatalogActionKind.INCREMENT),
            callback_message_id=42,
        )
        == "delivered"
    )
    values = (await graph.aget_state(config)).values
    assert values["cart"] == [{"dish_id": str(DISH_ID), "quantity": 1}]
    assert values["draft_revision"] == 1


async def test_first_mutation_after_service_restart_uses_persisted_initial_revision() -> (
    None
):
    graph, service = runtime()
    thread_id = "fresh-restart-before-first-mutation"
    config = {"configurable": {"thread_id": thread_id}}
    bot = SimpleNamespace(
        send_message=AsyncMock(return_value=SimpleNamespace(message_id=42)),
        edit_message_text=AsyncMock(return_value=SimpleNamespace(message_id=42)),
    )
    assert (
        await run_catalog_update(
            service=service,
            menu_factory=FakeMenu,
            bot=bot,
            chat_id=1,
            conversation_id=thread_id,
            update_id=1,
            recovery=True,
            recovery_screen=CatalogScreen.DISH_DETAIL,
            recovery_dish_id=DISH_ID,
        )
        == "delivered"
    )
    ui = CatalogUiState.from_checkpoint(
        (await graph.aget_state(config)).values["catalog_ui"]
    )
    restarted = AgentService(graph, persistence_required=True)
    assert (
        await run_catalog_update(
            service=restarted,
            menu_factory=FakeMenu,
            bot=bot,
            chat_id=1,
            conversation_id=thread_id,
            update_id=2,
            payload=payload_for(ui, CatalogActionKind.INCREMENT),
            callback_message_id=42,
        )
        == "delivered"
    )
    assert (await graph.aget_state(config)).values["cart"] == [
        {"dish_id": str(DISH_ID), "quantity": 1}
    ]


async def test_text_and_button_mutations_share_one_fresh_cart_state() -> None:
    class AddExtractor:
        async def extract(self, message, context):
            del message, context
            return ActionOutcome(action="add", items=[{"name": "Суп", "quantity": 1}])

    order = OrderDialog(FakeMenu, object(), AddExtractor())
    graph = build_agent_graph(None, checkpointer=InMemorySaver(), order_dialog=order)
    service = AgentService(graph, persistence_required=True)
    thread_id = "fresh-alternating-mutations"
    config = {"configurable": {"thread_id": thread_id}}
    bot = SimpleNamespace(
        send_message=AsyncMock(return_value=SimpleNamespace(message_id=42)),
        edit_message_text=AsyncMock(return_value=SimpleNamespace(message_id=42)),
    )
    assert (
        await run_catalog_update(
            service=service,
            menu_factory=FakeMenu,
            bot=bot,
            chat_id=1,
            conversation_id=thread_id,
            update_id=1,
            recovery=True,
            recovery_screen=CatalogScreen.DISH_DETAIL,
            recovery_dish_id=DISH_ID,
        )
        == "delivered"
    )
    ui = CatalogUiState.from_checkpoint(
        (await graph.aget_state(config)).values["catalog_ui"]
    )
    assert (
        await run_catalog_update(
            service=service,
            menu_factory=FakeMenu,
            bot=bot,
            chat_id=1,
            conversation_id=thread_id,
            update_id=2,
            payload=payload_for(ui, CatalogActionKind.INCREMENT),
            callback_message_id=42,
        )
        == "delivered"
    )
    await service.handle_message_result("Добавь ещё одну порцию супа", thread_id, 3)
    assert (await graph.aget_state(config)).values["cart"] == [
        {"dish_id": str(DISH_ID), "quantity": 2}
    ]
    assert (
        await run_catalog_update(
            service=service,
            menu_factory=FakeMenu,
            bot=bot,
            chat_id=1,
            conversation_id=thread_id,
            update_id=4,
            recovery=True,
            recovery_screen=CatalogScreen.DISH_DETAIL,
            recovery_dish_id=DISH_ID,
        )
        == "delivered"
    )
    refreshed = CatalogUiState.from_checkpoint(
        (await graph.aget_state(config)).values["catalog_ui"]
    )
    assert (
        await run_catalog_update(
            service=service,
            menu_factory=FakeMenu,
            bot=bot,
            chat_id=1,
            conversation_id=thread_id,
            update_id=5,
            payload=payload_for(refreshed, CatalogActionKind.DECREMENT),
            callback_message_id=42,
        )
        == "delivered"
    )
    assert (await graph.aget_state(config)).values["cart"] == [
        {"dish_id": str(DISH_ID), "quantity": 1}
    ]


async def test_fresh_thread_plus_plus_minus_minus_reaches_empty_cart() -> None:
    graph, service = runtime()
    thread_id = "fresh-sequence-thread"
    config = {"configurable": {"thread_id": thread_id}}
    bot = SimpleNamespace(
        send_message=AsyncMock(return_value=SimpleNamespace(message_id=42)),
        edit_message_text=AsyncMock(return_value=SimpleNamespace(message_id=42)),
    )
    assert (
        await run_catalog_update(
            service=service,
            menu_factory=FakeMenu,
            bot=bot,
            chat_id=1,
            conversation_id=thread_id,
            update_id=1,
            recovery=True,
            recovery_screen=CatalogScreen.DISH_DETAIL,
            recovery_dish_id=DISH_ID,
        )
        == "delivered"
    )
    expected = (1, 2, 1, 0)
    for update_id, (kind, quantity) in enumerate(
        zip(
            (
                CatalogActionKind.INCREMENT,
                CatalogActionKind.INCREMENT,
                CatalogActionKind.DECREMENT,
                CatalogActionKind.DECREMENT,
            ),
            expected,
            strict=True,
        ),
        start=2,
    ):
        ui = CatalogUiState.from_checkpoint(
            (await graph.aget_state(config)).values["catalog_ui"]
        )
        assert (
            await run_catalog_update(
                service=service,
                menu_factory=FakeMenu,
                bot=bot,
                chat_id=1,
                conversation_id=thread_id,
                update_id=update_id,
                payload=payload_for(ui, kind),
                callback_message_id=42,
            )
            == "delivered"
        )
        cart = (await graph.aget_state(config)).values.get("cart", [])
        assert sum(item["quantity"] for item in cart) == quantity


@pytest.mark.parametrize(
    ("media_name", "expected_kind"),
    [
        ("dishes/fresh.jpg", CatalogMessageKind.PHOTO),
        ("dishes/fresh.png", CatalogMessageKind.PHOTO),
        (None, CatalogMessageKind.TEXT),
        ("dishes/missing.jpg", CatalogMessageKind.TEXT),
    ],
)
async def test_fresh_detail_media_variants_allow_first_mutation(
    media_name: str | None,
    expected_kind: CatalogMessageKind,
) -> None:
    class MediaMenu(FakeMenu):
        async def get_dish(self, dish_id):
            detail = await super().get_dish(dish_id)
            return detail.model_copy(update={"image_path": media_name})

    graph, service = runtime()
    thread_id = f"fresh-media-{expected_kind.value}-{media_name}"
    config = {"configurable": {"thread_id": thread_id}}
    bot = SimpleNamespace(
        send_message=AsyncMock(return_value=SimpleNamespace(message_id=42)),
        send_photo=AsyncMock(return_value=SimpleNamespace(message_id=42)),
        edit_message_text=AsyncMock(return_value=SimpleNamespace(message_id=42)),
        edit_message_caption=AsyncMock(return_value=SimpleNamespace(message_id=42)),
    )
    resolved = (
        SimpleNamespace(reference=media_name, content=b"synthetic-image")
        if expected_kind is CatalogMessageKind.PHOTO
        else None
    )
    with patch(
        "app.bot.catalog_delivery.resolve_catalog_media",
        new=AsyncMock(return_value=resolved),
    ):
        assert (
            await run_catalog_update(
                service=service,
                menu_factory=MediaMenu,
                bot=bot,
                chat_id=1,
                conversation_id=thread_id,
                update_id=1,
                recovery=True,
                recovery_screen=CatalogScreen.DISH_DETAIL,
                recovery_dish_id=DISH_ID,
            )
            == "delivered"
        )
    values = (await graph.aget_state(config)).values
    ui = CatalogUiState.from_checkpoint(values["catalog_ui"])
    assert values["draft_revision"] == 0
    assert ui.active_message_kind is expected_kind
    mutation = next(
        action
        for action in ui.active_actions
        if action.kind is CatalogActionKind.INCREMENT
    )
    assert mutation.draft_revision == 0
    with patch(
        "app.bot.catalog_delivery.resolve_catalog_media",
        new=AsyncMock(return_value=resolved),
    ):
        assert (
            await run_catalog_update(
                service=service,
                menu_factory=MediaMenu,
                bot=bot,
                chat_id=1,
                conversation_id=thread_id,
                update_id=2,
                payload=payload_for(ui, CatalogActionKind.INCREMENT),
                callback_message_id=42,
            )
            == "delivered"
        )
    assert (await graph.aget_state(config)).values["cart"] == [
        {"dish_id": str(DISH_ID), "quantity": 1}
    ]


async def test_stale_reason_is_bounded_and_contains_no_identifiers(
    caplog: pytest.LogCaptureFixture,
) -> None:
    graph, service = runtime()
    thread_id = "telegram:v1:" + "f" * 64
    config = {"configurable": {"thread_id": thread_id}}
    active = active_detail(revision=3, message_id=42)
    await graph.aupdate_state(
        config,
        {"catalog_ui": active.to_checkpoint(), "draft_revision": 3, "cart": []},
    )
    caplog.set_level(logging.INFO, logger="app.bot.catalog_runtime")
    assert (
        await run_catalog_update(
            service=service,
            menu_factory=FakeMenu,
            bot=SimpleNamespace(),
            chat_id=999999999,
            conversation_id=thread_id,
            update_id=1,
            payload=payload_for(active, CatalogActionKind.INCREMENT),
            callback_message_id=41,
        )
        == "stale"
    )
    reason_records = [
        record
        for record in caplog.records
        if getattr(record, "operation", None) == "catalog_stale_reason"
    ]
    assert [getattr(record, "stale_reason", None) for record in reason_records] == [
        "active_message_mismatch"
    ]
    assert thread_id not in caplog.text
    assert "999999999" not in caplog.text


async def test_recovery_prepare_ack_and_duplicate_delivery_protection() -> None:
    graph, service = runtime()
    config = {"configurable": {"thread_id": "thread"}}
    await graph.aupdate_state(
        config,
        {
            "cart": [],
            "contacts": {"name": "Synthetic"},
            "draft_revision": 7,
            "quote_snapshot": {"total_minor": 1000},
        },
    )
    bot = SimpleNamespace(
        send_message=AsyncMock(return_value=SimpleNamespace(message_id=42)),
        edit_message_text=AsyncMock(return_value=SimpleNamespace(message_id=42)),
    )
    args = dict(
        service=service,
        menu_factory=FakeMenu,
        bot=bot,
        chat_id=1,
        conversation_id="thread",
        update_id=10,
        recovery=True,
    )
    assert await run_catalog_update(**args) == "delivered"
    assert await run_catalog_update(**args) == "replay"
    assert bot.send_message.await_count == 1
    assert bot.edit_message_text.await_count == 0
    values = (await graph.aget_state(config)).values
    ui = CatalogUiState.from_checkpoint(values["catalog_ui"])
    assert ui.active_screen is CatalogScreen.HOME
    assert ui.pending_render is None and ui.active_message_id == 42
    assert values["cart"] == []
    assert values["contacts"] == {"name": "Synthetic"}
    assert values["draft_revision"] == 7
    assert values["quote_snapshot"] == {"total_minor": 1000}
    assert values["catalog_transition"] is None

    payload = ui.pending_render
    assert payload is None
    open_categories = ui.active_actions.index(
        next(action for action in ui.active_actions if action.kind == "open_categories")
    )
    callback_data = f"cat:1:{ui.active_token}:{open_categories}"
    assert (
        await run_catalog_update(
            service=service,
            menu_factory=FakeMenu,
            bot=bot,
            chat_id=1,
            conversation_id="thread",
            update_id=11,
            payload=callback_data,
            callback_message_id=42,
        )
        == "delivered"
    )
    updated = CatalogUiState.from_checkpoint(
        (await graph.aget_state(config)).values["catalog_ui"]
    )
    assert updated.active_screen is CatalogScreen.CATEGORIES
    assert bot.edit_message_text.await_count == 1


async def test_timeout_keeps_pending_without_acknowledgement() -> None:
    graph, service = runtime()
    bot = SimpleNamespace(
        send_message=AsyncMock(side_effect=TimedOut("synthetic")),
        edit_message_text=AsyncMock(),
    )
    assert (
        await run_catalog_update(
            service=service,
            menu_factory=FakeMenu,
            bot=bot,
            chat_id=1,
            conversation_id="timeout-thread",
            update_id=20,
            recovery=True,
        )
        == "unknown"
    )
    values = (
        await graph.aget_state({"configurable": {"thread_id": "timeout-thread"}})
    ).values
    ui = CatalogUiState.from_checkpoint(values["catalog_ui"])
    assert ui.pending_render is not None
    assert ui.active_token is None


async def test_explicit_menu_recovery_sends_new_home_instead_of_editing_old_ui() -> (
    None
):
    graph, service = runtime()
    config = {"configurable": {"thread_id": "deleted-history-thread"}}
    previous = CatalogUiState(
        active_message_id=777,
        active_token="oldtoken1",
    )
    await graph.aupdate_state(
        config,
        {
            "catalog_ui": previous.to_checkpoint(),
            "cart": [],
            "contacts": {"name": "Synthetic"},
            "draft_revision": 8,
        },
    )
    bot = SimpleNamespace(
        send_message=AsyncMock(return_value=SimpleNamespace(message_id=778)),
        edit_message_text=AsyncMock(return_value=SimpleNamespace(message_id=777)),
    )
    assert (
        await run_catalog_update(
            service=service,
            menu_factory=FakeMenu,
            bot=bot,
            chat_id=1,
            conversation_id="deleted-history-thread",
            update_id=40,
            recovery=True,
        )
        == "delivered"
    )
    bot.send_message.assert_awaited_once()
    bot.edit_message_text.assert_not_awaited()
    ui = CatalogUiState.from_checkpoint(
        (await graph.aget_state(config)).values["catalog_ui"]
    )
    assert ui.active_screen is CatalogScreen.HOME
    assert ui.active_message_id == 778
    assert ui.active_token != "oldtoken1"


async def test_checkpoint_failures_bound_telegram_delivery() -> None:
    graph, service = runtime()
    bot = SimpleNamespace(
        send_message=AsyncMock(return_value=SimpleNamespace(message_id=50)),
        edit_message_text=AsyncMock(),
    )
    original_commit = service.commit_catalog_unlocked
    service.commit_catalog_unlocked = AsyncMock(side_effect=RuntimeError("checkpoint"))
    with pytest.raises(RuntimeError, match="checkpoint"):
        await run_catalog_update(
            service=service,
            menu_factory=FakeMenu,
            bot=bot,
            chat_id=1,
            conversation_id="before-failure",
            update_id=30,
            recovery=True,
        )
    bot.send_message.assert_not_awaited()

    service.commit_catalog_unlocked = original_commit
    service.acknowledge_catalog_unlocked = AsyncMock(
        side_effect=RuntimeError("ack checkpoint")
    )
    with pytest.raises(RuntimeError, match="ack checkpoint"):
        await run_catalog_update(
            service=service,
            menu_factory=FakeMenu,
            bot=bot,
            chat_id=1,
            conversation_id="after-failure",
            update_id=31,
            recovery=True,
        )
    assert bot.send_message.await_count == 1
    ui = CatalogUiState.from_checkpoint(
        (
            await graph.aget_state({"configurable": {"thread_id": "after-failure"}})
        ).values["catalog_ui"]
    )
    assert ui.pending_render is not None and ui.active_token is None


async def test_replacement_cleanup_runs_after_durable_ack() -> None:
    graph, service = runtime()
    config = {"configurable": {"thread_id": "cleanup-order"}}
    await graph.aupdate_state(
        config,
        {"catalog_ui": active_detail(message_id=42).to_checkpoint(), "cart": []},
    )
    events: list[str] = []
    original_ack = service.acknowledge_catalog_unlocked

    async def tracked_ack(*args, **kwargs):
        events.append("ack")
        return await original_ack(*args, **kwargs)

    async def tracked_delete(**kwargs):
        assert kwargs["message_id"] == 42
        events.append("delete")

    service.acknowledge_catalog_unlocked = AsyncMock(side_effect=tracked_ack)
    bot = SimpleNamespace(
        delete_message=AsyncMock(side_effect=tracked_delete),
        edit_message_reply_markup=AsyncMock(),
    )
    delivered = CatalogDeliveryResult(
        CatalogDeliveryOutcome.SUCCESS,
        message_id=99,
        operation="send_photo",
        message_kind=CatalogMessageKind.PHOTO,
        media_path="dishes/dish.jpg",
        replaced_message=True,
    )
    with patch(
        "app.bot.catalog_runtime.deliver_catalog_screen",
        new=AsyncMock(return_value=delivered),
    ):
        assert (
            await run_catalog_update(
                service=service,
                menu_factory=FakeMenu,
                bot=bot,
                chat_id=1,
                conversation_id="cleanup-order",
                update_id=32,
                recovery=True,
            )
            == "delivered"
        )
    assert events == ["ack", "delete"]
    bot.edit_message_reply_markup.assert_not_awaited()
    ui = CatalogUiState.from_checkpoint(
        (await graph.aget_state(config)).values["catalog_ui"]
    )
    assert (
        ui.active_message_id,
        ui.active_message_kind.value,
        ui.active_media_path,
    ) == (
        99,
        "photo",
        "dishes/dish.jpg",
    )


async def test_cleanup_is_skipped_for_failed_delivery_and_ack_failure() -> None:
    for suffix, delivery in (
        ("failure", CatalogDeliveryResult(CatalogDeliveryOutcome.DEFINITIVE_REJECTION)),
        ("ambiguous", CatalogDeliveryResult(CatalogDeliveryOutcome.UNKNOWN)),
    ):
        graph, service = runtime()
        await graph.aupdate_state(
            {"configurable": {"thread_id": f"cleanup-{suffix}"}},
            {"catalog_ui": active_detail(message_id=42).to_checkpoint(), "cart": []},
        )
        bot = SimpleNamespace(
            delete_message=AsyncMock(), edit_message_reply_markup=AsyncMock()
        )
        with patch(
            "app.bot.catalog_runtime.deliver_catalog_screen",
            new=AsyncMock(return_value=delivery),
        ):
            assert (
                await run_catalog_update(
                    service=service,
                    menu_factory=FakeMenu,
                    bot=bot,
                    chat_id=1,
                    conversation_id=f"cleanup-{suffix}",
                    update_id=33,
                    recovery=True,
                )
                == "unknown"
            )
        bot.delete_message.assert_not_awaited()
        bot.edit_message_reply_markup.assert_not_awaited()

    graph, service = runtime()
    await graph.aupdate_state(
        {"configurable": {"thread_id": "cleanup-ack-failure"}},
        {"catalog_ui": active_detail(message_id=42).to_checkpoint(), "cart": []},
    )
    service.acknowledge_catalog_unlocked = AsyncMock(side_effect=RuntimeError("ack"))
    bot = SimpleNamespace(
        delete_message=AsyncMock(), edit_message_reply_markup=AsyncMock()
    )
    delivered = CatalogDeliveryResult(
        CatalogDeliveryOutcome.SUCCESS,
        message_id=99,
        operation="send",
        replaced_message=True,
    )
    with patch(
        "app.bot.catalog_runtime.deliver_catalog_screen",
        new=AsyncMock(return_value=delivered),
    ):
        with pytest.raises(RuntimeError, match="ack"):
            await run_catalog_update(
                service=service,
                menu_factory=FakeMenu,
                bot=bot,
                chat_id=1,
                conversation_id="cleanup-ack-failure",
                update_id=34,
                recovery=True,
            )
    bot.delete_message.assert_not_awaited()
    bot.edit_message_reply_markup.assert_not_awaited()


async def test_delete_failure_removes_markup_and_does_not_rollback_ack() -> None:
    graph, service = runtime()
    config = {"configurable": {"thread_id": "cleanup-delete-failure"}}
    await graph.aupdate_state(
        config,
        {"catalog_ui": active_detail(message_id=42).to_checkpoint(), "cart": []},
    )
    bot = SimpleNamespace(
        delete_message=AsyncMock(side_effect=RuntimeError("delete")),
        edit_message_reply_markup=AsyncMock(side_effect=RuntimeError("markup")),
    )
    delivered = CatalogDeliveryResult(
        CatalogDeliveryOutcome.SUCCESS,
        message_id=99,
        operation="send",
        replaced_message=True,
    )
    with patch(
        "app.bot.catalog_runtime.deliver_catalog_screen",
        new=AsyncMock(return_value=delivered),
    ):
        assert (
            await run_catalog_update(
                service=service,
                menu_factory=FakeMenu,
                bot=bot,
                chat_id=1,
                conversation_id="cleanup-delete-failure",
                update_id=35,
                recovery=True,
            )
            == "delivered"
        )
    bot.delete_message.assert_awaited_once_with(chat_id=1, message_id=42)
    bot.edit_message_reply_markup.assert_awaited_once_with(
        chat_id=1, message_id=42, reply_markup=None
    )
    ui = CatalogUiState.from_checkpoint(
        (await graph.aget_state(config)).values["catalog_ui"]
    )
    assert ui.active_message_id == 99


@pytest.mark.parametrize(("old_message_id", "new_message_id"), [(42, 42), (None, 99)])
async def test_cleanup_skips_same_or_absent_old_message(
    old_message_id: int | None, new_message_id: int
) -> None:
    graph, service = runtime()
    thread_id = f"cleanup-skip-{old_message_id}"
    state = active_detail(message_id=old_message_id or 42)
    if old_message_id is None:
        state = state.model_copy(update={"active_message_id": None})
    await graph.aupdate_state(
        {"configurable": {"thread_id": thread_id}},
        {"catalog_ui": state.to_checkpoint(), "cart": []},
    )
    bot = SimpleNamespace(
        delete_message=AsyncMock(), edit_message_reply_markup=AsyncMock()
    )
    delivered = CatalogDeliveryResult(
        CatalogDeliveryOutcome.SUCCESS,
        message_id=new_message_id,
        operation="send",
        replaced_message=True,
    )
    with patch(
        "app.bot.catalog_runtime.deliver_catalog_screen",
        new=AsyncMock(return_value=delivered),
    ):
        assert (
            await run_catalog_update(
                service=service,
                menu_factory=FakeMenu,
                bot=bot,
                chat_id=1,
                conversation_id=thread_id,
                update_id=36,
                recovery=True,
            )
            == "delivered"
        )
    bot.delete_message.assert_not_awaited()
    bot.edit_message_reply_markup.assert_not_awaited()


async def test_photo_to_text_cleanup_targets_only_previous_catalog_photo() -> None:
    graph, service = runtime()
    thread_id = "cleanup-photo-to-text"
    state = active_detail(message_id=42).model_copy(
        update={
            "active_message_kind": CatalogMessageKind.PHOTO,
            "active_media_path": "dishes/old.jpg",
        }
    )
    await graph.aupdate_state(
        {"configurable": {"thread_id": thread_id}},
        {"catalog_ui": state.to_checkpoint(), "cart": []},
    )
    bot = SimpleNamespace(
        delete_message=AsyncMock(), edit_message_reply_markup=AsyncMock()
    )
    delivered = CatalogDeliveryResult(
        CatalogDeliveryOutcome.SUCCESS,
        message_id=99,
        operation="send",
        message_kind=CatalogMessageKind.TEXT,
        replaced_message=True,
    )
    with patch(
        "app.bot.catalog_runtime.deliver_catalog_screen",
        new=AsyncMock(return_value=delivered),
    ):
        assert (
            await run_catalog_update(
                service=service,
                menu_factory=FakeMenu,
                bot=bot,
                chat_id=1,
                conversation_id=thread_id,
                update_id=37,
                recovery=True,
            )
            == "delivered"
        )
    bot.delete_message.assert_awaited_once_with(chat_id=1, message_id=42)
    ui = CatalogUiState.from_checkpoint(
        (await graph.aget_state({"configurable": {"thread_id": thread_id}})).values[
            "catalog_ui"
        ]
    )
    assert ui.active_message_kind is CatalogMessageKind.TEXT
    assert ui.active_media_path is None


async def test_increment_is_atomic_replayed_and_revision_bound() -> None:
    class TrackingMenu(FakeMenu):
        sessions = 0
        get_dish_calls = 0

        async def __aenter__(self):
            type(self).sessions += 1
            return await super().__aenter__()

        async def get_dish(self, dish_id):
            type(self).get_dish_calls += 1
            return await super().get_dish(dish_id)

    graph, service = runtime()
    config = {"configurable": {"thread_id": "mutation-thread"}}
    active = active_detail()
    await graph.aupdate_state(
        config,
        {
            "catalog_ui": active.to_checkpoint(),
            "cart": [{"dish_id": str(DISH_ID), "quantity": 1}],
            "contacts": {"customer_name": "Synthetic"},
            "quote_snapshot": {"synthetic": True},
            "draft_revision": 7,
            "order_stage": "idle",
        },
    )
    bot = SimpleNamespace(
        send_message=AsyncMock(),
        edit_message_text=AsyncMock(return_value=SimpleNamespace(message_id=42)),
    )
    payload = payload_for(active, CatalogActionKind.INCREMENT)
    args = dict(
        service=service,
        menu_factory=TrackingMenu,
        bot=bot,
        chat_id=1,
        conversation_id="mutation-thread",
        update_id=50,
        payload=payload,
        callback_message_id=42,
    )
    assert await run_catalog_update(**args) == "delivered"
    assert await run_catalog_update(**args) == "replay"
    values = (await graph.aget_state(config)).values
    assert values["cart"] == [{"dish_id": str(DISH_ID), "quantity": 2}]
    assert values["draft_revision"] == 8
    assert values["quote_snapshot"] is None
    assert values["contacts"] == {"customer_name": "Synthetic"}
    assert bot.edit_message_text.await_count == 1
    assert TrackingMenu.sessions == 1
    assert TrackingMenu.get_dish_calls == 1
    assert await run_catalog_update(**{**args, "update_id": 51}) == "stale"


async def test_category_pagination_uses_one_session_and_one_category_read() -> None:
    class TrackingMenu(FakeMenu):
        sessions = 0
        category_reads = 0

        async def __aenter__(self):
            type(self).sessions += 1
            return await super().__aenter__()

        async def list_categories(self):
            type(self).category_reads += 1
            return CategoryList(
                categories=[
                    CategorySummary(
                        id=f"category-{index}",
                        name=f"Категория {index}",
                        available_dish_count=1,
                    )
                    for index in range(15)
                ]
            )

    state = CatalogUiState(
        active_screen=CatalogScreen.CATEGORIES,
        requested_screen=CatalogScreen.CATEGORIES,
    )
    rendered = render_screen(
        state,
        RenderData(categories=await TrackingMenu().list_categories()),
    )
    active = acknowledge_render(
        prepare_render(state, rendered, token="token001", draft_revision=3),
        token="token001",
        message_id=42,
    )
    TrackingMenu.category_reads = 0
    graph, service = runtime()
    config = {"configurable": {"thread_id": "category-page-single-read"}}
    await graph.aupdate_state(
        config,
        {"catalog_ui": active.to_checkpoint(), "cart": [], "draft_revision": 3},
    )
    bot = SimpleNamespace(
        send_message=AsyncMock(),
        edit_message_text=AsyncMock(return_value=SimpleNamespace(message_id=42)),
    )

    assert (
        await run_catalog_update(
            service=service,
            menu_factory=TrackingMenu,
            bot=bot,
            chat_id=1,
            conversation_id="category-page-single-read",
            update_id=53,
            payload=payload_for(active, CatalogActionKind.NEXT_PAGE),
            callback_message_id=42,
        )
        == "delivered"
    )
    assert TrackingMenu.sessions == 1
    assert TrackingMenu.category_reads == 1
    updated = CatalogUiState.from_checkpoint(
        (await graph.aget_state(config)).values["catalog_ui"]
    )
    assert updated.categories_offset == 10


async def test_quantity_button_is_revision_bound_noop_without_delivery_or_mutation() -> (
    None
):
    graph, service = runtime()
    config = {"configurable": {"thread_id": "quantity-noop"}}
    active = active_detail(revision=7)
    await graph.aupdate_state(
        config,
        {
            "catalog_ui": active.to_checkpoint(),
            "cart": [{"dish_id": str(DISH_ID), "quantity": 2}],
            "draft_revision": 7,
            "order_stage": "idle",
        },
    )
    bot = SimpleNamespace(send_message=AsyncMock(), edit_message_text=AsyncMock())
    assert (
        await run_catalog_update(
            service=service,
            menu_factory=FakeMenu,
            bot=bot,
            chat_id=1,
            conversation_id="quantity-noop",
            update_id=52,
            payload=payload_for(active, CatalogActionKind.QUANTITY_NOOP),
            callback_message_id=42,
        )
        == "noop"
    )
    values = (await graph.aget_state(config)).values
    assert values["cart"] == [{"dish_id": str(DISH_ID), "quantity": 2}]
    assert values["draft_revision"] == 7
    bot.edit_message_text.assert_not_awaited()


async def test_text_recovery_opens_detail_through_catalog_authority() -> None:
    graph, service = runtime()
    config = {"configurable": {"thread_id": "text-detail-recovery"}}
    await graph.aupdate_state(
        config,
        {
            "cart": [{"dish_id": str(DISH_ID), "quantity": 2}],
            "draft_revision": 7,
            "order_stage": "idle",
        },
    )
    bot = SimpleNamespace(
        send_message=AsyncMock(return_value=SimpleNamespace(message_id=77)),
        edit_message_text=AsyncMock(),
    )

    assert (
        await run_catalog_update(
            service=service,
            menu_factory=FakeMenu,
            bot=bot,
            chat_id=1,
            conversation_id="text-detail-recovery",
            update_id=None,
            recovery=True,
            recovery_screen=CatalogScreen.DISH_DETAIL,
            recovery_dish_id=DISH_ID,
        )
        == "delivered"
    )

    values = (await graph.aget_state(config)).values
    ui = CatalogUiState.from_checkpoint(values["catalog_ui"])
    assert ui.active_screen is CatalogScreen.DISH_DETAIL
    assert ui.selected_dish_id == str(DISH_ID)
    assert ui.category_id == "Супы"
    assert ui.active_message_id == 77
    assert values["cart"] == [{"dish_id": str(DISH_ID), "quantity": 2}]
    assert values["draft_revision"] == 7
    bot.send_message.assert_awaited_once()


async def test_decrement_one_removes_line_and_preserves_contacts() -> None:
    graph, service = runtime()
    config = {"configurable": {"thread_id": "remove-thread"}}
    active = active_detail(revision=3)
    await graph.aupdate_state(
        config,
        {
            "catalog_ui": active.to_checkpoint(),
            "cart": [{"dish_id": str(DISH_ID), "quantity": 1}],
            "contacts": {"phone": "+34123456789"},
            "draft_revision": 3,
            "order_stage": "idle",
        },
    )
    bot = SimpleNamespace(
        send_message=AsyncMock(),
        edit_message_text=AsyncMock(return_value=SimpleNamespace(message_id=42)),
    )
    assert (
        await run_catalog_update(
            service=service,
            menu_factory=FakeMenu,
            bot=bot,
            chat_id=1,
            conversation_id="remove-thread",
            update_id=60,
            payload=payload_for(active, CatalogActionKind.DECREMENT),
            callback_message_id=42,
        )
        == "delivered"
    )
    values = (await graph.aget_state(config)).values
    assert values["cart"] == []
    assert values["draft_revision"] == 4
    assert values["contacts"] == {"phone": "+34123456789"}


async def test_mutation_delivery_timeout_keeps_single_persisted_change_pending() -> (
    None
):
    graph, service = runtime()
    config = {"configurable": {"thread_id": "mutation-timeout"}}
    active = active_detail(revision=2)
    await graph.aupdate_state(
        config,
        {
            "catalog_ui": active.to_checkpoint(),
            "cart": [],
            "draft_revision": 2,
            "order_stage": "idle",
        },
    )
    bot = SimpleNamespace(
        send_message=AsyncMock(),
        edit_message_text=AsyncMock(side_effect=TimedOut("synthetic")),
    )
    args = dict(
        service=service,
        menu_factory=FakeMenu,
        bot=bot,
        chat_id=1,
        conversation_id="mutation-timeout",
        update_id=70,
        payload=payload_for(active, CatalogActionKind.INCREMENT),
        callback_message_id=42,
    )
    assert await run_catalog_update(**args) == "unknown"
    restarted_service = AgentService(graph, persistence_required=True)
    assert (
        await run_catalog_update(**{**args, "service": restarted_service}) == "replay"
    )
    values = (await graph.aget_state(config)).values
    assert values["cart"] == [{"dish_id": str(DISH_ID), "quantity": 1}]
    assert values["draft_revision"] == 3
    ui = CatalogUiState.from_checkpoint(values["catalog_ui"])
    assert ui.pending_render is not None
    assert ui.active_token == "token001"
    assert bot.edit_message_text.await_count == 1


async def test_limit_and_unavailable_increment_fail_without_partial_mutation() -> None:
    graph, service = runtime()
    config = {"configurable": {"thread_id": "rejected-mutation"}}
    active = active_detail(revision=5)
    initial = [{"dish_id": str(DISH_ID), "quantity": 20}]
    await graph.aupdate_state(
        config,
        {
            "catalog_ui": active.to_checkpoint(),
            "cart": initial,
            "draft_revision": 5,
            "order_stage": "idle",
        },
    )
    bot = SimpleNamespace(send_message=AsyncMock(), edit_message_text=AsyncMock())
    args = dict(
        service=service,
        menu_factory=FakeMenu,
        bot=bot,
        chat_id=1,
        conversation_id="rejected-mutation",
        update_id=80,
        payload=payload_for(active, CatalogActionKind.INCREMENT),
        callback_message_id=42,
    )
    assert await run_catalog_update(**args) == "unavailable"
    values = (await graph.aget_state(config)).values
    assert values["cart"] == initial and values["draft_revision"] == 5
    bot.edit_message_text.assert_not_awaited()

    class UnavailableMenu(FakeMenu):
        available = False

    assert (
        await run_catalog_update(
            **{**args, "menu_factory": UnavailableMenu, "update_id": 81}
        )
        == "unavailable"
    )
    values = (await graph.aget_state(config)).values
    assert values["cart"] == initial and values["draft_revision"] == 5


async def test_cart_remove_and_active_checkout_stage_guard() -> None:
    graph, service = runtime()
    config = {"configurable": {"thread_id": "cart-remove"}}
    active = active_cart(revision=9)
    await graph.aupdate_state(
        config,
        {
            "catalog_ui": active.to_checkpoint(),
            "cart": [{"dish_id": str(DISH_ID), "quantity": 2}],
            "draft_revision": 9,
            "order_stage": "idle",
        },
    )
    bot = SimpleNamespace(
        send_message=AsyncMock(),
        edit_message_text=AsyncMock(return_value=SimpleNamespace(message_id=42)),
    )
    assert (
        await run_catalog_update(
            service=service,
            menu_factory=FakeMenu,
            bot=bot,
            chat_id=1,
            conversation_id="cart-remove",
            update_id=100,
            payload=payload_for(active, CatalogActionKind.REMOVE),
            callback_message_id=42,
        )
        == "delivered"
    )
    values = (await graph.aget_state(config)).values
    assert values["cart"] == [] and values["draft_revision"] == 10

    guarded = active_detail(revision=10)
    await graph.aupdate_state(
        config,
        {
            "catalog_ui": guarded.to_checkpoint(),
            "cart": [],
            "draft_revision": 10,
            "order_stage": "collecting_name",
        },
    )
    assert (
        await run_catalog_update(
            service=service,
            menu_factory=FakeMenu,
            bot=bot,
            chat_id=1,
            conversation_id="cart-remove",
            update_id=101,
            payload=payload_for(guarded, CatalogActionKind.INCREMENT),
            callback_message_id=42,
        )
        == "unavailable"
    )
    values = (await graph.aget_state(config)).values
    assert values["cart"] == [] and values["draft_revision"] == 10
    assert values["order_stage"] == "collecting_name"
    assert bot.edit_message_text.await_count == 1


async def test_mcp_failure_has_no_partial_mutation() -> None:
    graph, service = runtime()
    config = {"configurable": {"thread_id": "mcp-failure"}}
    active = active_detail(revision=6)
    await graph.aupdate_state(
        config,
        {
            "catalog_ui": active.to_checkpoint(),
            "cart": [],
            "contacts": {"customer_name": "Synthetic"},
            "quote_snapshot": {"synthetic": True},
            "draft_revision": 6,
            "order_stage": "idle",
        },
    )

    class FailingMenu(FakeMenu):
        async def get_dish(self, dish_id):
            del dish_id
            raise RuntimeError("synthetic MCP failure")

    bot = SimpleNamespace(send_message=AsyncMock(), edit_message_text=AsyncMock())
    with pytest.raises(RuntimeError, match="synthetic MCP failure"):
        await run_catalog_update(
            service=service,
            menu_factory=FailingMenu,
            bot=bot,
            chat_id=1,
            conversation_id="mcp-failure",
            update_id=110,
            payload=payload_for(active, CatalogActionKind.INCREMENT),
            callback_message_id=42,
        )
    values = (await graph.aget_state(config)).values
    assert values["cart"] == []
    assert values["draft_revision"] == 6
    assert values["quote_snapshot"] == {"synthetic": True}
    assert values["contacts"] == {"customer_name": "Synthetic"}
    bot.edit_message_text.assert_not_awaited()


async def test_checkout_requires_current_nonempty_cart_and_is_replay_safe() -> None:
    graph, service = runtime()
    config = {"configurable": {"thread_id": "checkout-entry"}}
    active = active_cart(revision=11)
    await graph.aupdate_state(
        config,
        {
            "catalog_ui": active.to_checkpoint(),
            "cart": [{"dish_id": str(DISH_ID), "quantity": 2}],
            "contacts": {"phone": "+34123456789"},
            "draft_revision": 11,
            "order_stage": "idle",
        },
    )
    delivery = AsyncMock()
    args = dict(
        service=service,
        menu_factory=FakeMenu,
        bot=SimpleNamespace(send_message=AsyncMock(), edit_message_text=AsyncMock()),
        chat_id=1,
        conversation_id="checkout-entry",
        update_id=120,
        payload=payload_for(active, CatalogActionKind.CHECKOUT),
        callback_message_id=42,
        checkout_delivery=delivery,
    )
    assert await run_catalog_update(**args) == "checkout"
    assert await run_catalog_update(**args) == "replay"
    delivery.assert_awaited_once()
    values = (await graph.aget_state(config)).values
    assert values["cart"] == [{"dish_id": str(DISH_ID), "quantity": 2}]
    assert values["contacts"] == {"phone": "+34123456789"}
    assert values["draft_revision"] == 11
    assert CatalogUiState.from_checkpoint(values["catalog_ui"]).active_token is None

    empty_active = active_cart(revision=12)
    await graph.aupdate_state(
        config,
        {
            "catalog_ui": empty_active.to_checkpoint(),
            "cart": [],
            "draft_revision": 12,
            "order_stage": "idle",
        },
    )
    assert (
        await run_catalog_update(
            **{
                **args,
                "update_id": 121,
                "payload": payload_for(empty_active, CatalogActionKind.CHECKOUT),
            }
        )
        == "unavailable"
    )
    delivery.assert_awaited_once()


async def test_empty_suspended_cart_still_delivers_resume_without_losing_context() -> (
    None
):
    graph = build_agent_graph(
        None,
        checkpointer=InMemorySaver(),
        order_dialog=OrderDialog(FakeMenu, object(), None),
    )
    service = AgentService(graph, persistence_required=True)
    config = {"configurable": {"thread_id": "empty-suspended-resume"}}
    ui = CatalogUiState(
        active_screen=CatalogScreen.CART,
        requested_screen=CatalogScreen.CART,
    )
    rendered = render_screen(
        ui,
        RenderData(
            cart=CartInspection(
                items=[],
                available_subtotal_minor=0,
                has_unavailable_items=False,
            ),
            checkout_suspended=True,
        ),
    )
    active = acknowledge_render(
        prepare_render(ui, rendered, token="token011", draft_revision=7),
        token="token011",
        message_id=42,
    )
    contacts = {"customer_name": "Иван Тестов", "phone": "+34600000001"}
    await graph.aupdate_state(
        config,
        {
            "catalog_ui": active.to_checkpoint(),
            "cart": [],
            "contacts": contacts,
            "draft_revision": 7,
            "order_stage": "collecting_address",
            "checkout_suspended": True,
            "checkout_return_stage": "collecting_address",
            "checkout_suspend_mode": "cart",
            "checkout_navigation_id": "session00001",
        },
    )
    delivery = AsyncMock()
    outcome = await run_catalog_update(
        service=service,
        menu_factory=FakeMenu,
        bot=SimpleNamespace(send_message=AsyncMock(), edit_message_text=AsyncMock()),
        chat_id=1,
        conversation_id="empty-suspended-resume",
        update_id=122,
        payload=payload_for(active, CatalogActionKind.CHECKOUT),
        callback_message_id=42,
        checkout_delivery=delivery,
    )
    assert outcome == "checkout"
    response = delivery.await_args.args[0]
    assert response.error_code == "empty_cart"
    values = (await graph.aget_state(config)).values
    assert values["checkout_suspended"] is True
    assert values["checkout_navigation_id"] == "session00001"
    assert values["contacts"] == contacts


async def test_suspended_catalog_cancel_routes_to_destructive_confirmation() -> None:
    graph = build_agent_graph(
        None,
        checkpointer=InMemorySaver(),
        order_dialog=OrderDialog(FakeMenu, object(), None),
    )
    service = AgentService(graph, persistence_required=True)
    config = {"configurable": {"thread_id": "catalog-cancel-checkout"}}
    ui = CatalogUiState(
        active_screen=CatalogScreen.CATEGORIES,
        requested_screen=CatalogScreen.CATEGORIES,
    )
    rendered = render_screen(
        ui,
        RenderData(
            categories=CategoryList(categories=[]),
            cart=CartInspection(
                items=[], available_subtotal_minor=0, has_unavailable_items=False
            ),
            checkout_suspended=True,
        ),
    )
    active = acknowledge_render(
        prepare_render(ui, rendered, token="token012", draft_revision=7),
        token="token012",
        message_id=42,
    )
    await graph.aupdate_state(
        config,
        {
            "catalog_ui": active.to_checkpoint(),
            "cart": [{"dish_id": str(DISH_ID), "quantity": 1}],
            "contacts": {"customer_name": "Иван Тестов"},
            "draft_revision": 7,
            "order_stage": "collecting_phone",
            "checkout_suspended": True,
            "checkout_return_stage": "collecting_phone",
            "checkout_suspend_mode": "catalog",
            "checkout_navigation_id": "session00001",
        },
    )
    delivery = AsyncMock()
    outcome = await run_catalog_update(
        service=service,
        menu_factory=FakeMenu,
        bot=SimpleNamespace(send_message=AsyncMock(), edit_message_text=AsyncMock()),
        chat_id=1,
        conversation_id="catalog-cancel-checkout",
        update_id=123,
        payload=payload_for(active, CatalogActionKind.CANCEL_CHECKOUT),
        callback_message_id=42,
        checkout_delivery=delivery,
    )
    assert outcome == "cancel_checkout"
    response = delivery.await_args.args[0]
    assert response.order_stage == "awaiting_checkout_cancel_confirmation"
    assert response.text == (
        "Отменить оформление? Введённые контакты будут удалены, корзина сохранится."
    )
    assert response.destructive_confirmation_id is not None


async def test_concurrent_same_thread_mutations_apply_at_most_one_active_screen() -> (
    None
):
    graph, service = runtime()
    config = {"configurable": {"thread_id": "concurrent-mutation"}}
    active = active_detail(revision=15)
    await graph.aupdate_state(
        config,
        {
            "catalog_ui": active.to_checkpoint(),
            "cart": [{"dish_id": str(DISH_ID), "quantity": 1}],
            "draft_revision": 15,
            "order_stage": "idle",
        },
    )
    bot = SimpleNamespace(
        send_message=AsyncMock(),
        edit_message_text=AsyncMock(return_value=SimpleNamespace(message_id=42)),
    )

    async def run(kind: CatalogActionKind, update_id: int) -> str:
        return await run_catalog_update(
            service=service,
            menu_factory=FakeMenu,
            bot=bot,
            chat_id=1,
            conversation_id="concurrent-mutation",
            update_id=update_id,
            payload=payload_for(active, kind),
            callback_message_id=42,
        )

    results = await asyncio.gather(
        run(CatalogActionKind.INCREMENT, 130),
        run(CatalogActionKind.DECREMENT, 131),
    )
    values = (await graph.aget_state(config)).values
    assert results.count("delivered") == 1
    assert set(results) <= {"delivered", "stale", "replay"}
    assert values["draft_revision"] == 16
    assert values["cart"] in (
        [],
        [{"dish_id": str(DISH_ID), "quantity": 2}],
    )
    assert bot.edit_message_text.await_count == 1


async def test_fresh_cart_checkout_ignores_inherited_order_callback_envelope() -> None:
    order = OrderDialog(FakeMenu, object(), None)  # settings are not read before name
    graph = build_agent_graph(None, checkpointer=InMemorySaver(), order_dialog=order)
    service = AgentService(graph, persistence_required=True)
    config = {"configurable": {"thread_id": "fresh-checkout-after-increment"}}
    active = active_detail(revision=7)
    await graph.aupdate_state(
        config,
        {
            "catalog_ui": active.to_checkpoint(),
            "cart": [{"dish_id": str(DISH_ID), "quantity": 1}],
            "draft_revision": 7,
            "order_stage": "idle",
            "callback_action": "confirm",
            "callback_revision": 1,
            "callback_confirmation_id": "oldsummary01",
        },
    )
    bot = SimpleNamespace(
        send_message=AsyncMock(),
        edit_message_text=AsyncMock(return_value=SimpleNamespace(message_id=42)),
    )
    assert (
        await run_catalog_update(
            service=service,
            menu_factory=FakeMenu,
            bot=bot,
            chat_id=1,
            conversation_id="fresh-checkout-after-increment",
            update_id=201,
            payload=payload_for(active, CatalogActionKind.INCREMENT),
            callback_message_id=42,
        )
        == "delivered"
    )
    ui = CatalogUiState.from_checkpoint(
        (await graph.aget_state(config)).values["catalog_ui"]
    )
    assert (
        await run_catalog_update(
            service=service,
            menu_factory=FakeMenu,
            bot=bot,
            chat_id=1,
            conversation_id="fresh-checkout-after-increment",
            update_id=202,
            payload=payload_for(ui, CatalogActionKind.OPEN_CART),
            callback_message_id=42,
        )
        == "delivered"
    )
    cart_ui = CatalogUiState.from_checkpoint(
        (await graph.aget_state(config)).values["catalog_ui"]
    )
    delivery = AsyncMock()
    assert (
        await run_catalog_update(
            service=service,
            menu_factory=FakeMenu,
            bot=bot,
            chat_id=1,
            conversation_id="fresh-checkout-after-increment",
            update_id=203,
            payload=payload_for(cart_ui, CatalogActionKind.CHECKOUT),
            callback_message_id=42,
            checkout_delivery=delivery,
        )
        == "checkout"
    )
    response = delivery.await_args.args[0]
    assert response.error_code is None
    assert response.order_stage == "collecting_name"
