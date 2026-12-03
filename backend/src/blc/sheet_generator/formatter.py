"""format_pull_sheet: the sheet as plain text (spec 051 4.4); pure."""

from __future__ import annotations

from fractions import Fraction

from blc.sheet_generator.sheet import CheckByHand, PullSheet, SheetBox, SheetLine

CHECK = "check"     # how a line with no count is shown
UNKNOWN = "?"       # how a count that could not be worked out is shown
CHECK_TITLE = "Check by hand"


def _header(sheet: PullSheet) -> list[str]:
    order = sheet.order
    fields = (
        ("BEO #", order.contract), ("Date", order.event_date), ("Time", order.start_time),
        ("Location", order.location), ("Guests", order.guest_count),
    )
    return ["Pull sheet"] + [f"{label}: {'' if value is None else value}" for label, value in fields]


def _count(line: SheetLine) -> str:
    if line.check:
        return CHECK
    return UNKNOWN if line.qty is None else str(line.qty)


def _box(box: SheetBox) -> list[str]:
    lines = [box.name]
    lines += [f"- {line.item}: {_count(line)}" for line in box.lines]
    lines += [f"  Note: {note}" for note in box.notes]
    return lines


def _quantity(qty: Fraction) -> str:
    return str(qty.numerator) if qty.denominator == 1 else str(float(qty))


def _check_line(entry: CheckByHand) -> str:
    line = entry.line
    unit = f" {line.unit}" if line.unit else ""
    return f"- {line.description}, {_quantity(line.qty)}{unit}: {entry.reason}"


def format_pull_sheet(sheet: PullSheet) -> str:
    """Plain text; boxes and sections are separated by one blank line."""
    sections = [_header(sheet)] + [_box(box) for box in sheet.boxes]
    if sheet.check_by_hand:
        sections.append([CHECK_TITLE] + [_check_line(entry) for entry in sheet.check_by_hand])
    return "\n\n".join("\n".join(section) for section in sections)
