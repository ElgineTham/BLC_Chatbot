"""Spec 051 section 6.2 GEN-11 to GEN-15 (AC-3, AC-4, AC-5, AC-7): Food Items, Always and edge inputs. Real rules."""
from __future__ import annotations

import pytest

from blc.sheet_generator import BOX_NAMES
from blc.tools.food_tools import calculate_food_item

FIVE = ["spoons", "forks", "knives", "small plates", "large plates"]
COFFEE = "Fresh-brewed coffee"


def food_rows(sheet, box_of, rows):
    return rows(box_of(sheet, "Food Items"))


# ---------------------------------------------------------------- GEN-11 / GEN-12: napkins

@pytest.mark.parametrize("event_type,kind", [
    ("Hot Breakfast", "cocktail napkins"),
    ("Deli Lunch", "dinner napkins"),
    ("Plated Dinner", "dinner napkins"),
    ("Evening Reception", "cocktail napkins"),
])
def test_gen_11_napkin_kind_by_event_type(gen, mk, box_of, rows, event_type, kind):
    """Covers: AC-4 (right), GEN-11. Meal from event_type picks the napkin kind; its count equals the forks count."""
    got = food_rows(gen(mk([], event_type=event_type)), box_of, rows)
    assert [i for i, _ in got] == FIVE + [kind]
    d = dict(got)
    assert d[kind] == d["forks"] == 120


@pytest.mark.parametrize("event_type,kind", [
    ("HOT BREAKFAST", "cocktail napkins"),
    ("breakfast", "cocktail napkins"),
    ("Breakfast Lunch Buffet", "cocktail napkins"),      # breakfast wins over lunch
    ("Breakfast Reception", "cocktail napkins"),
    ("Lunch Reception", "dinner napkins"),               # lunch wins over reception
    ("Lunch and Dinner", "dinner napkins"),
    ("Dinner Reception", "dinner napkins"),              # dinner wins over reception
    ("RECEPTION", "cocktail napkins"),
])
def test_gen_11_meal_mapping_priority(gen, mk, box_of, rows, event_type, kind):
    """Covers: AC-4 (boundary), GEN-11. Case is ignored; the first match in breakfast, lunch, dinner, reception wins."""
    got = food_rows(gen(mk([], event_type=event_type)), box_of, rows)
    assert got[-1][0] == kind


@pytest.mark.parametrize("event_type", [None, "Brunch", "Cocktail hour", "Wedding"])
def test_gen_12_no_napkin_line_without_meal(gen, mk, box_of, rows, event_type):
    """Covers: AC-4 (wrong), GEN-12. No event_type, or one that matches no meal: no napkin line and one note that
    mentions the meal."""
    sheet = gen(mk([], event_type=event_type))
    box = box_of(sheet, "Food Items")
    assert [l.item for l in box.lines] == FIVE
    assert len(box.notes) == 1
    assert "meal" in box.notes[0].casefold()


def test_gen_11_no_note_when_meal_known(gen, mk, box_of):
    """Covers: AC-4 (right), GEN-11. A known meal gives no Food Items note."""
    assert box_of(gen(mk([], event_type="Hot Breakfast")), "Food Items").notes == ()


# ---------------------------------------------------------------- GEN-13: counts equal the tool

@pytest.mark.parametrize("guests", [1, 10, 15, 20, 21, 50, 51, 100, 101, 150])
def test_gen_13_counts_equal_tool(gen, mk, box_of, rows, guests):
    """Covers: AC-3 (right, boundary), AC-4, GEN-13. Each Food Items count equals calculate_food_item(item, guests=G)."""
    got = dict(food_rows(gen(mk([], guest_count=guests)), box_of, rows))
    for item in FIVE:
        tool = calculate_food_item(item, guests=guests)
        assert tool.status == "ok"
        assert got[item] == tool.count
    forks = calculate_food_item("forks", guests=guests).count
    assert got["forks"] == forks
    assert got["cocktail napkins"] == forks   # Hot Breakfast: the napkin count is the forks count


def test_gen_13_napkin_kind_matches_tool(gen, mk, box_of, rows):
    """Covers: AC-3 (right), GEN-13. The napkin kind chosen is one the tool answers yes for the meal."""
    for event_type, meal in [("Hot Breakfast", "breakfast"), ("Deli Lunch", "lunch"),
                             ("Plated Dinner", "dinner"), ("Evening Reception", "reception")]:
        kind = food_rows(gen(mk([], event_type=event_type)), box_of, rows)[-1][0]
        assert calculate_food_item(kind, meal=meal).answer is True


def test_food_items_use_guest_count_not_line_qty(gen, mk, box_of, rows):
    """Covers: AC-3 (boundary). Food Items depend on guest_count only: a line of 300 does not change them."""
    plain = food_rows(gen(mk([], guest_count=15)), box_of, rows)
    with_lines = food_rows(gen(mk([("Breakfast muffins", 300, "Each")], guest_count=15)), box_of, rows)
    assert plain == with_lines


# ---------------------------------------------------------------- GEN-14: food only

