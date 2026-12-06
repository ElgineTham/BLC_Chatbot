"""Web chat backend (spec 032): FastAPI app that streams the planned flow's answer."""

from __future__ import annotations

from blc.web.answerer import Answerer, ChatTurn, build_answerer
from blc.web.app import (
    LOGO_URL,
    MANIFEST_URL,
    NO_PHOTO_SHEET_MESSAGE,
    PHOTO_ERROR_MESSAGE,
    create_app,
)
from blc.web.photo_request import PHOTO_SHEET_URL
from blc.web.requests import ALLOWED_ROLES, ERROR_MESSAGE, MAX_QUESTION_CHARS
from blc.web.sheet_maker import PhotoSheetMaker, build_sheet_maker

__all__ = [
    "Answerer", "ChatTurn", "build_answerer", "create_app", "LOGO_URL", "MANIFEST_URL",
    "PHOTO_SHEET_URL", "PHOTO_ERROR_MESSAGE", "NO_PHOTO_SHEET_MESSAGE",
    "PhotoSheetMaker", "build_sheet_maker",
    "ALLOWED_ROLES", "ERROR_MESSAGE", "MAX_QUESTION_CHARS",
]
