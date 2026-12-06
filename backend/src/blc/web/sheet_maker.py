"""The photo-to-sheet function the web app calls (spec 055)."""

from __future__ import annotations

from collections.abc import Callable, Sequence

from langchain_core.language_models import BaseChatModel

from blc.beo_vision import Photo
from blc.photo_sheet import PhotoSheet, photos_to_pull_sheet

PhotoSheetMaker = Callable[[Sequence[Photo]], PhotoSheet]


def build_sheet_maker(llm: BaseChatModel) -> PhotoSheetMaker:
    """photos -> photos_to_pull_sheet(photos, llm). No model call until it is used."""
    def make(photos: Sequence[Photo]) -> PhotoSheet:
        return photos_to_pull_sheet(photos, llm)
    return make
