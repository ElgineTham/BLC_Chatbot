"""Spec 051 section 6.2 GEN-5 to GEN-10 and GEN-16 (AC-2, AC-3): where each BEO line is placed. Real rules files."""
from __future__ import annotations

import pytest

from blc.sheet_generator import CheckByHand
from blc.tools.bev_tools import DrinkRequest, calculate_bev_item
from blc.tools.serv_tools import calculate_serving_utensils

COFFEE = "Fresh-brewed coffee"


def bev(sheet, box_of, rows):
    return dict(rows(box_of(sheet, "Beverages")))


def cambro_rows(pairs):
    return [(s, q) for s, q in pairs if "cambro" in s.casefold()]


# ---------------------------------------------------------------- GEN-5 / GEN-6 / GEN-7: drink units

def test_gen_5_cup_base_is_largest_of_guests_and_line_qty(gen, mk, box_of, rows):
    """Covers: AC-3 (right), AC-2, GEN-5. guest_count 50 with coffee 70 (no unit): 3 gal of coffee in one
    5 gal cambro, and 120 hot cups (cup base 70, not 50)."""
    sheet = gen(mk([(COFFEE, 70, None)], guest_count=50))
    got = bev(sheet, box_of, rows)
    assert got["5 gal cambro"] == 1
    assert got["hot-cups"] == 120


def test_gen_5_cup_base_when_guest_count_is_larger(gen, mk, box_of, rows):
    """Covers: AC-3 (boundary), GEN-5. guest_count 100 with coffee 70: cups come from 100 guests (the tool's
    hot-cups for 100), while the coffee itself is still worked out from its own 70."""
    sheet = gen(mk([(COFFEE, 70, None)], guest_count=100))
    tool = calculate_bev_item("everything", [DrinkRequest(COFFEE, 3, "gallons")], 100)
    expected = {l.supply: l.quantity for l in tool.lines}
    got = bev(sheet, box_of, rows)
    assert got["hot-cups"] == expected["hot-cups"]
    assert got["5 gal cambro"] == 1


def test_gen_6_two_drinks_own_gallons(gen, mk, box_of, rows):
    """Covers: AC-3 (right), GEN-6. guest_count 70: coffee 70 and lemonade 30 (no units): cambros as for coffee 3 gal
    and lemonade 1 gal; cold cups 120."""
    sheet = gen(mk([(COFFEE, 70, None), ("Lemonade", 30, None)], guest_count=70))
    tool = calculate_bev_item("everything", [DrinkRequest(COFFEE, 3, "gallons"),
                                             DrinkRequest("Lemonade", 1, "gallons")], 70)
    expected = cambro_rows([(l.supply, l.quantity) for l in tool.lines])
    got = cambro_rows(rows(box_of(sheet, "Beverages")))
    assert got == expected
    assert bev(sheet, box_of, rows)["cold-cups"] == 120


@pytest.mark.parametrize("unit", ["Gallons", "Gallon", "gallons", "GALLON"])
def test_gen_7_gallons_unit(gen, mk, box_of, rows, unit):
    """Covers: AC-2 (right), AC-3, GEN-7. Iced water 5 Gallons (or Gallon): one 5 gal cambro and one drip tray."""
    sheet = gen(mk([("Iced water", 5, unit)], guest_count=50))
    got = bev(sheet, box_of, rows)
    assert got["5 gal cambro"] == 1
    assert got["Drip trays"] == 1
    assert sheet.check_by_hand == ()


def test_gen_7_drip_trays_feed_always_box(gen, mk, box_of, rows):
    """Covers: AC-5 (right), GEN-7. One drip tray in Beverages means one black napkin in Always."""
    sheet = gen(mk([("Iced water", 5, "Gallons")], guest_count=50, tables=2))
    assert dict(rows(box_of(sheet, "Always")))["black napkins"] == 1


def test_gen_7_gallons_equal_tool(gen, mk, box_of, rows):
    """Covers: AC-3 (right), GEN-7. The Beverages box equals the tool's lines for 5 gallons of iced water."""
    sheet = gen(mk([("Iced water", 5, "Gallons")], guest_count=50))
    tool = calculate_bev_item("everything", [DrinkRequest("Iced water", 5, "gallons")], 50)
    assert [(l.item, l.qty) for l in box_of(sheet, "Beverages").lines] == [(l.supply, l.quantity) for l in tool.lines]


def test_each_unit_on_a_menu_drink_is_not_checked_by_hand(gen, mk):
    """Covers: AC-2 (right). A menu drink with unit Each (pieces) is placed as a drink, not sent to Check by hand."""
    sheet = gen(mk([("Oatmilk", 2, "Each")], guest_count=50))
    assert all("oatmilk" not in c.line.description.casefold() for c in sheet.check_by_hand)


@pytest.mark.parametrize("unit", ["Each", "each", "EACH"])
def test_gen_17_drink_in_each(gen, mk, box_of, unit):
    """Covers: AC-2 (right), AC-3 (right), GEN-17. guest_count 50, Oatmilk 2 Each: the Beverages lines equal the
    tool's lines for DrinkRequest("Oatmilk", 2, "each"); nothing in Check by hand."""
    sheet = gen(mk([("Oatmilk", 2, unit)], guest_count=50))
    tool = calculate_bev_item("everything", [DrinkRequest("Oatmilk", 2, "each")], 50)
    assert [(l.item, l.qty, l.check) for l in box_of(sheet, "Beverages").lines] == [
        (l.supply, l.quantity, l.quantity is None) for l in tool.lines]
    assert sheet.check_by_hand == ()


