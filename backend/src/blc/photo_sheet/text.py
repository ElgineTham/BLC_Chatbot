"""format_photo_sheet: check block, sheet, unread lines (spec 054 4.2). No I/O."""

from __future__ import annotations

from blc.photo_sheet.flow import NO_SHEET_TITLE, PhotoSheet, UnreadLine
from blc.sheet_generator import format_pull_sheet

CHECK_TITLE: str = "Read from the photo, please check:"
UNREAD_TITLE: str = "Could not read from the photo"
UNKNOWN_VALUE: str = "?"
LINEN_DEFAULT: str = "not stated (black)"


def _value(value: object) -> str:
    return UNKNOWN_VALUE if value is None else str(value)


def _check_block(result: PhotoSheet) -> str:
    fields = result.draft.data
    linen = fields.get("linen")
    rows = [
        CHECK_TITLE,
        f"- Guests: {_value(fields.get('guest_count'))}",
        f"- Tables: {_value(fields.get('tables'))}",
        f"- Linen: {LINEN_DEFAULT if linen is None else linen}",
        f"- Event type: {_value(fields.get('event_type'))}",
    ]
    return "\n".join(rows)


def _unread_row(line: UnreadLine) -> str:
    description = UNKNOWN_VALUE if line.description is None else line.description
    qty = "qty ?" if line.qty is None else str(line.qty)
    row = f"- line {line.number}: {description}, {qty}"
    return row if line.unit is None else f"{row}, {line.unit}"


def format_photo_sheet(result: PhotoSheet) -> str:
    """The check block, then the sheet or the no-sheet line, then the unread lines."""
    if result.sheet is not None:
        middle = format_pull_sheet(result.sheet)
    else:
        middle = f"{NO_SHEET_TITLE} {result.problem}"
    sections = [_check_block(result), middle]
    if result.unread_lines:
        sections.append("\n".join([UNREAD_TITLE, *(_unread_row(line) for line in result.unread_lines)]))
    return "\n\n".join(sections)
