"""Spec 049 section 6.1 BEV (AC-1, AC-2): the beverage item "drip_trays". Unit: real rules under data/pull_sheet/."""
from __future__ import annotations

import pytest

from blc.tools.bev_tools import BEV_ITEMS, BevResult, DrinkRequest, calculate_bev_item

PKG = "Coffee, decaf, tea, iced water & juice"
COFFEE_LEMONADE = {"drinks": ["Coffee", "Lemonade"], "gallons": [7, 3]}


def _pairs(result):
    return [(line.supply, line.quantity) for line in result.lines]


def _tray_line(result):
    """The (supply, quantity) pairs named 'Drip trays'."""
    return [p for p in _pairs(result) if p[0] == "Drip trays"]


# ---------------------------------------------------------------- BEV-1 .. BEV-4 (AC-1)

def test_bev_1_coffee_and_lemonade_three_trays(bev):
    """Covers: AC-1 (right), BEV-1. Coffee 7 gal (5+2) + lemonade 3 gal (5) is three cambros: last line
    'Drip trays' 3, and the text has 'Drip trays: 3'."""
    r = bev({"item": "drip_trays", **COFFEE_LEMONADE})
    assert r.status == "ok"
    assert _pairs(r)[-1] == ("Drip trays", 3)
    assert "Drip trays: 3" in r.text


def test_bev_1_cambro_lines_come_first_unchanged(bev):
    """Covers: AC-1 (right), BEV-1. The lines before 'Drip trays' are exactly the cambros item's lines."""
    r = bev({"item": "drip_trays", **COFFEE_LEMONADE})
    cambros = bev({"item": "cambros", **COFFEE_LEMONADE})
    assert _pairs(r)[:-1] == _pairs(cambros)
    assert sum(q for _, q in _pairs(cambros)) == 3


def test_bev_2_coffee_70_guests_one_tray(real_catalog):
    """Covers: AC-1 (right), BEV-2. Coffee for 70 guests (gallons from guests): '5 gal cambro' 1, 'Drip trays' 1."""
    r = calculate_bev_item("drip_trays", [DrinkRequest("Coffee")], 70, real_catalog)
    assert r.status == "ok"
    assert _pairs(r) == [("5 gal cambro", 1), ("Drip trays", 1)]
    assert "Drip trays: 1" in r.text


def test_bev_3_package_70_guests_five_trays(real_catalog):
    """Covers: AC-1 (right), BEV-3. The coffee/decaf/tea/iced water/juice package for 70 guests: 'Drip trays' 5."""
    r = calculate_bev_item("drip_trays", [DrinkRequest(PKG)], 70, real_catalog)
    assert r.status == "ok"
    assert _pairs(r)[-1] == ("Drip trays", 5)
    assert "Drip trays: 5" in r.text


def test_bev_4_oatmilk_only_zero_trays(bev):
    """Covers: AC-1 (boundary), BEV-4. Oatmilk 2 each needs no cambro: ok, 'Drip trays' 0 is still listed, and
    the text says 'Drip trays: 0'."""
    r = bev({"item": "drip_trays", "drinks": ["Oatmilk"], "gallons": [2]})
    assert r.status == "ok"
    assert _pairs(r) == [("Drip trays", 0)]
    assert "Drip trays: 0" in r.text


def test_bev_4_oatmilk_with_coffee_counts_only_cambros(bev):
    """Covers: AC-1 (boundary), BEV-4. Extra: oatmilk adds no tray; coffee 1 gal adds one."""
    r = bev({"item": "drip_trays", "drinks": ["Oatmilk", "Coffee"], "gallons": [2, 1]})
    assert r.status == "ok"
    assert _pairs(r)[-1] == ("Drip trays", 1)


@pytest.mark.parametrize("args", [
    {"drinks": ["Coffee"], "gallons": [5]},
    {"drinks": ["Coffee", "Lemonade"], "gallons": [12, 2.5]},
    {"drinks": ["Oatmilk"], "gallons": [2]},
])
def test_ac1_last_line_is_total_cambros(bev, args):
    """Covers: AC-1 (right, boundary). An ok result's last line is 'Drip trays' equal to the number of cambros
    the cambros item lists (0 when none)."""
    r = bev({"item": "drip_trays", **args})
    cambros = bev({"item": "cambros", **args})
    assert r.status == "ok"
    assert _pairs(r)[-1] == ("Drip trays", sum(q for _, q in _pairs(cambros)))
    assert len(_tray_line(r)) == 1


# ---------------------------------------------------------------- BEV-5 (AC-1): other outcomes match "cambros"

def _same_outcome(bev, args):
    a = bev({"item": "drip_trays", **args})
    b = bev({"item": "cambros", **args})
    assert (a.status, _pairs(a), a.text) == (b.status, _pairs(b), b.text)
    return a


def test_bev_5_coffee_without_amount_asks_like_cambros(bev):
    """Covers: AC-1 (wrong), BEV-5. Coffee with no gallons and no guests: need_info, no lines, same question
    as cambros (it asks for gallons or guests)."""
    a = _same_outcome(bev, {"drinks": ["Coffee"]})
    assert a.status == "need_info"
    assert a.lines == ()
    assert "gallons" in a.text.casefold() or "guests" in a.text.casefold()


def test_bev_5_no_drinks_same_as_cambros(bev):
    """Covers: AC-1 (wrong), BEV-5. No drinks: need_info, same status and text as cambros."""
    a = _same_outcome(bev, {"drinks": []})
    assert a.status == "need_info"
    assert a.lines == ()


