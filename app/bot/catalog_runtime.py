import logging
import secrets
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from dataclasses import dataclass
from pathlib import Path
from time import perf_counter
from typing import Any, Protocol
from uuid import UUID

from app.agent.service import AgentResponse, AgentService
from app.bot.catalog_delivery import CatalogDeliveryOutcome, deliver_catalog_screen
from app.catalog_ui import (
    CatalogActionKind,
    CatalogScreen,
    CatalogUiState,
    acknowledge_render,
    navigate,
    prepare_render,
    render_screen,
    resolve_callback_with_reason,
)
from app.catalog_ui.rendering import RenderData
from app.catalog_ui.navigation import CATEGORIES_PAGE_SIZE, normalize_offset
from app.menu.contracts import CartInspection, CartItemInput, CartQuote, DishDetail
from app.orders.cart import CartOperationError, add_items, decrement, remove_item
from app.orders.contracts import CartStateItem

logger = logging.getLogger(__name__)


class CatalogMenu(Protocol):
    async def __aenter__(self) -> "CatalogMenu": ...
    async def __aexit__(self, *args: object) -> None: ...
    async def list_categories(self) -> Any: ...
    async def browse_menu(
        self, category: str, offset: int = 0, limit: int = 5
    ) -> Any: ...
    async def get_dish(self, dish_id: UUID) -> Any: ...
    async def inspect_cart(self, items: list[CartItemInput]) -> CartInspection: ...
    async def calculate_cart(self, items: list[CartItemInput]) -> CartQuote: ...


_NAVIGATION_ACTIONS = {
    CatalogActionKind.OPEN_CATEGORIES,
    CatalogActionKind.OPEN_CATEGORY,
    CatalogActionKind.OPEN_DISH,
    CatalogActionKind.BACK,
    CatalogActionKind.OPEN_CART,
    CatalogActionKind.CONTINUE_CATALOG,
    CatalogActionKind.NEXT_PAGE,
    CatalogActionKind.PREVIOUS_PAGE,
}

_MUTATION_ACTIONS = {
    CatalogActionKind.INCREMENT,
    CatalogActionKind.DECREMENT,
    CatalogActionKind.REMOVE,
}

_CHECKOUT_STAGES = {
    "collecting_name",
    "collecting_phone",
    "collecting_address",
    "collecting_time",
    "collecting_edit_name",
    "collecting_edit_phone",
    "collecting_edit_address",
    "collecting_edit_time",
    "awaiting_date_selection",
    "awaiting_slot_selection",
    "awaiting_edit_date_selection",
    "awaiting_edit_slot_selection",
    "awaiting_time_confirmation",
    "awaiting_edit_time_confirmation",
    "awaiting_confirmation",
    "awaiting_edit_choice",
    "editing_cart",
}


@dataclass
class CatalogReadTimings:
    session_setup: float = 0.0
    session_shutdown: float = 0.0
    list_categories: float = 0.0
    browse_menu: float = 0.0
    get_dish: float = 0.0
    inspect_cart: float = 0.0
    calculate_cart: float = 0.0
    list_categories_calls: int = 0
    browse_menu_calls: int = 0
    get_dish_calls: int = 0
    inspect_cart_calls: int = 0
    calculate_cart_calls: int = 0

    @property
    def tool_calls(self) -> float:
        return sum(
            (
                self.list_categories,
                self.browse_menu,
                self.get_dish,
                self.inspect_cart,
                self.calculate_cart,
            )
        )

    @property
    def catalog_io(self) -> float:
        return self.session_setup + self.tool_calls + self.session_shutdown


