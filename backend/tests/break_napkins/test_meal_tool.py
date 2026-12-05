"""Spec 053 section 6.1 (MEAL-1 to MEAL-6): the food tool and the three new meals. Unit tests.

Most tests use a tmp_path rules file with seven meals (the real file after the planner's data edit).
The last block runs on the real data/pull_sheet/rules/food.json (skipped if data/pull_sheet/ is missing).
"""
from __future__ import annotations

import re

import pytest

from blc.tools.food_tools import FOOD_ITEMS, calculate_food_item, run_food_tool

SEVEN = ("breakfast", "reception", "lunch", "dinner", "am break", "pm break", "boxed meal")
OLD_FOUR = {"breakfast": (True, False), "reception": (True, False), "lunch": (False, True), "dinner": (False, True)}
NEW_THREE = {"am break": (True, False), "pm break": (False, True), "boxed meal": (False, True)}


def _word(text, w):
    return re.search(rf"\b{w}\b", text) is not None


# ---------------------------------------------------------------- MEAL-1 / MEAL-2


@pytest.mark.parametrize("meal,expected", [(m, c) for m, (c, _d) in NEW_THREE.items()])
def test_meal_1_2_cocktail_napkins(rules7, meal, expected):
    """Covers: AC-1 (right), MEAL-1, MEAL-2. Cocktail napkins: yes for am break, no for pm break and boxed meal."""
    r = calculate_food_item("cocktail napkins", meal=meal, rules=rules7)
    assert r.status == "ok"
    assert r.answer is expected
    assert r.meal == meal
    assert r.item == "cocktail napkins"


@pytest.mark.parametrize("meal,expected", [(m, d) for m, (_c, d) in NEW_THREE.items()])
def test_meal_1_2_dinner_napkins(rules7, meal, expected):
    """Covers: AC-1 (right), MEAL-1, MEAL-2. Dinner napkins: no for am break, yes for pm break and boxed meal."""
    r = calculate_food_item("dinner napkins", meal=meal, rules=rules7)
    assert r.status == "ok"
    assert r.answer is expected
    assert r.meal == meal


@pytest.mark.parametrize("meal", list(NEW_THREE))
def test_meal_1_2_exactly_one_napkin_kind_per_new_meal(rules7, meal):
    """Covers: AC-1 (boundary). Each new meal answers yes for exactly one napkin kind (never both, never neither)."""
    cocktail = calculate_food_item("cocktail napkins", meal=meal, rules=rules7).answer
    dinner = calculate_food_item("dinner napkins", meal=meal, rules=rules7).answer
    assert cocktail != dinner


def test_meal_2_count_fields_unset_for_new_meal(rules7):
    """Covers: AC-1 (right). A napkin answer for a new meal leaves guests, extra and count None."""
    r = calculate_food_item("dinner napkins", meal="boxed meal", rules=rules7)
    assert (r.guests, r.extra, r.count) == (None, None, None)
    assert isinstance(r.answer, bool)


# ---------------------------------------------------------------- MEAL-3


@pytest.mark.parametrize("given,canonical", [
    ("AM Break", "am break"),
    (" Boxed Meals ", "boxed meal"),
    ("pm breaks", "pm break"),
    ("AM breaks", "am break"),
    ("Boxed Meal", "boxed meal"),
    ("PM BREAK", "pm break"),
    ("  am break  ", "am break"),
    ("BOXED MEALS", "boxed meal"),
])
def test_meal_3_case_space_and_trailing_s(rules7, given, canonical):
    """Covers: AC-1 (right), MEAL-3. Case, surrounding spaces and one trailing s are ignored; FoodResult.meal is the
    rules file's name."""
    r = calculate_food_item("dinner napkins", meal=given, rules=rules7)
    assert r.status == "ok", r.text
    assert r.meal == canonical
    assert r.answer is NEW_THREE[canonical][1]


@pytest.mark.parametrize("given,canonical", [("Dinners", "dinner"), ("receptions", "reception"),
                                              ("Breakfasts", "breakfast")])
def test_meal_3_trailing_s_on_single_word_meal(rules7, given, canonical):
    """Covers: AC-1 (boundary), MEAL-3. A trailing s on a one-word meal is ignored too."""
    r = calculate_food_item("dinner napkins", meal=given, rules=rules7)
    assert r.status == "ok", r.text
    assert r.meal == canonical


def test_meal_3_via_run_food_tool(rules7):
    """Covers: AC-1 (right), MEAL-3. The raw-argument path gives the same answer, including a one-item list."""
    r = run_food_tool({"item": "dinner napkins", "meal": " Boxed Meals "}, rules7)
    assert (r.status, r.answer, r.meal) == ("ok", True, "boxed meal")
    r2 = run_food_tool({"item": "cocktail napkins", "meal": ["AM breaks"]}, rules7)
    assert (r2.status, r2.answer, r2.meal) == ("ok", True, "am break")


# ---------------------------------------------------------------- MEAL-4


@pytest.mark.parametrize("meal,expected", [(m, c) for m, (c, _d) in OLD_FOUR.items()])
def test_meal_4_old_meals_cocktail_unchanged(rules7, meal, expected):
    """Covers: AC-1 (right), MEAL-4. The four old meals give the spec 029 AC-3 cocktail answers."""
    assert calculate_food_item("cocktail napkins", meal=meal, rules=rules7).answer is expected


@pytest.mark.parametrize("meal,expected", [(m, d) for m, (_c, d) in OLD_FOUR.items()])
def test_meal_4_old_meals_dinner_unchanged(rules7, meal, expected):
    """Covers: AC-1 (right), MEAL-4. The four old meals give the spec 029 AC-3 dinner answers."""
    assert calculate_food_item("dinner napkins", meal=meal, rules=rules7).answer is expected


