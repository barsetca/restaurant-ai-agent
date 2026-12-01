import json
import logging
from unittest.mock import AsyncMock

import pytest

from app.admin.unanswered import (
    SENSITIVE_MARKER,
    UNSAFE_MARKER,
    FaqOutcomePersistence,
    sanitize_unanswered_question,
)
from app.agent.graph import build_agent_graph
from app.core.logging import JsonFormatter
from app.rag.answer_service import (
    FALLBACK_MESSAGE,
    TECHNICAL_FALLBACK_MESSAGE,
    FaqAssistant,
)
from app.rag.schemas import AnswerDecision, FaqEntry, RetrievedFaq


def _context():
    return [
        RetrievedFaq(
            entry=FaqEntry(
                source_id="hours",
                category="hours",
                question="Hours?",
                answer="Until 22:00",
            ),
            score=0.9,
        )
    ]


@pytest.mark.parametrize(
    "question",
    [
        "Email me at synthetic@example.test",
        "Call +34600000001",
        "Telegram @synthetic_user",
        "My name is Synthetic Person",
        "token sk-synthetic_token_123456789",
        "password: synthetic-credential",
    ],
)
def test_sensitive_questions_are_replaced_whole(question):
    assert sanitize_unanswered_question(question) == SENSITIVE_MARKER


def test_safe_malformed_and_excessive_questions():
    assert sanitize_unanswered_question("Есть ли парковка?") == (
        "Есть ли парковка?"
    )
    assert sanitize_unanswered_question("") == UNSAFE_MARKER
    assert sanitize_unanswered_question("x" * 501) == UNSAFE_MARKER


@pytest.mark.parametrize(
    "question",
    [
        "Есть\nли парковка?",
        "Есть\x7fли парковка?",
        "Есть\x85ли парковка?",
        "Есть\u200bли парковка?",
    ],
)
def test_controls_and_invisible_unicode_are_not_stored(question):
    assert sanitize_unanswered_question(question) == UNSAFE_MARKER


def test_ordinary_multilingual_question_remains_useful():
    question = "Есть ли веганские блюда? ¿Hay terraza?"
    assert sanitize_unanswered_question(question) == question


async def test_fallback_persists_once_but_answer_and_clarification_do_not():
    repository = AsyncMock()
    observer = FaqOutcomePersistence(repository)
    retrieval = AsyncMock()
    answerer = AsyncMock()
    retrieval.retrieve.return_value = []
    assistant = FaqAssistant(retrieval, answerer, observer)
    assert await assistant.answer("Есть ли парковка?") == FALLBACK_MESSAGE
    repository.add.assert_awaited_once_with("Есть ли парковка?")

    repository.reset_mock()
    retrieval.retrieve.return_value = _context()
    answerer.answer.return_value = AnswerDecision(
        supported=True,
        conflicting=False,
        answer="До 22:00",
        clarification_needed=False,
        clarification="",
    )
    assert await assistant.answer("Часы?") == "До 22:00"
    repository.add.assert_not_awaited()

    answerer.answer.return_value = AnswerDecision(
        supported=False,
        conflicting=False,
        answer="",
        clarification_needed=True,
        clarification="Уточните вопрос",
    )
    clarification = await assistant.answer("Как работает?")
    assert clarification == "Уточните вопрос"
    repository.add.assert_not_awaited()


async def test_persistence_failure_preserves_fallback():
    repository = AsyncMock()
    repository.add.side_effect = RuntimeError("synthetic database details")
    observer = FaqOutcomePersistence(repository)
    retrieval = AsyncMock()
    retrieval.retrieve.return_value = []
    assistant = FaqAssistant(retrieval, AsyncMock(), observer)
    assert await assistant.answer("Есть ли парковка?") == FALLBACK_MESSAGE


async def test_sensitive_fallback_is_redacted_from_storage_and_logs(caplog):
    raw_question = "Email me at synthetic@example.test"
    repository = AsyncMock()
    observer = FaqOutcomePersistence(repository)
    retrieval = AsyncMock()
    retrieval.retrieve.return_value = []
    assistant = FaqAssistant(retrieval, AsyncMock(), observer)
    with caplog.at_level(logging.INFO):
        assert await assistant.answer(raw_question) == FALLBACK_MESSAGE
    repository.add.assert_awaited_once_with(SENSITIVE_MARKER)
    assert raw_question not in caplog.text
    outcome_records = [
        record
        for record in caplog.records
        if getattr(record, "event_category", None) == "faq_outcome"
    ]
    assert len(outcome_records) == 1
    assert outcome_records[0].outcome == "fallback"
    assert outcome_records[0].persistence_result == "stored"


def test_metadata_log_contains_no_question_or_answer():
    record = logging.LogRecord(
        "faq",
        logging.INFO,
        "",
        0,
        "FAQ processing outcome",
        (),
        None,
    )
    record.event_category = "faq_outcome"
    record.final_route = "faq"
    record.outcome = "fallback"
    record.fallback_reason = "no_context"
    record.persistence_result = "stored"
    record.correlation_id = "a" * 32
    payload = json.loads(JsonFormatter().format(record))
    assert payload["event_category"] == "faq_outcome"
    assert payload["persistence_result"] == "stored"
    assert "question" not in payload and "answer" not in payload


@pytest.mark.parametrize(
    ("available", "expected"),
    [(False, "unavailable"), (True, "error")],
)
async def test_graph_unavailable_and_error_outcomes_are_observed(available, expected):
    observer = AsyncMock()
    observer.observe.return_value = "stored"
    assistant = AsyncMock() if available else None
    if assistant is not None:
        assistant.answer.side_effect = RuntimeError("private")
    graph = build_agent_graph(assistant, faq_outcome_observer=observer)
    result = await graph.ainvoke(
        {
            "user_message": "Когда вы открыты?",
            "intent": "unknown",
            "response": "",
            "error_code": None,
            "conversation_id": "synthetic",
        }
    )
    assert result["response"] == TECHNICAL_FALLBACK_MESSAGE
    assert observer.observe.await_args.args[1] == expected


async def test_non_faq_fallback_does_not_create_unanswered_record():
    observer = AsyncMock()
    graph = build_agent_graph(None, faq_outcome_observer=observer)
    result = await graph.ainvoke(
        {
            "user_message": "!!!",
            "intent": "unknown",
            "response": "",
            "error_code": None,
            "conversation_id": "synthetic",
        }
    )
    assert result["response"] == (
        "Я виртуальный помощник ресторана. Могу ответить на вопросы о нашем ресторане, "
        "меню, доставке и помочь оформить заказ."
    )
    observer.observe.assert_not_awaited()