class _TimedCatalogMenu:
    def __init__(self, menu: CatalogMenu, timings: CatalogReadTimings) -> None:
        self._menu = menu
        self._timings = timings

    async def _call(self, name: str, awaitable: Awaitable[Any]) -> Any:
        started = perf_counter()
        try:
            return await awaitable
        finally:
            setattr(
                self._timings,
                name,
                getattr(self._timings, name) + perf_counter() - started,
            )
            calls = f"{name}_calls"
            setattr(self._timings, calls, getattr(self._timings, calls) + 1)

    async def list_categories(self) -> Any:
        return await self._call("list_categories", self._menu.list_categories())

    async def browse_menu(self, category: str, offset: int = 0, limit: int = 5) -> Any:
        return await self._call(
            "browse_menu", self._menu.browse_menu(category, offset, limit)
        )

    async def get_dish(self, dish_id: UUID) -> Any:
        return await self._call("get_dish", self._menu.get_dish(dish_id))

    async def inspect_cart(self, items: list[CartItemInput]) -> CartInspection:
        return await self._call("inspect_cart", self._menu.inspect_cart(items))

    async def calculate_cart(self, items: list[CartItemInput]) -> CartQuote:
        return await self._call("calculate_cart", self._menu.calculate_cart(items))


@asynccontextmanager
async def _timed_menu_session(
    menu_factory: Callable[[], CatalogMenu], timings: CatalogReadTimings
) -> AsyncIterator[_TimedCatalogMenu]:
    context = menu_factory()
    setup_started = perf_counter()
    menu = await context.__aenter__()
    timings.session_setup += perf_counter() - setup_started
    try:
        yield _TimedCatalogMenu(menu, timings)
    except BaseException as exc:
        shutdown_started = perf_counter()
        suppressed = await context.__aexit__(type(exc), exc, exc.__traceback__)
        timings.session_shutdown += perf_counter() - shutdown_started
        if not suppressed:
            raise
    else:
        shutdown_started = perf_counter()
        await context.__aexit__(None, None, None)
        timings.session_shutdown += perf_counter() - shutdown_started


def _timing(
    operation: str,
    started: float,
    *,
    lock_wait: float | None = None,
    checkpoint_load: float | None = None,
    mcp_mutation: float | None = None,
    graph_checkpoint: float | None = None,
    telegram_delivery: float | None = None,
    acknowledgement: float | None = None,
    ui_render: float | None = None,
    reads: CatalogReadTimings | None = None,
) -> None:
    """Emit non-overlapping catalog-runtime phases without request content."""
    elapsed = perf_counter() - started
    catalog_io = reads.catalog_io if reads else None
    exclusive_phases = (
        lock_wait,
        checkpoint_load,
        catalog_io,
        ui_render,
        graph_checkpoint,
        telegram_delivery,
        acknowledgement,
    )
    runtime_overhead = max(
        0.0, elapsed - sum(value or 0.0 for value in exclusive_phases)
    )
    total_ms = round(elapsed * 1000, 2)
    logger.info(
        "Catalog callback timing",
        extra={
            "operation": operation,
            # duration_ms remains for existing dashboards; total_ms is the explicit
            # catalog-runtime envelope. Each phase is measured once only.
            "duration_ms": total_ms,
            "total_ms": total_ms,
            "lock_wait_ms": _milliseconds(lock_wait),
            "checkpoint_load_ms": _milliseconds(checkpoint_load),
            "mcp_mutation_ms": _milliseconds(mcp_mutation),
            "graph_checkpoint_ms": _milliseconds(graph_checkpoint),
            "telegram_delivery_ms": _milliseconds(telegram_delivery),
            "acknowledgement_ms": _milliseconds(acknowledgement),
            "ui_render_ms": _milliseconds(ui_render),
            "runtime_overhead_ms": _milliseconds(runtime_overhead),
            "catalog_io_ms": _milliseconds(catalog_io),
            "mcp_session_setup_ms": _milliseconds(
                reads.session_setup if reads else None
            ),
            "mcp_session_shutdown_ms": _milliseconds(
                reads.session_shutdown if reads else None
            ),
            "mcp_tool_calls_ms": _milliseconds(reads.tool_calls if reads else None),
            "list_categories_ms": _milliseconds(
                reads.list_categories if reads else None
            ),
            "browse_menu_ms": _milliseconds(reads.browse_menu if reads else None),
            "get_dish_ms": _milliseconds(reads.get_dish if reads else None),
            "inspect_cart_ms": _milliseconds(reads.inspect_cart if reads else None),
            "calculate_cart_ms": _milliseconds(reads.calculate_cart if reads else None),
            "list_categories_calls": reads.list_categories_calls if reads else None,
            "browse_menu_calls": reads.browse_menu_calls if reads else None,
            "get_dish_calls": reads.get_dish_calls if reads else None,
            "inspect_cart_calls": reads.inspect_cart_calls if reads else None,
            "calculate_cart_calls": reads.calculate_cart_calls if reads else None,
        },
    )


