"""Shared fixtures for the spec 055 tests (BEO photo upload on the web page). Written from the spec only.

Test files use the fixtures below; they do not import this module.
Unit tests use a scripted fake chat model and a recording fake maker: no key, no network.
"""
from __future__ import annotations

import base64
import copy
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
SRC = ROOT / "backend" / "src"
SCRIPTS = ROOT / "backend" / "scripts"
FRONTEND = ROOT / "frontend"

for _p in (SRC, SCRIPTS):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from fastapi.testclient import TestClient  # noqa: E402

PKG = "Coffee, decaf, tea, iced water & juice"

# Spec 051 Appendix A (spec 052 A.1), with the linen key spec 053 added.
A1 = {
    "guest_count": 70, "event_type": "Hot Breakfast", "tables": 5, "linen": None, "contract": "00014068",
    "event_date": "2026-11-17", "start_time": "6:15 am", "location": "Health Sciences Building BB-1136",
    "lines": [
        {"description": "Organic, cage-free eggs scrambled with cheddar cheese", "qty": 70, "unit": "Each"},
        {"description": "Chicken-apple sausage links", "qty": 70, "unit": "Each"},
        {"description": "Roasted breakfast potatoes", "qty": 70, "unit": "Each"},
        {"description": "Breakfast muffins", "qty": 6, "unit": "Dozen"},
        {"description": "~Additional Items~", "qty": 0, "unit": None},
        {"description": "Cascade Breakfast", "qty": 70, "unit": "Packages"},
        {"description": "Butter croissants served with raspberry preserves", "qty": 70, "unit": None},
        {"description": "Freshly cut fruit platter", "qty": 70, "unit": None},
        {"description": "Creamy Greek yogurt w/ honey and granola", "qty": 70, "unit": None},
        {"description": "~Beverages~", "qty": 0, "unit": None},
        {"description": PKG, "qty": 70, "unit": None},
        {"description": "Orange juice", "qty": 70, "unit": None},
    ],
}


class _Bound:
    def __init__(self, parent):
        self._parent = parent

    def invoke(self, messages, *args, **kwargs):
        self._parent.invoke_calls.append((messages, args, kwargs))
        return self._parent.reply


class FakeLLM:
    """Scripted chat model. Records bind_tools and invoke arguments; returns a fixed reply."""

    def __init__(self, reply):
        self.reply = reply
        self.bind_calls = []
        self.invoke_calls = []

    def bind_tools(self, tools, *args, **kwargs):
        self.bind_calls.append((tools, args, kwargs))
        return _Bound(self)

    def invoke(self, *args, **kwargs):
        raise AssertionError("invoke called on the unbound model")


class FakeMaker:
    """A PhotoSheetMaker that records its calls and returns a fixed result or raises."""

    def __init__(self, result=None, raises=None):
        self.result = result
        self.raises = raises
        self.calls = []

    def __call__(self, photos):
        self.calls.append(list(photos))
        if self.raises is not None:
            raise self.raises
        return self.result


def _ai_reply(args, name="record_beo"):
    from langchain_core.messages import AIMessage

    return AIMessage(content="", tool_calls=[{"name": name, "args": args, "id": "call_1", "type": "tool_call"}])


@pytest.fixture
def need_rules():
    if not (ROOT / "data" / "pull_sheet").is_dir():
        pytest.skip("data/pull_sheet/ is missing")


@pytest.fixture
def fake_llm_cls():
    return FakeLLM


@pytest.fixture
def ai_reply():
    return _ai_reply


@pytest.fixture
def a1():
    """A fresh deep copy of Appendix A.1 (as the model's reply arguments)."""
    return copy.deepcopy(A1)


@pytest.fixture
def two_photos():
    from blc.beo_vision import Photo

    return [Photo("front.jpg", b"front", "image/jpeg"), Photo("back.png", b"back", "image/png")]


@pytest.fixture
def sheet_result(need_rules, two_photos):
    """sheet_result(args) -> PhotoSheet made by photos_to_pull_sheet with a fake model replying `args`."""
    from blc.photo_sheet import photos_to_pull_sheet

    def _make(args):
        return photos_to_pull_sheet(two_photos, FakeLLM(_ai_reply(args)))

    return _make


@pytest.fixture
def ok_result(sheet_result, a1):
    return sheet_result(a1)


@pytest.fixture
def unread_result(sheet_result, a1):
    a1["lines"][3]["qty"] = None
    return sheet_result(a1)


@pytest.fixture
def nosheet_result(sheet_result, a1):
    a1["guest_count"] = None
    return sheet_result(a1)


@pytest.fixture
def fake_answer():
    from web import ChatTurn  # spec 032 name, as the existing web tests import it

    def answer(question, history, on_token):
        on_token("hello")
        return ChatTurn(reply="hello", history=[{"role": "user", "content": question}])

    return answer


@pytest.fixture
def fake_maker_cls():
    return FakeMaker


@pytest.fixture
def make_client(fake_answer):
    """make_client(maker=None) -> TestClient on create_app(fake_answer, maker)."""
    from blc.web import create_app

    def _make(maker=None):
        if maker is None:
            return TestClient(create_app(fake_answer))
        return TestClient(create_app(fake_answer, maker))

    return _make


@pytest.fixture
def b64():
    return lambda raw: base64.b64encode(raw).decode("ascii")


@pytest.fixture
def photo_item(b64):
    """photo_item(name, media_type, raw) -> one request item."""
    return lambda name="a.jpg", media_type="image/jpeg", raw=b"abc": {
        "name": name, "media_type": media_type, "data": b64(raw),
    }


@pytest.fixture
def post_photos(photo_item):
    """post_photos(client, photos) -> the response of POST /api/pull-sheet with {"photos": photos}."""
    from blc.web import PHOTO_SHEET_URL

    return lambda client, photos: client.post(PHOTO_SHEET_URL, json={"photos": photos})
