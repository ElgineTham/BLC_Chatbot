"""Spec 053 sections 4.2 and 6.2 LINEN-4 to LINEN-7 (AC-5): the Always box with white linen. Unit tests on the real
rules files in data/pull_sheet/ (skipped if missing)."""
from __future__ import annotations

import pytest

from blc.tools.always_tools import calculate_always_items

DRINKS = [("Coffee, decaf, tea, iced water & juice", 70, None), ("Orange juice", 70, None)]
FOOD_ONLY = [("Freshly cut fruit platter", 70, None)]


def drip_trays(sheet, box_of, rows):
    got = dict(rows(box_of(sheet, "Beverages")))
    return got.get("Drip trays", 0)


def items(box):
    return [l.item for l in box.lines]


# ---------------------------------------------------------------- LINEN-4


def test_linen_4_white_box_lines(gen, mk, box_of, rows):
    """Covers: AC-5 (right), LINEN-4. White, 4 tables, drinks: bus tubs check, towels check, white linens 9,
    black napkins = drip trays, purple napkins 8; no black linens."""
    sheet = gen(mk(DRINKS, tables=4, linen="white"))
    drip = drip_trays(sheet, box_of, rows)
    assert drip >= 1
    assert rows(box_of(sheet, "Always")) == [
        ("bus tubs", "check"), ("towels", "check"), ("white linens", 9),
        ("black napkins", drip), ("purple napkins", 8),
    ]
    assert box_of(sheet, "Always").notes == ()


def test_linen_4_no_black_linens_line(gen, mk, box_of):
    """Covers: AC-5 (wrong), LINEN-4. White linen: there is no 'black linens' line at all."""
    always = box_of(gen(mk(DRINKS, tables=4, linen="white")), "Always")
    assert "black linens" not in items(always)
    assert "white linens" in items(always)


def test_linen_4_counts_equal_always_tool(gen, mk, box_of, rows):
    """Covers: AC-5 (right), LINEN-4. The box counts equal calculate_always_items(0, drip, "both", white_tables=4)."""
    sheet = gen(mk(DRINKS, tables=4, linen="white"))
    drip = drip_trays(sheet, box_of, rows)
    want = calculate_always_items(0, drip, "both", white_tables=4).counts
    got = dict(rows(box_of(sheet, "Always")))
    assert got["white linens"] == want["white linens"] == 9
    assert got["black napkins"] == want["black napkins"]
    assert got["purple napkins"] == want["purple napkins"] == 8


@pytest.mark.parametrize("tables", [1, 2, 4, 10, 31])
def test_linen_4_matches_tool_for_other_table_counts(gen, mk, box_of, rows, tables):
    """Covers: AC-5 (right). White linens are tables * 2 + 1 and purple napkins tables * 2, as the tool says."""
    sheet = gen(mk(DRINKS, tables=tables, linen="white"))
    drip = drip_trays(sheet, box_of, rows)
    want = calculate_always_items(0, drip, "both", white_tables=tables).counts
    got = dict(rows(box_of(sheet, "Always")))
    assert got["white linens"] == want["white linens"] == tables * 2 + 1
    assert got["purple napkins"] == want["purple napkins"] == tables * 2


def test_linen_4_zero_tables_boundary(gen, mk, box_of, rows):
    """Covers: AC-5 (boundary). White with 0 tables is a real count: white linens 0, purple napkins 0, no
    black linens, no note."""
    always = box_of(gen(mk(DRINKS, tables=0, linen="white")), "Always")
    got = dict(rows(always))
    assert got["white linens"] == 0
    assert got["purple napkins"] == 0
    assert "black linens" not in got
    assert always.notes == ()


def test_linen_4_no_drinks_gives_zero_black_napkins(gen, mk, box_of, rows):
    """Covers: AC-5 (boundary). With no drinks there are no drip trays: black napkins 0; white linens still 9."""
    sheet = gen(mk(FOOD_ONLY, tables=4, linen="white"))
    assert rows(box_of(sheet, "Always")) == [
        ("bus tubs", "check"), ("towels", "check"), ("white linens", 9),
        ("black napkins", 0), ("purple napkins", 8),
    ]


# ---------------------------------------------------------------- LINEN-5


def test_linen_5_tables_unknown(gen, mk, box_of, rows):
    """Covers: AC-5 (wrong), LINEN-5. White with tables None: white linens and purple napkins are None, one note
    mentions tables."""
    sheet = gen(mk(DRINKS, tables=None, linen="white"))
    always = box_of(sheet, "Always")
    lines = {l.item: l for l in always.lines}
    assert lines["white linens"].qty is None and lines["white linens"].check is False
    assert lines["purple napkins"].qty is None
    assert lines["black napkins"].qty is not None
    assert "black linens" not in lines
    assert len(always.notes) == 1
    assert "tables" in always.notes[0].casefold()
    assert items(always) == ["bus tubs", "towels", "white linens", "black napkins", "purple napkins"]


