from typing import Any, Literal, TypedDict

AgentIntent = Literal["faq", "order", "unknown", "replay", "catalog"]


class AgentState(TypedDict, total=False):
    """Serializable state persisted by the LangGraph checkpointer."""

    user_message: str
    intent: AgentIntent
    response: str
    error_code: str | None
    conversation_id: str | None
    telegram_user_id: int | None
    turn_count: int
    update_id: int | None
    callback_action: str | None
    callback_revision: int | None
    callback_confirmation_id: str | None
    checkout_session_id: str | None
    checkout_owner_user_id: int | None
    checkout_suspended: bool
    checkout_return_stage: str | None
    checkout_suspend_mode: str | None
    checkout_just_suspended: bool
    checkout_navigation_id: str | None
    summary_session_id: str | None
    delivery_picker: dict[str, Any] | None
    post_cancel_navigation_id: str | None
    catalog_recovery_screen: str | None
    stale_summary_navigation_id: str | None
    highest_update_id: int | None
    processed_updates: list[dict[str, Any]]
    action_proposal: dict[str, Any] | None
    order_stage: str
    cart: list[dict[str, Any]]
    pending_action: dict[str, Any] | None
    pending_destructive_action: dict[str, Any] | None
    pending_clarification: dict[str, Any] | None
    pending_batch: dict[str, Any] | None
    candidates: list[dict[str, Any]]
    contacts: dict[str, Any]
    quote_snapshot: dict[str, Any] | None
    draft_revision: int
    confirmed_order: dict[str, Any] | None
    confirmed_order_archive: list[dict[str, Any]]
    placement_confirmation_key: str | None
    placement_reconciliation_pending: bool
    durable_order_reference: dict[str, str] | None
    recent_interactions: list[dict[str, Any]]
    last_action: str | None
    last_referenced_dish_name: str | None
    last_referenced_dish_id: str | None
    catalog_ui: dict[str, Any]
    catalog_transition: dict[str, Any] | None
    catalog_order_action: str | None
    catalog_order_ui: dict[str, Any] | None
    catalog_open_dish_id: str | None
    # Best-effort server-side record that the global keyboard was offered.  It
    # never claims that Telegram rendered it on the user's device.
    global_keyboard_offered: bool
