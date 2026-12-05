"""Spec 052 section 6.3 (DRAFT-1 to DRAFT-8): BeoDraft.data and BeoDraft.unreadable. Unit tests, fake model."""
from __future__ import annotations

import copy

from blc.beo_vision import BeoDraft
from blc.sheet_generator import read_beo

KEYS = ["guest_count", "event_type", "tables", "linen", "contract", "event_date", "start_time", "location", "lines"]


def record(**over):
    """A small complete record; keyword overrides replace top-level values."""
    base = {
        "guest_count": 50, "event_type": "AM Break", "tables": 3, "contract": "00012457",
        "event_date": "2026-11-18", "start_time": "9:00 am", "location": "UW Tower, 4th Floor",
        "lines": [{"description": "Coffee", "qty": 3, "unit": "Gallon"}],
    }
    base.update(over)
    return base


def test_draft_is_frozen_dataclass(draft_of):
    """Covers: AC-4 (right), section 3. BeoDraft is a frozen dataclass with data and unreadable."""
    import dataclasses
    import pytest
    draft = draft_of(record())
    assert isinstance(draft, BeoDraft)
    with pytest.raises(dataclasses.FrozenInstanceError):
        draft.unreadable = ()


# ---------------------------------------------------------------- DRAFT-1


def test_draft_1_shuffled_keys_reordered(draft_of, expected_1512):
    """Covers: AC-4 (right), AC-5 (right), DRAFT-1. Shuffled keys come out in section 4.2 order, equal to the original."""
    shuffled = {k: expected_1512[k] for k in reversed(list(expected_1512))}
    shuffled["lines"] = [{k: ln[k] for k in ("unit", "qty", "description")} for ln in expected_1512["lines"]]
    assert list(shuffled) != KEYS
    draft = draft_of(shuffled)
    assert list(draft.data) == KEYS
    assert draft.data == expected_1512
    assert all(list(ln) == ["description", "qty", "unit"] for ln in draft.data["lines"])
    assert draft.unreadable == ()
    assert read_beo(draft.data) is not None


def test_draft_1_data_is_json_ready(draft_of, expected_1512):
    """Covers: AC-4 (right). data survives a JSON round trip unchanged."""
    import json
    draft = draft_of(expected_1512)
    assert json.loads(json.dumps(draft.data)) == draft.data


# ---------------------------------------------------------------- DRAFT-2


def test_draft_2_extra_keys_dropped(draft_of, expected_1512):
    """Covers: AC-4 (wrong), DRAFT-2. An extra top-level key and an extra line key are dropped."""
    args = copy.deepcopy(expected_1512)
    args["customer"] = "X"
    args["lines"][0]["price"] = 1
    draft = draft_of(args)
    assert "customer" not in draft.data
    assert list(draft.data) == KEYS
    assert all("price" not in ln for ln in draft.data["lines"])
    assert all(list(ln) == ["description", "qty", "unit"] for ln in draft.data["lines"])
    assert draft.data == expected_1512


# ---------------------------------------------------------------- DRAFT-3


def test_draft_3_missing_keys_become_null(draft_of):
    """Covers: AC-4 (boundary), DRAFT-3. No tables, location or lines: null, null and []."""
    args = record()
    for key in ("tables", "location", "lines"):
        del args[key]
    draft = draft_of(args)
    assert draft.data["tables"] is None
    assert draft.data["location"] is None
    assert draft.data["lines"] == []
    assert list(draft.data) == KEYS


def test_draft_3_all_keys_missing(draft_of):
    """Covers: AC-4 (boundary), DRAFT-3. An empty object gives all eight keys: nulls and an empty list."""
    draft = draft_of({})
    assert list(draft.data) == KEYS
    for key in KEYS:
        assert draft.data[key] == ([] if key == "lines" else None)


# ---------------------------------------------------------------- DRAFT-4


