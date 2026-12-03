"""The Beverages box (spec 051 4.3): the lines of calculate_bev_item("everything")."""

from __future__ import annotations

from blc.sheet_generator.drink_requests import GUESTS, DrinkLine, drink_request, own_guests
from blc.sheet_generator.sheet import BOX_NAMES, SheetBox, SheetLine
from blc.tools.bev_tools import Catalog, calculate_bev_item

BEVERAGES = BOX_NAMES[0]
DRIP_TRAYS = "Drip trays"
NOT_WORKED_OUT_NOTE = "The beverage tool could not work out the drinks: {text}"


def cup_base(guest_count: int, drinks: tuple[DrinkLine, ...]) -> int:
    """The largest of the guest count and every blank-unit drink line's qty."""
    return max([guest_count] + [own_guests(item) for item in drinks if item.kind == GUESTS])


def beverages_box(
    catalog: Catalog, guest_count: int, drinks: tuple[DrinkLine, ...]
) -> SheetBox:
    if not drinks:
        return SheetBox(BEVERAGES, (), ())
    guests = cup_base(guest_count, drinks)
    requests = [drink_request(catalog, item, guests) for item in drinks]
    result = calculate_bev_item("everything", requests, guests, catalog)
    if result.status != "ok":
        return SheetBox(BEVERAGES, (), (NOT_WORKED_OUT_NOTE.format(text=result.text),))
    lines = tuple(SheetLine(ln.supply, ln.quantity, ln.quantity is None) for ln in result.lines)
    return SheetBox(BEVERAGES, lines, ())


def drip_tray_count(box: SheetBox) -> int:
    """The box's Drip trays quantity, or 0 when there is no such line."""
    for line in box.lines:
        if line.item == DRIP_TRAYS:
            return line.qty or 0
    return 0
