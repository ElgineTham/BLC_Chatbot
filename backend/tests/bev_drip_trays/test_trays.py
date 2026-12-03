"""Spec 048 section 6.1 (TRAY-1 to TRAY-13): drip trays, AC-1 to AC-4 and AC-7.

Drip trays = total cambros pulled for all drinks. Where the cambro packing is unambiguous the expected number is
literal; elsewhere it is derived from item="cambros" on the same call (the spec defines drip trays as that total).
Unit tests with a catalog written to tmp_path.
"""

from __future__ import annotations

import pytest

from blc.tools.bev_tools import DrinkRequest, calculate_bev_item
from blc.tools.bev_tools.reply_text import DRIP_TRAY_NOTE

PKG = "Coffee, decaf, tea, iced water & juice"
TRAYS = "Drip trays"


def calc(cat, item, drinks=(), guests=None):
    return calculate_bev_item(item, drinks, guests, cat)


def gal(name, qty=None, unit="gallons"):
    return DrinkRequest(name, qty, unit if qty is not None else None)


def test_note_constant_text():
    """Covers: §3.3 (right). DRIP_TRAY_NOTE has the exact documented text."""
    assert DRIP_TRAY_NOTE == "Drip tray counts need the gallons of each drink, or the number of guests."


# ------------------------------------------------------------------ AC-1


@pytest.mark.parametrize("item", ["supplies", "everything"])
def test_tray_1_sum_over_drinks(catalog, qty, cambro_total, item):
    """Covers: AC-1 (right), TRAY-1. Drip trays equals the cambros pulled for coffee 7 gal + lemonade 3 gal."""
    drinks = [gal("Coffee", 7), gal("Lemonade", 3)]
    r = calc(catalog, item, drinks)
    assert r.status == "ok"
    assert qty(r, TRAYS) == cambro_total(catalog, drinks)
    assert qty(r, TRAYS) >= 3  # coffee 7 gal is 5+2 (two cambros), lemonade at least one


def test_coffee_7_gal_is_two_trays(catalog, qty):
    """Covers: AC-1 (right). 7 gal is a 5 gal and a 2 gal cambro, so 2 trays (one per cambro of any size)."""
    r = calc(catalog, "supplies", [gal("Coffee", 7)])
    assert qty(r, TRAYS) == 2


def test_tray_2_one_gallon(catalog, qty):
    """Covers: AC-1 (boundary), TRAY-2. Coffee 1 gal, everything -> Drip trays 1."""
    r = calc(catalog, "everything", [gal("Coffee", 1)])
    assert qty(r, TRAYS) == 1


def test_tray_3_one_five_gallon_cambro(catalog, qty):
    """Covers: AC-1 (boundary), TRAY-3. Coffee 5 gal, everything -> Drip trays 1."""
    r = calc(catalog, "everything", [gal("Coffee", 5)])
    assert qty(r, TRAYS) == 1


def test_tray_4_three_drinks(catalog, qty, cambro_total):
    """Covers: AC-1 (right), TRAY-4. Coffee 7 + lemonade 3 + hot water 2: drip trays equals the cambro total."""
    drinks = [gal("Coffee", 7), gal("Lemonade", 3), gal("Hot water", 2)]
    r = calc(catalog, "supplies", drinks)
    assert qty(r, TRAYS) == cambro_total(catalog, drinks)
    assert qty(r, TRAYS) >= 4


def test_trays_add_across_drinks(catalog, qty):
    """Covers: AC-1 (right). Two identical drinks of 1 gal each give 2 trays (summed, not maximum)."""
    r = calc(catalog, "supplies", [gal("Coffee", 1), gal("Lemonade", 1)])
    assert qty(r, TRAYS) == 2


def test_tray_5_package_for_70_guests(catalog, qty, cambro_total):
    """Covers: AC-1 (right), AC-3 (right), TRAY-5. Package for 70 guests: five drinks of 3 gal, trays = cambros."""
    drinks = [DrinkRequest(PKG)]
    r = calc(catalog, "everything", drinks, guests=70)
    assert r.status == "ok"
    per_drink = cambro_total(catalog, [gal("Coffee", 3)])
    assert qty(r, TRAYS) == 5 * per_drink
    assert qty(r, TRAYS) == cambro_total(catalog, drinks, 70)


def test_trays_quantity_is_int(catalog):
    """Covers: AC-1 (right). The drip trays quantity is a positive whole number, not a tick."""
    r = calc(catalog, "supplies", [gal("Coffee", 7)])
    line = next(l for l in r.lines if l.supply == TRAYS)
    assert isinstance(line.quantity, int) and line.quantity > 0


def test_gallons_item_has_no_drip_trays(catalog, has):
    """Covers: AC-7 (right). Item gallons adds no drip tray line."""
    r = calc(catalog, "gallons", [gal("Coffee", 7)])
    assert not has(r, TRAYS)


# ------------------------------------------------------------------ AC-2


def test_tray_6_each_only_no_line(catalog, has):
    """Covers: AC-2 (wrong), TRAY-6. Oatmilk 2 each only -> no drip trays line (never quantity 0)."""
    r = calc(catalog, "everything", [DrinkRequest("Oatmilk", 2, "each")])
    assert r.status == "ok"
    assert not has(r, TRAYS)
    assert all(l.supply != TRAYS or l.quantity != 0 for l in r.lines)


def test_each_only_with_guests_no_line(catalog, has):
    """Covers: AC-2 (boundary). Oatmilk with a guest count given still has no drip trays line."""
    r = calc(catalog, "supplies", [DrinkRequest("Oatmilk", 2, "each")], guests=70)
    assert not has(r, TRAYS)