def _milliseconds(value: float | None) -> float | None:
    return round(value * 1000, 2) if value is not None else None


def _cart_items(values: dict[str, Any]) -> list[CartItemInput]:
    result: list[CartItemInput] = []
    for item in values.get("cart", []):
        if not isinstance(item, dict):
            continue
        try:
            result.append(CartItemInput.model_validate(item))
        except (TypeError, ValueError):
            continue
    return result


def _cart_state(values: dict[str, Any]) -> list[CartStateItem]:
    return [
        CartStateItem(dish_id=item.dish_id, quantity=item.quantity)
        for item in _cart_items(values)
    ]


def _dump_cart(items: list[CartStateItem]) -> list[dict[str, object]]:
    return [item.model_dump(mode="json") for item in items]


def _invalidate_catalog_authority(state: CatalogUiState) -> CatalogUiState:
    retired = list(state.retired_tokens)
    if state.active_token:
        retired.append(state.active_token)
    if state.pending_render is not None:
        retired.append(state.pending_render.token)
    return state.model_copy(
        update={
            "active_token": None,
            "active_actions": [],
            "pending_render": None,
            "retired_tokens": retired[-32:],
        }
    )


async def _mutate_cart(
    menu: CatalogMenu,
    values: dict[str, Any],
    action: Any,
) -> tuple[dict[str, Any], dict[str, Any], DishDetail | None]:
    suspended = values.get("checkout_suspended") is True
    if (
        values.get("order_stage", "idle") not in {"idle", "editing_cart"}
        and not suspended
    ):
        raise CartOperationError("Сначала завершите текущее оформление.")
    if not action.target:
        raise CartOperationError("Блюдо не указано.")
    dish_id = UUID(action.target)
    cart = _cart_state(values)
    dish_name: str | None = None
    prefetched_dish: DishDetail | None = None
    if action.kind is CatalogActionKind.INCREMENT:
        dish = await menu.get_dish(dish_id)
        if not dish.available:
            raise CartOperationError("Блюдо сейчас недоступно.")
        dish_name = dish.name
        prefetched_dish = dish
        changed = add_items(cart, [CartStateItem(dish_id=dish_id, quantity=1)])
    elif action.kind is CatalogActionKind.DECREMENT:
        changed = decrement(cart, dish_id)
    elif action.kind is CatalogActionKind.REMOVE:
        changed = remove_item(cart, dish_id)
    else:  # pragma: no cover - guarded by _MUTATION_ACTIONS
        raise CartOperationError("Действие с корзиной недоступно.")
    revision = int(values.get("draft_revision", 0)) + 1
    business = {
        "cart": _dump_cart(changed),
        "quote_snapshot": None,
        "confirmed_order": None,
        "draft_revision": revision,
        "order_stage": values.get("order_stage", "idle")
        if suspended
        else (
            "editing_cart" if values.get("order_stage") == "editing_cart" else "idle"
        ),
        "last_referenced_dish_id": str(dish_id),
        "pending_action": None,
        "pending_batch": None,
        "candidates": [],
    }
    if dish_name is not None:
        business["last_referenced_dish_name"] = dish_name
    updated = dict(values)
    updated.update(business)
    return updated, business, prefetched_dish


