"""generate_pull_sheet: BeoOrder to PullSheet with the tools' default rules (spec 051 4)."""

from __future__ import annotations

from blc.sheet_generator.always_box import always_box
from blc.sheet_generator.beo_order import BeoOrder
from blc.sheet_generator.beverages_box import beverages_box, drip_tray_count
from blc.sheet_generator.food_box import food_items_box
from blc.sheet_generator.placement import place_lines
from blc.sheet_generator.sheet import PullSheet
from blc.sheet_generator.utensils_box import utensils_box
from blc.tools.bev_tools import load_catalog
from blc.tools.food_tools import FoodRules, load_food_rules
from blc.tools.serv_tools import load_serv_rules


def generate_pull_sheet(order: BeoOrder, food_rules: FoodRules | None = None) -> PullSheet:
    """Never raises for a valid BeoOrder. food_rules None means the default food rules file."""
    catalog = load_catalog()
    serv_rules = load_serv_rules()
    food_rules = food_rules if food_rules is not None else load_food_rules()
    placed = place_lines(order.lines, catalog, serv_rules, order.guest_count)
    beverages = beverages_box(catalog, order.guest_count, placed.drinks)
    boxes = (
        beverages,
        food_items_box(order.guest_count, order.event_type, food_rules),
        utensils_box(placed.foods, serv_rules),
        always_box(order.tables, drip_tray_count(beverages), order.linen),
    )
    return PullSheet(order, boxes, placed.check_by_hand)
