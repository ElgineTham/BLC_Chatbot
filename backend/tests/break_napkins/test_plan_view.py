"""Spec 053 section 6.4 (PLAN-1, AC-7): the planner's food tool view. Unit tests, no model.
PLAN-2 is manual (planner checks the git diff)."""
from __future__ import annotations

import pytest
from langchain_core.utils.function_calling import convert_to_openai_tool

from blc.planner import PLANNER_TOOLS
from blc.planner.food_view import PLANNER_FOOD_DESCRIPTION, PLANNER_FOOD_MEAL_DESCRIPTION

SEVEN = ("breakfast", "reception", "lunch", "dinner", "am break", "pm break", "boxed meal")


def _fn(tool):
    return convert_to_openai_tool(tool)["function"]


def _tool(name):
    found = [t for t in PLANNER_TOOLS if t.name == name]
    assert len(found) == 1, name
    return found[0]


# ---------------------------------------------------------------- PLAN-1


@pytest.mark.parametrize("name", SEVEN)
def test_plan_1_description_names_every_meal(name):
    """Covers: AC-7 (right), PLAN-1. PLANNER_FOOD_DESCRIPTION names all seven meals (case-insensitive)."""
    assert name in PLANNER_FOOD_DESCRIPTION.casefold()


@pytest.mark.parametrize("name", SEVEN)
def test_plan_1_meal_description_names_every_meal(name):
    """Covers: AC-7 (right), PLAN-1. PLANNER_FOOD_MEAL_DESCRIPTION names all seven meals (case-insensitive)."""
    assert name in PLANNER_FOOD_MEAL_DESCRIPTION.casefold()


def test_plan_1_descriptions_are_non_empty_strings():
    """Covers: AC-7 (boundary). Both constants are non-blank strings."""
    for text in (PLANNER_FOOD_DESCRIPTION, PLANNER_FOOD_MEAL_DESCRIPTION):
        assert isinstance(text, str) and text.strip()


def test_plan_1_food_tool_in_planner_shows_new_meals():
    """Covers: AC-7 (right). The food tool the model sees names the three new meals in its description or its
    meal property."""
    fn = _fn(_tool("calculate_food_item"))
    text = (fn["description"] + " " + fn["parameters"]["properties"]["meal"]["description"]).casefold()
    for name in ("am break", "pm break", "boxed meal"):
        assert name in text


# PLAN-2 (every other planner schema unchanged) is a manual check by the planner (git diff), per spec
# Revision 3: no unit test pins the other tools' schemas.
