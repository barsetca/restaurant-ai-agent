import asyncio
import io
import os
from pathlib import Path

import pytest
from PIL import Image

from app.bot.catalog_media import caption_fits, resolve_catalog_media


@pytest.fixture(autouse=True)
def synchronous_worker_in_sandbox(monkeypatch):
    async def run(function, *args):
        return function(*args)

    monkeypatch.setattr("app.bot.catalog_media.asyncio.to_thread", run)


def image_bytes(format_name: str = "JPEG", size: tuple[int, int] = (16, 12)) -> bytes:
    output = io.BytesIO()
    Image.new("RGB", size, "red").save(output, format=format_name)
    return output.getvalue()


@pytest.mark.parametrize(
    "reference",
    [
        "../x.jpg",
        "/x.jpg",
        "https://x/y.jpg",
        "dishes\\x.jpg",
        "dishes/../x.jpg",
        "dishes//x.jpg",
        "other/x.jpg",
        "dishes/x.webp",
        "dishes/Upper.JPG",
        "dishes/sub/x.jpg",
        "dishes/not ok.jpg",
    ],
)
async def test_invalid_media_references_fall_back(
    tmp_path: Path, reference: str
) -> None:
    assert await resolve_catalog_media(tmp_path, reference) is None


@pytest.mark.parametrize(
    ("extension", "format_name"), [("jpg", "JPEG"), ("jpeg", "JPEG"), ("png", "PNG")]
)
async def test_jpeg_and_png_are_decoded(
    tmp_path: Path, extension: str, format_name: str
) -> None:
    dishes = tmp_path / "dishes"
    dishes.mkdir()
    path = dishes / f"dish.{extension}"
    path.write_bytes(image_bytes(format_name))
    result = await resolve_catalog_media(tmp_path, f"dishes/dish.{extension}")
    assert result is not None and result.content == path.read_bytes()


async def test_corrupt_mismatched_oversized_and_missing_media_fall_back(
    tmp_path: Path,
) -> None:
    dishes = tmp_path / "dishes"
    dishes.mkdir()
    (dishes / "corrupt.jpg").write_bytes(b"not-an-image")
    (dishes / "mismatch.jpg").write_bytes(image_bytes("PNG"))
    (dishes / "large.jpg").write_bytes(b"x" * (5 * 1024 * 1024 + 1))
    for name in ("corrupt.jpg", "mismatch.jpg", "large.jpg", "missing.jpg"):
        assert await resolve_catalog_media(tmp_path, f"dishes/{name}") is None


async def test_dimension_and_pixel_limits_fall_back(tmp_path: Path) -> None:
    dishes = tmp_path / "dishes"
    dishes.mkdir()
    (dishes / "wide.png").write_bytes(image_bytes("PNG", (4097, 1)))
    (dishes / "pixels.png").write_bytes(image_bytes("PNG", (4001, 4000)))
    assert await resolve_catalog_media(tmp_path, "dishes/wide.png") is None
    assert await resolve_catalog_media(tmp_path, "dishes/pixels.png") is None


async def test_symlinked_directory_file_and_nonregular_file_fall_back(
    tmp_path: Path,
) -> None:
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "dish.jpg").write_bytes(image_bytes())
    linked_root = tmp_path / "linked-root"
    linked_root.mkdir()
    (linked_root / "dishes").symlink_to(outside, target_is_directory=True)
    assert await resolve_catalog_media(linked_root, "dishes/dish.jpg") is None

    dishes = tmp_path / "dishes"
    dishes.mkdir()
    (dishes / "linked.jpg").symlink_to(outside / "dish.jpg")
    (dishes / "fifo.jpg").mkdir()
    assert await resolve_catalog_media(tmp_path, "dishes/linked.jpg") is None
    assert await resolve_catalog_media(tmp_path, "dishes/fifo.jpg") is None


async def test_fifo_falls_back_without_blocking(tmp_path: Path) -> None:
    dishes = tmp_path / "dishes"
    dishes.mkdir()
    os.mkfifo(dishes / "fifo.jpg")
    result = await asyncio.wait_for(
        resolve_catalog_media(tmp_path, "dishes/fifo.jpg"), timeout=1
    )
    assert result is None


def test_caption_counts_rendered_html_entities_tags_unicode_and_emoji() -> None:
    assert caption_fits("<b>" + "я" * 1022 + "&amp;</b>", "HTML")
    assert not caption_fits("<b>" + "я" * 1024 + "&amp;</b>", "HTML")
    assert caption_fits("😀" * 1024, "HTML")
    assert not caption_fits("😀" * 1025, "HTML")