def test_draft_4_section_rows_get_qty_zero(draft_of):
    """Covers: AC-4 (right), AC-5 (right), DRAFT-4. ~Beverages~ and ~ with null qty get 0; Coffee stays null."""
    lines = [
        {"description": "~Beverages~", "qty": None, "unit": None},
        {"description": "~", "qty": None, "unit": None},
        {"description": "Coffee", "qty": None, "unit": "Gallon"},
    ]
    draft = draft_of(record(lines=lines))
    assert [ln["qty"] for ln in draft.data["lines"]] == [0, 0, None]
    assert draft.unreadable == ("lines[2].qty",)


def test_draft_4_section_row_with_qty_keeps_it(draft_of):
    """Covers: AC-4 (boundary). A section row whose qty is already a number keeps that number."""
    lines = [{"description": "~Beverages~", "qty": 0, "unit": None},
             {"description": "~Extras~", "qty": 2, "unit": None}]
    draft = draft_of(record(lines=lines))
    assert [ln["qty"] for ln in draft.data["lines"]] == [0, 2]
    assert draft.unreadable == ()


def test_draft_4_half_tilde_is_not_a_section_row(draft_of):
    """Covers: AC-4 (wrong, boundary). A description that only starts with ~ is not a section row: null qty is unreadable."""
    lines = [{"description": "~Beverages", "qty": None, "unit": None},
             {"description": "Beverages~", "qty": None, "unit": None}]
    draft = draft_of(record(lines=lines))
    assert [ln["qty"] for ln in draft.data["lines"]] == [None, None]
    assert draft.unreadable == ("lines[0].qty", "lines[1].qty")


def test_draft_4_section_row_null_qty_read_beo_ok(draft_of):
    """Covers: AC-5 (right). With only section rows nulled, unreadable is empty and read_beo succeeds."""
    lines = [{"description": "~Beverages~", "qty": None, "unit": None},
             {"description": "Coffee", "qty": 3, "unit": "Gallon"}]
    draft = draft_of(record(lines=lines))
    assert draft.unreadable == ()
    order = read_beo(draft.data)
    assert [ln.description for ln in order.lines] == ["Coffee"]


# ---------------------------------------------------------------- DRAFT-5


def test_draft_5_unreadable_order(draft_of):
    """Covers: AC-5 (right), DRAFT-5. guest_count first, then line 1's description before its qty."""
    lines = [{"description": "Coffee", "qty": 3, "unit": "Gallon"},
             {"description": None, "qty": None, "unit": "Each"}]
    draft = draft_of(record(guest_count=None, lines=lines))
    assert draft.unreadable == ("guest_count", "lines[1].description", "lines[1].qty")
    assert isinstance(draft.unreadable, tuple)


def test_draft_5_ordered_by_line_index(draft_of):
    """Covers: AC-5 (boundary). Lines are listed by index, and description comes before qty within a line."""
    lines = [{"description": "A", "qty": None, "unit": None},
             {"description": None, "qty": 2, "unit": None},
             {"description": None, "qty": None, "unit": None},
             {"description": "D", "qty": None, "unit": None}]
    draft = draft_of(record(lines=lines))
    assert draft.unreadable == ("lines[0].qty", "lines[1].description", "lines[2].description",
                                "lines[2].qty", "lines[3].qty")


def test_draft_5_guest_count_missing_is_unreadable(draft_of):
    """Covers: AC-5 (wrong). A missing guest_count becomes null and is reported."""
    args = record()
    del args["guest_count"]
    draft = draft_of(args)
    assert draft.data["guest_count"] is None
    assert draft.unreadable == ("guest_count",)


def test_draft_5_nothing_unreadable(draft_of):
    """Covers: AC-5 (right). A complete record has an empty unreadable tuple."""
    assert draft_of(record()).unreadable == ()


# ---------------------------------------------------------------- DRAFT-6


def test_draft_6_whole_floats_become_ints(draft_of):
    """Covers: AC-4 (right), DRAFT-6. 70.0 gives 70 and qty 3.0 gives 3, as ints; qty 1.5 stays 1.5."""
    lines = [{"description": "Coffee", "qty": 3.0, "unit": "Gallon"},
             {"description": "Tea", "qty": 1.5, "unit": "Gallon"}]
    draft = draft_of(record(guest_count=70.0, lines=lines))
    assert draft.data["guest_count"] == 70
    assert type(draft.data["guest_count"]) is int
    assert draft.data["lines"][0]["qty"] == 3
    assert type(draft.data["lines"][0]["qty"]) is int
    assert draft.data["lines"][1]["qty"] == 1.5
    assert type(draft.data["lines"][1]["qty"]) is float


