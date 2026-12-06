"""Spec 054 section 6.2 (FMT-1 to FMT-7): format_photo_sheet and the title constants."""
from __future__ import annotations

from blc.photo_sheet import (
    CHECK_TITLE,
    NO_SHEET_TITLE,
    UNREAD_TITLE,
    PhotoSheet,
    UnreadLine,
    format_photo_sheet,
)
from blc.sheet_generator import format_pull_sheet

CHECK_A1 = (
    "Read from the photo, please check:\n"
    "- Guests: 70\n"
    "- Tables: 5\n"
    "- Linen: not stated (black)\n"
    "- Event type: Hot Breakfast"
)


def test_title_constants():
    """Covers: AC-5 (right), section 3. The three titles have the contract's exact text."""
    assert CHECK_TITLE == "Read from the photo, please check:"
    assert UNREAD_TITLE == "Could not read from the photo"
    assert NO_SHEET_TITLE == "No pull sheet:"


# ---------------------------------------------------------------- FMT-1


def test_fmt_1_check_block_first(result_of, a1):
    """Covers: AC-5 (right), FMT-1. The text starts with the title and the four check lines in order."""
    text = format_photo_sheet(result_of(a1))
    assert text.startswith(CHECK_A1)
    assert text.startswith(CHECK_TITLE + "\n- Guests: 70\n- Tables: 5\n- Linen: not stated (black)\n- Event type: Hot Breakfast")


def test_fmt_1_exact_text(result_of, a1):
    """Covers: AC-5 (right), FMT-1. Check block, one blank line, exactly format_pull_sheet(sheet); nothing after."""
    result = result_of(a1)
    assert format_photo_sheet(result) == CHECK_A1 + "\n\n" + format_pull_sheet(result.sheet)


def test_fmt_1_no_unread_section(result_of, a1):
    """Covers: AC-5 (wrong), FMT-1. With nothing unread the unread section is absent."""
    assert UNREAD_TITLE not in format_photo_sheet(result_of(a1))


def test_fmt_1_sheet_header_follows_blank_line(result_of, a1):
    """Covers: AC-5 (right), FMT-1. The sheet's own 'Pull sheet' title comes after one blank line."""
    text = format_photo_sheet(result_of(a1))
    assert "Event type: Hot Breakfast\n\nPull sheet\n" in text


# ---------------------------------------------------------------- FMT-2, 3


def test_fmt_2_white_linen(result_of, a1):
    """Covers: AC-5 (right), FMT-2. linen white shows as '- Linen: white'."""
    a1["linen"] = "white"
    text = format_photo_sheet(result_of(a1))
    assert "- Linen: white\n" in text
    assert "not stated" not in text


def test_fmt_2_black_linen(result_of, a1):
    """Covers: AC-5 (right). linen black shows as '- Linen: black', not 'not stated'."""
    a1["linen"] = "black"
    text = format_photo_sheet(result_of(a1))
    assert "- Linen: black\n" in text
    assert "not stated" not in text


def test_fmt_3_null_tables_and_event_type(result_of, a1):
    """Covers: AC-5 (boundary), FMT-3. Null tables and event_type show as '?'."""
    a1["tables"] = None
    a1["event_type"] = None
    text = format_photo_sheet(result_of(a1))
    assert "- Tables: ?\n" in text
    assert text.split("\n")[4] == "- Event type: ?"


def test_fmt_3_check_lines_in_order(result_of, a1):
    """Covers: AC-5 (right). The four lines come in the order Guests, Tables, Linen, Event type."""
    lines = format_photo_sheet(result_of(a1)).split("\n")
    assert [ln.split(":")[0] for ln in lines[1:5]] == ["- Guests", "- Tables", "- Linen", "- Event type"]


def test_fmt_3_zero_tables_is_a_number(result_of, a1):
    """Covers: AC-5 (boundary). tables 0 shows as 0, not '?'."""
    a1["tables"] = 0
    assert "- Tables: 0\n" in format_photo_sheet(result_of(a1))


# ---------------------------------------------------------------- FMT-4, 5, 6


def test_fmt_4_unread_section_at_the_end(result_of, a1):
    """Covers: AC-5 (right), FMT-4. The text ends with the unread title and the line 4 entry."""
    a1["lines"][3]["qty"] = None
    text = format_photo_sheet(result_of(a1))
    assert text.endswith(UNREAD_TITLE + "\n- line 4: Breakfast muffins, qty ?, Dozen")


def test_fmt_4_exact_text(result_of, a1):
    """Covers: AC-5 (right), FMT-4. Check block, sheet and unread section, each separated by one blank line."""
    a1["lines"][3]["qty"] = None
    result = result_of(a1)
    expected = (CHECK_A1 + "\n\n" + format_pull_sheet(result.sheet)
                + "\n\n" + UNREAD_TITLE + "\n- line 4: Breakfast muffins, qty ?, Dozen")
    assert format_photo_sheet(result) == expected


