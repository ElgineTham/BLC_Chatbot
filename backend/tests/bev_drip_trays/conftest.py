"""Shared setup for spec 048 (drip trays, trash bucket, honey packs). Written from the spec only.

Unit tests: no network, no Ollama, no Chroma. Catalogs are written to tmp_path.
Helpers are fixtures so test files never import this module.

Fixtures:
- build_catalog(supplies=None, new_rules=True)  load a catalog from tmp_path. `supplies` replaces the whole
                                                supplies list; otherwise the spec 048 rules (Drip trays,
                                                Trash bucket first, Honey packs) plus the older supplies are
                                                used, or only the older ones when new_rules=False.
- base_supplies()                               the older supplies (no drip tray, trash bucket, honey packs)
- catalog / old_catalog                         catalog with / without the three new rules
- real_catalog                                  catalog loaded from the real data/pull_sheet directory
- pairs(lines)                                  lines -> list of (supply, quantity)
- qty(result, supply)                           quantity of the named line (AssertionError if absent)
- has(result, supply)                           True if a line with that supply exists
- cambro_total(catalog, drinks, guests)         number of cambros pulled, taken from item="cambros"
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
REAL_RULES_DIR = ROOT / "data" / "pull_sheet"
PKG = "Coffee, decaf, tea, iced water & juice"


def _menu():
    return {
        "items": {
            "Coffee": {"unit": "gallon", "also_written_as": ["Fresh-brewed coffee"], "tags": ["HOT", "COFFEE"]},
            "Decaf": {"unit": "gallon", "also_written_as": [], "tags": ["HOT", "COFFEE"]},
            "Hot water": {"unit": "gallon", "also_written_as": [], "tags": ["HOT", "HOT-WATER"]},
            "Iced water": {"unit": "gallon", "also_written_as": [], "tags": ["COLD"]},
            "Orange juice": {"unit": "gallon", "also_written_as": [], "tags": ["COLD", "JUICE"]},
            "Lemonade": {"unit": "gallon", "also_written_as": [], "tags": ["COLD"]},
            "Oatmilk": {"unit": "each", "also_written_as": [], "tags": []},
        },
        "packages": {
            PKG: {
                "includes": ["Coffee", "Decaf", "Hot water", "Iced water"],
                "placeholders": {"JUICE": "Orange juice"},
            }
        },
    }


def _base_supplies():
    return [
        {"supply": "hot-cups", "qty": 1, "per": "guest+extra", "when_tagged": "HOT"},
        {"supply": "cold-cups", "qty": 1, "per": "guest+extra", "when_tagged": "COLD"},
        {"supply": "Cocktail napkins", "tick": True},
        {"supply": "Creamer", "tick": True, "when_tagged": "COFFEE"},
        {"supply": "Stir sticks", "qty": 1, "per": "event", "when_tagged": "COFFEE"},
        {"supply": "Sugar", "qty": 1, "per": "event", "when_tagged": "COFFEE"},
        {"supply": "Tea packets", "qty": 1, "per": "event", "when_tagged": "HOT-WATER"},
    ]


def _new_supplies_front():
    return [
        {"supply": "Drip trays", "qty": 1, "per": "cambro"},
        {"supply": "Trash bucket", "tick": True},
    ]


def _honey():
    return {"supply": "Honey packs", "qty": 1, "per": "event", "when_tagged": "HOT-WATER"}


def _rules(supplies):
    return {
        "cambros": [
            {"supply": "5 gal cambro", "gallons": 5},
            {"supply": "2 gal cambro", "gallons": 2},
            {"supply": "1 gal cambro", "gallons": 1},
        ],
        "supplies": supplies,
        "extras": [
            {"guests_up_to": 20, "extra": 10},
            {"guests_up_to": 50, "extra": 20},
            {"guests_up_to": 100, "extra": 50},
            {"guests_up_to": None, "extra": 100},
        ],
    }


@pytest.fixture
def base_supplies():
    return _base_supplies


@pytest.fixture
def build_catalog(tmp_path):
    from blc.pull_sheet import load_catalog

    counter = {"n": 0}

    def _build(supplies=None, new_rules=True):
        if supplies is None:
            supplies = _base_supplies()
            if new_rules:
                supplies = _new_supplies_front() + supplies + [_honey()]
        counter["n"] += 1
        base = tmp_path / f"cat{counter['n']}"
        for rel, data in (("menu/beverages.json", _menu()), ("rules/beverages.json", _rules(supplies))):
            path = base / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(data), encoding="utf-8")
        return load_catalog(base)

    return _build


@pytest.fixture
def catalog(build_catalog):
    return build_catalog()


@pytest.fixture
def old_catalog(build_catalog):
    return build_catalog(new_rules=False)


@pytest.fixture
def real_catalog():
    from blc.pull_sheet import load_catalog

    return load_catalog(REAL_RULES_DIR)


@pytest.fixture
def real_rules_json():
    return json.loads((REAL_RULES_DIR / "rules" / "beverages.json").read_text(encoding="utf-8"))


@pytest.fixture
def real_rules_dir():
    return REAL_RULES_DIR


@pytest.fixture
def pairs():
    def _pairs(lines):
        return [(l.supply, l.quantity) for l in lines]

    return _pairs


@pytest.fixture
def has():
    def _has(result, supply):
        return any(l.supply == supply for l in result.lines)

    return _has


@pytest.fixture
def qty():
    def _qty(result, supply):
        for l in result.lines:
            if l.supply == supply:
                return l.quantity
        raise AssertionError(f"no line {supply!r} in {[l.supply for l in result.lines]}")

    return _qty


@pytest.fixture
def cambro_total():
    from blc.tools.bev_tools import calculate_bev_item

    def _total(cat, drinks, guests=None):
        r = calculate_bev_item("cambros", drinks, guests, cat)
        assert r.status == "ok"
        return sum(l.quantity for l in r.lines)

    return _total
