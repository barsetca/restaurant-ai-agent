import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock

import httpx
import pytest
from telegram.error import TimedOut

from app.agent.graph import build_agent_graph
from app.agent.service import AgentService
from app.bot.bootstrap import build_telegram_application, start_command
from app.bot.handlers import (
    _normalize_standalone_command,
    _offer_global_keyboard_before_catalog,
    conversation_id_for_update,
    safe_send_reply,
    text_message_handler,
    time_choice_callback_handler,
)

_HMAC_SECRET = "synthetic-hmac-secret-at-least-32-characters"


def _agent_service(
    response: str = "Ресторан работает до 22:00.",
    *,
    stage: str | None = None,
    revision: int | None = None,
    confirmation_id: str | None = None,
    checkout_session_id: str | None = None,
    summary_session_id: str | None = None,
    delivery_picker: dict[str, object] | None = None,
    post_cancel_navigation_id: str | None = None,
    checkout_suspended: bool = False,
    checkout_navigation_id: str | None = None,
    stale_summary_navigation_id: str | None = None,
    last_action: str | None = None,
    last_referenced_dish_id: str | None = None,
    catalog_open_dish_id: str | None = None,
) -> tuple[AgentService, AsyncMock]:
    graph = AsyncMock()
    graph.ainvoke.return_value = {
        "response": response,
        "order_stage": stage,
        "draft_revision": revision,
        "checkout_session_id": checkout_session_id,
        "summary_session_id": summary_session_id,
        "delivery_picker": delivery_picker,
        "post_cancel_navigation_id": post_cancel_navigation_id,
        "checkout_suspended": checkout_suspended,
        "checkout_navigation_id": checkout_navigation_id,
        "stale_summary_navigation_id": stale_summary_navigation_id,
        "last_action": last_action,
        "last_referenced_dish_id": last_referenced_dish_id,
        "catalog_open_dish_id": catalog_open_dish_id,
        "pending_destructive_action": (
            {"confirmation_id": confirmation_id}
            if confirmation_id is not None
            else None
        ),
    }
    return AgentService(graph), graph


def test_bootstrap_reuses_single_application_and_registers_agent_handler() -> None:
    service, _ = _agent_service()
    application = build_telegram_application(
        "123456:synthetic-token",
        service,
        thread_id_hmac_secret=_HMAC_SECRET,
    )
    assert application.bot_data["agent_service"] is service
    assert len(application.handlers[0]) == 4
    assert len(application.error_handlers) == 1


@pytest.mark.asyncio
async def test_legacy_catalog_only_path_offers_global_keyboard_once() -> None:
    graph = AsyncMock()
    graph.aget_state.return_value = SimpleNamespace(values={})
    service = AgentService(graph)
    target = SimpleNamespace(reply_text=AsyncMock())

    await _offer_global_keyboard_before_catalog(service, "legacy-catalog", target)
    graph.aget_state.return_value = SimpleNamespace(
        values={"global_keyboard_offered": True}
    )
    await _offer_global_keyboard_before_catalog(service, "legacy-catalog", target)

    target.reply_text.assert_awaited_once()
    markup = target.reply_text.await_args.kwargs["reply_markup"]
    assert [button.text for button in markup.keyboard[0]] == ["🍽 Меню", "🛒 Корзина"]
    graph.aupdate_state.assert_awaited_once()


@pytest.mark.asyncio
async def test_keyboard_offer_delivery_or_marker_failure_does_not_break_catalog_path() -> (
    None
):
    graph = AsyncMock()
    graph.aget_state.return_value = SimpleNamespace(values={})
    service = AgentService(graph)
    target = SimpleNamespace(reply_text=AsyncMock(side_effect=TimedOut("synthetic")))

    await _offer_global_keyboard_before_catalog(service, "keyboard-failure", target)
    graph.aupdate_state.assert_not_awaited()

    target.reply_text = AsyncMock()
    service.mark_global_keyboard_offered = AsyncMock(
        side_effect=RuntimeError("synthetic")
    )  # type: ignore[method-assign]
    await _offer_global_keyboard_before_catalog(
        service, "keyboard-marker-failure", target
    )
    target.reply_text.assert_awaited_once()


