"""Deciding where each BEO line goes (spec 051 4.2); only the tools' own name lookups."""

from __future__ import annotations

from dataclasses import dataclass

from blc.sheet_generator.beo_order import BeoLine
from blc.sheet_generator.drink_requests import GUESTS, DrinkLine, drink_kind, fits
from blc.sheet_generator.sheet import CheckByHand
from blc.sheet_generator.utensils_box import serv_entry
from blc.tools.bev_tools import Catalog, DrinkRequest, calculate_bev_item
from blc.tools.serv_tools import ServRules, calculate_serving_utensils

PACKAGES_UNIT = "packages"
UNKNOWN_UNIT_REASON = "unknown unit {unit!r} for a drink"
UNFIT_UNIT_REASON = "unit {unit!r} does not fit this drink"
NOT_FOUND_REASON = "not on the beverage menu or the food list"


@dataclass(frozen=True)
class Placement:
    drinks: tuple[DrinkLine, ...]
    foods: tuple[BeoLine, ...]
    check_by_hand: tuple[CheckByHand, ...]


def _is_drink(catalog: Catalog, line: BeoLine) -> bool:
    result = calculate_bev_item("everything", [DrinkRequest(line.description)], 1, catalog)
    return result.status != "not_on_menu"


def _place_drink(catalog: Catalog, line: BeoLine, guests: int) -> DrinkLine | CheckByHand:
    kind = drink_kind(line)
    if kind is None:
        return CheckByHand(line, UNKNOWN_UNIT_REASON.format(unit=line.unit))
    item = DrinkLine(line, kind)
    if kind != GUESTS and not fits(catalog, item, guests):
        return CheckByHand(line, UNFIT_UNIT_REASON.format(unit=line.unit))
    return item


def _food_problem(rules: ServRules, line: BeoLine) -> str | None:
    """The tool's reason when it rejects the line, else None."""
    result = calculate_serving_utensils([serv_entry(line)], rules)
    return None if result.status == "ok" else result.text


def place_lines(
    lines: tuple[BeoLine, ...], catalog: Catalog, rules: ServRules, guests: int
) -> Placement:
    """Each line, in order, takes the first matching rule of spec 051 4.2."""
    drinks: list[DrinkLine] = []
    foods: list[BeoLine] = []
    checks: list[CheckByHand] = []
    for line in lines:
        if _is_drink(catalog, line):
            placed = _place_drink(catalog, line, guests)
            if isinstance(placed, DrinkLine):
                drinks.append(placed)
            else:
                checks.append(placed)
        elif (line.unit or "").casefold() == PACKAGES_UNIT:
            continue
        elif rules.find(line.description) is not None:
            problem = _food_problem(rules, line)
            if problem is None:
                foods.append(line)
            else:
                checks.append(CheckByHand(line, problem))
        else:
            checks.append(CheckByHand(line, NOT_FOUND_REASON))
    return Placement(tuple(drinks), tuple(foods), tuple(checks))
