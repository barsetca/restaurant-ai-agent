import asyncio
import io
import threading
from contextlib import suppress
from pathlib import Path

from PIL import Image

from app.bot import catalog_media


def _write_jpeg(root: Path) -> None:
    dishes = root / "dishes"
    dishes.mkdir()
    output = io.BytesIO()
    Image.new("RGB", (16, 12), "blue").save(output, "JPEG")
    (dishes / "dish.jpg").write_bytes(output.getvalue())


async def test_resolver_runs_worker_off_loop_and_keeps_loop_available(
    tmp_path: Path, monkeypatch
) -> None:
    _write_jpeg(tmp_path)
    loop_thread = threading.get_ident()
    worker_thread: list[int] = []
    worker_started = threading.Event()
    worker_release = threading.Event()
    original = catalog_media._read_and_validate

    def controlled_worker(root: Path, reference: str):
        worker_thread.append(threading.get_ident())
        worker_started.set()
        assert worker_release.wait(timeout=2)
        return original(root, reference)

    monkeypatch.setattr(catalog_media, "_read_and_validate", controlled_worker)
    task = asyncio.create_task(
        catalog_media.resolve_catalog_media(tmp_path, "dishes/dish.jpg")
    )
    try:
        async with asyncio.timeout(5):
            while not worker_started.is_set():
                await asyncio.sleep(0)
        loop_progressed = False
        await asyncio.sleep(0)
        loop_progressed = True
        worker_release.set()
        result = await task
    finally:
        worker_release.set()
        if not task.done():
            task.cancel()
            with suppress(asyncio.CancelledError):
                await task

    assert loop_progressed
    assert worker_thread and worker_thread[0] != loop_thread
    assert result is not None


async def test_worker_exception_is_safe_text_fallback(
    tmp_path: Path, monkeypatch
) -> None:
    def failing_worker(root: Path, reference: str):
        del root, reference
        raise RuntimeError("synthetic worker failure")

    monkeypatch.setattr(catalog_media, "_read_and_validate", failing_worker)
    assert (
        await catalog_media.resolve_catalog_media(tmp_path, "dishes/dish.jpg") is None
    )