@pytest.mark.parametrize("message", ["Меню", "меню", "МЕНЮ", "мЕнЮ", "  \tМеню  "])
def test_menu_command_normalization_is_exact_and_case_insensitive(message: str) -> None:
    assert _normalize_standalone_command(message) == "меню"
    assert _normalize_standalone_command("покажи меню") != "меню"


async def test_casefolded_menu_command_uses_catalog_recovery(monkeypatch) -> None:
    service, graph = _agent_service()
    message = SimpleNamespace(text="  мЕнЮ  ", chat_id=111, reply_text=AsyncMock())
    update = SimpleNamespace(
        message=message, effective_chat=SimpleNamespace(id=111), update_id=988
    )
    catalog = AsyncMock(return_value="delivered")
    monkeypatch.setattr("app.bot.handlers.run_catalog_update", catalog)
    context = SimpleNamespace(
        bot=SimpleNamespace(),
        application=SimpleNamespace(
            bot=SimpleNamespace(),
            bot_data={
                "agent_service": service,
                "thread_id_hmac_secret": _HMAC_SECRET,
                "thread_id_hmac_key_id": "v1",
                "catalog_menu_factory": lambda: None,
            },
        ),
    )

    await text_message_handler(update, context)

    graph.ainvoke.assert_awaited_once()
    catalog.assert_awaited_once()
    assert catalog.await_args.kwargs["recovery_screen"].value == "categories"


async def test_explicit_dish_request_opens_existing_catalog_detail(monkeypatch) -> None:
    dish_id = "11111111-1111-1111-1111-111111111111"
    service, _ = _agent_service(
        "Тирамису — 7,00 EUR",
        last_action="dish_info",
        last_referenced_dish_id=dish_id,
        catalog_open_dish_id=dish_id,
    )
    message = SimpleNamespace(
        text="Открой карточку тирамису", chat_id=111, reply_text=AsyncMock()
    )
    update = SimpleNamespace(
        message=message, effective_chat=SimpleNamespace(id=111), update_id=989
    )
    catalog = AsyncMock(return_value="delivered")
    monkeypatch.setattr("app.bot.handlers.run_catalog_update", catalog)
    context = SimpleNamespace(
        bot=SimpleNamespace(),
        application=SimpleNamespace(
            bot=SimpleNamespace(),
            bot_data={
                "agent_service": service,
                "thread_id_hmac_secret": _HMAC_SECRET,
                "thread_id_hmac_key_id": "v1",
                "catalog_menu_factory": lambda: None,
            },
        ),
    )

    await text_message_handler(update, context)

    message.reply_text.assert_not_awaited()
    catalog.assert_awaited_once()
    assert catalog.await_args.kwargs["recovery_screen"].value == "dish_detail"
    assert str(catalog.await_args.kwargs["recovery_dish_id"]) == dish_id


async def test_dish_information_keeps_text_without_extra_catalog_message(
    monkeypatch,
) -> None:
    dish_id = "11111111-1111-1111-1111-111111111111"
    service, _ = _agent_service(
        "Тирамису стоит 7,00 EUR.",
        last_action="dish_info",
        last_referenced_dish_id=dish_id,
    )
    message = SimpleNamespace(
        text="Сколько стоит тирамису?", chat_id=111, reply_text=AsyncMock()
    )
    update = SimpleNamespace(
        message=message, effective_chat=SimpleNamespace(id=111), update_id=990
    )
    catalog = AsyncMock(return_value="delivered")
    monkeypatch.setattr("app.bot.handlers.run_catalog_update", catalog)
    context = SimpleNamespace(
        bot=SimpleNamespace(),
        application=SimpleNamespace(
            bot=SimpleNamespace(),
            bot_data={
                "agent_service": service,
                "thread_id_hmac_secret": _HMAC_SECRET,
                "thread_id_hmac_key_id": "v1",
                "catalog_menu_factory": lambda: None,
            },
        ),
    )

    await text_message_handler(update, context)

    assert message.reply_text.await_args.args == ("Тирамису стоит 7,00 EUR.",)
    keyboard = message.reply_text.await_args.kwargs["reply_markup"]
    assert [button.text for button in keyboard.keyboard[0]] == [
        "🍽 Меню",
        "🛒 Корзина",
    ]
    catalog.assert_not_awaited()


