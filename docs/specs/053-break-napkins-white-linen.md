# Spec 053: Napkins for breaks and boxed meals, and white linen

- **Status:** done
- **Closed** (2026-12-05): every AC met, with the photo eval accepted by the user at 4 of 5. Full unit suite: 4296 passed, 3 skipped, 0 failed. Evals: MEAL 4 of 4; food_wiring, planner_prompt and napkin_knowledge all pass; photo eval 4 of 5 with 0 wrong numbers, run twice, and `00013917` reads linen "white". Known limit: `00012468` reads linen "white" although its BEO names no colour, so a staff check of the JSON should catch a wrong "white". Planner checks: AC-11 and PLAN-2 (only `food_view.py` changed in `blc/planner/`). Rounds: the first implementation had a photo regression (3 of 5) and no meal names in the invalid text (Revisions 1 and 2); PLAN-2 tests pinned stale schemas (Revision 3).
- **Date:** 2026-12-04
- **Revised** (2026-12-05): Revision 1 after the implementation round. §3.4 names the module `blc.planner.food_view`. AC-10 states the measured baseline of the photo eval. Revision 2 (2026-12-05): the planner's measurements of the first implementation added to §4 and AC-10; still open after Revision 1. Revision 3 (2026-12-05): PLAN-2 ("every other planner schema is unchanged") becomes a manual check by the planner (git diff), because the tests can't know the earlier schemas; the user accepted the photo eval at 4 of 5 (00012468 reads linen "white" where the BEO names no colour; a known limit).

## 1. Goal
Running real BEOs through specs 051 and 052 showed two gaps in the pull sheet:
- **Napkins:** event types "AM Break", "PM Break" and "Boxed Meals" match no meal, so the sheet has no napkin line. The user's rules: **AM break → cocktail napkins; PM break and boxed meal → dinner napkins.** These become meals in the food rules data, so the pull sheet and the chatbot give the same answer.
- **White linen:** "Bay Laurel will provide complimentary **white** linen" (IMG_1518) is counted as black linen. The BEO JSON gets a linen colour. The photo reader fills it in, and the sheet shows white linens for those tables.

## 2. Out of scope
- A BEO with tables in both colours. Other linen colours.
- Other new meal types, and other napkin rules (napkins with drinks stay as they are).
- The beverage, serving-utensils and Always tools. The Always tool already counts white linens (spec 047).
- `frontend/`, the web API, and any prompt other than the food tool's planner description.

