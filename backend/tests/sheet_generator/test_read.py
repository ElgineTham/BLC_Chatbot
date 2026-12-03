"""Spec 051 section 6.1 READ (AC-1): read_beo. Unit; no rules files needed."""
from __future__ import annotations

import copy
import json
from fractions import Fraction
from types import MappingProxyType

import pytest

from blc.sheet_generator import BeoFormatError, BeoLine, BeoOrder, read_beo

MISSING = object()


def base(**over):
    """A minimal valid BEO dict; pass key=MISSING to delete a key."""
    d = {"guest_count": 70, "lines": [{"description": "Breakfast muffins", "qty": 6, "unit": "Dozen"}]}
    for k, v in over.items():
        if v is MISSING:
            d.pop(k, None)
        else:
            d[k] = v
    return d


def with_line(**over):
    """A BEO whose only line is {"description": "Eggs", "qty": 2, "unit": "Each"} with fields overridden."""
    line = {"description": "Eggs", "qty": 2, "unit": "Each"}
    for k, v in over.items():
        if v is MISSING:
            line.pop(k, None)
        else:
            line[k] = v
    return base(lines=[line])


# ---------------------------------------------------------------- READ-1

def test_read_1_json_and_dict_equal(appendix_json, appendix_dict):
    """Covers: AC-1 (right), READ-1. Appendix A as JSON text and as a dict give equal BeoOrders."""
    from_text = read_beo(appendix_json)
    from_dict = read_beo(appendix_dict)
    assert isinstance(from_text, BeoOrder)
    assert from_text == from_dict


def test_read_1_appendix_values(appendix_dict):
    """Covers: AC-1 (right), READ-1. 10 lines (qty-0 headers dropped); muffins and orange juice values; header fields."""
    order = read_beo(appendix_dict)
    assert len(order.lines) == 10
    assert all(isinstance(l, BeoLine) for l in order.lines)
    assert all(l.qty > 0 for l in order.lines)
    muffins = [l for l in order.lines if l.description == "Breakfast muffins"]
    assert len(muffins) == 1
    assert muffins[0].qty == Fraction(6) and isinstance(muffins[0].qty, Fraction)
    assert muffins[0].unit == "Dozen"
    oj = [l for l in order.lines if l.description == "Orange juice"]
    assert len(oj) == 1 and oj[0].unit is None
    assert (order.guest_count, order.event_type, order.tables) == (70, "Hot Breakfast", 5)
    assert order.contract == "00014068"
    assert order.event_date == "2026-11-17"
    assert order.start_time == "6:15 am"
    assert order.location == "Health Sciences Building BB-1136"


def test_read_1_lines_keep_beo_order(appendix_dict):
    """Covers: AC-1 (right), READ-1. Lines stay in BEO order after the headers are dropped."""
    order = read_beo(appendix_dict)
    names = [l.description for l in order.lines]
    assert names[0].startswith("Organic, cage-free eggs")
    assert names[-1] == "Orange juice"
    assert "~Beverages~" not in names and "~Additional Items~" not in names


def test_read_1_mapping_not_dict(appendix_dict):
    """Covers: AC-1 (right), READ-1. Any Mapping is accepted, not only dict."""
    assert read_beo(MappingProxyType(appendix_dict)) == read_beo(appendix_dict)


def test_read_1_does_not_mutate_input(appendix_dict):
    """Covers: AC-1 (boundary). Reading a dict leaves the dict unchanged."""
    before = copy.deepcopy(appendix_dict)
    read_beo(appendix_dict)
    assert appendix_dict == before


def test_read_error_is_value_error():
    """Covers: AC-1 (wrong). BeoFormatError is a ValueError."""
    assert issubclass(BeoFormatError, ValueError)


# ---------------------------------------------------------------- READ-2 / READ-3 guest_count

@pytest.mark.parametrize("raw", [70, 70.0, "70"])
def test_read_2_guest_count_accepted(raw):
    """Covers: AC-1 (right), READ-2. 70, 70.0 and "70" are all 70."""
    order = read_beo(base(guest_count=raw))
    assert order.guest_count == 70
    assert isinstance(order.guest_count, int)


def test_read_2_guest_count_one_is_smallest():
    """Covers: AC-1 (boundary), READ-2. 1 is the smallest accepted guest count."""
    assert read_beo(base(guest_count=1)).guest_count == 1


