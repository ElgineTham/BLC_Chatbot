"""read_beo_photos: one vision-model call that turns BEO photos into a BeoDraft (spec 052)."""

from __future__ import annotations

import base64
from collections.abc import Sequence

from langchain_core.language_models import BaseChatModel
from langchain_core.messages import HumanMessage

from blc.beo_vision.draft import BeoDraft, build_draft
from blc.beo_vision.photos import Photo
from blc.beo_vision.prompt import BEO_TOOL, BEO_TOOL_NAME, PROMPT

MAX_PHOTOS: int = 6


class VisionError(RuntimeError):
    """The model call failed, or the reply had no usable record_beo call."""


def _message(photos: Sequence[Photo]) -> HumanMessage:
    content: list[str | dict] = [{"type": "text", "text": PROMPT}]
    for photo in photos:
        encoded = base64.b64encode(photo.data).decode("ascii")
        content.append({"type": "text", "text": f"Photo: {photo.name}"})
        content.append(
            {"type": "image_url", "image_url": {"url": f"data:{photo.media_type};base64,{encoded}"}}
        )
    return HumanMessage(content=content)


def _record_args(reply: object) -> dict[str, object]:
    for call in getattr(reply, "tool_calls", None) or []:
        if call.get("name") == BEO_TOOL_NAME:
            args = call.get("args")
            if isinstance(args, dict):
                return args
            raise VisionError(f"{BEO_TOOL_NAME} arguments are not an object")
    raise VisionError(f"the model reply has no {BEO_TOOL_NAME} call")


def read_beo_photos(photos: Sequence[Photo], llm: BaseChatModel) -> BeoDraft:
    """Reads one BEO from its pages. ValueError for a bad photo count; VisionError on model trouble."""
    if not photos or len(photos) > MAX_PHOTOS:
        raise ValueError(f"give 1 to {MAX_PHOTOS} photos, got {len(photos)}")
    try:
        bound = llm.bind_tools([BEO_TOOL], tool_choice=BEO_TOOL_NAME)
        reply = bound.invoke([_message(photos)])
    except Exception as exc:  # any provider failure is a VisionError
        raise VisionError(f"model call failed: {exc}") from exc
    return build_draft(_record_args(reply))