def _fresh_token(state: CatalogUiState) -> str:
    excluded = {state.active_token, *state.retired_tokens}
    if state.pending_render is not None:
        excluded.add(state.pending_render.token)
    for _ in range(8):
        token = secrets.token_urlsafe(8)
        if token not in excluded:
            return token
    raise RuntimeError("unable to create a unique catalog token")


async def _render_data(
    menu: CatalogMenu,
    state: CatalogUiState,
    values: dict[str, Any],
    *,
    prefetched_dish: DishDetail | None = None,
) -> tuple[CatalogUiState, RenderData]:
    cart_items = _cart_items(values)
    cart = await menu.inspect_cart(cart_items)
    quote = None
    delivery_fee_minor = None
    total_minor = None
    checkout_suspended = values.get("checkout_suspended") is True
    if (
        state.requested_screen is CatalogScreen.CART
        and cart_items
        and not cart.has_unavailable_items
    ):
        quote = await menu.calculate_cart(cart_items)
        quote_snapshot = values.get("quote_snapshot")
        if (
            isinstance(quote_snapshot, dict)
            and quote_snapshot.get("draft_revision") == values.get("draft_revision")
            and isinstance(quote_snapshot.get("delivery_fee_minor"), int)
            and isinstance(quote_snapshot.get("total_minor"), int)
        ):
            delivery_fee_minor = quote_snapshot["delivery_fee_minor"]
            total_minor = quote_snapshot["total_minor"]
    quantities = {str(item.dish_id): item.quantity for item in cart_items}
    if state.requested_screen is CatalogScreen.HOME:
        return state, RenderData(
            cart=cart, cart_quote=quote, checkout_suspended=checkout_suspended
        )
    if state.requested_screen is CatalogScreen.CATEGORIES:
        categories = await menu.list_categories()
        state = state.model_copy(
            update={
                "categories_offset": normalize_offset(
                    state.categories_offset,
                    len(categories.categories),
                    CATEGORIES_PAGE_SIZE,
                )
            }
        )
        return state, RenderData(
            categories=categories,
            cart=cart,
            cart_quote=quote,
            checkout_suspended=checkout_suspended,
        )
    if state.requested_screen is CatalogScreen.DISH_LIST:
        category = state.category_id
        if not category:
            raise ValueError("catalog category is missing")
        page = await menu.browse_menu(category, state.offset, 5)
        if not page.items and state.offset > 0:
            recovered_offset = max(0, state.offset - 5)
            page = await menu.browse_menu(category, recovered_offset, 5)
            state = state.model_copy(update={"offset": recovered_offset})
        return state, RenderData(
            menu_page=page,
            cart=cart,
            cart_quote=quote,
            cart_quantities=quantities,
            checkout_suspended=checkout_suspended,
        )
    if state.requested_screen is CatalogScreen.DISH_DETAIL:
        if not state.selected_dish_id:
            raise ValueError("catalog dish is missing")
        selected_dish_id = UUID(state.selected_dish_id)
        dish = (
            prefetched_dish
            if prefetched_dish is not None
            and prefetched_dish.dish_id == selected_dish_id
            else await menu.get_dish(selected_dish_id)
        )
        return state, RenderData(
            dish=dish,
            cart=cart,
            cart_quote=quote,
            cart_quantities=quantities,
            checkout_suspended=checkout_suspended,
        )
    return state, RenderData(
        cart=cart,
        cart_quote=quote,
        delivery_fee_minor=delivery_fee_minor,
        total_minor=total_minor,
        checkout_suspended=checkout_suspended,
    )


