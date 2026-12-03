"""Spec 048 section 6.2 (SUP-1 to SUP-7): trash bucket (AC-5) and honey packs (AC-6)."""

from __future__ import annotations

import pytest

from blc.tools.bev_tools import DrinkRequest, calculate_bev_item

PKG = "Coffee, decaf, tea, iced water & juice"
TRASH = "Trash bucket"
HONEY = "Honey packs"


def calc(cat, item, drinks=(), guests=None):
    return calculate_bev_item(item, drinks, guests, cat)


def gal(name, qty, unit="gallons"):
    return DrinkRequest(name, qty, unit)


# ------------------------------------------------------------------ AC-5


def test_sup_1_trash_bucket_tick_and_text(catalog, qty):
    """Covers: AC-5 (right), SUP-1. Supplies, coffee 1 gal: Trash bucket quantity None, 'Trash bucket: bring.'."""
    r = calc(catalog, "supplies", [gal("Coffee", 1)])
    assert r.status == "ok"
    assert qty(r, TRASH) is None
    assert "Trash bucket: bring." in r.text


def test_sup_2_everything_lemonade(catalog, qty):
    """Covers: AC-5 (right), SUP-2. Everything, lemonade 3 gal: Trash bucket is a tick."""
    r = calc(catalog, "everything", [gal("Lemonade", 3)])
    assert qty(r, TRASH) is None
    assert "Trash bucket: bring." in r.text


def test_sup_3_each_only_still_gets_bucket(catalog, qty):
    """Covers: AC-5 (boundary), SUP-3. Oatmilk 2 each only: Trash bucket still ticked."""
    r = calc(catalog, "everything", [DrinkRequest("Oatmilk", 2, "each")])
    assert r.status == "ok"
    assert qty(r, TRASH) is None


def test_trash_bucket_once(catalog):
    """Covers: AC-5 (boundary). Several drinks give a single Trash bucket line, not one per drink."""
    r = calc(catalog, "supplies", [gal("Coffee", 7), gal("Lemonade", 3), gal("Hot water", 2)])
    assert [l.supply for l in r.lines].count(TRASH) == 1


def test_trash_bucket_with_guest_derived_amounts(catalog, qty):
    """Covers: AC-5 (right). Package for 70 guests also gets the bucket."""
    r = calc(catalog, "supplies", [DrinkRequest(PKG)], guests=70)
    assert qty(r, TRASH) is None


@pytest.mark.parametrize("item", ["cambros", "cups"])
def test_no_trash_bucket_for_cambros_or_cups(catalog, has, item):
    """Covers: AC-7 (wrong), AC-5. Cambros and cups results carry no Trash bucket line."""
    r = calc(catalog, item, [DrinkRequest("Coffee", 7, "gallons")], guests=50)
    assert not has(r, TRASH)
    assert "Trash bucket" not in r.text


def test_no_trash_bucket_when_not_ok(catalog, has):
    """Covers: AC-5 (wrong). A need_info result (cups with no guests) has no Trash bucket line."""
    r = calc(catalog, "cups", [DrinkRequest("Coffee")])
    assert r.status == "need_info"
    assert not has(r, TRASH)


# ------------------------------------------------------------------ AC-6


def test_sup_4_hot_water(catalog, qty):
    """Covers: AC-6 (right), SUP-4. Hot water 2 gal: Honey packs 1 and Tea packets 1."""
    r = calc(catalog, "supplies", [gal("Hot water", 2)])
    assert qty(r, HONEY) == 1
    assert qty(r, "Tea packets") == 1


def test_sup_5_package_honey_once(catalog, qty):
    """Covers: AC-6 (right), SUP-5. Package for 70 guests (includes hot water): Honey packs 1, not 3."""
    r = calc(catalog, "supplies", [DrinkRequest(PKG)], guests=70)
    assert qty(r, HONEY) == 1
    assert qty(r, "Tea packets") == 1


def test_honey_once_for_two_hot_water_entries(catalog, qty):
    """Covers: AC-6 (boundary). Two hot water requests still give 1 honey pack (per event)."""
    r = calc(catalog, "supplies", [gal("Hot water", 2), gal("Hot water", 3)])
    assert qty(r, HONEY) == 1


def test_sup_6_no_hot_water_no_honey(catalog, has):
    """Covers: AC-6 (wrong), SUP-6. Coffee 3 gal + lemonade 3 gal: no Honey packs line."""
    r = calc(catalog, "supplies", [gal("Coffee", 3), gal("Lemonade", 3)])
    assert not has(r, HONEY)
    assert "Honey packs" not in r.text


def test_honey_with_everything(catalog, qty):
    """Covers: AC-6 (right). Item everything with hot water also has Honey packs 1."""
    r = calc(catalog, "everything", [gal("Hot water", 2)])
    assert qty(r, HONEY) == 1


@pytest.mark.parametrize("item", ["cambros", "cups"])
def test_no_honey_for_cambros_or_cups(catalog, has, item):
    """Covers: AC-7 (wrong), AC-6. Cambros and cups results with hot water have no Honey packs line."""
    r = calc(catalog, item, [gal("Hot water", 2)], guests=50)
    assert not has(r, HONEY)


def test_tea_packets_still_one_per_event(catalog, qty):
    """Covers: AC-6 (boundary). Tea packets stay 1 even with a large hot water order."""
    r = calc(catalog, "supplies", [gal("Hot water", 20)])
    assert qty(r, "Tea packets") == 1
    assert qty(r, HONEY) == 1


# ------------------------------------------------------------------ order (section 3.2)


def test_sup_7_order_with_fixture_rules(catalog):
    """Covers: AC-1 (right), AC-5 (right), SUP-7. Lines follow the rules-file order: Drip trays, Trash bucket first."""
    r = calc(catalog, "supplies", [gal("Hot water", 2), gal("Coffee", 3)])
    names = [l.supply for l in r.lines]
    assert names[:2] == ["Drip trays", TRASH]
    assert "Tea packets" in names[2:]
    assert HONEY in names[2:]