@pytest.mark.parametrize("raw", [MISSING, 0, -5, 2.5, True, False, "lots", None, 0.0, "0"])
def test_read_3_guest_count_rejected(raw):
    """Covers: AC-1 (wrong, boundary), READ-3. Missing, 0, negative, fraction, boolean, non-numeric."""
    with pytest.raises(BeoFormatError) as e:
        read_beo(base(guest_count=raw))
    assert "guest_count" in str(e.value)


# ---------------------------------------------------------------- READ-4 lines

@pytest.mark.parametrize("raw", [MISSING, "x", None, {"description": "a", "qty": 1}])
def test_read_4_lines_not_a_list(raw):
    """Covers: AC-1 (wrong), READ-4. lines missing or not a list."""
    with pytest.raises(BeoFormatError) as e:
        read_beo(base(lines=raw))
    assert "lines" in str(e.value)


def test_read_4_empty_lines_allowed():
    """Covers: AC-1 (boundary), READ-4. An empty lines list is valid."""
    assert read_beo(base(lines=[])).lines == ()


def test_read_4_line_not_an_object():
    """Covers: AC-1 (wrong), READ-4. lines[1] is 5."""
    good = {"description": "Eggs", "qty": 1}
    with pytest.raises(BeoFormatError) as e:
        read_beo(base(lines=[good, 5]))
    assert "lines[1]" in str(e.value)


# ---------------------------------------------------------------- READ-5 description

@pytest.mark.parametrize("raw", [MISSING, "  ", "", 3, None])
def test_read_5_description_rejected(raw):
    """Covers: AC-1 (wrong), READ-5. Missing, blank or non-string description."""
    with pytest.raises(BeoFormatError) as e:
        read_beo(with_line(description=raw))
    assert "lines[0].description" in str(e.value)


def test_read_5_description_is_stripped():
    """Covers: AC-1 (right), READ-5. Surrounding spaces are removed from the description."""
    assert read_beo(with_line(description="  Eggs ")).lines[0].description == "Eggs"


def test_read_5_error_names_the_right_index():
    """Covers: AC-1 (wrong), READ-5. The second line is the bad one; the error says lines[1]."""
    good = {"description": "Eggs", "qty": 1}
    with pytest.raises(BeoFormatError) as e:
        read_beo(base(lines=[good, {"description": " ", "qty": 1}]))
    assert "lines[1].description" in str(e.value)


# ---------------------------------------------------------------- READ-6 / READ-7 qty

@pytest.mark.parametrize("raw", [MISSING, -1, -0.5, True, False, "abc", None, "-2"])
def test_read_6_qty_rejected(raw):
    """Covers: AC-1 (wrong, boundary), READ-6. Missing, negative, boolean or non-numeric qty."""
    with pytest.raises(BeoFormatError) as e:
        read_beo(with_line(qty=raw))
    assert "lines[0].qty" in str(e.value)


@pytest.mark.parametrize("raw", [1.5, "1.5"])
def test_read_7_qty_exact(raw):
    """Covers: AC-1 (right), READ-7. 1.5 and "1.5" are Fraction(3, 2)."""
    qty = read_beo(with_line(qty=raw)).lines[0].qty
    assert qty == Fraction(3, 2)
    assert isinstance(qty, Fraction)


@pytest.mark.parametrize("raw", [0, "0", 0.0])
def test_read_7_qty_zero_dropped(raw):
    """Covers: AC-1 (boundary), READ-7. A qty-0 line is dropped, not an error."""
    assert read_beo(with_line(qty=raw)).lines == ()


def test_read_7_whole_qty_is_fraction():
    """Covers: AC-1 (right), READ-7. A whole qty is still a Fraction."""
    assert read_beo(with_line(qty=6)).lines[0].qty == Fraction(6)


def test_read_7_small_positive_qty_kept():
    """Covers: AC-1 (boundary), READ-7. 0.5 is above the qty-0 limit and is kept."""
    assert read_beo(with_line(qty=0.5)).lines[0].qty == Fraction(1, 2)