async def test_text_message_is_answered_through_agent_service() -> None:
    service, graph = _agent_service()
    message = SimpleNamespace(
        text="До какого времени вы открыты?",
        chat_id=111,
        reply_text=AsyncMock(),
    )
    update = SimpleNamespace(
        message=message, effective_chat=SimpleNamespace(id=111), update_id=987
    )
    context = SimpleNamespace(
        application=SimpleNamespace(
            bot_data={
                "agent_service": service,
                "thread_id_hmac_secret": _HMAC_SECRET,
                "thread_id_hmac_key_id": "v1",
            }
        )
    )

    await text_message_handler(update, context)

    assert message.reply_text.await_args.args == ("Ресторан работает до 22:00.",)
    state = graph.ainvoke.await_args.args[0]
    assert state["user_message"] == "До какого времени вы открыты?"
    assert state["conversation_id"] == conversation_id_for_update(update, _HMAC_SECRET)
    assert state["update_id"] == 987
    assert "111" not in state["conversation_id"]


async def test_start_command_behavior_is_unchanged() -> None:
    message = SimpleNamespace(reply_text=AsyncMock())
    update = SimpleNamespace(message=message)

    await start_command(update, SimpleNamespace())

    assert message.reply_text.await_args.args == ("Restaurant AI Agent is running.",)
    assert (
        message.reply_text.await_args.kwargs["reply_markup"].keyboard[0][0].text
        == "🍽 Меню"
    )


async def test_start_command_uses_agent_state_when_service_is_available() -> None:
    service, graph = _agent_service("Подтвержденный заказ сохранен.")
    message = SimpleNamespace(reply_text=AsyncMock())
    update = SimpleNamespace(
        message=message, effective_chat=SimpleNamespace(id=111), update_id=1001
    )
    context = SimpleNamespace(
        application=SimpleNamespace(
            bot_data={
                "agent_service": service,
                "thread_id_hmac_secret": _HMAC_SECRET,
                "thread_id_hmac_key_id": "v1",
            }
        )
    )
    await start_command(update, context)
    assert message.reply_text.await_args.args == ("Подтвержденный заказ сохранен.",)
    assert (
        message.reply_text.await_args.kwargs["reply_markup"].keyboard[0][0].text
        == "🍽 Меню"
    )
    assert graph.ainvoke.await_args.args[0]["user_message"] == "/start"


async def test_start_recovery_uses_only_resume_menu_cart_and_cancel_actions() -> None:
    service, _ = _agent_service(
        "У вас есть незавершённый заказ.\n\n"
        "Все выбранные блюда и данные доставки сохранены.\n\n"
        "Вы можете продолжить оформление или вернуться в меню.",
        stage="awaiting_confirmation",
        revision=9,
        checkout_suspended=True,
        checkout_navigation_id="session00009",
    )
    message = SimpleNamespace(reply_text=AsyncMock())
    update = SimpleNamespace(
        message=message, effective_chat=SimpleNamespace(id=111), update_id=1002
    )
    context = SimpleNamespace(
        application=SimpleNamespace(
            bot_data={
                "agent_service": service,
                "thread_id_hmac_secret": _HMAC_SECRET,
                "thread_id_hmac_key_id": "v1",
            }
        )
    )
    await start_command(update, context)
    text = message.reply_text.await_args.args[0]
    markup = message.reply_text.await_args.kwargs["reply_markup"]
    labels = [button.text for row in markup.inline_keyboard for button in row]
    assert "черновик" not in text.casefold()
    assert labels == [
        "Вернуться к оформлению",
        "Меню",
        "Корзина",
        "Отменить оформление",
    ]
    assert "Подтвердить" not in labels


