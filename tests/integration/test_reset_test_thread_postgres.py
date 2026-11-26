import os
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch
from urllib.parse import urlparse

import pytest
from psycopg import AsyncConnection

from app.agent.checkpoint import (
    checkpoint_connection_uri,
    open_checkpoint_saver,
    setup_checkpoint_schema,
)
from app.agent.graph import build_agent_graph
from app.agent.service import AgentService
from app.bot.catalog_delivery import (
    CatalogDeliveryOutcome,
    CatalogDeliveryResult,
)
from app.bot.catalog_runtime import run_catalog_update
from app.catalog_ui.callbacks import encode_callback
from app.catalog_ui.models import (
    CatalogActionKind,
    CatalogMessageKind,
    CatalogScreen,
    CatalogUiState,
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
    InspectedCartItem,
)
from app.orders.dialog import OrderDialog
from scripts.reset_test_thread import CliError, reset, status


TARGET = "telegram:v1:" + "a" * 64
OTHER = "telegram:v1:" + "b" * 64
MISSING = "telegram:v1:" + "c" * 64
APP_TABLES = (
    "conversation_state",
    "menu_items",
    "restaurant_settings",
    "orders",
    "order_items",
    "calendar_jobs",
)
CHECKPOINT_TABLES = (
    "checkpoints",
    "checkpoint_blobs",
    "checkpoint_writes",
)
DISH_ID = "11111111-1111-1111-1111-111111111111"


class IntegrationMenu:
    async def __aenter__(self) -> "IntegrationMenu":
        return self

    async def __aexit__(self, *_: object) -> None:
        return None

    async def list_categories(self) -> CategoryList:
        return CategoryList(
            categories=[
                CategorySummary(
                    id="synthetic", name="Synthetic", available_dish_count=1
                )
            ]
        )

    async def browse_menu(
        self, category: str, offset: int = 0, limit: int = 5
    ) -> BrowseMenuResult:
        return BrowseMenuResult(
            category=category,
            items=[
                BrowseMenuItem(
                    dish_id=DISH_ID,
                    name="Synthetic Dish",
                    price_minor=1000,
                    currency="EUR",
                )
            ][offset : offset + limit],
            offset=offset,
            limit=limit,
            has_more=False,
        )

    async def get_dish(self, dish_id: object) -> DishDetail:
        return DishDetail(
            dish_id=dish_id,
            name="Synthetic Dish",
            category="synthetic",
            dietary_tags=[],
            price_minor=1000,
            currency="EUR",
            description="Synthetic",
            ingredients=[],
            allergens=[],
            available=True,
        )

    async def inspect_cart(self, items: list[object]) -> CartInspection:
        inspected = [
            InspectedCartItem(
                dish_id=item.dish_id,
                name="Synthetic Dish",
                quantity=item.quantity,
                unit_price_minor=1000,
                line_total_minor=1000 * item.quantity,
                available=True,
                missing=False,
            )
            for item in items
        ]
        return CartInspection(
            items=inspected,
            available_subtotal_minor=sum(
                item.line_total_minor or 0 for item in inspected
            ),
            has_unavailable_items=False,
        )

    async def calculate_cart(self, items: list[object]) -> CartQuote:
        lines = [
            CartLine(
                dish_id=item.dish_id,
                name="Synthetic Dish",
                quantity=item.quantity,
                unit_price_minor=1000,
                line_total_minor=1000 * item.quantity,
            )
            for item in items
        ]
        return CartQuote(
            items=lines, subtotal_minor=sum(item.line_total_minor for item in lines)
        )


def _payload(ui: CatalogUiState, kind: CatalogActionKind) -> str:
    index = next(i for i, action in enumerate(ui.active_actions) if action.kind is kind)
    return encode_callback(ui.active_token or "", index)


def _url() -> str:
    url = os.getenv("TEST_CHECKPOINT_DATABASE_URL", "")
    if not url:
        pytest.skip("TEST_CHECKPOINT_DATABASE_URL is not set")
    if (
        "test"
        not in urlparse(url.replace("postgresql+asyncpg", "postgresql")).path.lower()
    ):
        pytest.fail("TEST_CHECKPOINT_DATABASE_URL must contain test")
    return url