def test_gen_14_food_only(gen, mk, box_of, rows):
    """Covers: AC-5 (right), AC-7 (right), GEN-14. Food lines only, tables 3: empty Beverages box, no drip trays so
    0 black napkins; 7 black linens and 6 purple napkins."""
    sheet = gen(mk([("Breakfast muffins", 6, "Dozen")], tables=3))
    bev = box_of(sheet, "Beverages")
    assert bev.lines == () and bev.notes == ()
    assert rows(box_of(sheet, "Always")) == [("bus tubs", "check"), ("towels", "check"), ("black linens", 7),
                                             ("black napkins", 0), ("purple napkins", 6)]
    assert box_of(sheet, "Always").notes == ()


def test_always_drip_trays_from_beverages_box(gen, mk, box_of, rows):
    """Covers: AC-5 (right). Black napkins equal the Drip trays qty in the Beverages box."""
    sheet = gen(mk([(COFFEE, 70, None)], guest_count=70, tables=2))
    drip = dict(rows(box_of(sheet, "Beverages")))["Drip trays"]
    assert drip >= 1
    assert dict(rows(box_of(sheet, "Always")))["black napkins"] == drip


@pytest.mark.parametrize("tables", [0, 1, 3, 5])
def test_always_tables_formula_via_tool(gen, mk, box_of, rows, tables):
    """Covers: AC-3 (right), AC-5 (boundary). The Always box equals calculate_always_items for the same tables and
    the drip trays of the Beverages box."""
    from blc.tools.always_tools import calculate_always_items
    sheet = gen(mk([(COFFEE, 70, None)], tables=tables))
    drip = dict(rows(box_of(sheet, "Beverages"))).get("Drip trays", 0)
    tool = calculate_always_items(tables, drip, "both")
    got = {l.item: l.qty for l in box_of(sheet, "Always").lines if not l.check}
    assert got == dict(tool.counts)
    assert [l.item for l in box_of(sheet, "Always").lines if l.check] == ["bus tubs", "towels"]


def test_always_missing_tables_never_guessed(gen, mk, box_of):
    """Covers: AC-5 (wrong). With tables None, no table-based line carries a number."""
    sheet = gen(mk([(COFFEE, 70, None)], tables=None))
    lines = {l.item: l for l in box_of(sheet, "Always").lines}
    assert lines["black linens"].qty is None and lines["purple napkins"].qty is None
    assert lines["black napkins"].qty is not None


# ---------------------------------------------------------------- GEN-15 / AC-7: never raises

def test_gen_15_empty_lines(gen, mk):
    """Covers: AC-7 (boundary), GEN-15. Empty lines: no exception, four boxes in BOX_NAMES order, nothing to check."""
    sheet = gen(mk([]))
    assert [b.name for b in sheet.boxes] == list(BOX_NAMES)
    assert sheet.check_by_hand == ()


def test_gen_15_empty_lines_boxes(gen, mk, box_of):
    """Covers: AC-7 (boundary), GEN-15. With no lines, Beverages and Serving Utensils are empty."""
    sheet = gen(mk([]))
    assert box_of(sheet, "Beverages").lines == () and box_of(sheet, "Serving Utensils").lines == ()


def test_gen_15_only_unknown_lines(gen, mk):
    """Covers: AC-7 (right), GEN-15. Only unknown lines: all go to Check by hand, in BEO order; boxes in order."""
    sheet = gen(mk([("Mystery stew", 3, "Each"), ("Strange pie", 2, None)]))
    assert [b.name for b in sheet.boxes] == list(BOX_NAMES)
    assert [c.line.description for c in sheet.check_by_hand] == ["Mystery stew", "Strange pie"]


def test_ac_7_only_drinks(gen, mk, box_of):
    """Covers: AC-7 (right). Only drinks: no exception; Serving Utensils is empty."""
    sheet = gen(mk([(COFFEE, 70, None)]))
    assert box_of(sheet, "Serving Utensils").lines == ()
    assert box_of(sheet, "Beverages").lines != ()


def test_ac_7_no_event_type_and_no_tables(gen, appendix_specs, mk):
    """Covers: AC-7 (boundary). No event_type and no tables together: no exception; two notes in total."""
    sheet = gen(mk(appendix_specs, event_type=None, tables=None))
    assert [b.name for b in sheet.boxes] == list(BOX_NAMES)
    assert sum(len(b.notes) for b in sheet.boxes) == 2


def test_ac_7_guest_count_one(gen, mk, box_of, rows):
    """Covers: AC-7 (boundary). Smallest valid guest count works and matches the tool."""
    sheet = gen(mk([(COFFEE, 1, None)], guest_count=1))
    got = dict(rows(box_of(sheet, "Food Items")))
    assert got["forks"] == calculate_food_item("forks", guests=1).count


def test_ac_7_huge_qty(gen, mk):
    """Covers: AC-7 (boundary). A very large quantity does not raise."""
    gen(mk([(COFFEE, 100000, None), ("Breakfast muffins", 100000, "Dozen")], guest_count=70))


def test_ac_2_every_line_placed_once(gen, appendix_specs, mk, box_of):
    """Covers: AC-2 (right). A line is never both in a box's input and in Check by hand: the known Appendix A lines
    plus two unknown ones leave exactly the two unknown ones in Check by hand."""
    sheet = gen(mk(appendix_specs + [("Mystery stew", 3, "Each"), ("Lemonade", 2, "Tray")]))
    assert [c.line.description for c in sheet.check_by_hand] == ["Mystery stew", "Lemonade"]
