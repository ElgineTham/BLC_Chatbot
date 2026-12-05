"""Shared fixtures for the spec 053 tests (break and boxed-meal napkins, white linen). Written from the spec only.

Test files do not import this module; they use the fixtures below.
- Food tool tests use a rules file written to tmp_path (Appendix A of spec 029 plus the three new meals).
- Sheet tests build a BeoOrder directly and run on the real rules files under data/pull_sheet/
  (the planner's data edits of spec 053 section 2 are assumed); they skip if that folder is missing.
- Draft tests use a scripted fake chat model: no key, no network.
"""
from __future__ import annotations

import copy
import json
import sys
from fractions import Fraction
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
SRC = ROOT / "backend" / "src"
SCRIPTS = ROOT / "backend" / "scripts"

for _p in (SRC, SCRIPTS):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

EXTRAS = [
    {"guests_up_to": 20, "extra": 10},
    {"guests_up_to": 50, "extra": 20},
    {"guests_up_to": 100, "extra": 50},
    {"guests_up_to": None, "extra": 100},
]

SEVEN_MEALS = {
    "breakfast": {"cocktail": True, "dinner": False},
    "reception": {"cocktail": True, "dinner": False},
    "lunch": {"cocktail": False, "dinner": True},
    "dinner": {"cocktail": False, "dinner": True},
    "am break": {"cocktail": True, "dinner": False},
    "pm break": {"cocktail": False, "dinner": True},
    "boxed meal": {"cocktail": False, "dinner": True},
}

SEVEN_MEAL_NAMES = tuple(SEVEN_MEALS)

PKG = "Coffee, decaf, tea, iced water & juice"

APPENDIX_A = {
    "guest_count": 70, "event_type": "Hot Breakfast", "tables": 5,
    "contract": "00014068", "event_date": "2026-11-17", "start_time": "6:15 am",
    "location": "Health Sciences Building BB-1136",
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

# The draft tests' key order: spec 053 section 3.3 puts linen right after tables.
DRAFT_KEYS = ["guest_count", "event_type", "tables", "linen", "contract", "event_date", "start_time",
              "location", "lines"]


# ------------------------------------------------------------------ food tool

@pytest.fixture
def write_rules(tmp_path):
    """write_rules(data_or_text, name="food.json") -> Path. Dicts are dumped as JSON."""
    def _write(data, name="food.json"):
        p = tmp_path / name
        p.write_text(data if isinstance(data, str) else json.dumps(data), encoding="utf-8")
        return p
    return _write


@pytest.fixture
def load_rules(write_rules):
    """load_rules(napkins: dict, name="food.json") -> FoodRules with the standard tiers."""
    from blc.tools.food_tools import load_food_rules

    def _load(napkins, name="food.json"):
        return load_food_rules(write_rules({"extras": copy.deepcopy(EXTRAS), "napkins": copy.deepcopy(napkins)}, name))
    return _load


@pytest.fixture
def rules7(load_rules):
    """The seven-meal rules: the old four plus am break, pm break and boxed meal."""
    return load_rules(SEVEN_MEALS)


@pytest.fixture
def need_data():
    if not (ROOT / "data" / "pull_sheet").is_dir():
        pytest.skip("data/pull_sheet/ is missing")


# ------------------------------------------------------------------ sheet generator

@pytest.fixture
def appendix_dict():
    return copy.deepcopy(APPENDIX_A)


@pytest.fixture
def mk():
    """mk(specs, guest_count=70, event_type="Hot Breakfast", tables=5, linen=None, **header) -> BeoOrder.
    specs: list of (description, qty, unit)."""
    from blc.sheet_generator import BeoLine, BeoOrder

    def _mk(specs, guest_count=70, event_type="Hot Breakfast", tables=5, linen=None, **header):
        lines = tuple(BeoLine(d, Fraction(q), u) for d, q, u in specs)
        return BeoOrder(guest_count=guest_count, lines=lines, event_type=event_type, tables=tables,
                        linen=linen, **header)
    return _mk


@pytest.fixture
def appendix_specs():
    """Appendix A lines with qty > 0, as (description, qty, unit) tuples."""
    return [(l["description"], l["qty"], l["unit"]) for l in APPENDIX_A["lines"] if l["qty"] > 0]


@pytest.fixture
def gen(need_data):
    from blc.sheet_generator import generate_pull_sheet
    return generate_pull_sheet


@pytest.fixture
def box_of():
    """box_of(sheet, name) -> the SheetBox with that name."""
    def _box(sheet, name):
        found = [b for b in sheet.boxes if b.name == name]
        assert len(found) == 1, name
        return found[0]
    return _box


@pytest.fixture
def rows():
    """rows(box) -> [(item, qty | "check")]; qty may be None for an unknown count."""
    def _rows(box):
        return [(l.item, "check" if l.check else l.qty) for l in box.lines]
    return _rows


# ------------------------------------------------------------------ photo reader (fake model)

class _Bound:
    def __init__(self, parent):
        self._parent = parent

    def invoke(self, messages, *args, **kwargs):
        self._parent.invoke_calls.append((messages, args, kwargs))
        return self._parent.reply


class FakeLLM:
    """Scripted chat model that returns a fixed reply from the bound model."""

    def __init__(self, reply):
        self.reply = reply
        self.invoke_calls = []

    def bind_tools(self, tools, *args, **kwargs):
        return _Bound(self)

    def invoke(self, *args, **kwargs):
        raise AssertionError("invoke called on the unbound model")


@pytest.fixture
def draft_of():
    """draft_of(args) -> BeoDraft from a fake model that answers record_beo(args)."""
    from langchain_core.messages import AIMessage

    from blc.beo_vision import Photo, read_beo_photos

    photos = [Photo("front.jpg", b"front", "image/jpeg"), Photo("back.jpg", b"back", "image/jpeg")]

    def _draft(args):
        reply = AIMessage(content="", tool_calls=[{"name": "record_beo", "args": args, "id": "call_1",
                                                   "type": "tool_call"}])
        return read_beo_photos(photos, FakeLLM(reply))
    return _draft


# ------------------------------------------------------------------ eval fixtures

@pytest.fixture(scope="session")
def eval_ready():
    import os

    from dotenv import load_dotenv

    load_dotenv()
    if not os.environ.get("ANTHROPIC_API_KEY", "").strip():
        pytest.skip("ANTHROPIC_API_KEY is not set; the chat model runs on Claude.")
    if not os.environ.get("GOOGLE_API_KEY", "").strip():
        pytest.skip("GOOGLE_API_KEY is not set; embeddings run on Gemini.")
    return True


@pytest.fixture(scope="session")
def eval_store(eval_ready):
    from chat import CHROMA_DIR, build_domain_store

    if not Path(CHROMA_DIR).exists():
        pytest.skip(f"Chroma store not found at {CHROMA_DIR}: run ingest.py first.")
    return build_domain_store()


@pytest.fixture(scope="session")
def eval_llm(eval_ready):
    from chat import CHAT_TEMPERATURE, build_chat_model

    llm = build_chat_model(temperature=CHAT_TEMPERATURE)
    llm.invoke("Reply with one word: ready")
    return llm
