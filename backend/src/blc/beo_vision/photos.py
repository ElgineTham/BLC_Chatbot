"""Reading one BEO photo from disk (spec 052). The only file reading in the package."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

MAX_PHOTO_BYTES: int = 5 * 1024 * 1024
PHOTO_TYPES: dict[str, str] = {
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
    ".webp": "image/webp",
}


class PhotoError(ValueError):
    """A photo can't be used. The message names the file."""


@dataclass(frozen=True)
class Photo:
    name: str
    data: bytes
    media_type: str


def load_photo(path: str | Path) -> Photo:
    """Reads one photo file. Raises PhotoError for any unusable file."""
    file = Path(path)
    suffix = file.suffix.lower()
    media_type = PHOTO_TYPES.get(suffix)
    if media_type is None:
        hint = " Export it as JPEG." if suffix == ".heic" else ""
        raise PhotoError(
            f"{file}: unsupported photo type {suffix or '(none)'}; "
            f"use one of {', '.join(PHOTO_TYPES)}.{hint}"
        )
    try:
        content = file.read_bytes()
    except OSError as exc:
        raise PhotoError(f"{file}: cannot read file ({exc.strerror or exc})") from None
    if not content:
        raise PhotoError(f"{file}: file is empty")
    if len(content) > MAX_PHOTO_BYTES:
        raise PhotoError(f"{file}: file is larger than {MAX_PHOTO_BYTES} bytes")
    return Photo(file.name, content, media_type)
