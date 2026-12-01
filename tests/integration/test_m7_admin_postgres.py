import os
from datetime import UTC, datetime, timedelta
from urllib.parse import urlparse
from uuid import uuid4

import httpx
import pytest
from sqlalchemy import delete
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.admin.unanswered import UNANSWERED_LIMIT, UnansweredQuestionRepository
from app.core.config import Settings
from app.db.models import UnansweredQuestion
from app.main import create_app


def _database_url() -> str:
    url = os.getenv("TEST_DATABASE_URL", "")
    if not url:
        pytest.skip("TEST_DATABASE_URL is not set")
    name = urlparse(url.replace("postgresql+asyncpg", "postgresql")).path.lower()
    if "test" not in name:
        pytest.fail("TEST_DATABASE_URL must use a database containing 'test'")
    return url


@pytest.mark.integration
async def test_unanswered_repository_and_protected_bounded_escaped_view():
    engine = create_async_engine(_database_url())
    sessions = async_sessionmaker(engine, expire_on_commit=False)
    marker = uuid4().hex
    ids = [uuid4() for _ in range(UNANSWERED_LIMIT + 2)]
    try:
        async with sessions() as session, session.begin():
            session.add_all(
                [
                    UnansweredQuestion(
                        id=item_id,
                        sanitized_question=(
                            f"{marker}-<script>alert(1)</script>"
                            if index == 0
                            else f"{marker}-{index}"
                        ),
                        escalation_status="pending",
                        created_at=(
                            datetime.now(UTC) + timedelta(days=1)
                            if index == 0
                            else datetime.now(UTC)
                        ),
                    )
                    for index, item_id in enumerate(ids)
                ]
            )
        repository = UnansweredQuestionRepository(engine)
        rows = await repository.latest(limit=1000)
        assert len(rows) == UNANSWERED_LIMIT

        settings = Settings(
            _env_file=None,
            admin_enabled=True,
            admin_username="admin_test",
            admin_password="synthetic-password",
            admin_csrf_secret="synthetic-csrf-secret-at-least-32-characters",
        )
        app = create_app(settings)
        app.state.db_engine = engine
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as client:
            denied = await client.get("/admin/unanswered")
            response = await client.get(
                "/admin/unanswered", auth=("admin_test", "synthetic-password")
            )
        assert denied.status_code == 401
        assert response.status_code == 200
        assert "&lt;script&gt;" in response.text
        assert "<script>" not in response.text
        assert response.text.count(marker) <= UNANSWERED_LIMIT
    finally:
        async with sessions() as session, session.begin():
            await session.execute(
                delete(UnansweredQuestion).where(UnansweredQuestion.id.in_(ids))
            )
        await engine.dispose()
