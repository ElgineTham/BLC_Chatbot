"""The Always box (spec 051 4.3): calculate_always_items with the drip trays of the drinks."""

from __future__ import annotations

from blc.sheet_generator.sheet import BOX_NAMES, SheetBox, SheetLine
from blc.tools.always_tools import ALWAYS_COUNT_ITEMS, ALWAYS_WHITE_LINENS, calculate_always_items

ALWAYS = BOX_NAMES[3]
SCOPE = "both"
WHITE = "white"
WHITE_COUNT_ITEMS: tuple[str, ...] = (ALWAYS_WHITE_LINENS, "black napkins", "purple napkins")
NEED_TABLES_NOTE = "Black linens and purple napkins need the number of tables."
NEED_WHITE_TABLES_NOTE = "White linens and purple napkins need the number of tables."
NOT_WORKED_OUT_NOTE = "The always tool could not work out the counts: {text}"


def always_box(tables: int | None, drip_trays: int, linen: str | None = None) -> SheetBox:
    white = linen == WHITE
    if white:
        result = calculate_always_items(
            0 if tables is not None else None, drip_trays, SCOPE, white_tables=tables
        )
    else:
        result = calculate_always_items(tables, drip_trays, SCOPE)
    if result.counts is None or result.checks is None:
        return SheetBox(ALWAYS, (), (NOT_WORKED_OUT_NOTE.format(text=result.text),))
    lines = [SheetLine(item, None, True) for item in result.checks]
    items = WHITE_COUNT_ITEMS if white else ALWAYS_COUNT_ITEMS
    lines += [SheetLine(item, result.counts.get(item)) for item in items]
    note = NEED_WHITE_TABLES_NOTE if white else NEED_TABLES_NOTE
    notes = (note,) if tables is None else ()
    return SheetBox(ALWAYS, tuple(lines), notes)