async def test_delivery_time_callback_is_forwarded_to_same_agent_thread() -> None:
    service, graph = _agent_service("Введите дату и время в формате ДД.ММ.ГГГГ ЧЧ:ММ.")
    callback_message = SimpleNamespace(reply_text=AsyncMock())
    query = SimpleNamespace(
        data="order:time_manual:4:session00001",
        message=callback_message,
        answer=AsyncMock(),
    )
    update = SimpleNamespace(
        callback_query=query,
        message=None,
        effective_chat=SimpleNamespace(id=111),
        update_id=1002,
    )
    context = SimpleNamespace(
        application=SimpleNamespace(
            bot_data={
                "agent_service": service,
                "thread_id_hmac_secret": _HMAC_SECRET,
                "thread_id_hmac_key_id": "v1",
            }
        )
    )
    await time_choice_callback_handler(update, context)
    query.answer.assert_awaited_once()
    assert graph.ainvoke.await_args.args[0]["user_message"] == "Выбрать дату и время"
    assert graph.ainvoke.await_args.args[0]["callback_action"] == "time_manual"
    assert graph.ainvoke.await_args.args[0]["callback_revision"] == 4
    assert (
        graph.ainvoke.await_args.args[0]["callback_confirmation_id"] == "session00001"
    )
    callback_message.reply_text.assert_awaited_once()


async def test_time_prompt_adds_two_inline_buttons() -> None:
    service, _ = _agent_service(
        "Выберите дату и время доставки:",
        stage="collecting_time",
        revision=3,
        checkout_session_id="session00001",
    )
    message = SimpleNamespace(text="адрес", chat_id=111, reply_text=AsyncMock())
    update = SimpleNamespace(
        message=message, effective_chat=SimpleNamespace(id=111), update_id=1003
    )
    context = SimpleNamespace(
        application=SimpleNamespace(
            bot_data={
                "agent_service": service,
                "thread_id_hmac_secret": _HMAC_SECRET,
                "thread_id_hmac_key_id": "v1",
            }
        )
    )
    await text_message_handler(update, context)
    markup = message.reply_text.await_args.kwargs["reply_markup"]
    assert [button.text for button in markup.inline_keyboard[0]] == [
        "Как можно скорее",
        "Дата и время",
    ]
    assert [button.text for button in markup.inline_keyboard[3]] == [
        "Отменить оформление"
    ]
    assert markup.inline_keyboard[0][0].callback_data.endswith(":session00001")
    assert markup.inline_keyboard[3][0].callback_data == (
        "order:cancel_checkout:3:session00001"
    )


async def test_confirmation_summary_adds_revision_bound_actions() -> None:
    service, _ = _agent_service(
        "Проверьте заказ:",
        stage="awaiting_confirmation",
        revision=7,
        summary_session_id="session00001",
    )
    message = SimpleNamespace(
        text="как можно скорее", chat_id=111, reply_text=AsyncMock()
    )
    update = SimpleNamespace(
        message=message, effective_chat=SimpleNamespace(id=111), update_id=1004
    )
    context = SimpleNamespace(
        application=SimpleNamespace(
            bot_data={
                "agent_service": service,
                "thread_id_hmac_secret": _HMAC_SECRET,
                "thread_id_hmac_key_id": "v1",
            }
        )
    )
    await text_message_handler(update, context)
    buttons = message.reply_text.await_args.kwargs["reply_markup"].inline_keyboard[0]
    assert [button.text for button in buttons] == [
        "Подтвердить",
        "Изменить",
        "Отменить заказ",
    ]
    assert [button.callback_data for button in buttons] == [
        "order:confirm:7:session00001",
        "order:edit:7:session00001",
        "order:cancel:7:session00001",
    ]


