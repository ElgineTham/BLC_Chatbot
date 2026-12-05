"""The Food Items box (spec 051 4.3): utensils and plates by guests, one napkin line."""

from __future__ import annotations

from blc.sheet_generator.sheet import BOX_NAMES, SheetBox, SheetLine
from blc.tools.food_tools import FOOD_ITEMS, FoodRules, calculate_food_item

FOOD_ITEMS_BOX = BOX_NAMES[1]
COUNT_ITEMS: tuple[str, ...] = ("spoons", "forks", "knives", "small plates", "large plates")
NAPKIN_ITEMS: tuple[str, ...] = tuple(item for item in FOOD_ITEMS if item.endswith("napkins"))
FORKS = "forks"
NO_MEAL_NOTE = "Napkins need the meal type."


def meal_of(event_type: str | None, rules: FoodRules) -> str | None:
    """The rules' meal name appearing earliest in the event type; the longer name wins a tie."""
    text = (event_type or "").casefold()
    found = [(text.find(meal), -len(meal), meal) for meal in rules.meals() if meal in text]
    return min(found)[2] if found else None


def _napkin_kind(meal: str, rules: FoodRules) -> str | None:
    for kind in NAPKIN_ITEMS:
        if calculate_food_item(kind, meal=meal, rules=rules).answer:
            return kind
    return None


def food_items_box(guest_count: int, event_type: str | None, rules: FoodRules) -> SheetBox:
    lines = [
        SheetLine(item, calculate_food_item(item, guests=guest_count, rules=rules).count)
        for item in COUNT_ITEMS
    ]
    forks = next(line.qty for line in lines if line.item == FORKS)
    meal = meal_of(event_type, rules)
    kind = None if meal is None else _napkin_kind(meal, rules)
    if kind is None:
        return SheetBox(FOOD_ITEMS_BOX, tuple(lines), (NO_MEAL_NOTE,))
    return SheetBox(FOOD_ITEMS_BOX, (*lines, SheetLine(kind, forks)), ())
