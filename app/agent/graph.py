import logging
from collections.abc import Awaitable, Callable
from contextvars import ContextVar, Token
from typing import Any, Protocol

from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.graph import END, START, StateGraph
from langgraph.graph.state import CompiledStateGraph

from app.agent.router import route_message
from app.agent.state import AgentIntent, AgentState
from app.orders.context import append_interaction
from app.orders.contracts import InteractionEvent, OrderActionPlan, OrderIntentProposal
from app.orders.dialog import OrderDialog
from app.rag.answer_service import (
    FALLBACK_MESSAGE,
    TECHNICAL_FALLBACK_MESSAGE,
    FaqOutcomeObserver,
    emit_faq_outcome,
)

logger = logging.getLogger(__name__)

FaqStartHook = Callable[[], Awaitable[None]]
_FAQ_START_HOOK: ContextVar[FaqStartHook | None] = ContextVar(
    "faq_start_hook", default=None
)


def set_faq_start_hook(hook: FaqStartHook | None) -> Token[FaqStartHook | None]:
    """Install a task-local Telegram feedback hook without checkpoint state."""
    return _FAQ_START_HOOK.set(hook)


def reset_faq_start_hook(token: Token[FaqStartHook | None]) -> None:
    _FAQ_START_HOOK.reset(token)


ORDER_PLACEHOLDER_MESSAGE = (
    "Оформление заказов пока недоступно. Сейчас я могу ответить на вопросы о ресторане."
)


class FaqAnswerService(Protocol):
    async def answer(self, question: str) -> str: ...