async def test_stale_summary_warning_has_only_recovery_navigation() -> None:
    service, _ = _agent_service(
        "Этот итог заказа устарел. Пожалуйста, откройте актуальный итог заказа.",
        stage="awaiting_confirmation",
        revision=7,
        summary_session_id="summary00001",
        stale_summary_navigation_id="recovery0001",
    )
    message = SimpleNamespace(text="stale", chat_id=111, reply_text=AsyncMock())
    update = SimpleNamespace(
        message=message, effective_chat=SimpleNamespace(id=111), update_id=1010
    )
    context = SimpleNamespace(
        application=SimpleNamespace(
            bot_data={
                "agent_service": service,
                "thread_id_hmac_secret": _HMAC_SECRET,
                "thread_id_hmac_key_id": "v1",
            }
        )
    )
    await text_message_handler(update, context)
    markup = message.reply_text.await_args.kwargs["reply_markup"]
    labels = [button.text for row in markup.inline_keyboard for button in row]
    assert labels == ["Открыть итог заказа", "Меню", "Корзина", "Задать вопрос"]
    assert not {"Подтвердить", "Изменить", "Отменить заказ"} & set(labels)
    assert markup.inline_keyboard[0][0].callback_data == (
        "order:open_summary:7:recovery0001"
    )


async def test_cancel_checkout_completion_has_fresh_menu_and_cart_navigation() -> None:
    service, _ = _agent_service(
        "Оформление отменено. Корзина сохранена.",
        stage="idle",
        revision=8,
        post_cancel_navigation_id="navigate0001",
    )
    message = SimpleNamespace(text="cancel", chat_id=111, reply_text=AsyncMock())
    update = SimpleNamespace(
        message=message, effective_chat=SimpleNamespace(id=111), update_id=1011
    )
    context = SimpleNamespace(
        application=SimpleNamespace(
            bot_data={
                "agent_service": service,
                "thread_id_hmac_secret": _HMAC_SECRET,
                "thread_id_hmac_key_id": "v1",
            }
        )
    )
    await text_message_handler(update, context)
    buttons = message.reply_text.await_args.kwargs["reply_markup"].inline_keyboard[0]
    assert [button.text for button in buttons] == ["Меню", "Корзина"]
    assert [button.callback_data for button in buttons] == [
        "order:post_cancel_menu:8:navigate0001",
        "order:post_cancel_cart:8:navigate0001",
    ]


async def test_concrete_time_requires_session_bound_confirmation() -> None:
    service, _ = _agent_service(
        "Ближайшее доступное время доставки: завтра, 12:00.",
        stage="awaiting_time_confirmation",
        revision=8,
        checkout_session_id="session00002",
    )
    message = SimpleNamespace(text="ASAP", chat_id=111, reply_text=AsyncMock())
    update = SimpleNamespace(
        message=message, effective_chat=SimpleNamespace(id=111), update_id=1005
    )
    context = SimpleNamespace(
        application=SimpleNamespace(
            bot_data={
                "agent_service": service,
                "thread_id_hmac_secret": _HMAC_SECRET,
                "thread_id_hmac_key_id": "v1",
            }
        )
    )
    await text_message_handler(update, context)
    markup = message.reply_text.await_args.kwargs["reply_markup"]
    assert [button.text for button in markup.inline_keyboard[0]] == [
        "Подтвердить",
        "Изменить",
    ]
    assert [button.callback_data for button in markup.inline_keyboard[0]] == [
        "order:confirm_time:8:session00002",
        "order:choose_other_time:8:session00002",
    ]


