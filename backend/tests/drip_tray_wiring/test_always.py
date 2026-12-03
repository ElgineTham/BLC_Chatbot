"""Spec 049 section 6.2 ALW-1 to ALW-7 (AC-3, AC-6): the always tool works out drip trays from drinks.
Unit: real rules under data/pull_sheet/ (the tool loads the default beverage catalog at call time)."""
from __future__ import annotations

import pytest

from blc.tools.always_tools import ALWAYS_CHECK_ITEMS

PKG = "Coffee, decaf, tea, iced water & juice"
CL = {"drinks": ["Coffee", "Lemonade"], "gallons": [7, 3]}


def _args(**kw):
    return {"about": "drip_trays", **kw}


# ---------------------------------------------------------------- ALW-1 .. ALW-3 (AC-3, AC-6)

def test_alw_1_coffee_and_lemonade(alw):
    """Covers: AC-3 (right), AC-6 (right), ALW-1. Coffee 7 gal + lemonade 3 gal: ok, black napkins 3, and the
    text shows 'Drip trays: 3'."""
    r = alw(_args(**CL))
    assert r.status == "ok"
    assert r.counts == {"black napkins": 3}
    assert "Drip trays: 3" in r.text
    assert r.checks == ALWAYS_CHECK_ITEMS


def test_alw_1_text_still_lists_bus_tubs_towels_and_count(alw):
    """Covers: AC-6 (right), ALW-1. Bus tubs, towels and 'Black napkins: 3' are listed as before."""
    text = alw(_args(**CL)).text
    assert "Bus tubs" in text and "Towels" in text
    assert "Black napkins: 3" in text


def test_alw_1_drip_trays_none_is_missing(alw):
    """Covers: AC-3 (boundary), ALW-1. drip_trays null and blank count as not given, so drinks are used."""
    for blank in (None, "", "  "):
        r = alw(_args(drip_trays=blank, **CL))
        assert r.status == "ok" and r.counts == {"black napkins": 3}, blank


def test_alw_2_package_for_70_guests(alw):
    """Covers: AC-3 (right), ALW-2. The coffee/decaf/tea/iced water/juice package for 70 guests: black napkins 5."""
    r = alw(_args(drinks=[PKG], guests=70))
    assert r.status == "ok"
    assert r.counts == {"black napkins": 5}
    assert "Drip trays: 5" in r.text


def test_alw_2_coffee_for_70_guests(alw):
    """Covers: AC-3 (right), ALW-2. Extra: coffee alone for 70 guests is one cambro, so black napkins 1."""
    r = alw(_args(drinks=["Coffee"], guests=70))
    assert r.status == "ok" and r.counts == {"black napkins": 1}


def test_alw_3_oatmilk_only_is_zero(alw):
    """Covers: AC-3 (boundary), ALW-3. Oatmilk 2 each needs no cambro: ok, black napkins 0, text 'Drip trays: 0'."""
    r = alw(_args(drinks=["Oatmilk"], gallons=[2]))
    assert r.status == "ok"
    assert r.counts == {"black napkins": 0}
    assert "Drip trays: 0" in r.text
    assert "Black napkins: 0" in r.text


# ---------------------------------------------------------------- ALW-4 (AC-3, AC-6): a given number wins

def test_alw_4_given_number_wins(alw):
    """Covers: AC-3 (right), AC-6 (wrong), ALW-4. drip_trays 5 with coffee 7 gal: black napkins 5, and no
    'Drip trays:' line (the count was given, not worked out)."""
    r = alw(_args(drip_trays=5, drinks=["Coffee"], gallons=[7]))
    assert r.status == "ok"
    assert r.counts == {"black napkins": 5}
    assert "Drip trays:" not in r.text


def test_alw_4_given_zero_wins(alw):
    """Covers: AC-3 (boundary), ALW-4. A given 0 is a given number: black napkins 0 even with drinks that need trays."""
    r = alw(_args(drip_trays=0, **CL))
    assert r.status == "ok"
    assert r.counts == {"black napkins": 0}
    assert "Drip trays:" not in r.text


def test_alw_4_given_number_wins_over_unusable_drinks(alw):
    """Covers: AC-3 (wrong), ALW-4. Given drip_trays 5: drinks are ignored, even a drink off the menu with no
    amounts, so the result is ok."""
    r = alw(_args(drip_trays=5, drinks=["hot chocolate"]))
    assert r.status == "ok" and r.counts == {"black napkins": 5}


def test_alw_4_as_string_number(alw):
    """Covers: AC-3 (boundary), ALW-4. A drip_trays written as '5' is the same as 5 (spec 044 rules)."""
    r = alw(_args(drip_trays="5", **CL))
    assert r.counts == {"black napkins": 5}


# ---------------------------------------------------------------- ALW-5 (AC-3): not enough to work it out

