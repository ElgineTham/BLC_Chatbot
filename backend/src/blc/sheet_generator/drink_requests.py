"""Turning a placed drink line into a DrinkRequest for the beverage tool (spec 051 4.2, 4.3)."""

from __future__ import annotations

import math
from dataclasses import dataclass

from blc.sheet_generator.beo_order import BeoLine
from blc.tools.bev_tools import Catalog, DrinkRequest, calculate_bev_item, guests_to_gallons

GUESTS = "guests"
GALLONS = "gallons"
EACH = "each"


@dataclass(frozen=True)
class DrinkLine:
    line: BeoLine
    kind: str   # GUESTS (blank unit), GALLONS or EACH


def drink_kind(line: BeoLine) -> str | None:
    """How a drink line is counted from its unit; None for a unit the sheet does not know."""
    unit = None if line.unit is None else line.unit.casefold()
    if unit is None:
        return GUESTS
    if unit in ("gallon", "gallons"):
        return GALLONS
    return EACH if unit == EACH else None


def own_guests(item: DrinkLine) -> int:
    """The guest count a blank-unit line states."""
    return math.ceil(item.line.qty)


def _ok(catalog: Catalog, request: DrinkRequest, guests: int) -> bool:
    return calculate_bev_item("everything", [request], guests, catalog).status == "ok"


def drink_request(catalog: Catalog, item: DrinkLine, cup_base: int) -> DrinkRequest:
    """The request for one drink line; cup_base is the guest count the sheet is built on."""
    name, qty = item.line.description, item.line.qty
    if item.kind == GALLONS:
        return DrinkRequest(name, qty, "gallon")  # type: ignore[arg-type]
    if item.kind == EACH:
        return DrinkRequest(name, qty, EACH)  # type: ignore[arg-type]
    guests = own_guests(item)
    if guests != cup_base:
        own = DrinkRequest(name, guests_to_gallons(guests), "gallon")  # type: ignore[arg-type]
        if _ok(catalog, own, cup_base):
            return own
    return DrinkRequest(name)


def fits(catalog: Catalog, item: DrinkLine, guests: int) -> bool:
    """True when the tool accepts the line (e.g. not Gallons on a package)."""
    return _ok(catalog, drink_request(catalog, item, guests), guests)
