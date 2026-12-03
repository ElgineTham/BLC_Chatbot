"""The Always box (spec 051 4.3): calculate_always_items with the drip trays of the drinks."""

from __future__ import annotations

from blc.sheet_generator.sheet import BOX_NAMES, SheetBox, SheetLine
from blc.tools.always_tools import ALWAYS_COUNT_ITEMS, calculate_always_items

ALWAYS = BOX_NAMES[3]
SCOPE = "both"
NEED_TABLES_NOTE = "Black linens and purple napkins need the number of tables."
NOT_WORKED_OUT_NOTE = "The always tool could not work out the counts: {text}"


def always_box(tables: int | None, drip_trays: int) -> SheetBox:
    result = calculate_always_items(tables, drip_trays, SCOPE)
    if result.counts is None or result.checks is None:
        return SheetBox(ALWAYS, (), (NOT_WORKED_OUT_NOTE.format(text=result.text),))
    lines = [SheetLine(item, None, True) for item in result.checks]
    lines += [SheetLine(item, result.counts.get(item)) for item in ALWAYS_COUNT_ITEMS]
    notes = (NEED_TABLES_NOTE,) if tables is None else ()
    return SheetBox(ALWAYS, tuple(lines), notes)
