"""Spec 053 sections 4.1 and 6.1 (MEAL-7 to MEAL-9): the sheet's napkin line follows the food rules' meal names.

Unit tests on the real rules files in data/pull_sheet/ (skipped if missing), except MEAL-9 and the fixture-rules
tests, which pass their own FoodRules through generate_pull_sheet(order, food_rules=...).
"""
from __future__ import annotations

import pytest

NAPKIN_LINES = ("cocktail napkins", "dinner napkins")


def napkin_rows(box):
    return [(l.item, l.qty) for l in box.lines if l.item in NAPKIN_LINES]


def food_counts(box):
    return {l.item: l.qty for l in box.lines}


# ---------------------------------------------------------------- MEAL-7


@pytest.mark.parametrize("event_type,expected", [
    ("AM Break", "cocktail napkins"),
    ("PM Break", "dinner napkins"),
    ("Boxed Meals", "dinner napkins"),
    ("Boxed Meal", "dinner napkins"),
])
def test_meal_7_new_event_types(gen, mk, box_of, event_type, expected):
    """Covers: AC-3 (right), MEAL-7. The new event types give the napkin line, count = forks, and no note."""
    sheet = gen(mk([], guest_count=55, event_type=event_type))
    food = box_of(sheet, "Food Items")
    napkins = napkin_rows(food)
    assert [n for n, _ in napkins] == [expected]
    assert napkins[0][1] == food_counts(food)["forks"]
    assert napkins[0][1] is not None
    assert food.notes == ()


def test_meal_7_napkin_line_is_last_in_food_items(gen, mk, box_of):
    """Covers: AC-3 (boundary), MEAL-7. The napkin line comes after the five count lines."""
    food = box_of(gen(mk([], guest_count=55, event_type="AM Break")), "Food Items")
    assert [l.item for l in food.lines] == ["spoons", "forks", "knives", "small plates", "large plates",
                                             "cocktail napkins"]


@pytest.mark.parametrize("event_type", ["am break", "AM BREAK", "pm break", "BOXED MEALS", "AM Breaks", "PM Breaks"])
def test_meal_7_case_and_trailing_s(gen, mk, box_of, event_type):
    """Covers: AC-3 (boundary). Case and a trailing s in the event type do not matter."""
    food = box_of(gen(mk([], guest_count=55, event_type=event_type)), "Food Items")
    assert len(napkin_rows(food)) == 1
    assert food.notes == ()


@pytest.mark.parametrize("guests", [1, 15, 20, 21, 50, 51, 100, 101])
def test_meal_7_napkin_count_is_forks_count(gen, mk, box_of, guests):
    """Covers: AC-3 (boundary). The napkin count equals the forks count at every tier edge."""
    food = box_of(gen(mk([], guest_count=guests, event_type="PM Break")), "Food Items")
    counts = food_counts(food)
    assert counts["dinner napkins"] == counts["forks"]


def test_meal_7_new_event_type_with_none_and_unknown_still_noted(gen, mk, box_of):
    """Covers: AC-3 (wrong). 'Brunch' and no event type still give no napkin line and one note naming the meal."""
    for event_type in ("Brunch", None, "Snack Time"):
        food = box_of(gen(mk([], event_type=event_type)), "Food Items")
        assert napkin_rows(food) == []
        assert len(food.notes) == 1
        assert "meal" in food.notes[0].casefold()


# ---------------------------------------------------------------- MEAL-8


@pytest.mark.parametrize("event_type,expected", [
    ("Hot Breakfast", "cocktail napkins"),
    ("Deli Lunch", "dinner napkins"),
    ("Plated Dinner", "dinner napkins"),
    ("Evening Reception", "cocktail napkins"),
    ("Dinner Reception", "dinner napkins"),
    ("Lunch Reception", "dinner napkins"),
    ("HOT BREAKFAST", "cocktail napkins"),
    ("Breakfast Lunch Buffet", "cocktail napkins"),
    ("Lunch and Dinner", "dinner napkins"),
    ("RECEPTION", "cocktail napkins"),
])
def test_meal_8_spec_051_examples_still_hold(gen, mk, box_of, event_type, expected):
    """Covers: AC-3 (right), MEAL-8. Every spec 051 GEN-11 and GEN-12 example still gives its napkin line."""
    food = box_of(gen(mk([], event_type=event_type)), "Food Items")
    assert [n for n, _ in napkin_rows(food)] == [expected]
    assert food.notes == ()


@pytest.mark.parametrize("event_type", ["Brunch", None])
def test_meal_8_no_match_no_napkin_line(gen, mk, box_of, event_type):
    """Covers: AC-3 (wrong), MEAL-8. Brunch and no event type: no napkin line, one note naming the meal."""
    food = box_of(gen(mk([], event_type=event_type)), "Food Items")
    assert napkin_rows(food) == []
    assert len(food.notes) == 1 and "meal" in food.notes[0].casefold()


@pytest.mark.parametrize("event_type,expected", [
    ("Reception PM Break", "cocktail napkins"),        # reception is earliest
    ("PM Break Reception", "dinner napkins"),          # pm break is earliest
    ("AM Break and Lunch", "cocktail napkins"),        # am break is earliest
    ("Lunch and AM Break", "dinner napkins"),          # lunch is earliest
    ("Boxed Meals with Breakfast", "dinner napkins"),  # boxed meal is earliest
    ("Breakfast Boxed Meal", "cocktail napkins"),      # breakfast is earliest
])
def test_meal_8_earliest_name_wins(gen, mk, box_of, event_type, expected):
    """Covers: AC-3 (boundary), section 4.1. With several meal names in the event type, the earliest one wins."""
    food = box_of(gen(mk([], event_type=event_type)), "Food Items")
    assert [n for n, _ in napkin_rows(food)] == [expected]


