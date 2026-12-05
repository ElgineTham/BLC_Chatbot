"""Spec 053 section 6.5 EVAL-1 (AC-8): the MEAL eval, 4 questions with the real planner model.

Marked eval; skips when ANTHROPIC_API_KEY or GOOGLE_API_KEY is unset or .chroma/ is missing. Writes nothing.
A case that raises counts as failed. The scorer is also unit-checked (pure, no model).
"""
from __future__ import annotations

import re

import pytest

FOOD = "calculate_food_item"
THRESHOLD = 3

# (id, question, expected meal, expected napkin kind, item must equal the kind)
CASES = [
    ("MEAL-E1", "Do we need cocktail napkins for an AM break?", "am break", "cocktail napkins", True),
    ("MEAL-E2", "Are dinner napkins needed for a PM break?", "pm break", "dinner napkins", True),
    ("MEAL-E3", "Which napkins go with boxed meals?", "boxed meal", "dinner napkins", False),
    ("MEAL-E4", "What napkins for a breakfast?", "breakfast", "cocktail napkins", False),
]


def norm_meal(value):
    """Lower case, stripped, one trailing s removed (boxed meals -> boxed meal)."""
    text = re.sub(r"\s+", " ", str(value or "")).strip().casefold()
    return text[:-1] if text.endswith("s") and text not in ("", "s") else text


def score_meal(plan, meal, kind, item_exact):
    """Set of failed checks (empty set = pass): the plan routes to the food tool with the right meal, and for the
    first two questions the right item."""
    failed = set()
    calls = [c for c in plan.calls if c.name == FOOD]
    if plan.route != "TOOL" or not calls:
        failed.add("route")
        return failed
    args = calls[0].args if isinstance(calls[0].args, dict) else {}
    meal_arg = args.get("meal")
    if isinstance(meal_arg, list) and len(meal_arg) == 1:
        meal_arg = meal_arg[0]
    if norm_meal(meal_arg) != meal:
        failed.add("meal")
    item = str(args.get("item", "")).casefold().strip().rstrip("s")
    if item_exact and item != kind.rstrip("s"):
        failed.add("item")
    return failed


@pytest.fixture(scope="module")
def meal_results(eval_llm, eval_store):
    from blc.flow import run_planned_turn

    results = {}
    for cid, question, meal, kind, item_exact in CASES:
        try:
            outcome = run_planned_turn(eval_llm, eval_store, question)
            results[cid] = score_meal(outcome.plan, meal, kind, item_exact)
        except Exception as exc:  # recorded and counted as failed
            results[cid] = {f"error: {exc!r}"}
    print("\nMEAL: " + ", ".join(f"{cid}: {'pass' if not f else 'fail ' + str(sorted(f))}"
                                 for cid, f in results.items()))
    return results


@pytest.mark.eval
def test_meal_eval_meets_threshold(meal_results):
    """Covers: AC-8 (right), EVAL-1. At least 3 of the 4 questions route to the food tool with the right meal."""
    passed = sum(1 for f in meal_results.values() if not f)
    bad = {cid: sorted(f) for cid, f in meal_results.items() if f}
    assert passed >= THRESHOLD, f"MEAL {passed}/4; failed: {bad}"


@pytest.mark.parametrize("cid,question,meal,kind,item_exact", CASES)
def test_meal_eval_tool_text_says_yes_for_expected_kind(need_data, cid, question, meal, kind, item_exact):
    """Covers: AC-8 (right), EVAL-1. The food tool's answer for the expected kind and meal says whole-word yes
    (and not no). Uses the real rules file, no model."""
    from blc.tools.food_tools import run_food_tool

    text = run_food_tool({"item": kind, "meal": meal}).text
    assert re.search(r"\byes\b", text) and not re.search(r"\bno\b", text), text


def test_meal_eval_scorer_checks():
    """Covers: AC-8 (wrong, boundary). The scorer passes a right plan and fails a wrong meal, a wrong item for the
    first two questions, and a plan with no food call."""
    from types import SimpleNamespace as NS

    def plan(calls, route="TOOL"):
        return NS(calls=[NS(name=n, args=a) for n, a in calls], route=route)

    good = plan([(FOOD, {"item": "cocktail napkins", "meal": "am break"})])
    assert score_meal(good, "am break", "cocktail napkins", True) == set()
    assert "meal" in score_meal(plan([(FOOD, {"item": "cocktail napkins", "meal": "pm break"})]),
                                "am break", "cocktail napkins", True)
    assert "item" in score_meal(plan([(FOOD, {"item": "dinner napkins", "meal": "am break"})]),
                                "am break", "cocktail napkins", True)
    assert "route" in score_meal(plan([("search_documents", {"query": "napkins"})], route="DOCS"),
                                 "am break", "cocktail napkins", True)
    assert score_meal(plan([(FOOD, {"meal": "boxed meals"})]), "boxed meal", "dinner napkins", False) == set()
