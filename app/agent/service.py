import logging
from asyncio import Lock
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from dataclasses import dataclass
from typing import Any, Protocol
from weakref import WeakValueDictionary

from langgraph.checkpoint.base import BaseCheckpointSaver
from langchain_core.runnables import RunnableConfig

from app.agent.graph import (
    FaqAnswerService,
    build_agent_graph,
    reset_faq_start_hook,
    set_faq_start_hook,
)
from app.orders.dialog import OrderDialog
from app.agent.state import AgentState
from app.rag.answer_service import FALLBACK_MESSAGE, FaqOutcomeObserver

logger = logging.getLogger(__name__)


class AsyncAgentGraph(Protocol):
    async def ainvoke(
        self,
        input: AgentState,
        config: RunnableConfig | None = None,
    ) -> dict[str, Any]: ...

    async def aget_state(self, config: RunnableConfig) -> Any: ...

    async def aupdate_state(
        self, config: RunnableConfig, values: dict[str, Any]
    ) -> Any: ...


class MissingConversationIdError(ValueError):
    """Raised when a persistent graph invocation has no isolated thread ID."""


@dataclass(frozen=True)
class AgentResponse:
    text: str
    order_stage: str | None
    draft_revision: int | None
    error_code: str | None
    destructive_confirmation_id: str | None = None
    clarification_id: str | None = None
    checkout_session_id: str | None = None
    checkout_suspended: bool = False
    checkout_suspend_mode: str | None = None
    checkout_just_suspended: bool = False
    checkout_navigation_id: str | None = None
    summary_session_id: str | None = None
    delivery_picker: dict[str, Any] | None = None
    post_cancel_navigation_id: str | None = None
    catalog_recovery_screen: str | None = None
    stale_summary_navigation_id: str | None = None
    last_action: str | None = None
    last_referenced_dish_id: str | None = None
    catalog_open_dish_id: str | None = None
    can_start_new_order: bool = False


@dataclass(frozen=True)
class CatalogCommitResult:
    state: dict[str, Any]
    replayed: bool


@dataclass(frozen=True)
class CatalogCheckoutResult:
    response: AgentResponse
    replayed: bool