async def test_date_and_slot_picker_callbacks_are_bounded_and_contain_no_pii() -> None:
    service, _ = _agent_service(
        "Выберите дату доставки",
        stage="awaiting_date_selection",
        revision=12,
        checkout_session_id="session00003",
        delivery_picker={
            "session_id": "session00003",
            "editing": False,
            "today": "2026-11-24",
            "view": "dates",
            "dates": [
                "2026-11-24",
                "2026-11-25",
                "2026-11-26",
                "2026-11-27",
                "2026-11-28",
                "2026-11-30",
            ],
            "slots": [],
            "selected_date": None,
            "date_page": 0,
            "slot_page": 0,
        },
    )
    message = SimpleNamespace(text="Выбрать время", chat_id=111, reply_text=AsyncMock())
    update = SimpleNamespace(
        message=message, effective_chat=SimpleNamespace(id=111), update_id=1006
    )
    context = SimpleNamespace(
        application=SimpleNamespace(
            bot_data={
                "agent_service": service,
                "thread_id_hmac_secret": _HMAC_SECRET,
                "thread_id_hmac_key_id": "v1",
            }
        )
    )
    await text_message_handler(update, context)
    markup = message.reply_text.await_args.kwargs["reply_markup"]
    callbacks = [
        button.callback_data for row in markup.inline_keyboard for button in row
    ]
    assert markup.inline_keyboard[0][0].text == "Как можно скорее"
    assert markup.inline_keyboard[1][0].text == "Сегодня, 24 ноября, вт"
    assert markup.inline_keyboard[2][0].text == "25 ноября, ср"
    assert any(
        button.text == "Следующие даты"
        for row in markup.inline_keyboard
        for button in row
    )
    assert all(len(value.encode()) <= 64 for value in callbacks)
    assert all("Иван" not in value and "+34" not in value for value in callbacks)

    service, _ = _agent_service(
        "Выберите время доставки на 25.11.2026",
        stage="awaiting_slot_selection",
        revision=12,
        checkout_session_id="session00003",
        delivery_picker={
            "session_id": "session00003",
            "editing": False,
            "today": "2026-11-24",
            "view": "slots",
            "dates": ["2026-11-25"],
            "slots": ["2026-11-25T12:00:00+01:00"],
            "selected_date": "2026-11-25",
            "date_page": 0,
            "slot_page": 0,
        },
    )
    message = SimpleNamespace(text="Выбрать время", chat_id=111, reply_text=AsyncMock())
    update.message = message
    context.application.bot_data["agent_service"] = service
    await text_message_handler(update, context)
    slot_markup = message.reply_text.await_args.kwargs["reply_markup"]
    slot_labels = [button.text for row in slot_markup.inline_keyboard for button in row]
    assert "Другая дата" in slot_labels
    assert "Назад" in slot_labels


async def test_new_order_warning_adds_revision_bound_safety_actions() -> None:
    service, _ = _agent_service(
        "Текущий черновик и корзина будут очищены.",
        stage="awaiting_new_order_confirmation",
        revision=8,
        confirmation_id="session00001",
    )
    message = SimpleNamespace(text="Новый заказ", chat_id=111, reply_text=AsyncMock())
    update = SimpleNamespace(
        message=message, effective_chat=SimpleNamespace(id=111), update_id=1005
    )
    context = SimpleNamespace(
        application=SimpleNamespace(
            bot_data={
                "agent_service": service,
                "thread_id_hmac_secret": _HMAC_SECRET,
                "thread_id_hmac_key_id": "v1",
            }
        )
    )
    await text_message_handler(update, context)
    buttons = message.reply_text.await_args.kwargs["reply_markup"].inline_keyboard[0]
    assert [button.text for button in buttons] == [
        "Начать новый заказ",
        "Оставить текущий",
    ]
    assert [button.callback_data for button in buttons] == [
        "order:confirm_new_order:8:session00001",
        "order:keep_current_order:8:session00001",
    ]