def build_agent_graph(
    faq_assistant: FaqAnswerService | None,
    checkpointer: BaseCheckpointSaver | None = None,
    *,
    order_dialog: OrderDialog | None = None,
    faq_outcome_observer: FaqOutcomeObserver | None = None,
) -> CompiledStateGraph:
    def replay_result(state: AgentState) -> tuple[bool, str, str | None]:
        update_id = state.get("update_id")
        if update_id is None:
            return False, "", None
        for processed in state.get("processed_updates", []):
            if processed.get("update_id") == update_id:
                return (
                    True,
                    str(processed.get("response") or FALLBACK_MESSAGE),
                    processed.get("error_code"),
                )
        highest = state.get("highest_update_id")
        if highest is not None and update_id <= highest:
            return True, "Это сообщение уже обработано.", "stale_update"
        return False, "", None

    def record_update(state: AgentState, changes: dict[str, Any]) -> dict[str, Any]:
        proposal_data = state.get("action_proposal")
        semantic = "contact_input"
        if state.get("intent") == "faq":
            semantic = "faq"
        elif state.get("intent") == "unknown":
            semantic = "unknown"
        elif isinstance(proposal_data, dict):
            try:
                if "operations" in proposal_data:
                    OrderActionPlan.model_validate(proposal_data)
                    semantic = "cart_batch"
                else:
                    semantic = OrderIntentProposal.model_validate(proposal_data).action
            except Exception:
                semantic = "unknown"

        error_code = changes.get("error_code")
        if error_code is None:
            event_outcome = "handled"
        elif error_code in {
            "order_clarification",
            "dish_ambiguous",
            "dish_not_found",
            "batch_dish_ambiguous",
            "batch_dish_not_found",
            "empty_cart",
            "invalid_contact",
            "invalid_requested_at",
            "explicit_confirmation_required",
            "confirmation_not_ready",
        }:
            event_outcome = "clarified"
        elif isinstance(error_code, str) and (
            error_code.endswith("_error") or error_code.endswith("_unavailable")
        ):
            event_outcome = "failed"
        else:
            event_outcome = "rejected"

        trusted_dish_name = changes.get("last_referenced_dish_name")
        event = InteractionEvent(
            source="callback" if state.get("callback_action") else "text",
            semantic=semantic,
            outcome=event_outcome,
            dish_name=(
                trusted_dish_name
                if isinstance(trusted_dish_name, str) and trusted_dish_name
                else None
            ),
        )
        history = changes.get(
            "recent_interactions",
            state.get("recent_interactions", []),
        )
        changes["recent_interactions"] = append_interaction(history, event)
        changes["last_action"] = event.semantic

        update_id = state.get("update_id")
        if update_id is None:
            return changes
        processed = list(state.get("processed_updates", []))
        processed.append(
            {
                "update_id": update_id,
                "response": changes.get("response") or FALLBACK_MESSAGE,
                "error_code": changes.get("error_code"),
            }
        )
        changes["processed_updates"] = processed[-32:]
        changes["highest_update_id"] = max(
            update_id, state.get("highest_update_id") or update_id
        )
        return changes

    async def routing_node(state: AgentState) -> dict[str, Any]:
        replay, response, error_code = replay_result(state)
        if replay:
            return {"intent": "replay", "response": response, "error_code": error_code}
        if isinstance(state.get("catalog_transition"), dict):
            return {"intent": "catalog"}
        if state.get("catalog_order_action") in {
            "checkout",
            "resume_checkout",
            "clear",
        }:
            catalog_action = state.get("catalog_order_action")
            return {
                "intent": "order",
                "action_proposal": OrderIntentProposal(
                    action=catalog_action
                ).model_dump(mode="json"),
                "turn_count": state.get("turn_count", 0) + 1,
            }
        if order_dialog is not None:
            intent, proposal = await order_dialog.classify(state)
            changes: dict[str, Any] = {
                "intent": intent,
                "action_proposal": proposal,
                "turn_count": state.get("turn_count", 0) + 1,
            }
            if state.get("pending_clarification") and intent in {"faq", "unknown"}:
                changes["pending_clarification"] = None
            return changes
        return {
            "intent": route_message(state["user_message"]),
            "turn_count": state.get("turn_count", 0) + 1,
        }

    async def faq_node(state: AgentState) -> dict[str, Any]:
        hook = _FAQ_START_HOOK.get()
        if hook is not None:
            try:
                await hook()
            except Exception as exc:
                logger.warning(
                    "FAQ processing feedback failed",
                    extra={"exception_type": type(exc).__name__},
                )
        if faq_assistant is None:
            logger.info(
                "Agent route diagnostic",
                extra={"final_route": "faq", "fallback_reason": "faq_unavailable"},
            )
            await emit_faq_outcome(
                faq_outcome_observer,
                state["user_message"],
                "unavailable",
                "faq_unavailable",
            )
            return record_update(
                state, {"response": TECHNICAL_FALLBACK_MESSAGE, "error_code": "faq_unavailable"}
            )
        try:
            response = await faq_assistant.answer(state["user_message"])
        except Exception as exc:
            # Do not log the user message or exception text: either may contain PII.
            logger.error(
                "FAQ graph node failed",
                extra={
                    "exception_type": type(exc).__name__,
                    "final_route": "faq",
                    "fallback_reason": "faq_error",
                },
            )
            await emit_faq_outcome(
                faq_outcome_observer,
                state["user_message"],
                "error",
                "faq_error",
            )
            return record_update(
                state, {"response": TECHNICAL_FALLBACK_MESSAGE, "error_code": "faq_error"}
            )
        if not response or response == FALLBACK_MESSAGE:
            logger.info(
                "Agent route diagnostic",
                extra={"final_route": "faq", "fallback_reason": "faq_safe_fallback"},
            )
        return record_update(
            state, {"response": response or FALLBACK_MESSAGE, "error_code": None}
        )

    async def order_placeholder_node(state: AgentState) -> dict[str, Any]:
        return record_update(
            state, {"response": ORDER_PLACEHOLDER_MESSAGE, "error_code": None}
        )

    async def order_node(state: AgentState) -> dict[str, Any]:
        if order_dialog is None:
            changes = {
                "response": ORDER_PLACEHOLDER_MESSAGE,
                "error_code": None,
            }
        else:
            changes = await order_dialog.handle(state)
        if (
            state.get("pending_clarification")
            and "pending_clarification" not in changes
        ):
            changes["pending_clarification"] = None
        catalog_order_ui = state.get("catalog_order_ui")
        if isinstance(catalog_order_ui, dict):
            changes["catalog_ui"] = catalog_order_ui
        changes["catalog_order_action"] = None
        changes["catalog_order_ui"] = None
        return record_update(state, changes)

    async def unknown_node(state: AgentState) -> dict[str, Any]:
        logger.info(
            "Agent route diagnostic",
            extra={
                "final_route": "unknown",
                "fallback_reason": "unsupported_message",
            },
        )
        return record_update(
            state, {"response": "Я виртуальный помощник ресторана. Могу ответить на вопросы о нашем ресторане, меню, доставке и помочь оформить заказ.", "error_code": "unsupported_message"}
        )

    async def replay_node(state: AgentState) -> dict[str, Any]:
        return {
            "response": state.get("response") or FALLBACK_MESSAGE,
            "error_code": state.get("error_code"),
            "catalog_transition": None,
        }

    async def catalog_node(state: AgentState) -> dict[str, Any]:
        transition = state.get("catalog_transition")
        if not isinstance(transition, dict):
            return {"response": FALLBACK_MESSAGE, "error_code": "catalog_invalid"}
        catalog_ui = transition.get("catalog_ui")
        if not isinstance(catalog_ui, dict):
            # Backward-compatible shape used by accepted A3.3 checkpoints/tests.
            catalog_ui = transition
        changes: dict[str, Any] = {
            "catalog_ui": catalog_ui,
            "catalog_transition": None,
            "response": "Каталог обновлён.",
            "error_code": None,
        }
        business = transition.get("business")
        if isinstance(business, dict):
            allowed = {
                "cart",
                "quote_snapshot",
                "confirmed_order",
                "draft_revision",
                "order_stage",
                "last_referenced_dish_id",
                "last_referenced_dish_name",
                "pending_action",
                "pending_batch",
                "candidates",
                "checkout_suspended",
                "checkout_return_stage",
                "checkout_suspend_mode",
                "checkout_navigation_id",
                "summary_session_id",
                "post_cancel_navigation_id",
                "catalog_recovery_screen",
            }
            changes.update(
                {key: value for key, value in business.items() if key in allowed}
            )
        update_id = state.get("update_id")
        if update_id is not None:
            processed = list(state.get("processed_updates", []))
            processed.append(
                {
                    "update_id": update_id,
                    "response": changes["response"],
                    "error_code": None,
                }
            )
            changes["processed_updates"] = processed[-32:]
            changes["highest_update_id"] = max(
                update_id, state.get("highest_update_id") or update_id
            )
        return changes

    async def select_route(state: AgentState) -> AgentIntent:
        return state["intent"]

    workflow = StateGraph(AgentState)
    workflow.add_node("route", routing_node)
    workflow.add_node("faq", faq_node)
    workflow.add_node("order", order_node)
    workflow.add_node("unknown", unknown_node)
    workflow.add_node("replay", replay_node)
    workflow.add_node("catalog", catalog_node)
    workflow.add_edge(START, "route")
    workflow.add_conditional_edges(
        "route",
        select_route,
        {
            "faq": "faq",
            "order": "order",
            "unknown": "unknown",
            "replay": "replay",
            "catalog": "catalog",
        },
    )
    workflow.add_edge("faq", END)
    workflow.add_edge("order", END)
    workflow.add_edge("unknown", END)
    workflow.add_edge("replay", END)
    workflow.add_edge("catalog", END)
    return workflow.compile(checkpointer=checkpointer)
