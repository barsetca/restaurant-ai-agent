import logging
import re
import unicodedata
from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncEngine, async_sessionmaker

from app.db.models import UnansweredQuestion

logger = logging.getLogger(__name__)

SENSITIVE_MARKER = "[SENSITIVE CONTENT REDACTED]"
UNSAFE_MARKER = "[UNSAFE QUESTION REDACTED]"
PENDING_STATUS = "pending"
UNANSWERED_LIMIT = 100

_EMAIL = re.compile(r"\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b", re.I)
_PHONE = re.compile(r"(?<!\w)(?:\+?\d[\d ()-]{7,}\d)(?!\w)")
_HANDLE = re.compile(r"(?<!\w)@[A-Za-z0-9_]{5,32}\b")
_TOKEN = re.compile(
    r"\b(?:sk-[A-Za-z0-9_-]{12,}|\d{6,12}:[A-Za-z0-9_-]{20,})\b",
    re.I,
)
_LABELED_CREDENTIAL = re.compile(
    r"\b(?:password|пароль|token|токен|api[_ -]?key)\s*[:=]\s*\S{4,}",
    re.I,
)
_INTRODUCTION = re.compile(
    r"\b(?:меня зовут|мо[йя] адрес|мой телефон|пишите мне|"
    r"call me|my name is|my address|my phone)\b",
    re.I,
)


def sanitize_unanswered_question(question: object) -> str:
    if not isinstance(question, str):
        return UNSAFE_MARKER
    if any(unicodedata.category(character).startswith("C") for character in question):
        return UNSAFE_MARKER
    normalized = " ".join(question.split())
    if not normalized or len(normalized) > 500:
        return UNSAFE_MARKER
    if any(
        pattern.search(normalized)
        for pattern in (
            _EMAIL,
            _PHONE,
            _HANDLE,
            _TOKEN,
            _LABELED_CREDENTIAL,
            _INTRODUCTION,
        )
    ):
        return SENSITIVE_MARKER
    return normalized


class UnansweredQuestionRepository:
    def __init__(self, engine: AsyncEngine) -> None:
        self._sessions = async_sessionmaker(engine, expire_on_commit=False)

    async def add(self, sanitized_question: str) -> None:
        async with self._sessions() as session, session.begin():
            session.add(
                UnansweredQuestion(
                    id=uuid4(),
                    sanitized_question=sanitized_question,
                    escalation_status=PENDING_STATUS,
                )
            )

    async def latest(self, limit: int = UNANSWERED_LIMIT):
        bounded = min(max(limit, 1), UNANSWERED_LIMIT)
        async with self._sessions() as session:
            rows = await session.scalars(
                select(UnansweredQuestion)
                .order_by(
                    UnansweredQuestion.created_at.desc(),
                    UnansweredQuestion.id.desc(),
                )
                .limit(bounded)
            )
            return tuple(rows.all())


class FaqOutcomePersistence:
    def __init__(self, repository: UnansweredQuestionRepository) -> None:
        self._repository = repository

    async def observe(self, question: str, outcome: str, reason: str) -> str:
        del reason
        if outcome not in {"fallback", "unavailable", "error"}:
            return "not_applicable"
        try:
            await self._repository.add(sanitize_unanswered_question(question))
            return "stored"
        except Exception as exc:
            logger.error(
                "Unanswered question persistence failed",
                extra={"exception_type": type(exc).__name__},
            )
            return "failed"