def test_draft_6_tables_float_becomes_int(draft_of):
    """Covers: AC-4 (boundary). A whole-number float table count also becomes an int."""
    draft = draft_of(record(tables=3.0))
    assert draft.data["tables"] == 3
    assert type(draft.data["tables"]) is int


def test_draft_6_numeric_strings_unchanged(draft_of):
    """Covers: AC-4 (boundary), AC-5 (right). Numeric strings stay as given, and read_beo accepts them."""
    lines = [{"description": "Coffee", "qty": "1.5", "unit": "Gallon"}]
    draft = draft_of(record(guest_count="70", lines=lines))
    assert draft.data["guest_count"] == "70"
    assert draft.data["lines"][0]["qty"] == "1.5"
    assert draft.unreadable == ()
    assert read_beo(draft.data).guest_count == 70


def test_draft_6_zero_float_qty_becomes_int_zero(draft_of):
    """Covers: AC-4 (boundary). qty 0.0 becomes 0 and is not unreadable."""
    lines = [{"description": "~Beverages~", "qty": 0.0, "unit": None}]
    draft = draft_of(record(lines=lines))
    assert draft.data["lines"][0]["qty"] == 0
    assert type(draft.data["lines"][0]["qty"]) is int
    assert draft.unreadable == ()


# ---------------------------------------------------------------- DRAFT-7


def test_draft_7_null_tables_and_event_type_not_unreadable(draft_of):
    """Covers: AC-5 (right), DRAFT-7. Null tables and event_type are not unreadable; read_beo succeeds."""
    draft = draft_of(record(tables=None, event_type=None))
    assert draft.unreadable == ()
    order = read_beo(draft.data)
    assert order.tables is None
    assert order.event_type is None


def test_draft_7_null_header_strings_not_unreadable(draft_of):
    """Covers: AC-5 (boundary). Null contract, date, time and location are not unreadable either."""
    draft = draft_of(record(contract=None, event_date=None, start_time=None, location=None))
    assert draft.unreadable == ()
    assert read_beo(draft.data).contract is None


# ---------------------------------------------------------------- DRAFT-8


def test_draft_8_null_lines_becomes_empty_list(draft_of):
    """Covers: AC-4 (boundary), DRAFT-8. A null lines becomes []; nothing unreadable."""
    draft = draft_of(record(lines=None))
    assert draft.data["lines"] == []
    assert draft.unreadable == ()


def test_draft_8_missing_line_keys_and_section_row_number(draft_of):
    """Covers: AC-4 (boundary), AC-5 (wrong), DRAFT-8. A line with only a description gets null qty and unit and its
    qty path is unreadable; the ~Extras~ section row with qty 2 keeps 2."""
    lines = [{"description": "Coffee"}, {"description": "~Extras~", "qty": 2, "unit": None}]
    draft = draft_of(record(lines=lines))
    assert draft.data["lines"][0] == {"description": "Coffee", "qty": None, "unit": None}
    assert list(draft.data["lines"][0]) == ["description", "qty", "unit"]
    assert draft.data["lines"][1]["qty"] == 2
    assert draft.unreadable == ("lines[0].qty",)


def test_draft_8_missing_description_is_unreadable(draft_of):
    """Covers: AC-4 (wrong), AC-5 (wrong), DRAFT-8. A line without a description key gets null and is reported
    before its qty."""
    lines = [{"qty": None, "unit": "Each"}]
    draft = draft_of(record(lines=lines))
    assert draft.data["lines"][0]["description"] is None
    assert draft.unreadable == ("lines[0].description", "lines[0].qty")


def test_unit_null_not_unreadable(draft_of):
    """Covers: AC-5 (boundary). A null unit is fine (blank unit means guests) and is not reported."""
    lines = [{"description": "Orange juice", "qty": 70, "unit": None}]
    draft = draft_of(record(lines=lines))
    assert draft.unreadable == ()
    assert read_beo(draft.data).lines[0].unit is None
