"""Spec 051 section 6.2 GEN-1 to GEN-4 (AC-3, AC-4, AC-5, AC-6, AC-7): the example BEO, on the real rules files."""
from __future__ import annotations

import pytest

from blc.sheet_generator import BOX_NAMES, CheckByHand, PullSheet, SheetBox, SheetLine
from blc.tools.bev_tools import DrinkRequest, calculate_bev_item
from blc.tools.serv_tools import SERV_UTENSILS, calculate_serving_utensils

PKG = "Coffee, decaf, tea, iced water & juice"


def test_gen_1_structure(gen, appendix_order):
    """Covers: AC-6 (right), GEN-1. A PullSheet with exactly one box per BOX_NAMES entry, in order."""
    sheet = gen(appendix_order)
    assert isinstance(sheet, PullSheet)
    assert sheet.order == appendix_order
    assert all(isinstance(b, SheetBox) for b in sheet.boxes)
    assert [b.name for b in sheet.boxes] == list(BOX_NAMES)


@pytest.mark.parametrize("name", list(BOX_NAMES))
def test_gen_1_box_rows(gen, appendix_order, box_of, rows, gen1, name):
    """Covers: AC-6 (right), AC-3, AC-4, AC-5, GEN-1. Each box has exactly the spec's lines, counts and order."""
    sheet = gen(appendix_order)
    assert rows(box_of(sheet, name)) == gen1[name]


def test_gen_1_no_notes_no_check_by_hand(gen, appendix_order):
    """Covers: AC-6 (right), GEN-1. Nothing is missing: no notes in any box and Check by hand is empty."""
    sheet = gen(appendix_order)
    assert all(b.notes == () for b in sheet.boxes)
    assert sheet.check_by_hand == ()


def test_gen_1_check_lines_have_no_count(gen, appendix_order, box_of):
    """Covers: AC-6 (right), GEN-1. A check line has qty None; a counted line has check False and an int qty."""
    sheet = gen(appendix_order)
    for box in sheet.boxes:
        for line in box.lines:
            assert isinstance(line, SheetLine)
            if line.check:
                assert line.qty is None
            else:
                assert isinstance(line.qty, int) and not isinstance(line.qty, bool)
    trash = [l for l in box_of(sheet, "Beverages").lines if l.item == "Trash bucket"]
    assert len(trash) == 1 and trash[0].check is True


def test_gen_1_is_deterministic(gen, appendix_order):
    """Covers: AC-7 (right), GEN-1. The same order gives equal sheets twice."""
    assert gen(appendix_order) == gen(appendix_order)


def test_gen_1_from_read_beo(gen, appendix_dict, appendix_order):
    """Covers: AC-6 (right), GEN-1. read_beo on Appendix A then generate gives the same sheet as a hand-built order."""
    from blc.sheet_generator import read_beo
    assert gen(read_beo(appendix_dict)) == gen(appendix_order)


# ---------------------------------------------------------------- GEN-2

def test_gen_2_tables_none(gen, appendix_specs, mk, box_of, rows, gen1):
    """Covers: AC-5 (wrong), GEN-2. No table count: black linens and purple napkins are None, black napkins stay 5."""
    sheet = gen(mk(appendix_specs, tables=None))
    got = rows(box_of(sheet, "Always"))
    assert got == [("bus tubs", "check"), ("towels", "check"), ("black linens", None),
                   ("black napkins", 5), ("purple napkins", None)]
    for line in box_of(sheet, "Always").lines:
        if line.item in ("black linens", "purple napkins"):
            assert line.check is False and line.qty is None


def test_gen_2_one_note_about_tables(gen, appendix_specs, mk, box_of):
    """Covers: AC-5 (wrong), GEN-2. Exactly one note across the sheet; it is in Always and mentions tables."""
    sheet = gen(mk(appendix_specs, tables=None))
    all_notes = [n for b in sheet.boxes for n in b.notes]
    assert len(all_notes) == 1
    assert "tables" in all_notes[0].casefold()
    assert box_of(sheet, "Always").notes == tuple(all_notes)