def test_fmt_5_description_unread(result_of, a1):
    """Covers: AC-5 (right), FMT-5. A null description shows '?'; qty and unit follow; line 11 comes next."""
    a1["lines"][1]["description"] = None
    a1["lines"][10]["qty"] = None
    text = format_photo_sheet(result_of(a1))
    assert text.endswith(
        UNREAD_TITLE + "\n- line 2: ?, 70, Each\n- line 11: Coffee, decaf, tea, iced water & juice, qty ?"
    )


def test_fmt_5_unread_lines_in_order(result_of, a1):
    """Covers: AC-5 (right), FMT-5. Unread lines are written in BEO order."""
    a1["lines"][1]["description"] = None
    a1["lines"][10]["qty"] = None
    text = format_photo_sheet(result_of(a1))
    assert text.index("- line 2:") < text.index("- line 11:")


def test_fmt_6_unit_null_has_no_trailing_part(result_of, a1):
    """Covers: AC-5 (boundary), FMT-6. An unread line with a null unit has no ', ' unit part and no trailing comma."""
    a1["lines"][11]["qty"] = None
    text = format_photo_sheet(result_of(a1))
    assert text.endswith("- line 12: Orange juice, qty ?")


def test_fmt_6_built_result_unit_none(result_of, a1):
    """Covers: AC-5 (boundary), FMT-6. A hand-built UnreadLine with unit None and a qty prints without a unit."""
    base = result_of(a1)
    built = PhotoSheet(draft=base.draft, sheet=base.sheet,
                       unread_lines=(UnreadLine(3, "Roasted potatoes", 4, None),), problem=None)
    assert format_photo_sheet(built).endswith(UNREAD_TITLE + "\n- line 3: Roasted potatoes, 4")


def test_fmt_6_built_result_description_none_unit_none(result_of, a1):
    """Covers: AC-5 (boundary), FMT-6. Description None and unit None: '- line 9: ?, 2'."""
    base = result_of(a1)
    built = PhotoSheet(draft=base.draft, sheet=base.sheet,
                       unread_lines=(UnreadLine(9, None, 2, None),), problem=None)
    assert format_photo_sheet(built).endswith("\n- line 9: ?, 2")


def test_unread_section_absent_for_empty_tuple(result_of, a1):
    """Covers: AC-5 (wrong). The unread section appears only when there are unread lines."""
    base = result_of(a1)
    built = PhotoSheet(draft=base.draft, sheet=base.sheet, unread_lines=(), problem=None)
    assert UNREAD_TITLE not in format_photo_sheet(built)


# ---------------------------------------------------------------- FMT-7


def test_fmt_7_no_sheet(result_of, a1):
    """Covers: AC-5 (right), FMT-7. guest_count null: '- Guests: ?', then 'No pull sheet: <problem>'."""
    a1["guest_count"] = None
    result = result_of(a1)
    text = format_photo_sheet(result)
    assert "- Guests: ?\n" in text
    assert NO_SHEET_TITLE + " " + result.problem in text


def test_fmt_7_exact_text(result_of, a1):
    """Covers: AC-5 (right), FMT-7. Check block, a blank line, the no-sheet line; nothing else."""
    a1["guest_count"] = None
    result = result_of(a1)
    check = CHECK_A1.replace("Guests: 70", "Guests: ?")
    assert format_photo_sheet(result) == check + "\n\nNo pull sheet: " + result.problem


def test_fmt_7_no_pull_sheet_header(result_of, a1):
    """Covers: AC-5 (wrong), FMT-7. No 'Pull sheet' title line and no box titles when there is no sheet."""
    a1["guest_count"] = None
    lines = format_photo_sheet(result_of(a1)).split("\n")
    assert "Pull sheet" not in lines
    assert "Beverages" not in lines and "Always" not in lines


def test_fmt_7_no_sheet_with_unread_lines(result_of, a1):
    """Covers: AC-5 (right). No sheet and an unread line: check block, no-sheet line, then the unread section."""
    a1["guest_count"] = None
    a1["lines"][3]["qty"] = None
    result = result_of(a1)
    check = CHECK_A1.replace("Guests: 70", "Guests: ?")
    assert format_photo_sheet(result) == (
        check + "\n\nNo pull sheet: " + result.problem
        + "\n\n" + UNREAD_TITLE + "\n- line 4: Breakfast muffins, qty ?, Dozen"
    )


def test_format_error_no_sheet_names_field(result_of, a1):
    """Covers: AC-5 (right). A BeoFormatError problem is shown after 'No pull sheet: ' and names tables."""
    a1["tables"] = -1
    result = result_of(a1)
    text = format_photo_sheet(result)
    assert "No pull sheet: " + result.problem in text
    assert "- Tables: -1" in text
