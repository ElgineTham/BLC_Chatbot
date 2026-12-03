"""Drip trays worked out from drinks with the beverage tool (spec 049); no I/O beyond the catalog."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from blc.tools.bev_tools import DrinkRequest, calculate_bev_item
from blc.tools.bev_tools.reply_text import invalid_text, not_on_menu_text

DRIP_TRAYS_ITEM = "drip_trays"
DRIP_TRAYS_LINE = "Drip trays"
NEED_GALLONS_HINT = "Drip trays need the gallons of each drink, or the number of guests."
NOT_ON_MENU_HINT = "I can't count drip trays for a drink that is not on the menu."


@dataclass(frozen=True)
class DripOutcome:
    status: str          # "none" (no drinks), "ok", "need_info" or "invalid"
    count: int | None    # the drip trays when "ok"
    text: str            # the hint or the invalid text; "" otherwise


NO_DRINKS = DripOutcome("none", None, "")


def drip_trays_from_drinks(
    drinks: Sequence[DrinkRequest], guests: int | None, error: str | None = None
) -> DripOutcome:
    """`error` is the reason the raw drink arguments could not be read, if any."""
    if error is not None:
        return DripOutcome("invalid", None, invalid_text(error))
    if not drinks:
        return NO_DRINKS
    result = calculate_bev_item(DRIP_TRAYS_ITEM, drinks, guests or None)  # 0 means not given
    if result.status == "invalid":
        return DripOutcome("invalid", None, result.text)
    if result.status == "not_on_menu" or result.not_on_menu:
        hint = f"{not_on_menu_text(result.not_on_menu)} {NOT_ON_MENU_HINT}"
        return DripOutcome("need_info", None, hint)
    if result.status == "need_info":
        return DripOutcome("need_info", None, NEED_GALLONS_HINT)
    trays = next(line for line in reversed(result.lines) if line.supply == DRIP_TRAYS_LINE)
    return DripOutcome("ok", trays.quantity or 0, "")
