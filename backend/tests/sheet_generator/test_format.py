"""Spec 051 section 6.3 FMT-1 to FMT-4 (AC-8): format_pull_sheet. Pure formatting tests build sheets by hand;
the GEN-based ones run on the real rules files."""
from __future__ import annotations

from fractions import Fraction

import pytest

from blc.sheet_generator import (
    BOX_NAMES, CHECK, UNKNOWN, BeoLine, BeoOrder, CheckByHand, PullSheet, SheetBox, SheetLine, format_pull_sheet,
)


def empty_boxes():
    return tuple(SheetBox(n, (), ()) for n in BOX_NAMES)


def make_sheet(boxes=None, check=(), **header):
    order = BeoOrder(guest_count=header.pop("guest_count", 70), lines=(), **header)
    return PullSheet(order=order, boxes=boxes if boxes is not None else empty_boxes(), check_by_hand=tuple(check))


def sections(text):
    return text.strip("\n").split("\n\n")


def test_constants():
    """Covers: AC-8 (right). The display words are CHECK == 'check' and UNKNOWN == '?'."""
    assert CHECK == "check" and UNKNOWN == "?"


# ---------------------------------------------------------------- FMT-1

def test_fmt_1_header_lines(gen, appendix_order):
    """Covers: AC-8 (right), FMT-1. The output starts with the six header lines of section 4.4."""
    lines = format_pull_sheet(gen(appendix_order)).splitlines()
    assert lines[:6] == ["Pull sheet", "BEO #: 00014068", "Date: 2026-11-17", "Time: 6:15 am",
                         "Location: Health Sciences Building BB-1136", "Guests: 70"]
    assert lines[6] == ""


def test_fmt_1_lines_and_titles(gen, appendix_order):
    """Covers: AC-8 (right), FMT-1. Contains the sample lines; box titles in BOX_NAMES order; no Check by hand."""
    text = format_pull_sheet(gen(appendix_order))
    lines = text.splitlines()
    assert "- 5 gal cambro: 5" in lines
    assert "- Trash bucket: check" in lines
    assert "- black linens: 11" in lines
    idx = [lines.index(n) for n in BOX_NAMES]
    assert idx == sorted(idx)
    assert "Check by hand" not in lines


def test_fmt_1_every_box_line_formatted(gen, appendix_order, box_of, rows):
    """Covers: AC-8 (right), FMT-1. Every SheetLine appears as '- item: qty' (or 'check')."""
    sheet = gen(appendix_order)
    lines = format_pull_sheet(sheet).splitlines()
    for box in sheet.boxes:
        for l in box.lines:
            assert f"- {l.item}: {'check' if l.check else l.qty}" in lines


def test_fmt_1_sections_separated_by_one_blank_line(gen, appendix_order):
    """Covers: AC-8 (boundary), FMT-1. Header and four boxes are separated by exactly one blank line."""
    text = format_pull_sheet(gen(appendix_order))
    assert "\n\n\n" not in text
    parts = sections(text)
    assert len(parts) == 5
    assert [p.splitlines()[0] for p in parts[1:]] == list(BOX_NAMES)


# ---------------------------------------------------------------- FMT-2

def test_fmt_2_unknown_count_and_note(gen, appendix_specs, mk):
    """Covers: AC-8 (right), FMT-2. Tables None: '- black linens: ?' followed by a '  Note: ' line about tables."""
    text = format_pull_sheet(gen(mk(appendix_specs, tables=None)))
    lines = text.splitlines()
    assert "- black linens: ?" in lines
    notes = [l for l in lines if l.startswith("  Note: ")]
    assert len(notes) == 1 and "tables" in notes[0].casefold()


# ---------------------------------------------------------------- FMT-3

def test_fmt_3_check_by_hand_section_last(gen, mk):
    """Covers: AC-8 (right), FMT-3. Muffins and Mystery stew: the output ends with a Check by hand section."""
    text = format_pull_sheet(gen(mk([("Breakfast muffins", 6, "Dozen"), ("Mystery stew", 3, "Each")])))
    last = sections(text)[-1].splitlines()
    assert last[0] == "Check by hand"
    assert len(last) == 2
    assert last[1].startswith("- Mystery stew, 3 Each: ")
    assert len(last[1]) > len("- Mystery stew, 3 Each: ")


