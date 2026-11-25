from collections import Counter

import pytest

from scripts.seed_dish_images import (
    DEV_DISH_IMAGES,
    require_explicit_development_environment,
)
from scripts.seed_menu import DEV_MENU_ITEMS


def test_image_seed_matches_all_stable_menu_ids_and_formats() -> None:
    assert set(DEV_DISH_IMAGES) == {item.id for item in DEV_MENU_ITEMS}
    assert Counter(path.rsplit(".", 1)[1] for path in DEV_DISH_IMAGES.values()) == {
        "jpg": 13,
        "png": 2,
    }
    assert len(set(DEV_DISH_IMAGES.values())) == 15


@pytest.mark.parametrize(
    "value", [None, "", "dev", "local", "production", "Development"]
)
def test_image_seed_requires_explicit_exact_development(
    monkeypatch, value: str | None
) -> None:
    if value is None:
        monkeypatch.delenv("APP_ENV", raising=False)
    else:
        monkeypatch.setenv("APP_ENV", value)
    with pytest.raises(RuntimeError, match="APP_ENV=development"):
        require_explicit_development_environment()


def test_image_seed_accepts_explicit_development(monkeypatch) -> None:
    monkeypatch.setenv("APP_ENV", "development")
    require_explicit_development_environment()
