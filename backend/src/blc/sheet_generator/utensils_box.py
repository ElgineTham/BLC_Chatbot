"""The Serving Utensils box (spec 051 4.3): calculate_serving_utensils over the food lines."""

from __future__ import annotations

from blc.sheet_generator.beo_order import BeoLine
from blc.sheet_generator.sheet import BOX_NAMES, SheetBox, SheetLine
from blc.tools.serv_tools import SERV_UTENSILS, ServRules, calculate_serving_utensils

SERVING_UTENSILS = BOX_NAMES[2]
BLANK_UNIT = "Each"  # a blank unit on a food line means each (component lines carry the guest count)
NOT_WORKED_OUT_NOTE = "The serving utensils tool could not work out the foods: {text}"


def serv_entry(line: BeoLine) -> tuple[str, float, str]:
    """The (food, qty, unit) the serving utensils tool takes for a BEO line."""
    return line.description, float(line.qty), line.unit or BLANK_UNIT


def utensils_box(foods: tuple[BeoLine, ...], rules: ServRules) -> SheetBox:
    if not foods:
        return SheetBox(SERVING_UTENSILS, (), ())
    result = calculate_serving_utensils(
        [serv_entry(line) for line in foods], rules
    )
    if result.utensils is None:
        return SheetBox(SERVING_UTENSILS, (), (NOT_WORKED_OUT_NOTE.format(text=result.text),))
    lines = tuple(
        SheetLine(name, result.utensils[name])
        for name in SERV_UTENSILS
        if result.utensils.get(name, 0) > 0
    )
    return SheetBox(SERVING_UTENSILS, lines, ())
