"""The record_beo tool schema and the prompt for the vision model (spec 052 4.1)."""

from __future__ import annotations

BEO_TOOL_NAME: str = "record_beo"

PROMPT = """\
These photos are the pages of ONE catering Banquet Event Order (BEO), in page order \
(usually front then back). Read them and call the record_beo tool exactly once.

Fill in:
- guest_count: the Guaranteed Count when it differs from the Guest Count, else the Guest Count.
- event_type: the event type as printed.
- contract: the contract number.
- event_date: the event date as YYYY-MM-DD.
- start_time: the start time as printed (e.g. "9:30 am").
- location: "<Building>, <Room>".
- tables: the number of tables in the Special Instructions ("(3)-6ft tables" means 3). The \
Special Instructions may be at the top of the back page, so look at every page.
- lines: EVERY row of the Menu Selections table, in order, including rows on a later page \
(the table may continue onto the next page). Each row has description, qty and unit. \
Section rows such as "~Beverages~" or "~" keep their text; leave their qty null if it is blank. \
unit is exactly what is printed in the Unit cell; when the Unit cell is blank, unit is null \
(never assume "Each").
- linen: "white" or "black" only when the Special Instructions name a colour for the table linen \
(e.g. "complimentary white linen" means "white"); otherwise null.

Faint text showing through from the next sheet is not part of the page: ignore it.
Never guess. If a value is unclear or unreadable, use null for it. A wrong number is much worse \
than null.
"""

_NULLABLE_TEXT = {"type": ["string", "null"]}
_NULLABLE_NUMBER = {"type": ["number", "null"]}

BEO_TOOL: dict[str, object] = {
    "name": BEO_TOOL_NAME,
    "description": "Record the fields read from the BEO photos. Use null for anything unreadable.",
    "parameters": {
        "type": "object",
        "properties": {
            "guest_count": _NULLABLE_NUMBER,
            "event_type": _NULLABLE_TEXT,
            "tables": _NULLABLE_NUMBER,
            "contract": _NULLABLE_TEXT,
            "event_date": _NULLABLE_TEXT,
            "start_time": _NULLABLE_TEXT,
            "location": _NULLABLE_TEXT,
            "lines": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "description": _NULLABLE_TEXT,
                        "qty": _NULLABLE_NUMBER,
                        "unit": _NULLABLE_TEXT,
                    },
                    "required": ["description", "qty", "unit"],
                },
            },
            "linen": _NULLABLE_TEXT,
        },
        "required": [
            "guest_count", "event_type", "tables", "contract",
            "event_date", "start_time", "location", "lines", "linen",
        ],
    },
}
