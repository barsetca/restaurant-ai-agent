import asyncio
import io
import os
import re
import stat
import warnings
from dataclasses import dataclass
from html.parser import HTMLParser
from pathlib import Path, PurePosixPath

from PIL import Image

MAX_MEDIA_BYTES = 5 * 1024 * 1024
MAX_MEDIA_SIDE = 4096
MAX_MEDIA_PIXELS = 16_000_000
MAX_CAPTION_CHARACTERS = 1024
_FILENAME = re.compile(r"^[A-Za-z0-9_-]+\.(?:jpg|jpeg|png)$")
_FORMAT_BY_EXTENSION = {"jpg": "JPEG", "jpeg": "JPEG", "png": "PNG"}


@dataclass(frozen=True)
class ResolvedCatalogMedia:
    reference: str
    content: bytes


class _VisibleTextParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []

    def handle_data(self, data: str) -> None:
        self.parts.append(data)


def caption_fits(text: str, parse_mode: str) -> bool:
    if parse_mode.casefold() != "html":
        return len(text) <= MAX_CAPTION_CHARACTERS
    try:
        parser = _VisibleTextParser()
        parser.feed(text)
        parser.close()
    except (TypeError, ValueError):
        return False
    return len("".join(parser.parts)) <= MAX_CAPTION_CHARACTERS


def _validated_reference(reference: str) -> tuple[str, str]:
    if not reference or "\\" in reference or "://" in reference:
        raise ValueError("invalid_reference")
    raw_parts = reference.split("/")
    if (
        len(raw_parts) != 2
        or raw_parts[0] != "dishes"
        or any(part in {"", ".", ".."} for part in raw_parts)
    ):
        raise ValueError("invalid_reference")
    path = PurePosixPath(reference)
    if path.is_absolute() or path.parts != ("dishes", path.name):
        raise ValueError("invalid_reference")
    if not _FILENAME.fullmatch(path.name):
        raise ValueError("invalid_reference")
    extension = path.suffix[1:]
    return path.name, _FORMAT_BY_EXTENSION[extension]


def _read_and_validate(root: Path, reference: str) -> ResolvedCatalogMedia:
    filename, expected_format = _validated_reference(reference)
    directory_flags = (
        os.O_RDONLY | getattr(os, "O_DIRECTORY", 0) | getattr(os, "O_NOFOLLOW", 0)
    )
    file_flags = (
        os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
    )
    root_fd = os.open(root, directory_flags)
    try:
        dishes_fd = os.open("dishes", directory_flags, dir_fd=root_fd)
        try:
            file_fd = os.open(filename, file_flags, dir_fd=dishes_fd)
            try:
                metadata = os.fstat(file_fd)
                if (
                    not stat.S_ISREG(metadata.st_mode)
                    or metadata.st_size > MAX_MEDIA_BYTES
                ):
                    raise ValueError("invalid_file")
                chunks: list[bytes] = []
                remaining = MAX_MEDIA_BYTES + 1
                while remaining:
                    chunk = os.read(file_fd, min(64 * 1024, remaining))
                    if not chunk:
                        break
                    chunks.append(chunk)
                    remaining -= len(chunk)
                content = b"".join(chunks)
                if not content or len(content) > MAX_MEDIA_BYTES:
                    raise ValueError("invalid_file")
            finally:
                os.close(file_fd)
        finally:
            os.close(dishes_fd)
    finally:
        os.close(root_fd)

    with warnings.catch_warnings():
        warnings.simplefilter("error", Image.DecompressionBombWarning)
        with Image.open(io.BytesIO(content)) as image:
            if image.format != expected_format:
                raise ValueError("format_mismatch")
            width, height = image.size
            if (
                width <= 0
                or height <= 0
                or max(width, height) > MAX_MEDIA_SIDE
                or width * height > MAX_MEDIA_PIXELS
            ):
                raise ValueError("invalid_dimensions")
            image.verify()
        with Image.open(io.BytesIO(content)) as image:
            image.load()
    return ResolvedCatalogMedia(reference=reference, content=content)


async def resolve_catalog_media(
    media_root: Path | None, reference: str | None
) -> ResolvedCatalogMedia | None:
    if media_root is None or reference is None:
        return None
    try:
        _validated_reference(reference)
        return await asyncio.to_thread(_read_and_validate, media_root, reference)
    except Exception:
        return None
