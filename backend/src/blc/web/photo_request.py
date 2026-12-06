"""Validation of POST /api/pull-sheet request bodies (spec 055)."""

from __future__ import annotations

import base64
import binascii
from typing import Any

from blc.beo_vision import MAX_PHOTO_BYTES, MAX_PHOTOS, PHOTO_TYPES, Photo
from blc.web.requests import BadRequest

PHOTO_SHEET_URL: str = "/api/pull-sheet"


class PhotoTooLarge(ValueError):
    """A decoded photo is over MAX_PHOTO_BYTES; the message names the photo."""


def _parse_photo(index: int, item: Any) -> Photo:
    where = f"photos[{index}]"
    if not isinstance(item, dict):
        raise BadRequest(f"{where} must be an object.")
    name = item.get("name")
    if not isinstance(name, str) or not name.strip():
        raise BadRequest(f"{where}.name must be a non-blank string.")
    media_type = item.get("media_type")
    allowed = sorted(set(PHOTO_TYPES.values()))
    if not isinstance(media_type, str) or media_type not in allowed:
        raise BadRequest(f"{where}.media_type must be one of {', '.join(allowed)}.")
    encoded = item.get("data")
    if not isinstance(encoded, str):
        raise BadRequest(f"{where}.data must be a base64 string.")
    try:
        decoded = base64.b64decode(encoded, validate=True)
    except (binascii.Error, ValueError):
        raise BadRequest(f"{where}.data is not valid base64.") from None
    if not decoded:
        raise BadRequest(f"{where}.data is empty.")
    if len(decoded) > MAX_PHOTO_BYTES:
        raise PhotoTooLarge(f"{where} ({name}) is larger than {MAX_PHOTO_BYTES} bytes.")
    return Photo(name, decoded, media_type)


def parse_photo_request(body: Any) -> list[Photo]:
    """Return the decoded photos in order, or raise BadRequest / PhotoTooLarge."""
    if not isinstance(body, dict):
        raise BadRequest("Request body must be a JSON object.")
    photos = body.get("photos")
    if not isinstance(photos, list):
        raise BadRequest("photos must be a list.")
    if not photos or len(photos) > MAX_PHOTOS:
        raise BadRequest(f"photos must hold 1 to {MAX_PHOTOS} photos.")
    return [_parse_photo(i, item) for i, item in enumerate(photos)]