def test_tray_7_each_adds_nothing(catalog, qty):
    """Covers: AC-2 (right), TRAY-7. Oatmilk 2 each + coffee 1 gal -> Drip trays 1."""
    r = calc(catalog, "everything", [DrinkRequest("Oatmilk", 2, "each"), gal("Coffee", 1)])
    assert qty(r, TRAYS) == 1


# ------------------------------------------------------------------ AC-3


def test_tray_8_guest_derived_gallons(catalog, qty, cambro_total):
    """Covers: AC-3 (right), TRAY-8. Coffee for 70 guests (3 gal from guests): trays = cambros for 3 gal."""
    r = calc(catalog, "supplies", [DrinkRequest("Coffee")], guests=70)
    assert r.status == "ok"
    expected = cambro_total(catalog, [gal("Coffee", 3)])
    assert qty(r, TRAYS) == expected
    assert qty(r, TRAYS) == cambro_total(catalog, [DrinkRequest("Coffee")], 70)


def test_guest_and_explicit_gallons_mix(catalog, qty, cambro_total):
    """Covers: AC-3 (right). Coffee 7 gal plus lemonade from guests: trays count both."""
    drinks = [gal("Coffee", 7), DrinkRequest("Lemonade")]
    r = calc(catalog, "supplies", drinks, guests=70)
    assert qty(r, TRAYS) == cambro_total(catalog, drinks, 70)
    assert qty(r, TRAYS) >= 3


# ------------------------------------------------------------------ AC-4


def test_tray_9_no_amount_no_guests(catalog, has):
    """Covers: AC-4 (wrong), TRAY-9. Coffee without gallons or guests: ok, no trays line, note in text."""
    r = calc(catalog, "supplies", [DrinkRequest("Coffee")])
    assert r.status == "ok"
    assert not has(r, TRAYS)
    assert DRIP_TRAY_NOTE in r.text


def test_tray_10_partial_count_refused(catalog, has):
    """Covers: AC-4 (wrong), TRAY-10. Coffee 7 gal + lemonade without amount, no guests: no line (not 2), note."""
    r = calc(catalog, "supplies", [gal("Coffee", 7), DrinkRequest("Lemonade")])
    assert r.status == "ok"
    assert not has(r, TRAYS)
    assert DRIP_TRAY_NOTE in r.text


def test_tray_11_no_note_when_counted(catalog, has):
    """Covers: AC-4 (right), TRAY-11. Coffee 7 gal: trays counted, note not in text."""
    r = calc(catalog, "supplies", [gal("Coffee", 7)])
    assert has(r, TRAYS)
    assert DRIP_TRAY_NOTE not in r.text


def test_no_note_when_no_cambro_needed(catalog):
    """Covers: AC-4 (boundary), AC-2. Oatmilk only: no cambro needed, so no drip tray note either."""
    r = calc(catalog, "everything", [DrinkRequest("Oatmilk", 2, "each")])
    assert DRIP_TRAY_NOTE not in r.text


def test_note_when_unknown_amount_but_each_item_given(catalog, has):
    """Covers: AC-4 (wrong). An each drink does not stand in for the missing gallons of coffee."""
    r = calc(catalog, "supplies", [DrinkRequest("Oatmilk", 2, "each"), DrinkRequest("Coffee")])
    assert not has(r, TRAYS)
    assert DRIP_TRAY_NOTE in r.text


def test_guests_given_means_no_note(catalog):
    """Covers: AC-4 (boundary). With a guest count the amounts are known, so the note is absent."""
    r = calc(catalog, "supplies", [DrinkRequest("Coffee")], guests=1)
    assert DRIP_TRAY_NOTE not in r.text


# ------------------------------------------------------------------ AC-7


def test_tray_12_cambros_unchanged(catalog, old_catalog, pairs):
    """Covers: AC-7 (right), TRAY-12. Item cambros, coffee 7 gal: only cambro lines, same as without the new rules."""
    drinks = [gal("Coffee", 7)]
    new = calc(catalog, "cambros", drinks)
    old = calc(old_catalog, "cambros", drinks)
    assert pairs(new.lines) == pairs(old.lines)
    assert new.text == old.text
    assert all("cambro" in l.supply for l in new.lines)
    assert DRIP_TRAY_NOTE not in new.text


def test_tray_13_cups_unchanged(catalog, old_catalog, pairs):
    """Covers: AC-7 (right), TRAY-13. Item cups, coffee, 50 guests: same lines and text as before."""
    drinks = [DrinkRequest("Coffee")]
    new = calc(catalog, "cups", drinks, guests=50)
    old = calc(old_catalog, "cups", drinks, guests=50)
    assert pairs(new.lines) == pairs(old.lines)
    assert new.text == old.text
    assert new.status == "ok"


def test_gallons_unchanged(catalog, old_catalog, pairs):
    """Covers: AC-7 (right). Item gallons gives the same lines and text as before."""
    drinks = [gal("Coffee", 7), gal("Lemonade", 3)]
    new = calc(catalog, "gallons", drinks)
    old = calc(old_catalog, "gallons", drinks)
    assert pairs(new.lines) == pairs(old.lines)
    assert new.text == old.text


def test_cambros_without_amount_has_no_drip_note(catalog):
    """Covers: AC-7 (wrong). Cambros for a drink with no amount and no guests: no drip tray note leaks in."""
    r = calc(catalog, "cambros", [DrinkRequest("Coffee")])
    assert DRIP_TRAY_NOTE not in r.text
