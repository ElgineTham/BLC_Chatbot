"""Spec 052 section 6.2 (CALL-1 to CALL-3): the model call. Unit tests with a scripted fake model."""
from __future__ import annotations

import base64

import pytest
from langchain_core.messages import AIMessage

from blc.beo_vision import BEO_TOOL_NAME, BeoDraft, VisionError, read_beo_photos


def test_tool_name_constant():
    """Covers: AC-3 (right), section 3. BEO_TOOL_NAME is record_beo."""
    assert BEO_TOOL_NAME == "record_beo"


def test_vision_error_is_runtime_error():
    """Covers: AC-6 (right), section 3. VisionError is a RuntimeError."""
    assert issubclass(VisionError, RuntimeError)


# ---------------------------------------------------------------- CALL-1


def test_call_1_bound_once_with_one_tool(fake_llm_cls, ai_reply, expected_1512, two_photos, tool_name):
    """Covers: AC-3 (right), CALL-1. One bind_tools with one tool named record_beo and tool_choice."""
    llm = fake_llm_cls(ai_reply(expected_1512))
    result = read_beo_photos(two_photos, llm)
    assert isinstance(result, BeoDraft)
    assert len(llm.bind_calls) == 1
    tools, _args, kwargs = llm.bind_calls[0]
    assert len(tools) == 1
    assert tool_name(tools[0]) == "record_beo"
    assert kwargs.get("tool_choice") == "record_beo"


def test_call_1_invoked_once(fake_llm_cls, ai_reply, expected_1512, two_photos):
    """Covers: AC-3 (right), CALL-1. The bound model is invoked exactly once."""
    llm = fake_llm_cls(ai_reply(expected_1512))
    read_beo_photos(two_photos, llm)
    assert len(llm.invoke_calls) == 1


def test_call_1_single_photo_still_one_call(fake_llm_cls, ai_reply, expected_1512, two_photos):
    """Covers: AC-3 (boundary). One photo: still one bind and one invoke."""
    llm = fake_llm_cls(ai_reply(expected_1512))
    read_beo_photos(two_photos[:1], llm)
    assert len(llm.bind_calls) == 1
    assert len(llm.invoke_calls) == 1


# ---------------------------------------------------------------- CALL-2


def test_call_2_photo_bytes_in_order(fake_llm_cls, ai_reply, expected_1512, two_photos):
    """Covers: AC-3 (right), CALL-2. Base64 of both photos is in the invoked messages, front before back."""
    llm = fake_llm_cls(ai_reply(expected_1512))
    read_beo_photos(two_photos, llm)
    text = repr(llm.invoke_calls[0][0])
    front = base64.b64encode(b"front").decode()
    back = base64.b64encode(b"back").decode()
    assert front in text
    assert back in text
    assert text.index(front) < text.index(back)


def test_call_2_order_follows_input_not_name(fake_llm_cls, ai_reply, expected_1512, photo_cls):
    """Covers: AC-3 (boundary), CALL-2. Order follows the list order, not file names or byte values."""
    photos = [photo_cls("z.jpg", b"zzz-first", "image/jpeg"), photo_cls("a.jpg", b"aaa-second", "image/jpeg")]
    llm = fake_llm_cls(ai_reply(expected_1512))
    read_beo_photos(photos, llm)
    text = repr(llm.invoke_calls[0][0])
    first = base64.b64encode(b"zzz-first").decode()
    second = base64.b64encode(b"aaa-second").decode()
    assert text.index(first) < text.index(second)


def test_call_2_every_photo_sent(fake_llm_cls, ai_reply, expected_1512, photo_cls):
    """Covers: AC-3 (boundary), CALL-2. Six photos: all six appear in order."""
    photos = [photo_cls(f"p{i}.png", b"img-%d-bytes" % i, "image/png") for i in range(6)]
    llm = fake_llm_cls(ai_reply(expected_1512))
    read_beo_photos(photos, llm)
    text = repr(llm.invoke_calls[0][0])
    positions = [text.index(base64.b64encode(b"img-%d-bytes" % i).decode()) for i in range(6)]
    assert positions == sorted(positions)


# ---------------------------------------------------------------- CALL-3


def test_call_3_model_raises(fake_llm_cls, two_photos):
    """Covers: AC-6 (wrong), CALL-3. The model raising gives VisionError."""
    llm = fake_llm_cls(raises=RuntimeError("boom"))
    with pytest.raises(VisionError):
        read_beo_photos(two_photos, llm)


def test_call_3_reply_text_only(fake_llm_cls, two_photos):
    """Covers: AC-6 (wrong), CALL-3. A text-only reply (no tool call) gives VisionError."""
    llm = fake_llm_cls(AIMessage(content="I could not read this."))
    with pytest.raises(VisionError):
        read_beo_photos(two_photos, llm)


def test_call_3_other_tool_name(fake_llm_cls, ai_reply, expected_1512, two_photos):
    """Covers: AC-6 (wrong), CALL-3. A call to another tool name gives VisionError."""
    llm = fake_llm_cls(ai_reply(expected_1512, name="other_tool"))
    with pytest.raises(VisionError):
        read_beo_photos(two_photos, llm)


@pytest.mark.parametrize("bad_args", [[1], "text", 5, None])
def test_call_3_non_object_arguments(fake_llm_cls, raw_reply, two_photos, bad_args):
    """Covers: AC-6 (wrong), CALL-3. record_beo with arguments that are not an object gives VisionError."""
    llm = fake_llm_cls(raw_reply(bad_args))
    with pytest.raises(VisionError):
        read_beo_photos(two_photos, llm)


def test_call_3_empty_tool_calls_list(fake_llm_cls, two_photos):
    """Covers: AC-6 (wrong, boundary). An AIMessage with an empty tool_calls list gives VisionError."""
    llm = fake_llm_cls(AIMessage(content="", tool_calls=[]))
    with pytest.raises(VisionError):
        read_beo_photos(two_photos, llm)


def test_call_3_empty_object_is_usable(fake_llm_cls, ai_reply, two_photos):
    """Covers: AC-6 (boundary). An empty object {} is still an object: a draft with everything null."""
    llm = fake_llm_cls(ai_reply({}))
    draft = read_beo_photos(two_photos, llm)
    assert draft.data["lines"] == []
    assert draft.unreadable == ("guest_count",)