def _snapshot(key: str) -> dict[str, object]:
    return {
        "items": [],
        "subtotal_minor": 1000,
        "delivery_fee_minor": 350,
        "total_minor": 1350,
        "currency": "EUR",
        "draft_revision": 7,
        "fingerprint": "a" * 64,
        "customer_name": "Synthetic Customer",
        "phone": "+34000000000",
        "address": "Synthetic Address",
        "requested_at": None,
        "confirmation_key": key,
        "confirmed_at": "2026-11-25T12:00:00+00:00",
    }


def _representative_state() -> dict[str, object]:
    return {
        "order_stage": "confirmed",
        "cart": [
            {"dish_id": "11111111-1111-1111-1111-111111111111", "quantity": 2},
            {"dish_id": "22222222-2222-2222-2222-222222222222", "quantity": 3},
        ],
        "contacts": {
            "customer_name": "Synthetic Customer",
            "phone": "+34000000000",
            "address": "Synthetic Address",
        },
        "checkout_session_id": "synthetic-checkout",
        "checkout_suspended": True,
        "confirmed_order": _snapshot("current"),
        "confirmed_order_archive": [_snapshot(f"archive-{i}") for i in range(4)],
        "catalog_ui": {
            "active_screen": "dish_detail",
            "requested_screen": "dish_detail",
            "active_token": "oldtoken01",
            "active_revision": 9,
            "active_actions": [],
            "active_message_id": 777,
            "selected_dish_id": "11111111-1111-1111-1111-111111111111",
            "ui_revision": 9,
        },
        "processed_updates": [{"update_id": 101, "response": "synthetic"}],
        "highest_update_id": 101,
        "pending_action": {"action": "add", "synthetic": True},
        "pending_batch": {"synthetic": True},
        "recent_interactions": [{"semantic": "cart_add", "outcome": "handled"}],
        "draft_revision": 7,
    }


async def _table_rows(conn: AsyncConnection, table: str) -> list[tuple[object, ...]]:
    result = await conn.execute(f"SELECT * FROM {table} ORDER BY ctid")
    return [tuple(row) for row in await result.fetchall()]


async def _thread_rows(
    conn: AsyncConnection, thread_id: str
) -> dict[str, list[tuple[object, ...]]]:
    rows: dict[str, list[tuple[object, ...]]] = {}
    for table in CHECKPOINT_TABLES:
        result = await conn.execute(
            f"SELECT * FROM {table} WHERE thread_id = %s ORDER BY ctid", (thread_id,)
        )
        rows[table] = [tuple(row) for row in await result.fetchall()]
    return rows


async def _seed_graph_state(url: str) -> tuple[dict[str, object], dict[str, object]]:
    assistant = type("Assistant", (), {})()

    async def answer(_: str) -> str:
        return "ok"

    assistant.answer = answer
    async with open_checkpoint_saver(url) as saver:
        graph = build_agent_graph(assistant, checkpointer=saver)
        target_config = {"configurable": {"thread_id": TARGET}}
        other_config = {"configurable": {"thread_id": OTHER}}
        await graph.aupdate_state(target_config, _representative_state())
        await graph.aupdate_state(target_config, {"response": "version two"})
        target_latest = await graph.aupdate_state(
            target_config, {"response": "version three"}
        )
        await saver.aput_writes(
            target_latest,
            [("synthetic_pending", {"safe": True})],
            "synthetic-target-task",
        )

        other_state = _representative_state()
        other_state["draft_revision"] = 11
        other_state["response"] = "other thread"
        await graph.aupdate_state(other_config, other_state)
        other_latest = await graph.aupdate_state(
            other_config, {"response": "other version two"}
        )
        await saver.aput_writes(
            other_latest,
            [("synthetic_pending", {"safe": "other"})],
            "synthetic-other-task",
        )
        target_values = dict((await graph.aget_state(target_config)).values)
        other_values = dict((await graph.aget_state(other_config)).values)
    return target_values, other_values


