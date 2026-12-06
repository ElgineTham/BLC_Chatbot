"""Shared fixtures for the spec 054 tests (photos to pull sheet). Written from the spec only.

Test files do not import this module; they use the fixtures below.
Every test uses a scripted fake chat model: no key, no network.
"""
from __future__ import annotations

import copy
import json
import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
SRC = ROOT / "backend" / "src"
SCRIPTS = ROOT / "backend" / "scripts"

for _p in (SRC, SCRIPTS):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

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
        if self._parent.raises is not None:
            raise self._parent.raises
        return self._parent.reply


class FakeLLM:
    """Scripted chat model. Records bind_tools and invoke arguments; returns a fixed reply."""

    def __init__(self, reply=None, raises=None):
        self.reply = reply
        self.raises = raises
        self.bind_calls = []
        self.invoke_calls = []

    def bind_tools(self, tools, *args, **kwargs):
        self.bind_calls.append((tools, args, kwargs))
        return _Bound(self)

    def invoke(self, *args, **kwargs):
        raise AssertionError("invoke called on the unbound model")


def _ai_reply(args, name="record_beo"):
    from langchain_core.messages import AIMessage
    return AIMessage(content="", tool_calls=[{"name": name, "args": args, "id": "call_1", "type": "tool_call"}])


@pytest.fixture(autouse=True)
def _need_rules_data():
    if not (ROOT / "data" / "pull_sheet").is_dir():
        pytest.skip("data/pull_sheet/ is missing")


@pytest.fixture
def fake_llm_cls():
    return FakeLLM


@pytest.fixture
def ai_reply():
    """ai_reply(args, name="record_beo") -> an AIMessage calling that tool with args."""
    return _ai_reply


@pytest.fixture
def a1():
    """A fresh deep copy of Appendix A.1 (as the model's reply arguments)."""
    return copy.deepcopy(A1)


@pytest.fixture
def two_photos():
    from blc.beo_vision import Photo
    return [Photo("front.jpg", b"front", "image/jpeg"), Photo("back.jpg", b"back", "image/jpeg")]


@pytest.fixture
def run_flow(two_photos):
    """run_flow(args) -> (PhotoSheet, fake_llm): photos_to_pull_sheet with a fake that answers record_beo(args)."""
    from blc.photo_sheet import photos_to_pull_sheet

    def _run(args):
        llm = FakeLLM(_ai_reply(args))
        return photos_to_pull_sheet(two_photos, llm), llm
    return _run


@pytest.fixture
def result_of(run_flow):
    """result_of(args) -> PhotoSheet."""
    return lambda args: run_flow(args)[0]


@pytest.fixture
def box_of():
    """box_of(pull_sheet, name) -> the SheetBox with that name."""
    def _box(sheet, name):
        for b in sheet.boxes:
            if b.name == name:
                return b
        raise AssertionError(f"no box named {name}")
    return _box


@pytest.fixture
def sheet_for():
    """sheet_for(data) -> generate_pull_sheet(read_beo(data)), the reference the spec compares with."""
    from blc.sheet_generator import generate_pull_sheet, read_beo
    return lambda data: generate_pull_sheet(read_beo(data))


@pytest.fixture
def without_lines():
    """without_lines(data, *numbers) -> a copy of data without the lines at those 1-based numbers."""
    def _drop(data, *numbers):
        out = copy.deepcopy(data)
        out["lines"] = [ln for i, ln in enumerate(out["lines"], start=1) if i not in numbers]
        return out
    return _drop


@pytest.fixture
def photo_files(tmp_path):
    """photo_files(n) -> n jpg paths (str) in tmp_path/photos, with small distinct bytes."""
    def _make(n=2):
        d = tmp_path / "photos"
        d.mkdir(exist_ok=True)
        paths = []
        for i in range(n):
            p = d / f"IMG_{i}.jpg"
            p.write_bytes(b"photo-%d" % i)
            paths.append(str(p))
        return paths
    return _make


@pytest.fixture
def workdir(tmp_path, monkeypatch):
    """An empty current directory, apart from the photos folder. Tests check nothing stray lands in it."""
    d = tmp_path / "work"
    d.mkdir()
    monkeypatch.chdir(d)
    return d


@pytest.fixture
def cli_module():
    import photos_to_sheet as cli
    return cli


@pytest.fixture
def use_model(monkeypatch, cli_module):
    """use_model(llm) makes the CLI build `llm` instead of the real Claude model."""
    def _use(llm):
        monkeypatch.setattr(cli_module, "build_vision_model", lambda: llm)
    return _use


@pytest.fixture
def expected_sheet_text(run_flow):
    """expected_sheet_text(args) -> format_photo_sheet of the flow's result (no trailing newline)."""
    from blc.photo_sheet import format_photo_sheet
    return lambda args: format_photo_sheet(run_flow(args)[0])


@pytest.fixture
def draft_json_text(result_of):
    """draft_json_text(args) -> the JSON text the spec says the CLI writes for the draft."""
    return lambda args: json.dumps(result_of(args).draft.data, indent=2) + "\n"


def listing(path):
    return sorted(os.listdir(path))
