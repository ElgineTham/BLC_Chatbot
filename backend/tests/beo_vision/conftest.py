"""Shared fixtures for the spec 052 tests (BEO photo reader). Written from the spec only.

Test files do not import this module; they use the fixtures below.
Unit tests use a scripted fake chat model: no key, no network.
"""
from __future__ import annotations

import copy
import json
import os
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[3]
SRC = ROOT / "backend" / "src"
SCRIPTS = ROOT / "backend" / "scripts"

for _p in (SRC, SCRIPTS):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

KEY_ORDER = ["guest_count", "event_type", "tables", "linen", "contract", "event_date", "start_time", "location", "lines"]
LINE_KEY_ORDER = ["description", "qty", "unit"]
PKG = "Coffee, decaf, tea, iced water & juice"

# Appendix A.1 (spec 051 Appendix A with start_time "6:15 am"), in the section 4.2 key order.
EXPECTED_1512 = {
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

    def invoke(self, *args, **kwargs):  # the unbound model must not be invoked directly
        raise AssertionError("invoke called on the unbound model")


def tool_name_of(tool):
    """Name of a tool given as a dict, a function/class, or a LangChain tool object."""
    if isinstance(tool, dict):
        if "name" in tool:
            return tool["name"]
        if isinstance(tool.get("function"), dict):
            return tool["function"].get("name")
        return None
    name = getattr(tool, "name", None)
    return name if isinstance(name, str) else getattr(tool, "__name__", None)


@pytest.fixture
def fake_llm_cls():
    return FakeLLM


@pytest.fixture
def tool_name():
    return tool_name_of


@pytest.fixture
def ai_reply():
    """ai_reply(args, name="record_beo") -> an AIMessage calling that tool with args."""
    from langchain_core.messages import AIMessage

    def _reply(args, name="record_beo"):
        return AIMessage(content="", tool_calls=[{"name": name, "args": args, "id": "call_1", "type": "tool_call"}])
    return _reply


@pytest.fixture
def raw_reply():
    """raw_reply(args, name="record_beo") -> a plain object with tool_calls (args need not be a dict)."""
    def _reply(args, name="record_beo"):
        return SimpleNamespace(content="", tool_calls=[{"name": name, "args": args, "id": "call_1"}])
    return _reply


@pytest.fixture
def expected_1512():
    return copy.deepcopy(EXPECTED_1512)


@pytest.fixture
def photo_cls():
    from blc.beo_vision import Photo
    return Photo


@pytest.fixture
def two_photos():
    from blc.beo_vision import Photo
    return [Photo("front.jpg", b"front", "image/jpeg"), Photo("back.jpg", b"back", "image/jpeg")]


@pytest.fixture
def draft_of(two_photos, ai_reply):
    """draft_of(args) -> BeoDraft from a fake model that answers record_beo(args)."""
    from blc.beo_vision import read_beo_photos

    def _draft(args):
        return read_beo_photos(two_photos, FakeLLM(ai_reply(args)))
    return _draft


@pytest.fixture
def photo_files(tmp_path):
    """photo_files(n) -> n jpg paths (str) with small distinct bytes."""
    def _make(n=2):
        paths = []
        for i in range(n):
            p = tmp_path / f"IMG_{i}.jpg"
            p.write_bytes(b"photo-%d" % i)
            paths.append(str(p))
        return paths
    return _make


@pytest.fixture
def cli_module():
    import read_beo_photos as cli
    return cli


@pytest.fixture
def use_model(monkeypatch, cli_module):
    """use_model(llm) makes the CLI build `llm` instead of the real Claude model."""
    import blc.beo_vision as pkg

    def _use(llm):
        monkeypatch.setattr(pkg, "build_vision_model", lambda: llm)
        monkeypatch.setattr(cli_module, "build_vision_model", lambda: llm, raising=False)
    return _use


@pytest.fixture
def forbidden_run():
    """Run code in a fresh interpreter with src/ on the path; return the JSON report it prints.
    The code may set REPORT_EXTRA (a dict) to add keys."""
    tail = (
        "\nimport json as _j\n"
        "_rep = {}\n"
        "_rep.update(globals().get('REPORT_EXTRA', {}))\n"
        "print('@@REPORT@@' + _j.dumps(_rep))\n"
    )

    def _run(code, env_extra=None):
        env = {k: v for k, v in os.environ.items() if k != "PYTHONPATH"}
        env.update(env_extra or {})
        full = "import sys\nsys.path.insert(0, %r)\n" % str(SRC) + code + tail
        proc = subprocess.run([sys.executable, "-c", full], capture_output=True, text=True,
                              env=env, cwd=str(ROOT), timeout=180)
        assert proc.returncode == 0, proc.stderr
        for line in proc.stdout.splitlines():
            if line.startswith("@@REPORT@@"):
                return json.loads(line[len("@@REPORT@@"):])
        raise AssertionError(proc.stdout + proc.stderr)
    return _run