async def test_clear_warning_adds_revision_bound_safety_actions() -> None:
    service, _ = _agent_service(
        "Текущая корзина будет очищена.",
        stage="awaiting_clear_confirmation",
        revision=9,
        confirmation_id="session00002",
    )
    message = SimpleNamespace(
        text="Очисти корзину", chat_id=111, reply_text=AsyncMock()
    )
    update = SimpleNamespace(
        message=message, effective_chat=SimpleNamespace(id=111), update_id=1006
    )
    context = SimpleNamespace(
        application=SimpleNamespace(
            bot_data={
                "agent_service": service,
                "thread_id_hmac_secret": _HMAC_SECRET,
                "thread_id_hmac_key_id": "v1",
            }
        )
    )
    await text_message_handler(update, context)
    buttons = message.reply_text.await_args.kwargs["reply_markup"].inline_keyboard[0]
    assert [button.text for button in buttons] == [
        "Очистить корзину",
        "Оставить текущий",
    ]
    assert [button.callback_data for button in buttons] == [
        "order:confirm_clear:9:session00002",
        "order:keep_current_order:9:session00002",
    ]


async def test_destructive_callback_forwards_confirmation_session() -> None:
    service, graph = _agent_service("Новый заказ начат.")
    callback_message = SimpleNamespace(reply_text=AsyncMock())
    query = SimpleNamespace(
        data="order:confirm_new_order:4:session00003",
        message=callback_message,
        answer=AsyncMock(),
    )
    update = SimpleNamespace(
        callback_query=query,
        message=None,
        effective_chat=SimpleNamespace(id=111),
        update_id=1007,
    )
    context = SimpleNamespace(
        application=SimpleNamespace(
            bot_data={
                "agent_service": service,
                "thread_id_hmac_secret": _HMAC_SECRET,
                "thread_id_hmac_key_id": "v1",
            }
        )
    )
    await time_choice_callback_handler(update, context)
    state = graph.ainvoke.await_args.args[0]
    assert state["callback_action"] == "confirm_new_order"
    assert state["callback_revision"] == 4
    assert state["callback_confirmation_id"] == "session00003"


async def test_safe_send_retries_connect_error_then_succeeds(caplog) -> None:
    target = SimpleNamespace(
        reply_text=AsyncMock(side_effect=[httpx.ConnectError("synthetic"), None])
    )
    assert await safe_send_reply(target, "safe response", operation="test_send") is True
    assert target.reply_text.await_count == 2
    assert "safe response" not in caplog.text


async def test_safe_send_exhausts_connect_retry_without_raising(caplog) -> None:
    target = SimpleNamespace(
        reply_text=AsyncMock(side_effect=httpx.ConnectError("synthetic"))
    )
    assert (
        await safe_send_reply(target, "private synthetic text", operation="test_send")
        is False
    )
    assert target.reply_text.await_count == 2
    assert "private synthetic text" not in caplog.text


async def test_safe_send_does_not_retry_ambiguous_timeout(caplog) -> None:
    target = SimpleNamespace(reply_text=AsyncMock(side_effect=TimedOut("synthetic")))
    assert (
        await safe_send_reply(target, "private synthetic text", operation="test_send")
        is False
    )
    assert target.reply_text.await_count == 1
    assert "private synthetic text" not in caplog.text


def test_conversation_identity_is_stable_and_chat_specific() -> None:
    first = SimpleNamespace(message=None, effective_chat=SimpleNamespace(id=111))
    same = SimpleNamespace(message=None, effective_chat=SimpleNamespace(id=111))
    other = SimpleNamespace(message=None, effective_chat=SimpleNamespace(id=222))

    assert conversation_id_for_update(
        first, _HMAC_SECRET
    ) == conversation_id_for_update(same, _HMAC_SECRET)
    assert conversation_id_for_update(
        first, _HMAC_SECRET
    ) != conversation_id_for_update(other, _HMAC_SECRET)
    assert conversation_id_for_update(first, _HMAC_SECRET).startswith("telegram:v1:")
    assert "111" not in conversation_id_for_update(first, _HMAC_SECRET)


def test_conversation_identity_changes_with_key_version_or_secret() -> None:
    update = SimpleNamespace(message=None, effective_chat=SimpleNamespace(id=111))
    first = conversation_id_for_update(update, _HMAC_SECRET, "v1")
    rotated = conversation_id_for_update(
        update,
        "rotated-synthetic-secret-at-least-32-characters",
        "v2",
    )
    assert first != rotated
    assert rotated.startswith("telegram:v2:")


