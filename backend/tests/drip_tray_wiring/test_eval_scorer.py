"""Spec 049 section 4.4 scorer (guards the copy in drip_helpers.py so the DRIP eval can fail) and section 6.4 case
list. Unit: no model; the scorer runs the real tools on the real rules."""
from __future__ import annotations

import drip_helpers as dh
from blc.planner import Plan, PlannedCall

ALWAYS = dh.ALWAYS
BEV = dh.BEV


def _plan(*calls, route="TOOL"):
    return Plan(route, tuple(PlannedCall(n, a) for n, a in calls), False)


def test_case_list_is_complete():
    """Covers: DRIP-1 to DRIP-8 (boundary). The copy of the eval cases holds all 8, in order."""
    assert dh.CASE_IDS == [f"DRIP-{i}" for i in range(1, 9)]
    assert dh.THRESHOLD == 6 and dh.AREA_SIZE == 8


def test_scorer_passes_a_correct_bev_plan():
    """Covers: AC-11 (right), DRIP-1. A bev drip_trays call for coffee 7 + lemonade 3 gal passes (3 trays)."""
    plan = _plan((BEV, {"item": "drip_trays", "drinks": ["coffee", "lemonade"], "gallons": [7, 3]}))
    assert dh.score_case(dh.CASES["DRIP-1"], plan) == set()


def test_scorer_bev_item_value_not_compared():
    """Covers: AC-11 (boundary), DRIP-1. Item 'everything' also gives a 'Drip trays' line of 3, so it passes."""
    plan = _plan((BEV, {"item": "everything", "drinks": ["coffee", "lemonade"], "gallons": [7, 3]}))
    assert dh.score_case(dh.CASES["DRIP-1"], plan) == set()


def test_scorer_bev_cambros_item_fails_result():
    """Covers: AC-11 (wrong), DRIP-1. Item cambros has no 'Drip trays' line: the result check fails."""
    plan = _plan((BEV, {"item": "cambros", "drinks": ["coffee", "lemonade"], "gallons": [7, 3]}))
    assert dh.score_case(dh.CASES["DRIP-1"], plan) == {"result"}


def test_scorer_wrong_tool_fails_tools_and_result():
    """Covers: AC-11 (wrong), DRIP-3. The beverage tool where the always tool is expected fails tools and result."""
    plan = _plan((BEV, {"item": "drip_trays", "drinks": ["coffee"], "gallons": [7]}))
    assert dh.score_case(dh.CASES["DRIP-3"], plan) == {"tools", "result"}


def test_scorer_always_with_invented_drip_trays_fails_result():
    """Covers: AC-11 (wrong), DRIP-3. The failure the spec describes: drip_trays 7 for '7 gallons of coffee'
    gives black napkins 7, not 2."""
    plan = _plan((ALWAYS, {"about": "drip_trays", "drip_trays": 7}))
    assert dh.score_case(dh.CASES["DRIP-3"], plan) == {"result"}


def test_scorer_passes_correct_always_plan():
    """Covers: AC-11 (right), DRIP-3. Drinks plus gallons give black napkins 2."""
    plan = _plan((ALWAYS, {"about": "drip_trays", "drinks": ["coffee"], "gallons": [7]}))
    assert dh.score_case(dh.CASES["DRIP-3"], plan) == set()


def test_scorer_need_info_case():
    """Covers: AC-11 (right, wrong), DRIP-8. Coffee with no amount passes DRIP-8; with gallons 7 it fails."""
    ask = _plan((ALWAYS, {"about": "drip_trays", "drinks": ["coffee"]}))
    assert dh.score_case(dh.CASES["DRIP-8"], ask) == set()
    guess = _plan((ALWAYS, {"about": "drip_trays", "drinks": ["coffee"], "gallons": [7]}))
    assert dh.score_case(dh.CASES["DRIP-8"], guess) == {"result"}


def test_scorer_extra_search_call_is_allowed_but_route_is_checked():
    """Covers: AC-11 (boundary), DRIP-4. A search call is not counted among the tool names; route BOTH fails route."""
    args = {"about": "drip_trays", "drip_trays": 5}
    plan = _plan(("search_documents", {"query": "black napkins"}), (ALWAYS, args), route="BOTH")
    assert dh.score_case(dh.CASES["DRIP-4"], plan) == {"route"}


def test_scorer_package_and_both_scope_cases():
    """Covers: AC-11 (right), DRIP-5, DRIP-7. The always box with tables plus drinks, and the package for 70 guests,
    pass with the expected arguments."""
    box = _plan((ALWAYS, {"about": "both", "tables": 4, "drinks": ["coffee", "lemonade"], "gallons": [7, 3]}))
    assert dh.score_case(dh.CASES["DRIP-5"], box) == set()
    pkg = _plan((ALWAYS, {"about": "drip_trays", "drinks": ["Coffee, decaf, tea, iced water & juice"],
                          "guests": 70}))
    assert dh.score_case(dh.CASES["DRIP-7"], pkg) == set()


def test_scorer_no_matching_call_fails_result():
    """Covers: AC-11 (wrong), DRIP-2. A plan with only a search fails tools and result."""
    plan = _plan(("search_documents", {"query": "drip trays"}), route="DOCS")
    assert dh.score_case(dh.CASES["DRIP-2"], plan) == {"route", "tools", "result"}