def test_gen_2_other_boxes_unchanged(gen, appendix_specs, mk, box_of, rows, gen1):
    """Covers: AC-5 (boundary), GEN-2. A missing table count changes only the Always box."""
    sheet = gen(mk(appendix_specs, tables=None))
    for name in ("Beverages", "Food Items", "Serving Utensils"):
        assert rows(box_of(sheet, name)) == gen1[name]


def test_gen_2_zero_tables_is_a_number(gen, appendix_specs, mk, box_of, rows):
    """Covers: AC-5 (boundary). tables 0 is a real count, not missing: no None counts and no note."""
    sheet = gen(mk(appendix_specs, tables=0))
    always = box_of(sheet, "Always")
    assert always.notes == ()
    counts = dict(rows(always))
    assert counts["black linens"] is not None and counts["purple napkins"] is not None


# ---------------------------------------------------------------- GEN-3

def test_gen_3_package_line_never_counted(gen, appendix_specs, mk, box_of, rows, gen1):
    """Covers: AC-2 (right), GEN-3. Removing the Cascade Breakfast package line leaves Serving Utensils identical."""
    without = [s for s in appendix_specs if s[0] != "Cascade Breakfast"]
    assert len(without) == len(appendix_specs) - 1
    sheet = gen(mk(without))
    assert rows(box_of(sheet, "Serving Utensils")) == gen1["Serving Utensils"]
    assert sheet.check_by_hand == ()


def test_gen_3_package_header_is_not_checked_by_hand(gen, appendix_order):
    """Covers: AC-2 (right), GEN-3. The package header goes to no box and not to Check by hand."""
    sheet = gen(appendix_order)
    assert all(c.line.description != "Cascade Breakfast" for c in sheet.check_by_hand)


@pytest.mark.parametrize("unit", ["Packages", "packages", "PACKAGES"])
def test_package_unit_case_insensitive(gen, mk, unit):
    """Covers: AC-2 (boundary). The Packages unit matches in any case: the line is skipped, not checked by hand."""
    sheet = gen(mk([("Cascade Breakfast", 70, unit)]))
    assert sheet.check_by_hand == ()


# ---------------------------------------------------------------- GEN-4

def test_gen_4_beverages_equal_tool(gen, appendix_order, box_of):
    """Covers: AC-3 (right), GEN-4. The Beverages lines equal calculate_bev_item('everything', ...).lines
    on supply, quantity and order."""
    sheet = gen(appendix_order)
    tool = calculate_bev_item("everything", [DrinkRequest(PKG), DrinkRequest("Orange juice")], 70)
    assert tool.status == "ok"
    expected = [(l.supply, l.quantity) for l in tool.lines]
    got = [(l.item, l.qty) for l in box_of(sheet, "Beverages").lines]
    assert got == expected


def test_gen_4_check_flag_follows_quantity_none(gen, appendix_order, box_of):
    """Covers: AC-3 (right), GEN-4. A line is a check line exactly when the tool's quantity is None."""
    tool = calculate_bev_item("everything", [DrinkRequest(PKG), DrinkRequest("Orange juice")], 70)
    got = box_of(gen(appendix_order), "Beverages").lines
    assert [l.check for l in got] == [l.quantity is None for l in tool.lines]


def test_gen_4_serving_utensils_equal_tool(gen, appendix_order, appendix_specs, box_of):
    """Covers: AC-3 (right), GEN-4. The Serving Utensils counts equal calculate_serving_utensils(...).utensils
    for the food lines (blank unit passed as Each; the package header and drinks left out)."""
    food = [(d, float(q), u or "Each") for d, q, u in appendix_specs
            if d not in ("Cascade Breakfast", PKG, "Orange juice")]
    tool = calculate_serving_utensils(food)
    assert tool.status == "ok"
    got = {l.item: l.qty for l in box_of(gen(appendix_order), "Serving Utensils").lines}
    assert got == dict(tool.utensils)


def test_serving_utensils_in_serv_utensils_order(gen, appendix_order, box_of):
    """Covers: AC-3 (boundary). Serving Utensils lines follow SERV_UTENSILS order and none has a zero count."""
    lines = box_of(gen(appendix_order), "Serving Utensils").lines
    items = [l.item for l in lines]
    assert items == sorted(items, key=SERV_UTENSILS.index)
    assert all(l.qty > 0 and not l.check for l in lines)