# ---------------------------------------------------------------- MEAL-9: names come from the rules


def test_meal_9_tea_rules_high_tea(gen, mk, box_of, load_rules):
    """Covers: AC-3 (right), MEAL-9. Food rules with only 'tea' (cocktail): 'High Tea' gives cocktail napkins."""
    from blc.sheet_generator import generate_pull_sheet

    rules = load_rules({"tea": {"cocktail": True, "dinner": False}})
    sheet = generate_pull_sheet(mk([], event_type="High Tea"), rules)
    food = box_of(sheet, "Food Items")
    assert [n for n, _ in napkin_rows(food)] == ["cocktail napkins"]
    assert food.notes == ()
    assert napkin_rows(food)[0][1] == food_counts(food)["forks"]


def test_meal_9_keyword_form(mk, box_of, load_rules, need_data):
    """Covers: AC-3 (right), MEAL-9. food_rules can be passed by keyword."""
    from blc.sheet_generator import generate_pull_sheet

    rules = load_rules({"tea": {"cocktail": True, "dinner": False}})
    sheet = generate_pull_sheet(mk([], event_type="High Tea"), food_rules=rules)
    assert [n for n, _ in napkin_rows(box_of(sheet, "Food Items"))] == ["cocktail napkins"]


def test_meal_9_old_meal_words_unknown_to_tea_rules(mk, box_of, load_rules, need_data):
    """Covers: AC-3 (wrong). The generator holds no meal words of its own: with tea-only rules 'Hot Breakfast' and
    'Plated Dinner' match nothing, so no napkin line and one note naming the meal."""
    from blc.sheet_generator import generate_pull_sheet

    rules = load_rules({"tea": {"cocktail": True, "dinner": False}})
    for event_type in ("Hot Breakfast", "Plated Dinner", "AM Break"):
        food = box_of(generate_pull_sheet(mk([], event_type=event_type), rules), "Food Items")
        assert napkin_rows(food) == [], event_type
        assert len(food.notes) == 1 and "meal" in food.notes[0].casefold(), event_type


def test_meal_9_dinner_napkin_rule_from_rules(mk, box_of, load_rules, need_data):
    """Covers: AC-3 (right). The napkin kind follows the rules file: a 'tea' meal with dinner napkins gives dinner."""
    from blc.sheet_generator import generate_pull_sheet

    rules = load_rules({"tea": {"cocktail": False, "dinner": True}})
    food = box_of(generate_pull_sheet(mk([], event_type="High Tea"), rules), "Food Items")
    assert [n for n, _ in napkin_rows(food)] == ["dinner napkins"]


def test_meal_9_same_position_longer_name_wins(mk, box_of, load_rules, need_data):
    """Covers: AC-3 (boundary), section 4.1. Two names start at the same place: the longer one wins."""
    from blc.sheet_generator import generate_pull_sheet

    rules = load_rules({
        "tea": {"cocktail": True, "dinner": False},
        "tea party": {"cocktail": False, "dinner": True},
    })
    food = box_of(generate_pull_sheet(mk([], event_type="Tea Party"), rules), "Food Items")
    assert [n for n, _ in napkin_rows(food)] == ["dinner napkins"]
    food2 = box_of(generate_pull_sheet(mk([], event_type="High Tea Party"), rules), "Food Items")
    assert [n for n, _ in napkin_rows(food2)] == ["dinner napkins"]  # "tea" and "tea party" both start at 5


def test_meal_9_trailing_s_in_event_type(mk, box_of, load_rules, need_data):
    """Covers: AC-3 (boundary), section 3.1. A trailing s on the meal word in the event type still matches."""
    from blc.sheet_generator import generate_pull_sheet

    rules = load_rules({"tea": {"cocktail": True, "dinner": False}})
    food = box_of(generate_pull_sheet(mk([], event_type="Teas"), rules), "Food Items")
    assert [n for n, _ in napkin_rows(food)] == ["cocktail napkins"]


def test_meal_9_rules_change_other_boxes_counts(mk, box_of, write_rules, need_data):
    """Covers: AC-3 (right). food_rules drives the Food Items counts too: bigger extras give bigger counts."""
    from blc.sheet_generator import generate_pull_sheet
    from blc.tools.food_tools import load_food_rules

    path = write_rules({
        "extras": [{"guests_up_to": None, "extra": 1}],
        "napkins": {"tea": {"cocktail": True, "dinner": False}},
    })
    food = box_of(generate_pull_sheet(mk([], guest_count=70, event_type="High Tea"), load_food_rules(path)),
                  "Food Items")
    counts = food_counts(food)
    assert counts["forks"] == 71
    assert counts["cocktail napkins"] == 71


def test_meal_9_default_rules_when_none(gen, mk, box_of):
    """Covers: AC-3 (right). food_rules None means the default rules file: 'AM Break' works without an argument."""
    from blc.sheet_generator import generate_pull_sheet

    a = generate_pull_sheet(mk([], event_type="AM Break"))
    b = generate_pull_sheet(mk([], event_type="AM Break"), None)
    assert a == b
    assert [n for n, _ in napkin_rows(box_of(a, "Food Items"))] == ["cocktail napkins"]