**Data edits (made by the planner before the round, with the user's approval; not by the developer):**
- `data/pull_sheet/rules/food.json`: `napkins` gains `"am break": {"cocktail": true, "dinner": false}`, `"pm break": {"cocktail": false, "dinner": true}` and `"boxed meal": {"cocktail": false, "dinner": true}`, after the existing four.
- `data/pull_sheet/rules/napkins.md`: the same three rules as bullet lines, then re-ingest.
- `evals/beo_photos/00013917.json`: `"linen": "white"` added to `expected`.

## 3. Interface contract
Unchanged unless listed: every other name in specs 029, 030, 051 and 052.

### 3.1 Food tool meal names (`blc.tools.food_tools`)
`calculate_food_item(item, meal=...)` matches a meal ignoring case, surrounding spaces and **one trailing "s"** on the meal or on its last word. `"Boxed Meals"` and `"AM breaks"` match `boxed meal` and `am break`. `FoodResult.meal` is the rules file's name (`"boxed meal"`).

### 3.2 `blc.sheet_generator`
```python
LINEN_COLOURS: tuple[str, ...] = ("black", "white")

@dataclass(frozen=True)
class BeoOrder:
    ...                      # every spec 051 field, unchanged
    linen: str | None = None # one of LINEN_COLOURS; None means black (the house default)
```
```python
def generate_pull_sheet(order: BeoOrder, food_rules: FoodRules | None = None) -> PullSheet:
    """food_rules None means the default food rules file (as today). Used for the meal names
    and for the Food Items box."""
```
`read_beo`: `linen` is optional; a string matching `LINEN_COLOURS` ignoring case and spaces is stored lower case. Blank or `null` becomes None. Anything else raises `BeoFormatError` naming `linen`.

### 3.3 `blc.beo_vision`
`BeoDraft.data` gains the key `linen` (string or `null`), placed after `tables`. The model is asked for `"white"` or `"black"` only when the Special Instructions name a colour for the table linen, and `null` otherwise. A `linen` value that is not `"black"` or `"white"` (ignoring case) becomes `null`. `linen` is never unreadable.

### 3.4 `blc.planner.food_view`
`PLANNER_FOOD_DESCRIPTION` and `PLANNER_FOOD_MEAL_DESCRIPTION`, importable from `blc.planner.food_view` (not re-exported from `blc.planner`), list the meal types: breakfast, reception, lunch, dinner, am break, pm break, boxed meal. Wording is the developer's.

## 4. Inputs and outputs
| Input | Output |
|---|---|
| `calculate_food_item("cocktail napkins", meal="am break")` | ok, answer True |
| `calculate_food_item("dinner napkins", meal="PM Break")` | ok, answer True, meal `"pm break"` |
| `calculate_food_item("dinner napkins", meal="Boxed Meals")` | ok, answer True, meal `"boxed meal"` |
| `calculate_food_item("cocktail napkins", meal="brunch")` | invalid, and the text names all seven meals from the rules. (fixed in Revision 2; the first implementation listed none) |
| sheet, `event_type` "AM Break" | napkin line `cocktail napkins`, count = forks |
| sheet, `event_type` "PM Break" / "Boxed Meals" | napkin line `dinner napkins`, count = forks |
| sheet, `linen` "white", `tables` 4 | Always: `bus tubs`, `towels`, `white linens` 9, `black napkins`, `purple napkins` 8; no `black linens` line |

### 4.1 Event type → meal (replaces spec 051 §4.3's meal bullet)
The meal is the food-rules meal name that appears **earliest** in the casefolded `event_type` (a trailing "s" allowed, as in §3.1). At the same position, the longer name wins. With no match there is no napkin line and the note stays as in spec 051. Every spec 051 example still holds: "Hot Breakfast" → breakfast, "Dinner Reception" → dinner, "Lunch Reception" → lunch, "Brunch" → none. The generator holds no meal words of its own; it takes the meal names from the food rules.

### 4.2 Always box with white linen (adds to spec 051 §4.3)
- `linen` None or `"black"`: as spec 051.
- `linen` `"white"`: `calculate_always_items(0, drip_trays, "both", white_tables=tables)`. The lines are `bus tubs`, `towels`, `white linens`, `black napkins`, `purple napkins`, with no `black linens` line.
- `linen` `"white"` with `tables` None: `white linens` and `purple napkins` are `?`, and the note says they need the number of tables.

## 5. Acceptance criteria
- **AC-1:** With the planner's data edits, the food tool gives the §4 answers for the three new meals, in any case, with or without one trailing "s". The existing four meals are unchanged, and an unknown meal is still invalid.
- **AC-2:** The food tool's `need_info` and `invalid` texts list all seven meal names from the rules (spec 029 §4.6 wording otherwise unchanged).
- **AC-3:** The sheet's napkin line follows §4.1 for "AM Break", "PM Break", "Boxed Meals", "Boxed Meal" and every spec 051 GEN-11/GEN-12 example. With a fixture rules file whose meals are only `"tea"` (cocktail), "High Tea" gives cocktail napkins. This shows the names come from the rules.
- **AC-4:** `read_beo` follows §3.2 for `linen`: "white", "White", " WHITE ", "black", null, "" and missing are accepted; "purple", 1 and true raise `BeoFormatError` naming `linen`.
- **AC-5:** The Always box follows §4.2. Its counts equal `calculate_always_items`' for the same arguments.
- **AC-6:** `BeoDraft.data` follows §3.3: `linen` is after `tables`, `"White"` becomes `"white"`, `"purple"` and a missing value become `null`, and `unreadable` never lists `linen`.
- **AC-7:** The planner's food tool descriptions name all seven meals. Every other planner schema is unchanged.
- **AC-8** *(eval)*: New MEAL eval, 4 questions with the real planner model:
  - "Do we need cocktail napkins for an AM break?" → `calculate_food_item {"item": "cocktail napkins", "meal": "am break"}`.
  - "Are dinner napkins needed for a PM break?" → `calculate_food_item` with item `dinner napkins` and meal `pm break`.
  - "Which napkins go with boxed meals?" → `calculate_food_item` with meal `boxed meal` (or `boxed meals`).
  - "What napkins for a breakfast?" → `calculate_food_item` with meal `breakfast`.

  At least 3 of 4 route to the food tool with the right meal. The food tool's answer text says yes for the expected kind.
- **AC-9** *(eval)*: food_wiring, planner_prompt and napkin_knowledge still pass, as they did on 2026-12-01.
- **AC-10** *(eval)*: The spec 052 photo eval still passes (≥ 4 of 5, 0 wrong numbers). Measured baseline before this spec (2026-12-04, code at commit a022aa5, run twice): 5 of 5 both times. Asking the model for `linen` must not lower the other fields' accuracy. The first implementation of this spec measured **3 of 5, twice** (2026-12-05). `00012468` lost its `tables` (null instead of 3), and `00014068`'s package lines with a blank Unit cell came back as `"Each"`. The fix must bring the eval back to at least 4 of 5. The developer can check by running `read_beo_photos.py` on those photo pairs and comparing the output with spec 052's Appendix A (A.1 and A.4). It also requires `linen` equal to the expected value, where `null` equals `"black"`: `00013917` must read `"white"`.
- **AC-11** *(manual)*: Only these change: `blc/tools/food_tools/`, `blc/sheet_generator/`, `blc/beo_vision/`, `blc/planner/food_view.py`, the planner's data edits (§2), and tests. Existing tests that pin the old meal list, the old draft keys or the Always box may be updated only where this spec changes them.
- **AC-12:** The full unit suite passes.

## 6. Test cases

### 6.1 MEAL (food tool and sheet napkins)
| ID | Input | Expected | Covers |
|---|---|---|---|
| MEAL-1 | `cocktail napkins` / `dinner napkins` with meal `am break` | True / False | AC-1 |
| MEAL-2 | same with `pm break`, `boxed meal` | False / True each | AC-1 |
| MEAL-3 | meal `"AM Break"`, `" Boxed Meals "`, `"pm breaks"` | ok; meals `am break`, `boxed meal`, `pm break` | AC-1 |
| MEAL-4 | meal `breakfast`, `lunch`, `dinner`, `reception` | as spec 029 AC-3 | AC-1 |
| MEAL-5 | meal `brunch`; `"am breakss"` | invalid | AC-1 |
| MEAL-6 | napkin item, no meal; unknown meal | `need_info` / `invalid` text contains all seven meal names | AC-2 |
| MEAL-7 | sheet, event_type "AM Break" / "PM Break" / "Boxed Meals" / "Boxed Meal", 55 guests | `cocktail napkins` / `dinner napkins` / `dinner napkins` / `dinner napkins`, each = forks count; no note | AC-3 |
| MEAL-8 | sheet, spec 051 GEN-11 and GEN-12 event types; "Dinner Reception"; "Lunch Reception" | as spec 051; dinner; lunch | AC-3 |
| MEAL-9 | `generate_pull_sheet` with food rules fixture meals `{"tea": cocktail}`, event_type "High Tea" | `cocktail napkins` line | AC-3 |

MEAL-9 builds its fixture rules with spec 029's `load_food_rules(path)` and passes them through §3.2's `food_rules` argument.

### 6.2 LINEN (BEO JSON and Always box)
| ID | Input | Expected | Covers |
|---|---|---|---|
| LINEN-1 | `read_beo` with linen "white" / "White" / " WHITE " / "black" | "white" ×3 / "black" | AC-4 |
| LINEN-2 | linen null / "" / missing | None | AC-4 |
| LINEN-3 | linen "purple" / 1 / true | `BeoFormatError` containing `linen` | AC-4 |
| LINEN-4 | sheet, linen "white", tables 4, drinks giving 2 drip trays | Always lines `bus tubs` check, `towels` check, `white linens` 9, `black napkins` 2, `purple napkins` 8; no `black linens` | AC-5 |
| LINEN-5 | linen "white", tables None | `white linens` ?, `purple napkins` ?; note mentions tables | AC-5 |
| LINEN-6 | linen "black" / None, tables 4 | identical to spec 051 (`black linens` 9) | AC-5 |
| LINEN-7 | spec 052 A.2 expected JSON with `"linen": "white"` | Always has `white linens` 9 (4 tables), no `black linens` | AC-5 |

### 6.3 DRAFT (photo reader)
| ID | Fake `record_beo` arguments | Expected | Covers |
|---|---|---|---|
| DRAFT-L1 | full record with `"linen": "White"` | `data["linen"] == "white"`; key order has `linen` right after `tables` | AC-6 |
| DRAFT-L2 | `"linen": "purple"`; no `linen` key; `"linen": null` | `null` each; `unreadable` unchanged | AC-6 |
| DRAFT-L3 | `read_beo(draft.data)` for DRAFT-L1 | `linen` "white" | AC-6 |

### 6.4 PLAN (planner view)
| ID | Input | Expected | Covers |
|---|---|---|---|
| PLAN-1 | `PLANNER_FOOD_DESCRIPTION`, `PLANNER_FOOD_MEAL_DESCRIPTION` | each contains "am break", "pm break", "boxed meal" (case-insensitive) and the four old meals | AC-7 |
| PLAN-2 *(manual)* | every other planner tool schema | unchanged: only `blc/planner/food_view.py` changes in `blc/planner/` (planner checks the git diff). No unit test pins other tools' schemas | AC-7 |

### 6.5 EVAL (real models)
| ID | Suite | Expected | Covers |
|---|---|---|---|
| EVAL-1 *(eval)* | new MEAL eval (§5 AC-8) | ≥ 3 of 4 | AC-8 |
| EVAL-2 *(eval)* | food_wiring, planner_prompt, napkin_knowledge | all pass | AC-9 |
| EVAL-3 *(eval)* | spec 052 photo eval with the linen check | ≥ 4 of 5, 0 wrong numbers, 00013917 linen "white" | AC-10 |
