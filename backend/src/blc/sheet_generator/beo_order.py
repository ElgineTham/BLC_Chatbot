"""The structured BEO the generator works from (spec 051 3.1); plain data, no I/O."""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction

LINEN_COLOURS: tuple[str, ...] = ("black", "white")


@dataclass(frozen=True)
class BeoLine:
    description: str          # stripped, non-empty
    qty: Fraction             # > 0 (qty-0 lines are dropped by read_beo)
    unit: str | None          # stripped; None when blank or missing


@dataclass(frozen=True)
class BeoOrder:
    guest_count: int                    # >= 1
    lines: tuple[BeoLine, ...]          # in BEO order; may be empty
    event_type: str | None = None       # e.g. "Hot Breakfast"
    tables: int | None = None           # >= 0; tables needing linen
    contract: str | None = None         # BEO / contract number
    event_date: str | None = None
    start_time: str | None = None
    location: str | None = None
    linen: str | None = None            # one of LINEN_COLOURS; None means black
