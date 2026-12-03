"""The pull sheet data (spec 051 3.1); plain data, no I/O."""

from __future__ import annotations

from dataclasses import dataclass

from blc.sheet_generator.beo_order import BeoLine, BeoOrder

BOX_NAMES: tuple[str, ...] = ("Beverages", "Food Items", "Serving Utensils", "Always")


@dataclass(frozen=True)
class SheetLine:
    item: str                 # the tool's own name for the item
    qty: int | None           # the count; None when check is True or the count is unknown
    check: bool = False       # True: bring it, no count


@dataclass(frozen=True)
class SheetBox:
    name: str                       # one of BOX_NAMES
    lines: tuple[SheetLine, ...]
    notes: tuple[str, ...]          # what is missing and why; () when nothing is


@dataclass(frozen=True)
class CheckByHand:
    line: BeoLine
    reason: str                     # non-empty, plain English


@dataclass(frozen=True)
class PullSheet:
    order: BeoOrder
    boxes: tuple[SheetBox, ...]             # one per BOX_NAMES entry, in that order
    check_by_hand: tuple[CheckByHand, ...]  # in BEO order