def test_linen_5_one_note_across_sheet(gen, mk):
    """Covers: AC-5 (wrong). With a known meal and tables None, the only note on the sheet is the tables note."""
    sheet = gen(mk(DRINKS, tables=None, linen="white"))
    notes = [n for b in sheet.boxes for n in b.notes]
    assert len(notes) == 1 and "tables" in notes[0].casefold()


# ---------------------------------------------------------------- LINEN-6


@pytest.mark.parametrize("linen", [None, "black"])
def test_linen_6_black_and_none_as_spec_051(gen, mk, box_of, rows, linen):
    """Covers: AC-5 (right), LINEN-6. Black or None with 4 tables: black linens 9, purple napkins 8, no white
    linens line."""
    sheet = gen(mk(DRINKS, tables=4, linen=linen))
    drip = drip_trays(sheet, box_of, rows)
    assert rows(box_of(sheet, "Always")) == [
        ("bus tubs", "check"), ("towels", "check"), ("black linens", 9),
        ("black napkins", drip), ("purple napkins", 8),
    ]


def test_linen_6_black_equals_none(gen, mk):
    """Covers: AC-5 (boundary), LINEN-6. linen 'black' gives exactly the same sheet boxes as linen None."""
    assert gen(mk(DRINKS, tables=4, linen="black")).boxes == gen(mk(DRINKS, tables=4, linen=None)).boxes


@pytest.mark.parametrize("linen", [None, "black"])
def test_linen_6_black_tables_unknown(gen, mk, box_of, linen):
    """Covers: AC-5 (wrong). Black or None with tables None: black linens and purple napkins None plus the note."""
    always = box_of(gen(mk(DRINKS, tables=None, linen=linen)), "Always")
    lines = {l.item: l for l in always.lines}
    assert lines["black linens"].qty is None and lines["purple napkins"].qty is None
    assert "white linens" not in lines
    assert len(always.notes) == 1 and "tables" in always.notes[0].casefold()


def test_linen_6_white_and_black_differ_only_in_always_box(gen, mk):
    """Covers: AC-5 (boundary). Changing only the linen colour leaves Beverages, Food Items and Serving Utensils
    boxes and Check by hand identical."""
    white = gen(mk(DRINKS, tables=4, linen="white"))
    black = gen(mk(DRINKS, tables=4, linen="black"))
    assert white.boxes[:3] == black.boxes[:3]
    assert white.boxes[3] != black.boxes[3]
    assert white.check_by_hand == black.check_by_hand


# ---------------------------------------------------------------- LINEN-7


def test_linen_7_appendix_a_white(gen, appendix_dict, box_of, rows):
    """Covers: AC-5 (right), LINEN-7. Spec 052 A.2 expected JSON with linen white and 4 tables, read through
    read_beo: white linens 9 and no black linens."""
    from blc.sheet_generator import read_beo

    appendix_dict["tables"] = 4
    appendix_dict["linen"] = "white"
    always = box_of(gen(read_beo(appendix_dict)), "Always")
    got = dict(rows(always))
    assert got["white linens"] == 9
    assert got["purple napkins"] == 8
    assert "black linens" not in got


def test_linen_7_appendix_a_unchanged_without_linen(gen, appendix_dict, box_of, rows):
    """Covers: AC-5 (right), LINEN-6. Appendix A with no linen key still gives black linens 11 (spec 051 GEN-1)."""
    from blc.sheet_generator import read_beo

    got = dict(rows(box_of(gen(read_beo(appendix_dict)), "Always")))
    assert got["black linens"] == 11
    assert "white linens" not in got


# ---------------------------------------------------------------- the text sheet


def test_linen_text_shows_white_linens(gen, mk):
    """Covers: AC-5 (right). format_pull_sheet shows '- white linens: 9' and no black linens line."""
    from blc.sheet_generator import format_pull_sheet

    text = format_pull_sheet(gen(mk(DRINKS, tables=4, linen="white")))
    assert "- white linens: 9" in text
    assert "black linens" not in text


def test_linen_text_unknown_tables(gen, mk):
    """Covers: AC-5 (wrong). With tables unknown the text shows '- white linens: ?' and a Note about tables."""
    from blc.sheet_generator import format_pull_sheet

    text = format_pull_sheet(gen(mk(DRINKS, tables=None, linen="white")))
    assert "- white linens: ?" in text
    assert "- purple napkins: ?" in text
    assert any(line.startswith("  Note: ") and "tables" in line.casefold() for line in text.splitlines())