def test_read_7_zero_qty_line_still_validated():
    """Covers: AC-1 (wrong). A qty-0 line among bad neighbours does not hide a later bad qty (lines[1])."""
    lines = [{"description": "~Header~", "qty": 0}, {"description": "Eggs", "qty": -1}]
    with pytest.raises(BeoFormatError) as e:
        read_beo(base(lines=lines))
    assert "lines[1].qty" in str(e.value)


# ---------------------------------------------------------------- READ-8 unit

@pytest.mark.parametrize("raw,expected", [("  ", None), (MISSING, None), (None, None), (" Dozen ", "Dozen"),
                                          ("", None), ("Each", "Each")])
def test_read_8_unit_values(raw, expected):
    """Covers: AC-1 (right, boundary), READ-8. Blank, missing and null units are None; others are stripped."""
    assert read_beo(with_line(unit=raw)).lines[0].unit == expected


@pytest.mark.parametrize("raw", [5, True, ["Each"]])
def test_read_8_unit_not_a_string(raw):
    """Covers: AC-1 (wrong), READ-8. A non-string, non-null unit is an error naming the field."""
    with pytest.raises(BeoFormatError) as e:
        read_beo(with_line(unit=raw))
    assert "lines[0].unit" in str(e.value)


# ---------------------------------------------------------------- READ-9 tables

@pytest.mark.parametrize("raw,expected", [(6, 6), (None, None), (0, 0), (MISSING, None)])
def test_read_9_tables_accepted(raw, expected):
    """Covers: AC-1 (right, boundary), READ-9. 6, null, 0 and missing."""
    assert read_beo(base(tables=raw)).tables == expected


@pytest.mark.parametrize("raw", [-1, 2.5, True, "many"])
def test_read_9_tables_rejected(raw):
    """Covers: AC-1 (wrong, boundary), READ-9. Negative, fraction, boolean, non-numeric."""
    with pytest.raises(BeoFormatError) as e:
        read_beo(base(tables=raw))
    assert "tables" in str(e.value)


# ---------------------------------------------------------------- header strings

HEADER_FIELDS = ["event_type", "contract", "event_date", "start_time", "location"]


@pytest.mark.parametrize("field", HEADER_FIELDS)
def test_header_blank_or_null_becomes_none(field):
    """Covers: AC-1 (right). A blank, null or missing header field is None."""
    for raw in ("   ", None, ""):
        assert getattr(read_beo(base(**{field: raw})), field) is None
    assert getattr(read_beo(base()), field) is None


@pytest.mark.parametrize("field", HEADER_FIELDS)
def test_header_value_kept(field):
    """Covers: AC-1 (right). A real header string is kept."""
    assert getattr(read_beo(base(**{field: "abc 1"})), field) == "abc 1"


@pytest.mark.parametrize("field", HEADER_FIELDS)
def test_header_not_a_string_rejected(field):
    """Covers: AC-1 (wrong). A header field that is a number is an error naming the field."""
    with pytest.raises(BeoFormatError) as e:
        read_beo(base(**{field: 5}))
    assert field in str(e.value)


# ---------------------------------------------------------------- READ-10 top level

@pytest.mark.parametrize("text", ["not json", "[1, 2]", "", "5", "null", '"text"'])
def test_read_10_not_a_json_object(text):
    """Covers: AC-1 (wrong), READ-10. Invalid JSON, or JSON that is not an object, raises BeoFormatError."""
    with pytest.raises(BeoFormatError):
        read_beo(text)


def test_read_10_unknown_keys_ignored(appendix_dict):
    """Covers: AC-1 (right), READ-10. An extra top-level key and an extra line key are ignored."""
    plain = read_beo(appendix_dict)
    appendix_dict["price"] = 5
    appendix_dict["lines"][0]["price"] = 9
    assert read_beo(appendix_dict) == plain


def test_read_10_json_text_with_extra_key():
    """Covers: AC-1 (right), READ-10. The same, from JSON text."""
    text = json.dumps(base(price=5))
    assert read_beo(text) == read_beo(base())


def test_read_10_first_problem_is_raised():
    """Covers: AC-1 (wrong). Two bad lines: the error names a bad field and is a BeoFormatError."""
    lines = [{"description": "A", "qty": 1}, {"description": "B", "qty": -1}, {"description": " ", "qty": 1}]
    with pytest.raises(BeoFormatError) as e:
        read_beo(base(lines=lines))
    assert "lines[1].qty" in str(e.value)
