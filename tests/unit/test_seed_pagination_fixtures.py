import pytest

from scripts.seed_pagination_fixtures import (
    FIXTURES,
    MAIN_CATEGORY,
    require_explicit_development_environment,
    validate_fixtures,
)


def test_fixture_shape_is_deterministic_and_safe() -> None:
    validate_fixtures()
    assert len(FIXTURES) == 20
    assert len({item.id for item in FIXTURES}) == len(FIXTURES)
    assert len({item.source_row_id for item in FIXTURES}) == len(FIXTURES)
    assert sum(item.available for item in FIXTURES) == 18
    assert (
        sum(item.category == MAIN_CATEGORY and item.available for item in FIXTURES)
        == 12
    )
    assert all(item.values()["image_path"] is None for item in FIXTURES)


def test_fixture_mutation_requires_explicit_development(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("APP_ENV", raising=False)
    with pytest.raises(RuntimeError):
        require_explicit_development_environment()
    monkeypatch.setenv("APP_ENV", "production")
    with pytest.raises(RuntimeError):
        require_explicit_development_environment()
    monkeypatch.setenv("APP_ENV", "development")
    require_explicit_development_environment()