async def run_catalog_update(
    *,
    service: AgentService,
    menu_factory: Callable[[], CatalogMenu],
    bot: Any,
    chat_id: int,
    conversation_id: str,
    telegram_user_id: int | None = None,
    update_id: int | None,
    payload: object | None = None,
    callback_message_id: int | None = None,
    recovery: bool = False,
    recovery_screen: CatalogScreen = CatalogScreen.HOME,
    recovery_dish_id: UUID | None = None,
    checkout_delivery: Callable[[AgentResponse], Awaitable[object]] | None = None,
    media_root: Path | None = None,
) -> str:
    """Run prepare/delivery/ack under AgentService's single thread lock."""
    started = perf_counter()
    lock_wait_started = started
    business: dict[str, Any] | None = None
    initialization: dict[str, Any] = {}
    mcp_mutation = 0.0
    reads = CatalogReadTimings()
    ui_render = 0.0
    rendered_data: tuple[CatalogUiState, RenderData] | None = None
    async with service.thread_lifecycle(conversation_id):
        lock_wait = perf_counter() - lock_wait_started
        checkpoint_started = perf_counter()
        values = await service.checkpoint_values_unlocked(conversation_id)
        if "draft_revision" not in values:
            # A missing key is the canonical pristine business revision. Persist it
            # with the first catalog checkpoint without incrementing on navigation.
            values["draft_revision"] = 0
            initialization["draft_revision"] = 0
        checkpoint_load = perf_counter() - checkpoint_started
        if update_id is not None:
            processed_ids = {
                item.get("update_id")
                for item in values.get("processed_updates", [])
                if isinstance(item, dict)
            }
            highest = values.get("highest_update_id")
            if update_id in processed_ids or (
                isinstance(highest, int) and update_id <= highest
            ):
                _timing(
                    "catalog_replay",
                    started,
                    lock_wait=lock_wait,
                    checkpoint_load=checkpoint_load,
                )
                return "replay"
        state = CatalogUiState.from_checkpoint(values.get("catalog_ui"))
        if recovery:
            if (
                recovery_screen is CatalogScreen.DISH_DETAIL
                and recovery_dish_id is None
            ):
                raise ValueError("dish recovery requires a dish id")
            current_stage = values.get("order_stage", "idle")
            if (
                current_stage in _CHECKOUT_STAGES
                and values.get("checkout_suspended") is not True
            ):
                business = {
                    "checkout_suspended": True,
                    "checkout_return_stage": current_stage,
                    "checkout_suspend_mode": (
                        "cart" if recovery_screen is CatalogScreen.CART else "catalog"
                    ),
                    "checkout_navigation_id": secrets.token_urlsafe(9),
                    "summary_session_id": None,
                    "quote_snapshot": (
                        None
                        if current_stage == "awaiting_confirmation"
                        else values.get("quote_snapshot")
                    ),
                }
                values.update(business)
            business = dict(business or {})
            business.update(
                post_cancel_navigation_id=None,
                catalog_recovery_screen=None,
            )
            values.update(business)
            retired = list(state.retired_tokens)
            if state.active_token:
                retired.append(state.active_token)
            if state.pending_render is not None:
                retired.append(state.pending_render.token)
            state = state.model_copy(
                update={
                    "requested_screen": recovery_screen,
                    "pending_render": None,
                    "active_token": None,
                    "active_actions": [],
                    "retired_tokens": retired[-32:],
                    "category_id": None,
                    "offset": 0,
                    "selected_dish_id": (
                        str(recovery_dish_id)
                        if recovery_screen is CatalogScreen.DISH_DETAIL
                        else None
                    ),
                    "categories_offset": 0,
                    "cart_return": None,
                }
            )
        else:
            action, stale_reason = resolve_callback_with_reason(
                state,
                payload,
                message_id=callback_message_id,
                draft_revision=values.get("draft_revision"),
            )
            if action is None:
                logger.info(
                    "Catalog callback rejected as stale",
                    extra={
                        "operation": "catalog_stale_reason",
                        "stale_reason": stale_reason,
                    },
                )
                _timing(
                    "catalog_stale",
                    started,
                    lock_wait=lock_wait,
                    checkpoint_load=checkpoint_load,
                )
                return "stale"
            if action.kind in {
                CatalogActionKind.DISH_NOOP,
                CatalogActionKind.QUANTITY_NOOP,
            }:
                _timing(
                    "catalog_quantity_noop",
                    started,
                    lock_wait=lock_wait,
                    checkpoint_load=checkpoint_load,
                )
                return "noop"
            if action.kind is CatalogActionKind.CANCEL_CHECKOUT:
                if (
                    checkout_delivery is None
                    or values.get("checkout_suspended") is not True
                ):
                    return "unavailable"
                invalidated = _invalidate_catalog_authority(state)
                cancelled = await service.start_catalog_order_action_unlocked(
                    conversation_id,
                    update_id,
                    invalidated.to_checkpoint(),
                    action="cancel_checkout",
                    draft_revision=int(values.get("draft_revision", 0)),
                    confirmation_id=values.get("checkout_navigation_id"),
                )
                if cancelled.replayed:
                    return "replay"
                await checkout_delivery(cancelled.response)
                return "cancel_checkout"
            if action.kind is CatalogActionKind.CHECKOUT:
                suspended = values.get("checkout_suspended") is True
                if checkout_delivery is None or (
                    not _cart_items(values) and not suspended
                ):
                    return "unavailable"
                invalidated = _invalidate_catalog_authority(state)
                if suspended:
                    checkout = await service.start_catalog_order_action_unlocked(
                        conversation_id,
                        update_id,
                        invalidated.to_checkpoint(),
                        action="resume_checkout",
                        draft_revision=int(values.get("draft_revision", 0)),
                        confirmation_id=values.get("checkout_navigation_id"),
                    )
                else:
                    checkout = await service.start_catalog_checkout_unlocked(
                        conversation_id,
                        update_id,
                        invalidated.to_checkpoint(),
                        telegram_user_id=telegram_user_id,
                    )
                if checkout.replayed:
                    _timing(
                        "catalog_checkout_replay",
                        started,
                        lock_wait=lock_wait,
                        checkpoint_load=checkpoint_load,
                    )
                    return "replay"
                delivery_started = perf_counter()
                await checkout_delivery(checkout.response)
                _timing(
                    "catalog_checkout",
                    started,
                    lock_wait=lock_wait,
                    checkpoint_load=checkpoint_load,
                    telegram_delivery=perf_counter() - delivery_started,
                )
                return "checkout"
            if action.kind is CatalogActionKind.CLEAR_CART:
                if checkout_delivery is None or not _cart_items(values):
                    return "unavailable"
                invalidated = _invalidate_catalog_authority(state)
                clear_result = await service.start_catalog_order_action_unlocked(
                    conversation_id,
                    update_id,
                    invalidated.to_checkpoint(),
                    action="clear",
                    draft_revision=int(values.get("draft_revision", 0)),
                )
                if clear_result.replayed:
                    return "replay"
                await checkout_delivery(clear_result.response)
                return "clear_cart"
            if action.kind in _MUTATION_ACTIONS:
                try:
                    async with _timed_menu_session(menu_factory, reads) as menu:
                        values, business, prefetched_dish = await _mutate_cart(
                            menu, values, action
                        )
                        # The post-mutation screen still performs fresh authoritative
                        # reads, but reuses this one gateway session instead of paying
                        # a second subprocess/connection setup on every +/- tap.
                        rendered_data = await _render_data(
                            menu,
                            state,
                            values,
                            prefetched_dish=prefetched_dish,
                        )
                    # Compatibility aggregate for the established LIVE dashboard.
                    # Detailed setup/tool/shutdown children below must not be added
                    # to this parent again when interpreting total_ms.
                    mcp_mutation = reads.catalog_io
                except (CartOperationError, TypeError, ValueError):
                    _timing(
                        "catalog_mutation_rejected",
                        started,
                        lock_wait=lock_wait,
                        checkpoint_load=checkpoint_load,
                        reads=reads,
                    )
                    return "unavailable"
            elif action.kind not in _NAVIGATION_ACTIONS:
                return "unavailable"
            if action.kind in _NAVIGATION_ACTIONS:
                # Category offsets are clamped by _render_data using the single
                # authoritative list_categories result. Reading it here as well
                # previously created a second stdio session and duplicate tool call.
                state = navigate(state, action, total_items=None)

        if rendered_data is None:
            async with _timed_menu_session(menu_factory, reads) as menu:
                state, data = await _render_data(menu, state, values)
                if (
                    recovery
                    and recovery_screen is CatalogScreen.DISH_DETAIL
                    and data.dish is not None
                ):
                    state = state.model_copy(update={"category_id": data.dish.category})
        else:
            state, data = rendered_data
        ui_render_started = perf_counter()
        rendered = render_screen(state, data)
        prepared = prepare_render(
            state,
            rendered,
            token=_fresh_token(state),
            draft_revision=(
                values.get("draft_revision")
                if isinstance(values.get("draft_revision"), int)
                else None
            ),
        )
        ui_render = perf_counter() - ui_render_started
        checkpoint_save_started = perf_counter()
        checkpoint_business = dict(initialization)
        if business is not None:
            checkpoint_business.update(business)
        committed = await service.commit_catalog_unlocked(
            conversation_id,
            update_id,
            prepared.to_checkpoint(),
            business=checkpoint_business or None,
        )
        checkpoint_save = perf_counter() - checkpoint_save_started
        if committed.replayed:
            _timing(
                "catalog_replay",
                started,
                lock_wait=lock_wait,
                checkpoint_load=checkpoint_load,
                graph_checkpoint=checkpoint_save,
                ui_render=ui_render,
                reads=reads,
            )
            return "replay"
        pending = prepared.pending_render
        if pending is None:  # pragma: no cover - prepare_render invariant
            raise RuntimeError("catalog pending render is missing")
        delivery_started = perf_counter()
        delivered = await deliver_catalog_screen(
            bot,
            chat_id=chat_id,
            pending=pending,
            # A reply-keyboard «Меню» is an explicit recovery request. Telegram
            # cannot tell the bot that the client deleted its local history, so
            # editing an old acknowledged message may succeed invisibly. A new
            # user-initiated HOME is deliberately sent instead; inline catalog
            # navigation remains edit-first.
            active_message_id=None if recovery else state.active_message_id,
            active_message_kind=state.active_message_kind,
            active_media_path=state.active_media_path,
            media_root=media_root,
        )
        telegram_delivery = perf_counter() - delivery_started
        if delivered.outcome is not CatalogDeliveryOutcome.SUCCESS:
            _timing(
                "catalog_delivery_unknown",
                started,
                lock_wait=lock_wait,
                checkpoint_load=checkpoint_load,
                mcp_mutation=mcp_mutation,
                graph_checkpoint=checkpoint_save,
                telegram_delivery=telegram_delivery,
                ui_render=ui_render,
                reads=reads,
            )
            return "unknown"
        old_message_id = state.active_message_id
        acknowledged = acknowledge_render(
            prepared,
            token=pending.token,
            message_id=delivered.message_id,
            message_kind=delivered.message_kind,
            media_path=delivered.media_path,
        )
        acknowledgement_started = perf_counter()
        await service.acknowledge_catalog_unlocked(
            conversation_id, acknowledged.to_checkpoint()
        )
        if (
            delivered.replaced_message
            and old_message_id is not None
            and old_message_id != delivered.message_id
        ):
            try:
                await bot.delete_message(chat_id=chat_id, message_id=old_message_id)
            except Exception:
                try:
                    await bot.edit_message_reply_markup(
                        chat_id=chat_id,
                        message_id=old_message_id,
                        reply_markup=None,
                    )
                except Exception as exc:
                    logger.warning(
                        "Catalog replacement cleanup failed",
                        extra={
                            "exception_type": type(exc).__name__,
                            "operation": "catalog_cleanup",
                        },
                    )
        _timing(
            "catalog_mutation" if business is not None else "catalog_navigation",
            started,
            lock_wait=lock_wait,
            checkpoint_load=checkpoint_load,
            mcp_mutation=mcp_mutation,
            graph_checkpoint=checkpoint_save,
            telegram_delivery=telegram_delivery,
            acknowledgement=perf_counter() - acknowledgement_started,
            ui_render=ui_render,
            reads=reads,
        )
        return "delivered"
