"""Turns the model's record_beo arguments into a BeoDraft (spec 052 4.2). No I/O."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

KEY_ORDER: tuple[str, ...] = (
    "guest_count", "event_type", "tables", "linen", "contract", "event_date", "start_time",
    "location",
)
LINE_KEYS: tuple[str, ...] = ("description", "qty", "unit")


@dataclass(frozen=True)
class BeoDraft:
    data: dict[str, object]
    unreadable: tuple[str, ...]


def _number(value: object) -> object:
    if isinstance(value, float) and value.is_integer():
        return int(value)
    return value


def _linen(value: object) -> str | None:
    colour = value.strip().lower() if isinstance(value, str) else None
    return colour if colour in ("black", "white") else None


def _is_section(description: object) -> bool:
    return isinstance(description, str) and (
        description == "~" or (len(description) >= 2 and description[0] == description[-1] == "~")
    )


def _line(raw: object) -> dict[str, object]:
    source = raw if isinstance(raw, Mapping) else {}
    line = {key: source.get(key) for key in LINE_KEYS}
    description = line["description"]
    if isinstance(description, str) and not description.strip():
        line["description"] = None
    line["qty"] = _number(line["qty"])
    if line["qty"] is None and _is_section(line["description"]):
        line["qty"] = 0
    return line


def build_draft(args: Mapping[str, object]) -> BeoDraft:
    """Normalises the tool arguments and lists the required values left null."""
    data: dict[str, object] = {key: args.get(key) for key in KEY_ORDER}
    data["guest_count"] = _number(data["guest_count"])
    data["tables"] = _number(data["tables"])
    data["linen"] = _linen(data["linen"])
    raw_lines = args.get("lines")
    lines = [_line(item) for item in raw_lines] if isinstance(raw_lines, list) else []
    data["lines"] = lines
    unreadable = ["guest_count"] if data["guest_count"] is None else []
    for index, line in enumerate(lines):
        for key in ("description", "qty"):
            if line[key] is None:
                unreadable.append(f"lines[{index}].{key}")
    return BeoDraft(data, tuple(unreadable))
