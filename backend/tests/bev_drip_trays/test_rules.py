"""Spec 048 section 6.3 (RULES-1 to RULES-7): the "cambro" per value, AC-8 and AC-9."""

from __future__ import annotations

import pytest

import blc.pull_sheet as pull_sheet_pkg
import blc.tools.bev_tools.catalog_entries as catalog_entries
from blc.pull_sheet import RuleFileError
from blc.tools.bev_tools import DrinkRequest, calculate_bev_item

EXPECTED_PER = ("event", "guest", "guest+extra", "item", "unit", "cambro")


def calc(cat, item, drinks=(), guests=None):
    return calculate_bev_item(item, drinks, guests, cat)


def gal(name, qty):
    return DrinkRequest(name, qty, "gallons")


def with_rule(base_supplies, rule):
    return [rule] + base_supplies()


# ------------------------------------------------------------------ AC-8


def test_rules_1_per_cambro_loads_and_counts(build_catalog, base_supplies, qty):
    """Covers: AC-8 (right), RULES-1. {"qty":1,"per":"cambro"}, coffee 7 gal -> Trays 2."""
    cat = build_catalog(with_rule(base_supplies, {"supply": "Trays", "qty": 1, "per": "cambro"}))
    r = calc(cat, "supplies", [gal("Coffee", 7)])
    assert qty(r, "Trays") == 2


@pytest.mark.parametrize("per", ["Cambro", "CAMBRO", "cAmBrO"])
def test_rules_2_case_insensitive(build_catalog, base_supplies, qty, per):
    """Covers: AC-8 (right), RULES-2. The per value is case-insensitive."""
    cat = build_catalog(with_rule(base_supplies, {"supply": "Trays", "qty": 1, "per": per}))
    r = calc(cat, "supplies", [gal("Coffee", 7)])
    assert qty(r, "Trays") == 2


def test_rules_3_tick_with_cambro_rejected(build_catalog, base_supplies):
    """Covers: AC-8 (wrong), RULES-3. tick together with per cambro raises RuleFileError."""
    with pytest.raises(RuleFileError):
        build_catalog(with_rule(base_supplies, {"supply": "Trays", "tick": True, "per": "cambro"}))


def test_rules_3b_tick_and_qty_with_cambro_rejected(build_catalog, base_supplies):
    """Covers: AC-8 (wrong). qty plus tick plus per cambro is still rejected."""
    with pytest.raises(RuleFileError):
        build_catalog(with_rule(base_supplies, {"supply": "Trays", "qty": 1, "tick": True, "per": "cambro"}))


def test_rules_4_missing_qty_rejected(build_catalog, base_supplies):
    """Covers: AC-8 (wrong), RULES-4. per cambro without qty raises RuleFileError."""
    with pytest.raises(RuleFileError):
        build_catalog(with_rule(base_supplies, {"supply": "Trays", "per": "cambro"}))


@pytest.mark.parametrize("bad_qty", [0, -1])
def test_rules_qty_not_positive_rejected(build_catalog, base_supplies, bad_qty):
    """Covers: AC-8 (boundary). qty must be > 0 (section 4): 0 and negative raise RuleFileError."""
    with pytest.raises(RuleFileError):
        build_catalog(with_rule(base_supplies, {"supply": "Trays", "qty": bad_qty, "per": "cambro"}))


def test_rules_unknown_per_still_rejected(build_catalog, base_supplies):
    """Covers: AC-8 (wrong). A per value outside PER_VALUES (e.g. "cambros") raises RuleFileError."""
    with pytest.raises(RuleFileError):
        build_catalog(with_rule(base_supplies, {"supply": "Trays", "qty": 1, "per": "cambros"}))


def test_rules_5_qty_multiplies(build_catalog, base_supplies, qty):
    """Covers: AC-8 (right), RULES-5. qty 2 per cambro, coffee 7 gal -> Trays 4."""
    cat = build_catalog(with_rule(base_supplies, {"supply": "Trays", "qty": 2, "per": "cambro"}))
    r = calc(cat, "supplies", [gal("Coffee", 7)])
    assert qty(r, "Trays") == 4


def test_rules_6_when_tagged_counts_only_matching(build_catalog, base_supplies, qty):
    """Covers: AC-8 (right), RULES-6. per cambro + when_tagged HOT: coffee 7 gal + lemonade 3 gal -> only coffee's 2."""
    rule = {"supply": "Trays", "qty": 1, "per": "cambro", "when_tagged": "HOT"}
    cat = build_catalog(with_rule(base_supplies, rule))
    r = calc(cat, "supplies", [gal("Coffee", 7), gal("Lemonade", 3)])
    assert qty(r, "Trays") == 2


def test_rules_6b_tag_matches_only_cold(build_catalog, base_supplies, qty):
    """Covers: AC-8 (boundary). Tag COLD with coffee 7 gal + lemonade 1 gal counts only lemonade's one cambro."""
    rule = {"supply": "Trays", "qty": 1, "per": "cambro", "when_tagged": "COLD"}
    cat = build_catalog(with_rule(base_supplies, rule))
    r = calc(cat, "supplies", [gal("Coffee", 7), gal("Lemonade", 1)])
    assert qty(r, "Trays") == 1


def test_rules_cambro_counts_in_everything(build_catalog, base_supplies, qty):
    """Covers: AC-8 (right). The custom per cambro rule also applies to item everything."""
    cat = build_catalog(with_rule(base_supplies, {"supply": "Trays", "qty": 1, "per": "cambro"}))
    r = calc(cat, "everything", [gal("Coffee", 7)])
    assert qty(r, "Trays") == 2


# ------------------------------------------------------------------ AC-9


def test_rules_7_per_values_bev_tools():
    """Covers: AC-9 (right), RULES-7. PER_VALUES from blc.tools.bev_tools.catalog_entries is the new tuple."""
    assert tuple(catalog_entries.PER_VALUES) == EXPECTED_PER


def test_rules_7_per_values_pull_sheet():
    """Covers: AC-9 (right), RULES-7. PER_VALUES re-exported by blc.pull_sheet is the new tuple."""
    assert tuple(pull_sheet_pkg.PER_VALUES) == EXPECTED_PER


def test_per_values_old_tuple_gone():
    """Covers: AC-9 (wrong). The old five-value tuple is no longer PER_VALUES."""
    assert tuple(catalog_entries.PER_VALUES) != ("event", "guest", "guest+extra", "item", "unit")
