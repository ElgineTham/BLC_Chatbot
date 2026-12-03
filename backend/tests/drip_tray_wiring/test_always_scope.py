"""Spec 049 section 6.2 ALW-8 to ALW-11 (AC-3, AC-4, AC-5, AC-6): scope, tables, no-drinks results unchanged, and
calculate_always_items agreeing with run_always_tool. Unit: real rules under data/pull_sheet/."""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

from blc.tools.always_tools import calculate_always_items
from blc.tools.bev_tools import DrinkRequest

PKG = "Coffee, decaf, tea, iced water & juice"
CL = {"drinks": ["Coffee", "Lemonade"], "gallons": [7, 3]}
BACKEND = Path(__file__).resolve().parents[2]


def _view(r):
    return (r.status, r.checks, r.counts, r.text)


def _cl_requests():
    return [DrinkRequest("Coffee", 7, "gallons"), DrinkRequest("Lemonade", 3, "gallons")]


# ---------------------------------------------------------------- ALW-8 (AC-3): tables unaffected

def test_alw_8_both_with_tables_and_drinks(alw):
    """Covers: AC-3 (right), ALW-8. about both, tables 4, coffee 7 gal + lemonade 3 gal: black linens 9, black
    napkins 3, purple napkins 8."""
    r = alw({"about": "both", "tables": 4, **CL})
    assert r.status == "ok"
    assert r.counts == {"black linens": 9, "black napkins": 3, "purple napkins": 8}
    assert "Drip trays: 3" in r.text


def test_alw_8_both_missing_tables_with_drinks(alw):
    """Covers: AC-3 (wrong), ALW-8. about both, drinks but no tables: need_info asking for tables; the worked-out
    black napkins count is known and kept."""
    r = alw({"about": "both", **CL})
    assert r.status == "need_info"
    assert "tables" in r.text.casefold()
    assert r.counts == {"black napkins": 3}


def test_alw_8_both_given_trays_and_tables_ignores_drinks(alw):
    """Covers: AC-3 (right), ALW-8. about both with tables 4, drip_trays 2 and drinks: the given 2 is used."""
    r = alw({"about": "both", "tables": 4, "drip_trays": 2, **CL})
    assert r.counts == {"black linens": 9, "black napkins": 2, "purple napkins": 8}
    assert "Drip trays:" not in r.text


def test_alw_8_both_with_unusable_drinks_still_asks(alw):
    """Covers: AC-3 (wrong), ALW-8. about both, tables 4, coffee with no amount: need_info mentioning gallons and
    drip trays; the table counts stay."""
    r = alw({"about": "both", "tables": 4, "drinks": ["Coffee"]})
    assert r.status == "need_info"
    assert "gallons" in r.text.casefold() and "drip trays" in r.text.casefold()
    assert r.counts == {"black linens": 9, "purple napkins": 8}


# ---------------------------------------------------------------- ALW-9 (AC-4): scope "tables" ignores drinks

@pytest.mark.parametrize("extra", [
    {"drinks": ["Coffee"], "gallons": [-3]},
    {"drinks": ["Coffee"], "gallons": ["lots"]},
    {"drinks": ["hot chocolate"], "gallons": [3]},
    {"drinks": ["Coffee"], "guests": -5},
    {"drinks": ["Coffee"], "gallons": [7]},
    {"drinks": 5, "gallons": {"x": 1}, "guests": "many"},
])
def test_alw_9_tables_scope_ignores_drinks(alw, extra):
    """Covers: AC-4 (right, wrong), ALW-9. about tables, tables 4: drinks, gallons and guests have no effect, even
    invalid ones; the result equals the one without them."""
    base = alw({"about": "tables", "tables": 4})
    r = alw({"about": "tables", "tables": 4, **extra})
    assert r.status == "ok"
    assert _view(r) == _view(base)
    assert r.counts == {"black linens": 9, "purple napkins": 8}
    assert "Black napkins" not in r.text and "Drip trays" not in r.text


def test_alw_9_tables_scope_missing_tables_still_asks_tables(alw):
    """Covers: AC-4 (boundary), ALW-9. about tables with no tables and a drinks list: need_info about tables only
    (drinks do not make it ask for drip trays or gallons)."""
    r = alw({"about": "tables", **CL})
    assert r.status == "need_info"
    folded = r.text.casefold()
    assert "tables" in folded
    assert "drip trays" not in folded and "gallons" not in folded


# ---------------------------------------------------------------- ALW-10 (AC-4): no drinks, as spec 045 / 047

