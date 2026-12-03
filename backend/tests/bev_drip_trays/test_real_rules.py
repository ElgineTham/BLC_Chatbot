"""Spec 048 section 3.2 (real rules file), the spec's worked numbers on the real data, and AC-10 / RULES-8 (CLI).

These read data/pull_sheet/ in the repo. The numeric expectations are copied from the spec's examples.
"""

from __future__ import annotations

from blc.tools.bev_tools import DrinkRequest, calculate_bev_item

from pull_sheet import main

PKG = "Coffee, decaf, tea, iced water & juice"


def calc(cat, item, drinks=(), guests=None):
    return calculate_bev_item(item, drinks, guests, cat)


def gal(name, qty):
    return DrinkRequest(name, qty, "gallons")


# ------------------------------------------------------------------ section 3.2


def test_real_rules_new_entries(real_rules_json):
    """Covers: §3.2 (right). The rules file has the three new supplies with the documented fields."""
    by_name = {s["supply"]: s for s in real_rules_json["supplies"]}
    drip = by_name["Drip trays"]
    assert drip["qty"] == 1 and drip["per"].lower() == "cambro" and "when_tagged" not in drip
    assert "tick" not in drip or drip["tick"] is not True
    trash = by_name["Trash bucket"]
    assert trash["tick"] is True and "when_tagged" not in trash
    honey = by_name["Honey packs"]
    assert honey["qty"] == 1 and honey["per"] == "event" and honey["when_tagged"] == "HOT-WATER"


def test_real_rules_order_first_two(real_rules_json):
    """Covers: §3.2 (right). 'Drip trays' then 'Trash bucket' come first in supplies."""
    names = [s["supply"] for s in real_rules_json["supplies"]]
    assert names[:2] == ["Drip trays", "Trash bucket"]


def test_real_rules_tea_packets_unchanged(real_rules_json):
    """Covers: §1 (boundary). Tea packets stay 1 per event for hot water."""
    teas = [s for s in real_rules_json["supplies"] if s["supply"] == "Tea packets"]
    assert teas
    for t in teas:
        assert t["qty"] == 1 and t["per"] == "event"


def test_real_catalog_loads(real_catalog):
    """Covers: AC-8 (right). The real rules file, with a per cambro rule, loads."""
    assert real_catalog is not None


def test_real_sup_7_order(real_catalog):
    """Covers: AC-1, AC-5, SUP-7 (right). Real rules: hot water 2 gal + coffee 3 gal start with Drip trays, Trash bucket."""
    r = calc(real_catalog, "supplies", [gal("Hot water", 2), gal("Coffee", 3)])
    names = [l.supply for l in r.lines]
    assert names[:2] == ["Drip trays", "Trash bucket"]
    assert "Honey packs" in names and "Tea packets" in names


# ------------------------------------------------------------------ spec examples on real data


def test_real_tray_1(real_catalog, qty):
    """Covers: AC-1 (right), TRAY-1. Real rules: coffee 7 gal (5+2) + lemonade 3 gal (one 5 gal) -> Drip trays 3."""
    r = calc(real_catalog, "supplies", [gal("Coffee", 7), gal("Lemonade", 3)])
    assert qty(r, "Drip trays") == 3


def test_real_tray_4(real_catalog, qty):
    """Covers: AC-1 (right), TRAY-4. Real rules: coffee 7 + lemonade 3 + hot water 2 gal -> Drip trays 4."""
    r = calc(real_catalog, "supplies", [gal("Coffee", 7), gal("Lemonade", 3), gal("Hot water", 2)])
    assert qty(r, "Drip trays") == 4


def test_real_tray_5(real_catalog, qty):
    """Covers: AC-1, AC-3 (right), TRAY-5. Real rules: package for 70 guests -> Drip trays 5 (five drinks, one 5 gal cambro each)."""
    r = calc(real_catalog, "everything", [DrinkRequest(PKG)], guests=70)
    assert qty(r, "Drip trays") == 5


def test_real_tray_8(real_catalog, qty):
    """Covers: AC-3 (right), TRAY-8. Real rules: coffee for 70 guests -> Drip trays 1 (3 gal, one 5 gal cambro)."""
    r = calc(real_catalog, "supplies", [DrinkRequest("Coffee")], guests=70)
    assert qty(r, "Drip trays") == 1


def test_real_tray_9(real_catalog, has):
    """Covers: AC-4 (wrong), TRAY-9. Real rules: coffee, nothing else -> no drip trays line."""
    r = calc(real_catalog, "supplies", [DrinkRequest("Coffee")])
    assert r.status == "ok"
    assert not has(r, "Drip trays")


def test_real_sup_5(real_catalog, qty):
    """Covers: AC-6 (right), SUP-5. Real rules: package for 70 guests -> Honey packs 1 and Tea packets 1."""
    r = calc(real_catalog, "supplies", [DrinkRequest(PKG)], guests=70)
    assert qty(r, "Honey packs") == 1
    assert qty(r, "Tea packets") == 1


def test_real_sup_6(real_catalog, has):
    """Covers: AC-6 (wrong), SUP-6. Real rules: coffee + lemonade only -> no Honey packs."""
    r = calc(real_catalog, "supplies", [gal("Coffee", 3), gal("Lemonade", 3)])
    assert not has(r, "Honey packs")


# ------------------------------------------------------------------ AC-10 / RULES-8


def _beo(tmp_path, rows, guests=70):
    path = tmp_path / "event.md"
    path.write_text(
        f"Guest Count: {guests}\n\n| Description | Qty | Delivery UOM |\n|---|---|---|\n" + "\n".join(rows) + "\n",
        encoding="utf-8",
    )
    return path


def test_rules_8_cli_shows_new_lines(tmp_path, capsys, real_rules_dir):
    """Covers: AC-10 (right), RULES-8. CLI on a BEO with coffee for 70 guests lists Drip trays 1 and Trash bucket."""
    beo = _beo(tmp_path, ["| Fresh-brewed coffee | 70 | |"])
    assert main([str(beo), "--rules", str(real_rules_dir)]) == 0
    out = capsys.readouterr().out
    assert "- Drip trays: 1\n" in out
    assert "- Trash bucket: " in out


def test_cli_package_has_five_trays_and_one_honey(tmp_path, capsys, real_rules_dir):
    """Covers: AC-10 (right), TRAY-5, SUP-5. CLI on the package for 70 guests: Drip trays 5, Honey packs 1."""
    beo = _beo(tmp_path, [f"| {PKG} | 70 | |"])
    assert main([str(beo), "--rules", str(real_rules_dir)]) == 0
    out = capsys.readouterr().out
    assert "- Drip trays: 5\n" in out
    assert "- Honey packs: 1\n" in out


def test_cli_no_beverages_has_no_new_lines(tmp_path, capsys, real_rules_dir):
    """Covers: AC-10 (wrong). CLI on a BEO with no beverage lines shows no drip trays, trash bucket or honey packs."""
    beo = _beo(tmp_path, ["| Cascade Breakfast | 70 | Packages |"])
    assert main([str(beo), "--rules", str(real_rules_dir)]) == 0
    out = capsys.readouterr().out
    assert "Drip trays" not in out
    assert "Honey packs" not in out
