"""photos_to_pull_sheet: read the photos, drop unread lines, make the sheet (spec 054 4.1)."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from langchain_core.language_models import BaseChatModel

from blc.beo_vision import BeoDraft, Photo, read_beo_photos
from blc.sheet_generator import BeoFormatError, PullSheet, generate_pull_sheet, read_beo

NO_SHEET_TITLE: str = "No pull sheet:"
GUEST_PROBLEM: str = "guest_count could not be read"


@dataclass(frozen=True)
class UnreadLine:
    number: int
    description: str | None
    qty: object | None
    unit: str | None


@dataclass(frozen=True)
class PhotoSheet:
    draft: BeoDraft
    sheet: PullSheet | None
    unread_lines: tuple[UnreadLine, ...]
    problem: str | None


def _split_lines(draft: BeoDraft) -> tuple[list[object], tuple[UnreadLine, ...]]:
    kept: list[object] = []
    unread: list[UnreadLine] = []
    raw_lines = draft.data.get("lines")
    for index, line in enumerate(raw_lines if isinstance(raw_lines, list) else []):
        bad = (f"lines[{index}].description" in draft.unreadable
               or f"lines[{index}].qty" in draft.unreadable)
        if bad and isinstance(line, dict):
            unread.append(UnreadLine(index + 1, line.get("description"), line.get("qty"), line.get("unit")))
        else:
            kept.append(line)
    return kept, tuple(unread)


def photos_to_pull_sheet(photos: Sequence[Photo], llm: BaseChatModel) -> PhotoSheet:
    """Reads the photos with read_beo_photos, then makes the sheet."""
    draft = read_beo_photos(photos, llm)
    kept, unread = _split_lines(draft)
    if "guest_count" in draft.unreadable:
        return PhotoSheet(draft, None, unread, GUEST_PROBLEM)
    try:
        sheet = generate_pull_sheet(read_beo({**draft.data, "lines": kept}))
    except BeoFormatError as exc:
        return PhotoSheet(draft, None, unread, str(exc))
    return PhotoSheet(draft, sheet, unread, None)