# ---------------------------------------------------------------- MEAL-5


@pytest.mark.parametrize("meal", ["brunch", "am breakss", "pm breakss", "boxed mealss", "breaks", "boxed", "am"])
def test_meal_5_unknown_meal_invalid(rules7, meal):
    """Covers: AC-1 (wrong), MEAL-5. An unknown meal is invalid: brunch, two trailing s, or only part of a name."""
    r = calculate_food_item("cocktail napkins", meal=meal, rules=rules7)
    assert r.status == "invalid"
    assert r.answer is None
    assert r.text.lower().startswith("invalid")


def test_meal_5_trailing_s_not_a_wildcard_on_count_items(rules7):
    """Covers: AC-1 (boundary). A bad meal is still ignored for a count item (spec 029 AC-7)."""
    r = calculate_food_item("forks", guests=70, meal="am breakss", rules=rules7)
    assert r.status == "ok" and r.count == 120


def test_meal_5_rules_without_new_meals_reject_them(load_rules):
    """Covers: AC-1 (wrong, boundary). Names come from the rules: with the old four meals only, 'am break' is invalid."""
    old = load_rules({m: {"cocktail": c, "dinner": d} for m, (c, d) in OLD_FOUR.items()})
    assert calculate_food_item("cocktail napkins", meal="am break", rules=old).status == "invalid"
    assert calculate_food_item("dinner napkins", meal="Boxed Meals", rules=old).status == "invalid"


# ---------------------------------------------------------------- MEAL-6


def test_meal_6_need_info_lists_all_seven(rules7):
    """Covers: AC-2 (right), MEAL-6. A napkin item with no meal asks a question that names all seven meals."""
    r = calculate_food_item("dinner napkins", rules=rules7)
    assert r.status == "need_info"
    text = r.text.casefold()
    assert text.strip().endswith("?")
    assert "meal" in text
    for name in SEVEN:
        assert name in text, name


def test_meal_6_need_info_blank_meal_lists_all_seven(rules7):
    """Covers: AC-2 (boundary). A blank meal is the same as no meal."""
    r = calculate_food_item("cocktail napkins", meal="   ", rules=rules7)
    assert r.status == "need_info"
    for name in SEVEN:
        assert name in r.text.casefold(), name


def test_meal_6_invalid_unknown_meal_lists_all_seven(rules7):
    """Covers: AC-2 (wrong), MEAL-6. An unknown meal gives an invalid text that names all seven meals."""
    r = calculate_food_item("dinner napkins", meal="brunch", rules=rules7)
    assert r.status == "invalid"
    text = r.text.casefold()
    for name in SEVEN:
        assert name in text, name


def test_meal_6_invalid_text_keeps_spec_029_wording(rules7):
    """Covers: AC-2 (right). The invalid text still starts with 'invalid' and has the three quoted keys."""
    t = calculate_food_item("dinner napkins", meal="brunch", rules=rules7).text
    assert t.lower().startswith("invalid")
    for k in ('"item"', '"guests"', '"meal"'):
        assert k in t


def test_meal_6_unknown_item_still_lists_food_items(rules7):
    """Covers: AC-2 (boundary). An unknown item's text still lists every FOOD_ITEMS name."""
    t = calculate_food_item("chairs", guests=5, rules=rules7).text
    for name in FOOD_ITEMS:
        assert name in t


def test_meal_6_ok_text_for_new_meal(rules7):
    """Covers: AC-1 (right). The ok text names the item and meal and has one whole word yes or no."""
    yes = calculate_food_item("dinner napkins", meal="Boxed Meals", rules=rules7).text
    assert "Dinner napkins" in yes and "boxed meal" in yes
    assert _word(yes, "yes") and not _word(yes, "no")
    no = calculate_food_item("cocktail napkins", meal="pm break", rules=rules7).text
    assert _word(no, "no") and not _word(no, "yes")


# ---------------------------------------------------------------- the real rules file (the planner's data edit)


def test_real_file_new_meals(need_data):
    """Covers: AC-1 (right). The real food.json has the three new meals with the section 4 answers."""
    cases = [
        ("cocktail napkins", "am break", True),
        ("dinner napkins", "am break", False),
        ("cocktail napkins", "PM Break", False),
        ("dinner napkins", "PM Break", True),
        ("cocktail napkins", "Boxed Meals", False),
        ("dinner napkins", "Boxed Meals", True),
    ]
    for item, meal, expected in cases:
        r = calculate_food_item(item, meal=meal)
        assert r.status == "ok", (item, meal, r.text)
        assert r.answer is expected, (item, meal)


def test_real_file_old_meals_and_unknown(need_data):
    """Covers: AC-1 (right, wrong). The real file keeps the old four meals; brunch is still invalid."""
    for meal, (c, d) in OLD_FOUR.items():
        assert calculate_food_item("cocktail napkins", meal=meal).answer is c
        assert calculate_food_item("dinner napkins", meal=meal).answer is d
    assert calculate_food_item("cocktail napkins", meal="brunch").status == "invalid"


def test_real_file_texts_list_seven_meals(need_data):
    """Covers: AC-2 (right). On the real file the need_info and invalid texts name all seven meals."""
    for r in (calculate_food_item("cocktail napkins"), calculate_food_item("cocktail napkins", meal="brunch")):
        for name in SEVEN:
            assert name in r.text.casefold(), (r.status, name)