# ---------------------------------------------------------------- FMT-4 and direct formatting

def test_fmt_4_decimal_qty_and_missing_contract():
    """Covers: AC-8 (boundary), FMT-4. Qty 3/2 shows as 1.5; a missing contract leaves 'BEO #: ' empty."""
    check = [CheckByHand(BeoLine("Mystery", Fraction(3, 2), "each"), "no idea")]
    text = format_pull_sheet(make_sheet(check=check))
    lines = text.splitlines()
    assert "- Mystery, 1.5 each: no idea" in lines
    beo = [l for l in lines if l.startswith("BEO #:")]
    assert len(beo) == 1 and beo[0].rstrip() == "BEO #:"
    assert beo[0].startswith("BEO #: ")


def test_missing_header_fields_show_nothing():
    """Covers: AC-8 (boundary). Date, Time and Location left out show nothing after their ': '; Guests still shows."""
    lines = format_pull_sheet(make_sheet(guest_count=12)).splitlines()
    assert lines[0] == "Pull sheet"
    assert [l.rstrip() for l in lines[1:5]] == ["BEO #:", "Date:", "Time:", "Location:"]
    assert lines[5] == "Guests: 12"


@pytest.mark.parametrize("qty,unit,expected", [
    (Fraction(3), "Each", "- Stew, 3 Each: why"),
    (Fraction(3), None, "- Stew, 3: why"),
    (Fraction(1, 4), "Dozen", "- Stew, 0.25 Dozen: why"),
    (Fraction(5, 2), None, "- Stew, 2.5: why"),
    (Fraction(70), "Packages", "- Stew, 70 Packages: why"),
])
def test_check_by_hand_line_format(qty, unit, expected):
    """Covers: AC-8 (right, boundary). '- description, qty[ unit]: reason'; whole qty as an integer, else a decimal."""
    text = format_pull_sheet(make_sheet(check=[CheckByHand(BeoLine("Stew", qty, unit), "why")]))
    assert expected in text.splitlines()


def test_check_by_hand_section_absent_when_empty():
    """Covers: AC-8 (wrong). No Check by hand lines: the title is not printed."""
    assert "Check by hand" not in format_pull_sheet(make_sheet()).splitlines()


def test_check_by_hand_after_boxes_in_order():
    """Covers: AC-8 (right). Check by hand comes after Always and keeps its lines in the given order."""
    check = [CheckByHand(BeoLine("A", Fraction(1), None), "r1"), CheckByHand(BeoLine("B", Fraction(2), None), "r2")]
    lines = format_pull_sheet(make_sheet(check=check)).splitlines()
    assert lines.index("Check by hand") > lines.index("Always")
    assert lines[lines.index("Check by hand") + 1:] == ["- A, 1: r1", "- B, 2: r2"]


def test_empty_boxes_show_title_only():
    """Covers: AC-8 (boundary). Empty boxes print their title alone, still separated by one blank line."""
    parts = sections(format_pull_sheet(make_sheet()))
    assert parts[1:] == list(BOX_NAMES)


def test_counts_notes_and_unknown_exact_text():
    """Covers: AC-8 (right). Exact text for a box with counted, check, unknown lines and notes (qty 0 prints as 0)."""
    always = SheetBox("Always", (
        SheetLine("bus tubs", None, True),
        SheetLine("black linens", None),
        SheetLine("black napkins", 0),
    ), ("Note one.", "Note two."))
    boxes = tuple(always if b == "Always" else SheetBox(b, (), ()) for b in BOX_NAMES)
    text = format_pull_sheet(make_sheet(boxes=boxes, contract="C1", event_date="D", start_time="T", location="L"))
    expected = (
        "Pull sheet\nBEO #: C1\nDate: D\nTime: T\nLocation: L\nGuests: 70\n\n"
        "Beverages\n\nFood Items\n\nServing Utensils\n\n"
        "Always\n- bus tubs: check\n- black linens: ?\n- black napkins: 0\n  Note: Note one.\n  Note: Note two."
    )
    assert text.rstrip("\n") == expected


def test_format_is_pure_and_repeatable():
    """Covers: AC-8 (right). The same sheet formats to the same text twice, and the text is a str."""
    sheet = make_sheet()
    assert isinstance(format_pull_sheet(sheet), str)
    assert format_pull_sheet(sheet) == format_pull_sheet(sheet)