@pytest.mark.integration
async def test_representative_reset_is_exact_complete_idempotent_and_runtime_clean(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("APP_ENV", "development")
    url = _url()
    await setup_checkpoint_schema(url)
    await reset(url, TARGET, TARGET)
    await reset(url, OTHER, OTHER)
    target_before, other_before = await _seed_graph_state(url)
    assert len(target_before["confirmed_order_archive"]) == 4
    assert target_before["confirmed_order"] is not None
    new_order = OrderDialog._start_new_order(target_before)
    assert new_order["error_code"] is None
    assert new_order["confirmed_order"] is None
    assert len(new_order["confirmed_order_archive"]) == 5
    assert new_order["cart"] == []

    old_delivery = CatalogDeliveryResult(
        CatalogDeliveryOutcome.SUCCESS,
        message_id=700,
        operation="send",
        message_kind=CatalogMessageKind.TEXT,
    )
    async with open_checkpoint_saver(url) as saver:
        old_graph = build_agent_graph(
            None,
            checkpointer=saver,
            order_dialog=OrderDialog(IntegrationMenu, object(), None),
        )
        old_service = AgentService(old_graph, persistence_required=True)
        with patch(
            "app.bot.catalog_runtime.deliver_catalog_screen",
            new=AsyncMock(return_value=old_delivery),
        ):
            assert (
                await run_catalog_update(
                    service=old_service,
                    menu_factory=IntegrationMenu,
                    bot=SimpleNamespace(),
                    chat_id=1,
                    conversation_id=TARGET,
                    update_id=102,
                    recovery=True,
                    recovery_screen=CatalogScreen.DISH_DETAIL,
                    recovery_dish_id=DISH_ID,
                )
                == "delivered"
            )
        old_ui = CatalogUiState.from_checkpoint(
            (
                await old_graph.aget_state({"configurable": {"thread_id": TARGET}})
            ).values["catalog_ui"]
        )
        old_payload = _payload(old_ui, CatalogActionKind.INCREMENT)

    async with await AsyncConnection.connect(checkpoint_connection_uri(url)) as conn:
        await conn.execute(
            "INSERT INTO conversation_state (thread_id, user_id) VALUES (%s, %s) "
            "ON CONFLICT (thread_id) DO NOTHING",
            (TARGET, 424242),
        )
        await conn.commit()
        business_before = {
            table: await _table_rows(conn, table) for table in APP_TABLES
        }
        migrations_before = await _table_rows(conn, "checkpoint_migrations")
        other_rows_before = await _thread_rows(conn, OTHER)
        target_rows_before = await _thread_rows(conn, TARGET)
    assert len(target_rows_before["checkpoints"]) >= 3
    assert target_rows_before["checkpoint_writes"]
    assert all(other_rows_before.values())

    status_before = await status(url, TARGET)
    assert status_before["database"]
    assert status_before["confirmed_snapshots"] == 5
    async with await AsyncConnection.connect(checkpoint_connection_uri(url)) as conn:
        assert await _thread_rows(conn, TARGET) == target_rows_before

    result = await reset(url, TARGET, TARGET)
    assert result["found"] is False
    assert result["confirmed_snapshots"] == "unavailable"
    assert await reset(url, TARGET, TARGET) == result
    missing = await reset(url, MISSING, MISSING)
    assert missing["found"] is False

    async with await AsyncConnection.connect(checkpoint_connection_uri(url)) as conn:
        assert not any((await _thread_rows(conn, TARGET)).values())
        assert await _thread_rows(conn, OTHER) == other_rows_before
        assert await _table_rows(conn, "checkpoint_migrations") == migrations_before
        assert {
            table: await _table_rows(conn, table) for table in APP_TABLES
        } == business_before

    new_delivery = CatalogDeliveryResult(
        CatalogDeliveryOutcome.SUCCESS,
        message_id=900,
        operation="send",
        message_kind=CatalogMessageKind.TEXT,
    )
    async with open_checkpoint_saver(url) as saver:
        graph = build_agent_graph(
            None,
            checkpointer=saver,
            order_dialog=OrderDialog(IntegrationMenu, object(), None),
        )
        service = AgentService(graph, persistence_required=True)
        assert (
            await run_catalog_update(
                service=service,
                menu_factory=IntegrationMenu,
                bot=SimpleNamespace(),
                chat_id=1,
                conversation_id=TARGET,
                update_id=1,
                payload=old_payload,
                callback_message_id=700,
            )
            == "stale"
        )
        with patch(
            "app.bot.catalog_runtime.deliver_catalog_screen",
            new=AsyncMock(return_value=new_delivery),
        ):
            assert (
                await run_catalog_update(
                    service=service,
                    menu_factory=IntegrationMenu,
                    bot=SimpleNamespace(),
                    chat_id=1,
                    conversation_id=TARGET,
                    update_id=2,
                    recovery=True,
                    recovery_screen=CatalogScreen.DISH_DETAIL,
                    recovery_dish_id=DISH_ID,
                )
                == "delivered"
            )
            assert (
                await run_catalog_update(
                    service=service,
                    menu_factory=IntegrationMenu,
                    bot=SimpleNamespace(),
                    chat_id=1,
                    conversation_id=TARGET,
                    update_id=3,
                    payload=old_payload,
                    callback_message_id=700,
                )
                == "stale"
            )
            new_ui = CatalogUiState.from_checkpoint(
                (
                    await graph.aget_state({"configurable": {"thread_id": TARGET}})
                ).values["catalog_ui"]
            )
            assert (
                await run_catalog_update(
                    service=service,
                    menu_factory=IntegrationMenu,
                    bot=SimpleNamespace(),
                    chat_id=1,
                    conversation_id=TARGET,
                    update_id=4,
                    payload=_payload(new_ui, CatalogActionKind.INCREMENT),
                    callback_message_id=900,
                )
                == "delivered"
            )
            mutated_ui = CatalogUiState.from_checkpoint(
                (
                    await graph.aget_state({"configurable": {"thread_id": TARGET}})
                ).values["catalog_ui"]
            )
            assert (
                await run_catalog_update(
                    service=service,
                    menu_factory=IntegrationMenu,
                    bot=SimpleNamespace(),
                    chat_id=1,
                    conversation_id=TARGET,
                    update_id=5,
                    payload=_payload(mutated_ui, CatalogActionKind.OPEN_CART),
                    callback_message_id=900,
                )
                == "delivered"
            )
        cart_ui = CatalogUiState.from_checkpoint(
            (await graph.aget_state({"configurable": {"thread_id": TARGET}})).values[
                "catalog_ui"
            ]
        )
        checkout_delivery = AsyncMock()
        assert (
            await run_catalog_update(
                service=service,
                menu_factory=IntegrationMenu,
                bot=SimpleNamespace(),
                chat_id=1,
                conversation_id=TARGET,
                update_id=6,
                payload=_payload(cart_ui, CatalogActionKind.CHECKOUT),
                callback_message_id=900,
                checkout_delivery=checkout_delivery,
            )
            == "checkout"
        )
        fresh = await service.checkpoint_values_unlocked(TARGET)
        other_after = dict(
            (await graph.aget_state({"configurable": {"thread_id": OTHER}})).values
        )
    assert fresh.get("cart") == [{"dish_id": DISH_ID, "quantity": 1}]
    assert fresh.get("contacts", {}) == {}
    assert fresh.get("confirmed_order") is None
    assert fresh.get("confirmed_order_archive", []) == []
    assert fresh.get("order_stage") == "collecting_name"
    assert fresh.get("draft_revision") == 1
    assert fresh.get("highest_update_id") == 6
    assert checkout_delivery.await_args.args[0].order_stage == "collecting_name"
    assert other_after == other_before
    await reset(url, TARGET, TARGET)
    await reset(url, OTHER, OTHER)


@pytest.mark.integration
async def test_aprune_fault_after_first_delete_rolls_back_every_table(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("APP_ENV", "development")
    url = _url()
    await setup_checkpoint_schema(url)
    await reset(url, TARGET, TARGET)
    await reset(url, OTHER, OTHER)
    await _seed_graph_state(url)
    async with await AsyncConnection.connect(checkpoint_connection_uri(url)) as conn:
        before = await _thread_rows(conn, TARGET)
        await conn.execute(
            "CREATE OR REPLACE FUNCTION reset_test_fail_after_checkpoints() "
            "RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN "
            "RAISE EXCEPTION 'synthetic reset fault'; END $$"
        )
        await conn.execute(
            "CREATE TRIGGER reset_test_fault AFTER DELETE ON checkpoints "
            "FOR EACH STATEMENT EXECUTE FUNCTION reset_test_fail_after_checkpoints()"
        )
        await conn.commit()
    try:
        with pytest.raises(CliError) as caught:
            await reset(url, TARGET, TARGET)
        assert caught.value.code == "RESET_OUTCOME_UNKNOWN"
        async with await AsyncConnection.connect(
            checkpoint_connection_uri(url)
        ) as conn:
            assert await _thread_rows(conn, TARGET) == before
    finally:
        async with await AsyncConnection.connect(
            checkpoint_connection_uri(url)
        ) as conn:
            await conn.execute("DROP TRIGGER IF EXISTS reset_test_fault ON checkpoints")
            await conn.execute(
                "DROP FUNCTION IF EXISTS reset_test_fail_after_checkpoints()"
            )
            await conn.commit()
        await reset(url, TARGET, TARGET)
        await reset(url, OTHER, OTHER)