def test_alw_5_coffee_without_amount_asks(alw):
    """Covers: AC-3 (wrong), ALW-5. Coffee, no gallons, no guests: need_info; the question has 'gallons' and
    'drip trays'; no black napkins count."""
    r = alw(_args(drinks=["Coffee"]))
    assert r.status == "need_info"
    folded = r.text.casefold()
    assert "gallons" in folded and "drip trays" in folded
    assert "black napkins" not in (r.counts or {})
    assert "Drip trays:" not in r.text
    assert r.checks == ALWAYS_CHECK_ITEMS


def test_alw_5_no_drinks_asks_drip_trays(alw):
    """Covers: AC-3 (wrong), ALW-5. No drinks and no number: as today, need_info asking 'drip trays', ending '?'."""
    r = alw(_args())
    assert r.status == "need_info"
    assert "drip trays" in r.text.casefold()
    assert r.text.strip().endswith("?")
    assert r.counts == {}


@pytest.mark.parametrize("empty", [{"drinks": []}, {"drinks": None}, {"drinks": [], "gallons": []}])
def test_alw_5_empty_drinks_is_none(alw, empty):
    """Covers: AC-3 (boundary), ALW-5. Empty or null drinks behave like no drinks: need_info asking 'drip trays'."""
    r = alw(_args(**empty))
    assert r.status == "need_info" and "drip trays" in r.text.casefold()


# ---------------------------------------------------------------- ALW-6 (AC-3): not on the menu

@pytest.mark.parametrize("extra", [
    {"drinks": ["hot chocolate"], "gallons": [3]},
    {"drinks": ["Coffee", "hot chocolate"], "gallons": [7, 3]},
    {"drinks": ["hot chocolate", "Coffee"], "gallons": [3, 7]},
])
def test_alw_6_drink_not_on_menu(alw, extra):
    """Covers: AC-3 (wrong), ALW-6. A drink not on the menu, alone or among others: need_info; the text names
    the drink, mentions the menu and asks for drip trays; never a partial count."""
    r = alw(_args(**extra))
    assert r.status == "need_info"
    folded = r.text.casefold()
    assert "hot chocolate" in folded
    assert "menu" in folded
    assert "drip trays" in folded
    assert "black napkins" not in (r.counts or {})
    assert "Drip trays:" not in r.text


def test_alw_6_both_scope_keeps_table_counts_but_no_napkins(alw):
    """Covers: AC-3 (wrong), ALW-6. Extra: about both, tables 4, a drink off the menu: need_info, no black
    napkins count (no partial count), the table counts are as in spec 045."""
    r = alw({"about": "both", "tables": 4, "drinks": ["hot chocolate"], "gallons": [3]})
    assert r.status == "need_info"
    assert "black napkins" not in (r.counts or {})
    assert (r.counts or {}).get("black linens") == 9


# ---------------------------------------------------------------- ALW-7 (AC-3): invalid drinks arguments

@pytest.mark.parametrize("bad", [
    {"drinks": ["Coffee"], "gallons": [-3]},
    {"drinks": ["Coffee"], "gallons": ["lots"]},
    {"drinks": ["Coffee"], "guests": -5},
    {"drinks": ["Coffee"], "guests": 2.5},
])
def test_alw_7_invalid_drinks_arguments(alw, bad):
    """Covers: AC-3 (wrong, boundary), ALW-7. Gallons -3 or 'lots', guests -5 or 2.5: status invalid, no counts."""
    r = alw(_args(**bad))
    assert r.status == "invalid"
    assert r.counts is None and r.checks is None


def test_alw_7_guests_zero_is_not_given(alw):
    """Covers: AC-3 (boundary), ALW-7 (revision 2). Coffee with guests 0 is need_info, as coffee with no amount
    (guests 0 means not given), not invalid: it asks for gallons and drip trays, no black napkins count."""
    r = alw(_args(drinks=["Coffee"], guests=0))
    base = alw(_args(drinks=["Coffee"]))
    assert r.status == "need_info"
    assert (r.status, r.text, r.counts) == (base.status, base.text, base.counts)
    assert "black napkins" not in (r.counts or {})


def test_alw_7_never_raises_on_odd_types(alw):
    """Covers: AC-3 (boundary), ALW-7. Extra: drinks that is a number or gallons that is a dict never raises;
    the result is a normal AlwaysResult."""
    for odd in ({"drinks": 5}, {"drinks": ["Coffee"], "gallons": {"a": 1}}):
        r = alw(_args(**odd))
        assert r.status in ("invalid", "need_info")


def test_alw_7_one_good_one_bad_gallons_is_invalid(alw):
    """Covers: AC-3 (wrong), ALW-7. Extra: one valid and one negative gallons value is invalid, not partial."""
    r = alw(_args(drinks=["Coffee", "Lemonade"], gallons=[7, -3]))
    assert r.status == "invalid"