@pytest.mark.parametrize("args,status,counts", [
    ({"about": "tables", "tables": 4}, "ok", {"black linens": 9, "purple napkins": 8}),
    ({"about": "drip_trays", "drip_trays": 3}, "ok", {"black napkins": 3}),
    ({"about": "both", "tables": 2, "drip_trays": 3}, "ok",
     {"black linens": 5, "black napkins": 3, "purple napkins": 4}),
    ({"about": "both", "tables": 4}, "need_info", {"black linens": 9, "purple napkins": 8}),
    ({"about": "both", "drip_trays": 3}, "need_info", {"black napkins": 3}),
    ({"about": "both"}, "need_info", {}),
    ({"about": "tables", "tables": 0}, "ok", {"black linens": 0, "purple napkins": 0}),
    ({"about": "tables", "tables": "two"}, "invalid", None),
])
def test_alw_10_results_without_drinks_unchanged(alw, args, status, counts):
    """Covers: AC-4 (right, boundary), ALW-10. Spec 045 rows with no drinks give the same status and counts."""
    r = alw(args)
    assert r.status == status
    assert r.counts == counts


@pytest.mark.parametrize("empty", [{}, {"drinks": []}, {"drinks": None}, {"gallons": None}, {"guests": None},
                                   {"drinks": [], "gallons": [], "guests": None}])
def test_alw_10_empty_drinks_fields_change_nothing(alw, empty):
    """Covers: AC-4 (boundary), ALW-10. Empty or null drinks, gallons and guests give a result identical to the
    one without them, for the drip_trays and both scopes."""
    for base in ({"about": "drip_trays"}, {"about": "both", "tables": 4}, {"about": "drip_trays", "drip_trays": 3}):
        assert _view(alw({**base, **empty})) == _view(alw(base))


def test_alw_10_no_drip_trays_line_without_drinks(alw):
    """Covers: AC-6 (wrong), ALW-10. With a given number and no drinks there is no 'Drip trays:' line."""
    assert "Drip trays:" not in alw({"about": "both", "tables": 2, "drip_trays": 3}).text


# ---------------------------------------------------------------- AC-6 text

def test_ac6_trays_line_only_when_worked_out(alw):
    """Covers: AC-6 (right, wrong). 'Drip trays: n' appears when worked out from drinks, not when given, and not
    in scope tables."""
    assert "Drip trays: 3" in alw({"about": "drip_trays", **CL}).text
    assert "Drip trays:" not in alw({"about": "drip_trays", "drip_trays": 3, **CL}).text
    assert "Drip trays:" not in alw({"about": "tables", "tables": 4, **CL}).text


# ---------------------------------------------------------------- ALW-11 (AC-5)

def test_alw_11_function_matches_runner_coffee_lemonade(alw):
    """Covers: AC-5 (right), ALW-11. calculate_always_items with DrinkRequests equals run_always_tool for ALW-1."""
    r = calculate_always_items(None, None, "drip_trays", drinks=_cl_requests())
    assert _view(r) == _view(alw({"about": "drip_trays", **CL}))
    assert r.counts == {"black napkins": 3}


def test_alw_11_function_matches_runner_package_guests(alw):
    """Covers: AC-5 (right), ALW-11. The package with guests 70 (ALW-2): same result from both entry points."""
    r = calculate_always_items(None, None, "drip_trays", drinks=[DrinkRequest(PKG)], guests=70)
    assert _view(r) == _view(alw({"about": "drip_trays", "drinks": [PKG], "guests": 70}))
    assert r.counts == {"black napkins": 5}


def test_alw_11_function_matches_runner_need_info(alw):
    """Covers: AC-5 (wrong), ALW-11. Coffee with no amount (ALW-5): same need_info from both entry points."""
    r = calculate_always_items(None, None, "drip_trays", drinks=[DrinkRequest("Coffee")])
    assert r.status == "need_info"
    assert _view(r) == _view(alw({"about": "drip_trays", "drinks": ["Coffee"]}))


def test_alw_11_function_given_number_wins():
    """Covers: AC-5 (right), AC-3 (right). calculate_always_items with drip_trays 5 ignores the drinks."""
    r = calculate_always_items(None, 5, "drip_trays", drinks=_cl_requests())
    assert r.status == "ok" and r.counts == {"black napkins": 5}


def test_alw_11_function_without_drinks_unchanged():
    """Covers: AC-5 (boundary), AC-4 (right). The old call shape still works and gives spec 045's result."""
    assert calculate_always_items(4, None, "tables").counts == {"black linens": 9, "purple napkins": 8}
    assert calculate_always_items(None, None).status == "need_info"


def test_alw_11_import_loads_no_langchain_core():
    """Covers: AC-5 (right), ALW-11. In a fresh interpreter, importing blc.tools.always_tools does not import
    langchain_core."""
    code = (
        "import sys\n"
        f"sys.path[:0] = [{str(BACKEND / 'src')!r}, {str(BACKEND / 'scripts')!r}]\n"
        "import blc.tools.always_tools\n"
        "bad = sorted(m for m in sys.modules if m == 'langchain_core' or m.startswith('langchain_core.'))\n"
        "assert not bad, bad\n"
    )
    done = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True)
    assert done.returncode == 0, done.stderr