def _faq_handler_fixture(assistant: object, bot: object):
    service = AgentService(build_agent_graph(assistant))
    message = SimpleNamespace(
        text="Когда вы открыты?", chat_id=111, reply_text=AsyncMock()
    )
    update = SimpleNamespace(
        message=message, effective_chat=SimpleNamespace(id=111), update_id=2001
    )
    application = SimpleNamespace(
        bot=bot,
        bot_data={
            "agent_service": service,
            "thread_id_hmac_secret": _HMAC_SECRET,
            "thread_id_hmac_key_id": "v1",
        },
    )
    return update, SimpleNamespace(application=application, bot=bot), message


async def test_faq_typing_failure_does_not_lose_successful_answer() -> None:
    assistant = SimpleNamespace(answer=AsyncMock(return_value="До 22:00."))
    bot = SimpleNamespace(
        send_chat_action=AsyncMock(side_effect=RuntimeError("synthetic"))
    )
    update, context, message = _faq_handler_fixture(assistant, bot)

    await text_message_handler(update, context)

    bot.send_chat_action.assert_awaited_once()
    assert message.reply_text.await_args.args == ("До 22:00.",)


async def test_long_faq_refreshes_typing_until_answer(monkeypatch) -> None:
    release = asyncio.Event()

    async def answer(_: str) -> str:
        await release.wait()
        return "До 22:00."

    monkeypatch.setattr("app.bot.handlers._TYPING_REFRESH_SECONDS", 0.01)
    bot = SimpleNamespace(send_chat_action=AsyncMock())
    update, context, _ = _faq_handler_fixture(SimpleNamespace(answer=answer), bot)
    task = asyncio.create_task(text_message_handler(update, context))
    for _ in range(50):
        if bot.send_chat_action.await_count >= 2:
            break
        await asyncio.sleep(0.005)
    release.set()
    await task
    count = bot.send_chat_action.await_count
    assert count >= 2
    await asyncio.sleep(0.025)
    assert bot.send_chat_action.await_count == count


async def test_faq_exception_stops_typing_and_delivers_fallback(monkeypatch) -> None:
    async def answer(_: str) -> str:
        await asyncio.sleep(0.015)
        raise RuntimeError("synthetic")

    monkeypatch.setattr("app.bot.handlers._TYPING_REFRESH_SECONDS", 0.005)
    bot = SimpleNamespace(send_chat_action=AsyncMock())
    update, context, message = _faq_handler_fixture(SimpleNamespace(answer=answer), bot)
    await text_message_handler(update, context)
    count = bot.send_chat_action.await_count
    assert count >= 2
    assert message.reply_text.await_count == 1
    await asyncio.sleep(0.015)
    assert bot.send_chat_action.await_count == count


async def test_faq_cancellation_cleans_up_typing_task(monkeypatch) -> None:
    entered = asyncio.Event()

    async def answer(_: str) -> str:
        entered.set()
        await asyncio.Event().wait()
        return "unreachable"

    monkeypatch.setattr("app.bot.handlers._TYPING_REFRESH_SECONDS", 0.005)
    bot = SimpleNamespace(send_chat_action=AsyncMock())
    update, context, _ = _faq_handler_fixture(SimpleNamespace(answer=answer), bot)
    task = asyncio.create_task(text_message_handler(update, context))
    await entered.wait()
    await asyncio.sleep(0.012)
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
    count = bot.send_chat_action.await_count
    await asyncio.sleep(0.015)
    assert bot.send_chat_action.await_count == count


async def test_non_faq_route_does_not_start_typing() -> None:
    assistant = SimpleNamespace(answer=AsyncMock(return_value="unreachable"))
    bot = SimpleNamespace(send_chat_action=AsyncMock())
    update, context, _ = _faq_handler_fixture(assistant, bot)
    update.message.text = "!!!"
    await text_message_handler(update, context)
    bot.send_chat_action.assert_not_awaited()
    assistant.answer.assert_not_awaited()
