"""Shared fixtures for the spec 051 tests (pull sheet generator). Written from the spec only.

Test files do not import this module; they use the fixtures below.
Generator tests build a BeoOrder directly (not via read_beo) so they do not depend on the reader.
All rows run on the real rules files under data/pull_sheet/ and skip if that folder is missing.
"""
from __future__ import annotations

import copy
import json
import os
import subprocess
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

# GEN-1 expected values ("check" marks a line with no count).
GEN1_BEVERAGES = [
    ("5 gal cambro", 5), ("Drip trays", 5), ("Trash bucket", "check"), ("hot-cups", 120), ("cold-cups", 120),
    ("Cocktail napkins", "check"), ("Creamer", "check"), ("Stir sticks", 1), ("Sugar", 1),
    ("Lemon tongs", 1), ("Lemons", "check"), ("Tea packets", 1), ("Honey packs", 1),
]
GEN1_FOOD = [
    ("spoons", 120), ("forks", 120), ("knives", 120), ("small plates", 120), ("large plates", 120),
    ("cocktail napkins", 120),
]
GEN1_SERVING = [
    ("small tongs", 18), ("large tongs", 2), ("serving spoon", 5), ("spreader/knives", 2), ("honey bear", 2),
]
GEN1_ALWAYS = [
    ("bus tubs", "check"), ("towels", "check"), ("black linens", 11), ("black napkins", 5), ("purple napkins", 10),
]


@pytest.fixture
def gen1():
    """The GEN-1 expected rows per box, as {box name: [(item, qty | "check")]}."""
    return {
        "Beverages": list(GEN1_BEVERAGES), "Food Items": list(GEN1_FOOD),
        "Serving Utensils": list(GEN1_SERVING), "Always": list(GEN1_ALWAYS),
    }


@pytest.fixture
def need_data():
    if not (ROOT / "data" / "pull_sheet").is_dir():
        pytest.skip("data/pull_sheet/ is missing")


@pytest.fixture
def appendix_dict():
    """A fresh deep copy of Appendix A as a dict."""
    return copy.deepcopy(APPENDIX_A)


@pytest.fixture
def appendix_json():
    return json.dumps(APPENDIX_A)


@pytest.fixture
def mk():
    """mk(specs, guest_count=70, event_type="Hot Breakfast", tables=5, **header) -> BeoOrder.
    specs: list of (description, qty, unit)."""
    from blc.sheet_generator import BeoLine, BeoOrder

    def _mk(specs, guest_count=70, event_type="Hot Breakfast", tables=5, **header):
        lines = tuple(BeoLine(d, Fraction(q), u) for d, q, u in specs)
        return BeoOrder(guest_count=guest_count, lines=lines, event_type=event_type, tables=tables, **header)
    return _mk


@pytest.fixture
def appendix_specs():
    """Appendix A lines with qty > 0, as (description, qty, unit) tuples."""
    return [(l["description"], l["qty"], l["unit"]) for l in APPENDIX_A["lines"] if l["qty"] > 0]


@pytest.fixture
def appendix_order(mk, appendix_specs):
    a = APPENDIX_A
    return mk(appendix_specs, guest_count=70, event_type=a["event_type"], tables=a["tables"],
              contract=a["contract"], event_date=a["event_date"], start_time=a["start_time"],
              location=a["location"])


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
    """rows(box) -> [(item, qty | "check")] ; qty may be None for an unknown count."""
    def _rows(box):
        return [(l.item, "check" if l.check else l.qty) for l in box.lines]
    return _rows


@pytest.fixture
def forbidden_run():
    """Run code in a fresh interpreter with src/ on the path; return the JSON report it prints.
    The code may set REPORT_EXTRA (a dict) to add keys."""
    forbidden = ["langchain", "langchain_core", "langchain_ollama", "langchain_chroma",
                 "langchain_anthropic", "langchain_google_genai", "langgraph", "chromadb", "ollama"]
    tail = (
        "\nimport json as _j, sys as _s\n"
        "_tops = {m.split('.')[0] for m in _s.modules}\n"
        "_rep = {'forbidden': sorted(_tops & set(%r))}\n"
        "_rep.update(globals().get('REPORT_EXTRA', {}))\n"
        "print('@@REPORT@@' + _j.dumps(_rep))\n" % (forbidden,)
    )

    def _run(code):
        env = {k: v for k, v in os.environ.items() if k != "PYTHONPATH"}
        full = "import sys\nsys.path.insert(0, %r)\n" % str(SRC) + code + tail
        proc = subprocess.run([sys.executable, "-c", full], capture_output=True, text=True,
                              env=env, cwd=str(ROOT), timeout=180)
        assert proc.returncode == 0, proc.stderr
        for line in proc.stdout.splitlines():
            if line.startswith("@@REPORT@@"):
                return json.loads(line[len("@@REPORT@@"):])
        raise AssertionError(proc.stdout + proc.stderr)
    return _run
