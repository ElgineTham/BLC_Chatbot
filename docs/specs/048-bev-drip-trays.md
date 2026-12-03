# Spec 048: Drip trays, trash bucket and honey packs in the beverage tool

- **Status:** done
- **Closed** (2026-12-01): every AC met. The full unit suite passed (3648 passed, 0 failed). The planner made the `data/` edits with the user's approval, because the developer may not edit `data/`. Spec 024's `024-bev-snapshot.jsonl` was regenerated: all 2,752 changed cases differ only by the new lines, the drip-tray note and shifted `supplies[n]` reasons.
- **Date:** 2026-12-01
- **Revised** (2026-12-01): drip-tray counts in AC-1, AC-3, TRAY-1, TRAY-4, TRAY-5, TRAY-8 and RULES-8 corrected; 3 gallons is one 5 gal cambro under the existing cambro rule.

## 1. Goal
The pull sheet's **Beverages** box has rows that `calculate_bev_item` does not fill yet. This spec adds three of them to the beverage supplies:
- **Drip trays:** one per cambro of any size, totalled across every drink in the call.
- **Trash bucket:** checked on every beverage order.
- **Honey packs:** 1 when hot water is ordered.

Tea packets stay at 1 per event when hot water is ordered (no change). The rules live in `data/pull_sheet/rules/beverages.json`, like the other supplies, so they can change without code changes.

## 2. Out of scope
- The planner, its prompts and tool descriptions, routing "how many drip trays" questions, and feeding the drip-tray count into `calculate_always_items`. These are left for a follow-up spec.
- Beverage stickers, soda in tubs, juice in tubs. Tea packets per gallon (the rule stays 1 per event).
- A new `item` value for `calculate_bev_item` (drip trays are a supply).
- Other tools (`food_tools`, `serv_tools`, `always_tools`, `recipe_tools`), `blc.planner`, `blc.flow`, `backend/scripts/`, ingest code and `frontend/`.

## 3. Interface contract
Unchanged unless listed: `calculate_bev_item`, `BevResult`, `PullLine`, `DrinkRequest`, `load_catalog`, `BEV_ITEMS`, `BEV_STATUSES`, and the pull sheet CLI of spec 002.

### 3.1 `blc.tools.bev_tools.catalog_entries` (re-exported by `blc.pull_sheet` as today)
```python
PER_VALUES: tuple[str, ...] = ("event", "guest", "guest+extra", "item", "unit", "cambro")
```
This replaces spec 002's `PER_VALUES`. A supply with `"per": "cambro"` counts `qty` × the number of cambros pulled for the drinks it matches (all drinks, or only drinks with its `when_tagged` tag). Validation is the same as for the other `per` values (case-insensitive, needs `qty`, no `tick`).

### 3.2 `data/pull_sheet/rules/beverages.json`
New `supplies` entries, with these exact `supply` names. They are what tests compare `PullLine.supply` against:
| `supply` | Rule |
|---|---|
| `"Drip trays"` | `qty` 1, `per` `"cambro"`, no tag |
| `"Trash bucket"` | `tick`, no tag |
| `"Honey packs"` | `qty` 1, `per` `"event"`, `when_tagged` `"HOT-WATER"` |

"Drip trays" and "Trash bucket" come first in `supplies`, in that order, matching the order on the paper sheet.

### 3.3 Reply text
```python
# blc.tools.bev_tools.reply_text
DRIP_TRAY_NOTE = "Drip tray counts need the gallons of each drink, or the number of guests."
```

## 4. Inputs and outputs
| Input | Type / format | Valid range | Output / effect |
|---|---|---|---|
| `calculate_bev_item(item="supplies" or "everything", drinks, guests)` | as today | as today | `lines` gains `Drip trays`, `Trash bucket` and `Honey packs` lines where §5 says |
| `item="cambros"` or `"cups"` | as today | as today | unchanged: no drip tray, trash bucket or honey pack lines |
| `beverages.json` supply with `"per": "cambro"` | JSON | `qty` > 0 | `qty` × cambros of matching drinks, rounded up |

## 5. Acceptance criteria
- **AC-1:** With item `"supplies"` or `"everything"`, the drip trays line has quantity = the total number of cambros pulled for all drinks in the call, of any size. Example: coffee 7 gal + lemonade 3 gal → cambros 5+2 and 5 → `Drip trays` 3. Cambros are chosen by the existing cambro rule (unchanged).
- **AC-2:** Drinks with no cambro (unit `"each"`, e.g. oatmilk) add no drip trays. If no drink in the call needs a cambro, there is no drip trays line (never a line with quantity 0).
- **AC-3:** When gallons come from the guest count, drip trays count the cambros for those gallons. Example: supplies, coffee, 70 guests → 3 gal → one 5 gal cambro → `Drip trays` 1.
- **AC-4:** If any drink in the call that needs a cambro has neither gallons nor a guest count, there is no drip trays line (not a partial count), and `text` contains `DRIP_TRAY_NOTE`. When drip trays are counted, `text` does not contain `DRIP_TRAY_NOTE`.
- **AC-5:** Every `"supplies"` or `"everything"` result with status `"ok"` and at least one drink on the menu has a `Trash bucket` line with quantity `None` (tick), shown as "Trash bucket: bring." in `text`. Orders with only "each" items included.
- **AC-6:** When hot water is ordered (directly or through a package), there is a `Honey packs` line with quantity 1, as there is for `Tea packets`. Without hot water there is no honey packs line.
- **AC-7:** Items `"cambros"` and `"cups"` return the same lines and text as before this spec. Item `"gallons"` is unchanged.
- **AC-8:** A rules file with a supply `"per": "cambro"` loads. `"per": "Cambro"` also loads (case-insensitive). `"per": "cambro"` combined with `"tick": true`, or without `qty`, raises `RuleFileError` like the other `per` values. A `"per": "cambro"` supply with `when_tagged` counts only the cambros of drinks with that tag.
- **AC-9:** `PER_VALUES` equals the tuple in §3.1, both from `blc.tools.bev_tools.catalog_entries` and from `blc.pull_sheet`. The existing spec 002 test that pins the old tuple is updated to the new one.
- **AC-10:** The pull sheet CLI (`backend/scripts/pull_sheet.py`, spec 002) shows the new lines for a BEO with beverages, because it uses the same rules file.
- **AC-11** *(manual)*: `data/pull_sheet/rules/beverages.md` states the three new rules in its "Other supplies" section, and its worked example matches the new output. Tea packets stay 1 per event.
- **AC-12** *(manual)*: Only these change: `backend/src/blc/tools/bev_tools/`, `data/pull_sheet/rules/beverages.json`, `data/pull_sheet/rules/beverages.md`, and tests. Existing tests that pin output from the real rules file may be updated only where this spec changes the output.
- **AC-13:** The full unit suite passes (`-m "not integration and not eval"`).

