"""read_beo: structured BEO (JSON text or dict) to a BeoOrder (spec 051 4.1); no I/O."""

from __future__ import annotations

import json
from collections.abc import Mapping
from fractions import Fraction

from blc.sheet_generator.beo_order import LINEN_COLOURS, BeoLine, BeoOrder

HEADER_FIELDS: tuple[str, ...] = ("event_type", "contract", "event_date", "start_time", "location")


class BeoFormatError(ValueError):
    """The structured BEO is invalid. str(error) names the field."""


def _number(value: object) -> Fraction | None:
    """An exact number from a number or numeric string; None when it is not one."""
    if isinstance(value, bool):
        return None
    try:
        if isinstance(value, int):
            return Fraction(value)
        if isinstance(value, float):
            return Fraction(str(value))
        if isinstance(value, str):
            return Fraction(value.strip())
    except (ValueError, ZeroDivisionError, OverflowError):
        return None
    return None


def _whole(value: object, field: str, minimum: int) -> int:
    number = _number(value)
    if number is None or number.denominator != 1 or number < minimum:
        raise BeoFormatError(f"{field}: must be a whole number >= {minimum}")
    return int(number)


def _optional_text(raw: Mapping[str, object], field: str, label: str | None = None) -> str | None:
    value = raw.get(field)
    if value is None:
        return None
    if not isinstance(value, str):
        raise BeoFormatError(f"{label or field}: must be text or null")
    return value.strip() or None


def _linen(raw: Mapping[str, object]) -> str | None:
    value = raw.get("linen")
    if value is None:
        return None
    if not isinstance(value, str):
        raise BeoFormatError("linen: must be text or null")
    colour = value.strip().lower()
    if not colour:
        return None
    if colour not in LINEN_COLOURS:
        raise BeoFormatError(f"linen: must be one of {', '.join(LINEN_COLOURS)}")
    return colour


def _line(raw: object, index: int) -> BeoLine | None:
    prefix = f"lines[{index}]"
    if not isinstance(raw, Mapping):
        raise BeoFormatError(f"{prefix}: must be an object")
    description = raw.get("description")
    if not isinstance(description, str) or not description.strip():
        raise BeoFormatError(f"{prefix}.description: must be non-empty text")
    qty = _number(raw.get("qty"))
    if qty is None or qty < 0:
        raise BeoFormatError(f"{prefix}.qty: must be a number >= 0")
    unit = _optional_text(raw, "unit", f"{prefix}.unit")
    if qty == 0:
        return None
    return BeoLine(description.strip(), qty, unit)


def _parse_top(source: str | Mapping[str, object]) -> Mapping[str, object]:
    if isinstance(source, str):
        try:
            source = json.loads(source)
        except ValueError as error:
            raise BeoFormatError(f"top level: invalid JSON ({error})") from None
    if not isinstance(source, Mapping):
        raise BeoFormatError("top level: must be a JSON object")
    return source


def read_beo(data: str | Mapping[str, object]) -> BeoOrder:
    """JSON text or an already-parsed dict. Raises BeoFormatError on any problem."""
    raw = _parse_top(data)
    guest_count = _whole(raw.get("guest_count"), "guest_count", 1)
    raw_lines = raw.get("lines")
    if not isinstance(raw_lines, list):
        raise BeoFormatError("lines: must be a list")
    lines = [_line(item, index) for index, item in enumerate(raw_lines)]
    tables = raw.get("tables")
    tables_value = None if tables is None else _whole(tables, "tables", 0)
    header = {field: _optional_text(raw, field) for field in HEADER_FIELDS}
    return BeoOrder(
        guest_count, tuple(line for line in lines if line is not None), tables=tables_value, linen=_linen(raw), **header
    )