class AgentService:
    def __init__(
        self, graph: AsyncAgentGraph, *, persistence_required: bool = False
    ) -> None:
        self._graph = graph
        self._persistence_required = persistence_required
        self._thread_locks: WeakValueDictionary[str, Lock] = WeakValueDictionary()
        self._thread_locks_guard = Lock()

    async def _lock_for_thread(self, thread_id: str) -> Lock:
        async with self._thread_locks_guard:
            lock = self._thread_locks.get(thread_id)
            if lock is None:
                lock = Lock()
                self._thread_locks[thread_id] = lock
            return lock

    @asynccontextmanager
    async def thread_lifecycle(self, thread_id: str) -> AsyncIterator[None]:
        """Own the single same-thread lock for the complete Telegram lifecycle."""
        lock = await self._lock_for_thread(thread_id)
        async with lock:
            yield

    async def handle_message(
        self,
        message: str,
        conversation_id: str | None = None,
        update_id: int | None = None,
        *,
        telegram_user_id: int | None = None,
    ) -> str:
        result = await self.handle_message_result(
            message,
            conversation_id,
            update_id,
            telegram_user_id=telegram_user_id,
        )
        return result.text

    async def handle_message_result(
        self,
        message: str,
        conversation_id: str | None = None,
        update_id: int | None = None,
        *,
        telegram_user_id: int | None = None,
        callback_action: str | None = None,
        callback_revision: int | None = None,
        callback_confirmation_id: str | None = None,
    ) -> AgentResponse:
        if self._persistence_required and not conversation_id:
            raise MissingConversationIdError(
                "conversation_id is required when checkpoint persistence is enabled"
            )

        state_update, config = self._message_input(
            message,
            conversation_id,
            update_id,
            telegram_user_id=telegram_user_id,
            callback_action=callback_action,
            callback_revision=callback_revision,
            callback_confirmation_id=callback_confirmation_id,
        )

        if self._persistence_required:
            async with self.thread_lifecycle(conversation_id or ""):
                return await self._invoke_result(state_update, config)
        return await self._invoke_result(state_update, config)

    def _message_input(
        self,
        message: str,
        conversation_id: str | None,
        update_id: int | None,
        *,
        telegram_user_id: int | None = None,
        callback_action: str | None = None,
        callback_revision: int | None = None,
        callback_confirmation_id: str | None = None,
    ) -> tuple[AgentState, RunnableConfig | None]:
        state_update: AgentState = {
            "user_message": message,
            "response": "",
            "error_code": None,
            "conversation_id": conversation_id,
            "telegram_user_id": telegram_user_id,
            "update_id": update_id,
            "callback_action": callback_action,
            "callback_revision": callback_revision,
            "callback_confirmation_id": callback_confirmation_id,
            "catalog_open_dish_id": None,
            "checkout_just_suspended": False,
        }
        config: RunnableConfig | None = None
        if conversation_id:
            config = {"configurable": {"thread_id": conversation_id}}

        return state_update, config

    async def handle_message_result_and_deliver(
        self,
        message: str,
        conversation_id: str,
        update_id: int | None,
        deliver: Callable[[AgentResponse], Awaitable[object]],
        *,
        telegram_user_id: int | None = None,
        callback_action: str | None = None,
        callback_revision: int | None = None,
        callback_confirmation_id: str | None = None,
        faq_start_hook: Callable[[], Awaitable[None]] | None = None,
    ) -> AgentResponse:
        state_update, config = self._message_input(
            message,
            conversation_id,
            update_id,
            telegram_user_id=telegram_user_id,
            callback_action=callback_action,
            callback_revision=callback_revision,
            callback_confirmation_id=callback_confirmation_id,
        )
        async with self.thread_lifecycle(conversation_id):
            state_update = await self._route_stale_summary_recovery_unlocked(
                state_update, config
            )
            hook_token = set_faq_start_hook(faq_start_hook)
            try:
                result = await self._invoke_result(state_update, config)
                await deliver(result)
                return result
            finally:
                reset_faq_start_hook(hook_token)

    async def _route_stale_summary_recovery_unlocked(
        self,
        state_update: AgentState,
        config: RunnableConfig | None,
    ) -> AgentState:
        """Map only stale summary business callbacks to an internal safe route."""
        if (
            not self._persistence_required
            or config is None
            or state_update.get("callback_action") not in {"confirm", "edit", "cancel"}
        ):
            return state_update
        snapshot = await self._graph.aget_state(config)
        values = dict(snapshot.values)
        if values.get("order_stage") != "awaiting_confirmation":
            return state_update
        current_revision = values.get("draft_revision")
        current_session = values.get("summary_session_id")
        if (
            state_update.get("callback_revision") == current_revision
            and isinstance(current_session, str)
            and state_update.get("callback_confirmation_id") == current_session
        ):
            return state_update
        routed = dict(state_update)
        routed.update(
            callback_action="recover_stale_summary",
            callback_revision=current_revision,
            callback_confirmation_id=None,
        )
        return routed  # type: ignore[return-value]

    async def checkpoint_values_unlocked(self, conversation_id: str) -> dict[str, Any]:
        snapshot = await self._graph.aget_state(
            {"configurable": {"thread_id": conversation_id}}
        )
        values = getattr(snapshot, "values", None)
        return dict(values) if isinstance(values, dict) else {}

    async def mark_global_keyboard_offered(self, conversation_id: str) -> None:
        """Persist only an offer attempt, never a client-visibility guarantee."""
        async with self.thread_lifecycle(conversation_id):
            await self._graph.aupdate_state(
                {"configurable": {"thread_id": conversation_id}},
                {"global_keyboard_offered": True},
            )

    async def commit_catalog_unlocked(
        self,
        conversation_id: str,
        update_id: int | None,
        catalog_ui: dict[str, Any],
        *,
        business: dict[str, Any] | None = None,
    ) -> CatalogCommitResult:
        transition: dict[str, Any] = {"catalog_ui": catalog_ui}
        if business is not None:
            transition["business"] = business
        result = await self._graph.ainvoke(
            {
                "user_message": "",
                "conversation_id": conversation_id,
                "update_id": update_id,
                "catalog_transition": transition,
            },
            config={"configurable": {"thread_id": conversation_id}},
        )
        return CatalogCommitResult(
            state=dict(result), replayed=result.get("intent") == "replay"
        )

    async def start_catalog_checkout_unlocked(
        self,
        conversation_id: str,
        update_id: int | None,
        catalog_ui: dict[str, Any],
        *,
        telegram_user_id: int | None = None,
    ) -> CatalogCheckoutResult:
        result = await self._graph.ainvoke(
            {
                "user_message": "",
                "conversation_id": conversation_id,
                "telegram_user_id": telegram_user_id,
                "update_id": update_id,
                "catalog_order_action": "checkout",
                "catalog_order_ui": catalog_ui,
                "callback_action": None,
                "callback_revision": None,
                "callback_confirmation_id": None,
            },
            config={"configurable": {"thread_id": conversation_id}},
        )
        return CatalogCheckoutResult(
            response=self._result_to_response(result),
            replayed=result.get("intent") == "replay",
        )

    async def start_catalog_order_action_unlocked(
        self,
        conversation_id: str,
        update_id: int | None,
        catalog_ui: dict[str, Any],
        *,
        action: str,
        draft_revision: int,
        confirmation_id: str | None = None,
    ) -> CatalogCheckoutResult:
        callback_action = (
            action if action in {"resume_checkout", "cancel_checkout"} else None
        )
        result = await self._graph.ainvoke(
            {
                "user_message": "",
                "conversation_id": conversation_id,
                "update_id": update_id,
                "catalog_order_action": action,
                "catalog_order_ui": catalog_ui,
                "callback_action": callback_action,
                "callback_revision": draft_revision if callback_action else None,
                "callback_confirmation_id": confirmation_id,
            },
            config={"configurable": {"thread_id": conversation_id}},
        )
        return CatalogCheckoutResult(
            response=self._result_to_response(result),
            replayed=result.get("intent") == "replay",
        )

    async def acknowledge_catalog_unlocked(
        self, conversation_id: str, catalog_ui: dict[str, Any]
    ) -> None:
        await self._graph.aupdate_state(
            {"configurable": {"thread_id": conversation_id}},
            {"catalog_ui": catalog_ui},
        )

    async def _invoke(
        self,
        state_update: AgentState,
        config: RunnableConfig | None,
    ) -> str:
        return (await self._invoke_result(state_update, config)).text

    async def _invoke_result(
        self,
        state_update: AgentState,
        config: RunnableConfig | None,
    ) -> AgentResponse:
        try:
            result = await self._graph.ainvoke(state_update, config=config)
        except Exception as exc:
            # Graph errors must not expose input state, PII, or exception details.
            logger.error(
                "Agent graph execution failed",
                extra={"exception_type": type(exc).__name__},
            )
            return AgentResponse(FALLBACK_MESSAGE, None, None, "agent_error")
        return self._result_to_response(result)

    @staticmethod
    def _result_to_response(result: dict[str, Any]) -> AgentResponse:
        response = result.get("response")
        text = (
            response.strip()
            if isinstance(response, str) and response.strip()
            else FALLBACK_MESSAGE
        )
        revision = result.get("draft_revision")
        pending = result.get("pending_destructive_action")
        confirmation_id = (
            pending.get("confirmation_id") if isinstance(pending, dict) else None
        )
        clarification = result.get("pending_clarification")
        clarification_id = (
            clarification.get("clarification_id")
            if isinstance(clarification, dict)
            and clarification.get("reason") == "order_intent"
            else None
        )
        checkout_session_id = result.get("checkout_session_id")
        checkout_navigation_id = result.get("checkout_navigation_id")
        summary_session_id = result.get("summary_session_id")
        delivery_picker = result.get("delivery_picker")
        post_cancel_navigation_id = result.get("post_cancel_navigation_id")
        catalog_recovery_screen = result.get("catalog_recovery_screen")
        stale_summary_navigation_id = result.get("stale_summary_navigation_id")
        return AgentResponse(
            text=text,
            order_stage=result.get("order_stage")
            if isinstance(result.get("order_stage"), str)
            else None,
            draft_revision=revision if isinstance(revision, int) else None,
            error_code=result.get("error_code")
            if isinstance(result.get("error_code"), str)
            else None,
            destructive_confirmation_id=(
                confirmation_id if isinstance(confirmation_id, str) else None
            ),
            clarification_id=(
                clarification_id if isinstance(clarification_id, str) else None
            ),
            checkout_session_id=(
                checkout_session_id if isinstance(checkout_session_id, str) else None
            ),
            checkout_suspended=result.get("checkout_suspended") is True,
            checkout_suspend_mode=(
                result.get("checkout_suspend_mode")
                if isinstance(result.get("checkout_suspend_mode"), str)
                else None
            ),
            checkout_just_suspended=result.get("checkout_just_suspended") is True,
            checkout_navigation_id=(
                checkout_navigation_id
                if isinstance(checkout_navigation_id, str)
                else None
            ),
            summary_session_id=(
                summary_session_id if isinstance(summary_session_id, str) else None
            ),
            delivery_picker=(
                delivery_picker if isinstance(delivery_picker, dict) else None
            ),
            post_cancel_navigation_id=(
                post_cancel_navigation_id
                if isinstance(post_cancel_navigation_id, str)
                else None
            ),
            catalog_recovery_screen=(
                catalog_recovery_screen
                if isinstance(catalog_recovery_screen, str)
                else None
            ),
            stale_summary_navigation_id=(
                stale_summary_navigation_id
                if isinstance(stale_summary_navigation_id, str)
                else None
            ),
            last_action=(
                result.get("last_action")
                if isinstance(result.get("last_action"), str)
                else None
            ),
            last_referenced_dish_id=(
                result.get("last_referenced_dish_id")
                if isinstance(result.get("last_referenced_dish_id"), str)
                else None
            ),
            catalog_open_dish_id=(
                result.get("catalog_open_dish_id")
                if isinstance(result.get("catalog_open_dish_id"), str)
                else None
            ),
            can_start_new_order=(result.get("order_stage") == "confirmed"),
        )


def build_agent_service(
    faq_assistant: FaqAnswerService | None,
    checkpointer: BaseCheckpointSaver | None = None,
    *,
    order_dialog: OrderDialog | None = None,
    faq_outcome_observer: FaqOutcomeObserver | None = None,
) -> AgentService:
    graph_kwargs: dict[str, Any] = {"checkpointer": checkpointer}
    if faq_outcome_observer is not None:
        graph_kwargs["faq_outcome_observer"] = faq_outcome_observer
    graph = (
        build_agent_graph(faq_assistant, **graph_kwargs)
        if order_dialog is None
        else build_agent_graph(
            faq_assistant,
            order_dialog=order_dialog,
            **graph_kwargs,
        )
    )
    return AgentService(
        graph,
        persistence_required=checkpointer is not None,
    )