## 6. Test cases

### 6.1 TRAY (drip trays)
| ID | Input / situation | Expected | Covers |
|---|---|---|---|
| TRAY-1 | supplies, coffee 7 gal + lemonade 3 gal | `Drip trays` 3 (5+2 for coffee, 5 for lemonade) | AC-1 |
| TRAY-2 | everything, coffee 1 gal | `Drip trays` 1 | AC-1 |
| TRAY-3 | everything, coffee 5 gal | `Drip trays` 1 (one 5 gal cambro) | AC-1 |
| TRAY-4 | supplies, coffee 7 gal + lemonade 3 gal + hot water 2 gal | `Drip trays` 4 | AC-1 |
| TRAY-5 | everything, "Coffee, decaf, tea, iced water & juice" package for 70 guests | 5 drinks × 3 gal → one 5 gal cambro each → `Drip trays` 5 | AC-1, AC-3 |
| TRAY-6 | everything, oatmilk 2 each only | no drip trays line | AC-2 |
| TRAY-7 | everything, oatmilk 2 each + coffee 1 gal | `Drip trays` 1 | AC-2 |
| TRAY-8 | supplies, coffee, 70 guests, no gallons | `Drip trays` 1 | AC-3 |
| TRAY-9 | supplies, coffee, no gallons, no guests | status `"ok"`, no drip trays line, `DRIP_TRAY_NOTE` in text | AC-4 |
| TRAY-10 | supplies, coffee 7 gal + lemonade (no gallons), no guests | no drip trays line (not a partial 2), `DRIP_TRAY_NOTE` in text | AC-4 |
| TRAY-11 | supplies, coffee 7 gal | `DRIP_TRAY_NOTE` not in text | AC-4 |
| TRAY-12 | cambros, coffee 7 gal | lines are only cambros, as before | AC-7 |
| TRAY-13 | cups, coffee, 50 guests | same lines and text as before | AC-7 |

### 6.2 SUP (trash bucket, honey packs)
| ID | Input / situation | Expected | Covers |
|---|---|---|---|
| SUP-1 | supplies, coffee 1 gal | `Trash bucket` line, quantity `None`; "Trash bucket: bring." in text | AC-5 |
| SUP-2 | everything, lemonade 3 gal | `Trash bucket` tick | AC-5 |
| SUP-3 | everything, oatmilk 2 each only | `Trash bucket` tick | AC-5 |
| SUP-4 | supplies, hot water 2 gal | `Honey packs` 1 and `Tea packets` 1 | AC-6 |
| SUP-5 | supplies, package for 70 guests (includes hot water) | `Honey packs` 1 (not 3) | AC-6 |
| SUP-6 | supplies, coffee 3 gal + lemonade 3 gal | no `Honey packs` line | AC-6 |
| SUP-7 | supplies, hot water 2 gal + coffee 3 gal | lines in order: Drip trays, Trash bucket, then the existing supplies | AC-1, AC-5, §3.2 |

### 6.3 RULES (rules file and constants)
| ID | Input / situation | Expected | Covers |
|---|---|---|---|
| RULES-1 | fixture rules with `{"supply": "Trays", "qty": 1, "per": "cambro"}`, coffee 7 gal | loads; `Trays` 2 | AC-8 |
| RULES-2 | same with `"per": "Cambro"` | loads | AC-8 |
| RULES-3 | `{"supply": "Trays", "tick": true, "per": "cambro"}` | `RuleFileError` | AC-8 |
| RULES-4 | `{"supply": "Trays", "per": "cambro"}` (no qty) | `RuleFileError` | AC-8 |
| RULES-5 | `{"supply": "Trays", "qty": 2, "per": "cambro"}`, coffee 7 gal | `Trays` 4 | AC-8 |
| RULES-6 | `"per": "cambro"` with `when_tagged` `"HOT"`, coffee 7 gal + lemonade 3 gal | counts only coffee's 2 cambros | AC-8 |
| RULES-7 | `PER_VALUES` from both modules | equals §3.1 tuple | AC-9 |
| RULES-8 | pull sheet CLI on a BEO with coffee for 70 guests | output includes Drip trays 1 and Trash bucket | AC-10 |