def test_bev_5_soda_only_not_on_menu_same_as_cambros(bev):
    """Covers: AC-1 (wrong), BEV-5. Only 'soda': not_on_menu, no lines, same text as cambros."""
    a = _same_outcome(bev, {"drinks": ["soda"], "gallons": [5]})
    assert a.status == "not_on_menu"
    assert a.lines == ()
    assert "soda" in a.text.casefold()


def test_bev_8_soda_with_coffee_ok_with_note(bev):
    """Covers: AC-1 (right), BEV-8 (revision 2). Coffee 5 gal + 'soda' 5 gal: both items are ok with the same
    not-on-menu note; drip_trays lines are the cambros lines plus 'Drip trays' 1, so lines and text are NOT equal
    to cambros'."""
    args = {"drinks": ["Coffee", "soda"], "gallons": [5, 5]}
    a = bev({"item": "drip_trays", **args})
    c = bev({"item": "cambros", **args})
    assert a.status == "ok" and c.status == "ok"
    assert _pairs(c) == [("5 gal cambro", 1)]
    assert _pairs(a) == [("5 gal cambro", 1), ("Drip trays", 1)]
    assert _pairs(a)[:-1] == _pairs(c)
    assert a.text != c.text
    assert "Drip trays: 1" in a.text
    assert "Drip trays" not in c.text
    assert "soda" in a.text.casefold() and "soda" in c.text.casefold()
    note_lines = [ln for ln in c.text.splitlines() if "soda" in ln.casefold()]
    assert note_lines
    for ln in note_lines:
        assert ln in a.text


def test_bev_5_guests_zero_means_not_given(bev):
    """Covers: AC-1 (wrong, boundary), BEV-5 (revision 2). Coffee with guests 0 is need_info (guests 0 means not
    given), same as cambros, no lines."""
    a = _same_outcome(bev, {"drinks": ["Coffee"], "guests": 0})
    assert a.status == "need_info"
    assert a.lines == ()


def test_bev_5_negative_gallons_same_as_cambros(bev):
    """Covers: AC-1 (wrong), BEV-5. Extra: gallons -3 is invalid for both items."""
    a = _same_outcome(bev, {"drinks": ["Coffee"], "gallons": [-3]})
    assert a.status == "invalid"


def test_bev_5_not_ok_results_have_no_tray_line(bev):
    """Covers: AC-1 (wrong), BEV-5. need_info, not_on_menu and invalid results have no 'Drip trays' line."""
    for args in ({"drinks": ["Coffee"]}, {"drinks": ["soda"], "gallons": [5]},
                 {"drinks": ["Coffee"], "gallons": [-3]}, {"drinks": ["Coffee"], "guests": 0}):
        r = bev({"item": "drip_trays", **args})
        assert r.status != "ok"
        assert _tray_line(r) == []


# ---------------------------------------------------------------- BEV-6 (AC-1): spellings

@pytest.mark.parametrize("spelling", ["drip trays", "Drip_Trays", "DRIP TRAYS", "Drip Trays"])
def test_bev_6_spellings_are_drip_trays(bev, spelling):
    """Covers: AC-1 (right), BEV-6. 'drip trays' with a space, in any case, and 'Drip_Trays' give the same
    result as 'drip_trays'."""
    expected = bev({"item": "drip_trays", **COFFEE_LEMONADE})
    r = bev({"item": spelling, **COFFEE_LEMONADE})
    assert r.status == "ok"
    assert (_pairs(r), r.text) == (_pairs(expected), expected.text)


def test_bev_6_unknown_item_still_invalid(bev):
    """Covers: AC-1 (wrong), BEV-6. Extra: a different item name is still invalid, not read as drip_trays."""
    assert bev({"item": "drip pans", **COFFEE_LEMONADE}).status == "invalid"


# ---------------------------------------------------------------- BEV-7 (AC-1, AC-2)

def test_bev_7_constant():
    """Covers: AC-1 (right), BEV-7. BEV_ITEMS is the six names of spec 049 section 3.1, in order."""
    assert BEV_ITEMS == ("gallons", "cambros", "cups", "supplies", "everything", "drip_trays")


def test_bev_7_cambros_has_no_tray_line(bev):
    """Covers: AC-2 (right), BEV-7. Item cambros, coffee 7 gal: ok, a 5 gal and a 2 gal cambro, no 'Drip trays'."""
    r = bev({"item": "cambros", "drinks": ["Coffee"], "gallons": [7]})
    assert r.status == "ok"
    assert _pairs(r) == [("5 gal cambro", 1), ("2 gal cambro", 1)]
    assert "Drip trays" not in r.text


def test_bev_9_cups_without_guests_still_need_info(bev):
    """Covers: AC-2 (wrong), BEV-9. Item cups, coffee 7 gal, no guests: need_info as before, no lines, no
    'Drip trays' line."""
    r = bev({"item": "cups", "drinks": ["Coffee"], "gallons": [7]})
    assert r.status == "need_info"
    assert r.lines == ()
    assert _tray_line(r) == []
    assert "Drip trays" not in r.text


def test_ac2_other_items_do_not_gain_a_tray_line(bev):
    """Covers: AC-2 (right). Item cambros (ok for coffee 7 gal) and item cups (need_info, BEV-9) do not gain a
    'Drip trays' line."""
    r = bev({"item": "cambros", "drinks": ["Coffee"], "gallons": [7]})
    assert r.status == "ok"
    assert _tray_line(r) == []


def test_ac2_result_type(real_catalog):
    """Covers: AC-1 (right). calculate_bev_item('drip_trays', ...) returns a BevResult (no exception for any
    status)."""
    r = calculate_bev_item("drip_trays", [], None, real_catalog)
    assert isinstance(r, BevResult)
    assert r.status == "need_info"