# ---------------------------------------------------------------- GEN-8: unknown drink unit

def test_gen_8_unknown_unit_checked_by_hand(gen, mk, box_of):
    """Covers: AC-2 (wrong), GEN-8. Lemonade 2 Tray: Check by hand, reason mentions the unit, no beverage line."""
    sheet = gen(mk([("Lemonade", 2, "Tray")], guest_count=50))
    assert len(sheet.check_by_hand) == 1
    item = sheet.check_by_hand[0]
    assert isinstance(item, CheckByHand)
    assert item.line.description == "Lemonade" and item.line.unit == "Tray"
    assert "unit" in item.reason.casefold()
    assert box_of(sheet, "Beverages").lines == ()


def test_gen_8_bad_unit_does_not_block_other_drinks(gen, mk, box_of, rows):
    """Covers: AC-2 (wrong), GEN-8. A drink with a bad unit goes to Check by hand; the good drink is still counted."""
    sheet = gen(mk([("Lemonade", 2, "Tray"), (COFFEE, 70, None)], guest_count=70))
    assert [c.line.description for c in sheet.check_by_hand] == ["Lemonade"]
    assert bev(sheet, box_of, rows)["hot-cups"] == 120


# ---------------------------------------------------------------- GEN-9 / GEN-10: food lines

def test_gen_9_unknown_food_checked_by_hand(gen, mk, box_of):
    """Covers: AC-2 (wrong), AC-3 (right), GEN-9. Muffins are counted; Mystery stew goes to Check by hand and the
    utensils are those of the muffins only."""
    sheet = gen(mk([("Breakfast muffins", 6, "Dozen"), ("Mystery stew", 3, "Each")]))
    tool = calculate_serving_utensils([("Breakfast muffins", 6.0, "Dozen")])
    got = {l.item: l.qty for l in box_of(sheet, "Serving Utensils").lines}
    assert got == dict(tool.utensils)
    assert [c.line.description for c in sheet.check_by_hand] == ["Mystery stew"]
    assert "not on the beverage menu or the food list" in sheet.check_by_hand[0].reason


def test_gen_10_tool_rejected_food_line(gen, mk, box_of):
    """Covers: AC-2 (wrong), AC-3 (right), GEN-10. Muffins in Crates go to Check by hand (non-empty reason); the
    fruit platter (blank unit = each) is still counted."""
    sheet = gen(mk([("Breakfast muffins", 6, "Crates"), ("Freshly cut fruit platter", 70, None)]))
    assert [c.line.description for c in sheet.check_by_hand] == ["Breakfast muffins"]
    assert sheet.check_by_hand[0].reason.strip() != ""
    tool = calculate_serving_utensils([("Freshly cut fruit platter", 70.0, "Each")])
    got = {l.item: l.qty for l in box_of(sheet, "Serving Utensils").lines}
    assert got == dict(tool.utensils)


@pytest.mark.parametrize("unit", ["Each", "Dozen", "Bags"])
def test_food_units_passed_on(gen, mk, box_of, unit):
    """Covers: AC-2 (right). A known food with unit Each, Dozen or Bags is not sent to Check by hand for its unit
    alone when the tool accepts it: the line lands where the tool puts it (box or Check by hand), never both."""
    sheet = gen(mk([("Breakfast muffins", 6, unit)]))
    tool = calculate_serving_utensils([("Breakfast muffins", 6.0, unit)])
    in_box = {l.item: l.qty for l in box_of(sheet, "Serving Utensils").lines}
    if tool.status == "ok":
        assert in_box == dict(tool.utensils)
        assert sheet.check_by_hand == ()
    else:
        assert in_box == {}
        assert len(sheet.check_by_hand) == 1


def test_blank_unit_food_counts_as_each(gen, mk, box_of):
    """Covers: AC-2 (boundary). A food line with a blank unit is counted as Each."""
    sheet = gen(mk([("Freshly cut fruit platter", 70, None)]))
    same = gen(mk([("Freshly cut fruit platter", 70, "Each")]))
    assert box_of(sheet, "Serving Utensils") == box_of(same, "Serving Utensils")


def test_rejected_food_line_keeps_beo_order_in_check_by_hand(gen, mk):
    """Covers: AC-2 (right). Check by hand lists lines in BEO order across all reasons."""
    sheet = gen(mk([("Mystery stew", 3, "Each"), ("Breakfast muffins", 6, "Crates"), ("Lemonade", 2, "Tray"),
                    ("Odd thing", 1, None)]))
    assert [c.line.description for c in sheet.check_by_hand] == ["Mystery stew", "Breakfast muffins", "Lemonade",
                                                                 "Odd thing"]
    assert all(c.reason.strip() for c in sheet.check_by_hand)


# ---------------------------------------------------------------- GEN-16

def test_gen_16_hot_chocolate_checked_by_hand(gen, appendix_specs, mk, box_of, rows, gen1):
    """Covers: AC-2 (wrong), GEN-16. Hot chocolate 70 (no unit) is not on the beverage menu: Check by hand, and the
    Beverages box is as in GEN-1."""
    sheet = gen(mk(appendix_specs + [("Hot chocolate", 70, None)]))
    assert [c.line.description for c in sheet.check_by_hand] == ["Hot chocolate"]
    assert rows(box_of(sheet, "Beverages")) == gen1["Beverages"]
    assert rows(box_of(sheet, "Serving Utensils")) == gen1["Serving Utensils"]
