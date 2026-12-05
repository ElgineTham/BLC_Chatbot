# Spec 051: Pull sheet generator (structured BEO → pull sheet)

- **Status:** done
- **Closed** (2026-12-02): every AC met. The 210 tests in `backend/tests/sheet_generator/` passed, and so did the full unit suite (4007 passed, 3 skipped, 0 failed). The planner checked the manual ACs: AC-11 (only the new package, entry point and tests; modules split by job; no copied rules) and AC-13 (the CLI catches `RuleFileError`, `FoodRulesError` and `ServRulesError`; the always tool reads no rules file). The first test audit failed (a napkin-count test bug and an untestable AC-9 branch) and led to Revision 1.
- **Date:** 2026-12-01
- **Revised** (2026-12-02): Revision 1 after the test audit. AC-9 is split: the rules-file branch is now AC-13 *(manual)*. New row GEN-17 (a drink in Each). §3.1 notes that `BeoOrder` fields built directly are used as given. §4.2 rule 1 units are case-insensitive; GEN-13 states the napkin count is compared with forks.

## 1. Goal
The end goal: a user takes a photo of a BEO and gets a pull sheet. This spec builds the second half of that pipeline:

**structured BEO (JSON) → `read_beo` → `BeoOrder` → `generate_pull_sheet` → `PullSheet` → `format_pull_sheet` → text.**

The generator calls the same calculator functions the chatbot uses (`calculate_bev_item`, `calculate_food_item`, `calculate_serving_utensils`, `calculate_always_items`), so the sheet always agrees with the chatbot's answers. It is deterministic and uses no LLM. Anything it can't place goes to a **Check by hand** list. It never guesses and never crashes on a valid `BeoOrder`. A small CLI prints the sheet for a BEO JSON file, so real BEOs can be tried before the photo step exists.

## 2. Out of scope
- **Photos:** reading BEO photos or PDFs (photo → JSON is the next spec), and the chatbot or web page calling the generator.
- **Boxes:** the Condiments box; the Service Food and Specialty boxes (their lines go to Check by hand in v1); bowls, salt & pepper, beverage stickers, soda and juice in tubs.
- **Inputs:** white linens; expanding packages into their components (on a BEO the components are always listed under the package line); combining several BEOs of one event.
- **Other code:** changes to any tool package (`blc.tools.*`), `blc.pull_sheet` or `backend/scripts/pull_sheet.py` (spec 002), the planner, the flow, `data/` and `frontend/`.

## 3. Interface contract

### 3.1 `backend/src/blc/sheet_generator/` (new feature package)
Everything is importable as `from blc.sheet_generator import ...`. Importing the package reads no file and loads no `langchain*` module.
```python
from collections.abc import Mapping
from dataclasses import dataclass
from fractions import Fraction

BOX_NAMES: tuple[str, ...] = ("Beverages", "Food Items", "Serving Utensils", "Always")
CHECK = "check"     # how format_pull_sheet shows a line with no count
UNKNOWN = "?"       # how format_pull_sheet shows a count that could not be worked out

class BeoFormatError(ValueError):
    """The structured BEO is invalid. str(error) names the field, e.g. 'lines[2].qty: must be a number >= 0'."""

@dataclass(frozen=True)
class BeoLine:
    description: str          # stripped, non-empty
    qty: Fraction             # > 0 (qty-0 lines are dropped by read_beo)
    unit: str | None          # stripped; None when blank or missing

@dataclass(frozen=True)
class BeoOrder:
    # Built directly (not via read_beo), fields are used as given: no stripping or blank-to-None.
    # Tests should pass None, not "", for a missing header field.
    guest_count: int                    # >= 1
    lines: tuple[BeoLine, ...]          # in BEO order; may be empty
    event_type: str | None = None       # e.g. "Hot Breakfast"
    tables: int | None = None           # >= 0; tables needing linen (Special Instructions, usually on the back page)
    contract: str | None = None         # BEO / contract number
    event_date: str | None = None
    start_time: str | None = None
    location: str | None = None

@dataclass(frozen=True)
class SheetLine:
    item: str                 # the tool's own name for the item (see §4.3)
    qty: int | None           # the count; None when check is True or the count is unknown
    check: bool = False       # True: bring it, no count

@dataclass(frozen=True)
class SheetBox:
    name: str                       # one of BOX_NAMES
    lines: tuple[SheetLine, ...]
    notes: tuple[str, ...]          # what is missing and why; () when nothing is

@dataclass(frozen=True)
class CheckByHand:
    line: BeoLine
    reason: str                     # non-empty, plain English

@dataclass(frozen=True)
class PullSheet:
    order: BeoOrder                         # the input, for the header
    boxes: tuple[SheetBox, ...]             # exactly one per BOX_NAMES entry, in that order
    check_by_hand: tuple[CheckByHand, ...]  # in BEO order

def read_beo(data: str | Mapping[str, object]) -> BeoOrder:
    """JSON text or an already-parsed dict (§4.1). Raises BeoFormatError on any problem."""

def generate_pull_sheet(order: BeoOrder) -> PullSheet:
    """Never raises for a valid BeoOrder. Uses the tools' default rules files."""

def format_pull_sheet(sheet: PullSheet) -> str:
    """Plain text (§4.4). Pure: no I/O."""
```

### 3.2 `backend/scripts/generate_pull_sheet.py` (new entry point)
- `poetry run python backend/scripts/generate_pull_sheet.py BEO_JSON`.
- It re-exports the §3.1 names and defines `main(argv: list[str] | None = None) -> int`.
- **On success:** prints `format_pull_sheet(...)` to stdout and returns 0.
- **On an unreadable file, `BeoFormatError`, or a rules-file error from a tool:** prints one line starting with `error: ` to stderr, prints nothing to stdout, and returns 1.

## 4. Inputs and outputs

### 4.1 `read_beo` input
```json
{
  "guest_count": 70,
  "event_type": "Hot Breakfast", "tables": 5, "contract": "00014068",
  "event_date": "2026-11-17", "start_time": "6:15 am", "location": "Health Sciences Building BB-1136",
  "lines": [{"description": "Breakfast muffins", "qty": 6, "unit": "Dozen"}]
}
```
| Field | Rule | Error (`BeoFormatError` names the field) |
|---|---|---|
| top level | a JSON object (or a Mapping) | invalid JSON, or not an object |
| `guest_count` | required whole number ≥ 1; `70`, `70.0` and `"70"` are all accepted | missing, 0, negative, a fraction, boolean, non-numeric |
| `lines` | required list; may be empty | missing, or not a list |
| `lines[i]` | object with `description` and `qty`; `unit` optional | not an object |
| `lines[i].description` | non-empty after stripping | missing, blank, or not a string |
| `lines[i].qty` | number ≥ 0, or a numeric string; exact (`1.5` → `Fraction(3, 2)`) | missing, negative, boolean, non-numeric |
| `lines[i].unit` | string or null; blank becomes None | not a string or null |
| `tables` | optional whole number ≥ 0, or null | negative, a fraction, boolean, non-numeric |
| `event_type`, `contract`, `event_date`, `start_time`, `location` | optional string or null; blank becomes None | not a string or null |

- A line with `qty` 0 (section headers such as "~Beverages~") is dropped.
- Unknown keys are ignored.
- The first problem found is raised.

### 4.2 How `generate_pull_sheet` places each line
Each `BeoLine`, in order, takes the first rule that matches:
1. **A drink on the beverage menu** (any name `calculate_bev_item` accepts, packages included) → the Beverages box.
   - A blank unit means that many **guests**.
   - `Gallon`/`Gallons` means gallons (case-insensitive).
   - `Each` means pieces, e.g. oatmilk (case-insensitive).
   - Any other unit sends the line to **Check by hand** ("unknown unit").
2. **Unit `Packages`** (case-insensitive) → a package header. It is skipped: its components are listed on their own lines. It goes to no box and not to Check by hand.
3. **A food the serving-utensils rules know** → the Serving Utensils box.
   - Units `Each`, `Dozen`, `Bags` and `Packages` are passed on.
   - A blank unit means **each**: component lines under a package carry the guest count.
   - A line the serving-utensils tool rejects (e.g. an unknown unit) goes to **Check by hand** with the tool's reason, and the other food lines are still counted.
4. **Anything else** → Check by hand ("not on the beverage menu or the food list").

### 4.3 The boxes
- **Beverages:** the lines of `calculate_bev_item("everything", <drinks>, guests=G)`, as `SheetLine(supply, quantity, check=quantity is None)`.
  - `G` is the largest of `guest_count` and every blank-unit drink line's qty (spec 002's cup base).
  - Drinks on blank-unit lines with a different qty from `G` get their own gallons from their own guest count, as spec 002 does.
  - With no drink lines, the box is empty (no lines, no notes).
- **Food Items:** spoons, forks, knives, small plates and large plates, in that order, each with `calculate_food_item(item, guests=guest_count).count`. Then one napkin line:
  - the kind `calculate_food_item(<kind>, meal=<meal>)` answers yes for, with the same count as forks;
  - meal comes from `event_type`, casefolded: contains "breakfast" → breakfast; else "lunch" → lunch; else "dinner" → dinner; else "reception" → reception;
  - with no `event_type`, or one that matches none of these, there is no napkin line, and the note says napkins need the meal type.
- **Serving Utensils:** one line per utensil with a count > 0, from `calculate_serving_utensils` over the food lines, in `SERV_UTENSILS` order. With no food lines, the box is empty.
- **Always:** `calculate_always_items(tables, drip_trays, "both")`.
  - `drip_trays` is the Beverages box's `Drip trays` qty, or 0 when there is no such line.
  - Lines: `bus tubs` and `towels` (check), then `black linens`, `black napkins` and `purple napkins`, in that order.
  - With `tables` None, black linens and purple napkins are `SheetLine(item, None)`, and the note says they need the number of tables.

### 4.4 `format_pull_sheet` output
```
Pull sheet
BEO #: 00014068
Date: 2026-11-17
Time: 6:15 am
Location: Health Sciences Building BB-1136
Guests: 70

Beverages
- 5 gal cambro: 5
- Trash bucket: check
...

Food Items
- spoons: 120
...

Always
- black linens: ?
  Note: Black linens and purple napkins need the number of tables.

Check by hand
- Mystery stew, 3 each: not on the beverage menu or the food list
```
- **Header:** a missing header field shows nothing after its `: `.
- **Boxes:** in `BOX_NAMES` order, each a title line, then one `- <item>: <qty | check | ?>` line per `SheetLine`, then `  Note: <note>` per note. An empty box shows its title only.
- **Check by hand:** only when the list is not empty. Each line is `- <description>, <qty>[ <unit>]: <reason>`, with qty as an integer when whole, else a decimal.
- Boxes and sections are separated by one blank line.

## 5. Acceptance criteria
- **AC-1:** `read_beo` accepts a JSON string or a Mapping and follows §4.1. Every invalid case raises `BeoFormatError` naming the field. qty-0 lines are dropped, and blank units and header fields become None.
- **AC-2:** Line placement follows §4.2. Every line that is not a package header ends up in exactly one place: a box's input or Check by hand.
- **AC-3:** **Consistency with the chatbot.** Each box equals what its tool returns for the same inputs (§4.3). In particular, the Beverages lines equal `calculate_bev_item("everything", ...).lines` (supply, quantity, order), and the Serving Utensils counts equal `calculate_serving_utensils(...).utensils`.
- **AC-4:** The Food Items box follows §4.3, including the meal mapping and the napkin count equal to the forks count.
- **AC-5:** The Always box follows §4.3: drip trays come from the Beverages box, and a missing table count gives `?` lines plus a note, never a guessed number.
- **AC-6:** **The example BEO** (Appendix A) gives exactly the §6.2 GEN-1 values.
- **AC-7:** `generate_pull_sheet` never raises for a valid `BeoOrder`. That includes empty `lines`, only unknown lines, only drinks, only food, and no `event_type` or `tables`.
- **AC-8:** `format_pull_sheet` follows §4.4.
- **AC-9:** The CLI follows §3.2: exit 0 with the sheet on stdout; on an unreadable file or a `BeoFormatError`, exit 1 with `error: …` on stderr and nothing on stdout.
- **AC-10:** Importing `blc.sheet_generator` reads no file and loads no `langchain*`, `langgraph`, `chromadb` or `ollama` module. Generating a sheet loads none of them either.
- **AC-11** *(manual)*:
  - **Files:** only these change: the new package, the new entry point and new tests.
  - **Structure:** the code follows `CLAUDE.md`. Modules are split by job (e.g. reading the BEO, placing lines, each box, formatting), and the calculation modules do no I/O except through the tools' own rule loaders.
  - **No copied rules:** no tool rule or number (extras tiers, cambro sizes, utensil rules, linen formula) is copied into the generator. It is only reached through the tools.
- **AC-12:** The full unit suite passes.
- **AC-13** *(manual)*: A rules-file error raised by any of the four tools is caught by the CLI and becomes exit 1 with one `error: …` line on stderr and nothing on stdout. No test covers it; the planner checks it in the code.

## 6. Test cases
All rows are unit tests on the real rules files in `data/pull_sheet/` (skip if missing, as spec 024 does).

### 6.1 READ (`read_beo`)
| ID | Input | Expected | Covers |
|---|---|---|---|
| READ-1 | Appendix A as JSON text, and as a dict | equal `BeoOrder`s; 10 lines (the qty-0 lines dropped); `Breakfast muffins` qty `Fraction(6)`, unit `"Dozen"`; `Orange juice` unit None | AC-1 |
| READ-2 | `guest_count` `70` / `70.0` / `"70"` | 70 | AC-1 |
| READ-3 | `guest_count` missing / `0` / `-5` / `2.5` / `true` / `"lots"` | `BeoFormatError` containing `guest_count` | AC-1 |
| READ-4 | `lines` missing / `"x"`; `lines[1]` is `5` | `BeoFormatError` containing `lines` / `lines[1]` | AC-1 |
| READ-5 | `lines[0].description` missing / `"  "` / `3` | error containing `lines[0].description` | AC-1 |
| READ-6 | `lines[0].qty` missing / `-1` / `true` / `"abc"` | error containing `lines[0].qty` | AC-1 |
| READ-7 | qty `1.5` / `"1.5"` / `"0"` | `Fraction(3, 2)` / `Fraction(3, 2)` / line dropped | AC-1 |
| READ-8 | unit `"  "` / missing / `null` / `" Dozen "`; unit `5` | None / None / None / `"Dozen"`; error containing `lines[0].unit` | AC-1 |
| READ-9 | `tables` `6` / `null` / `0`; `-1` / `2.5` | 6 / None / 0; error containing `tables` | AC-1 |
| READ-10 | `"not json"`; `"[1, 2]"`; extra key `"price": 5` | error; error; ignored | AC-1 |

### 6.2 GEN (`generate_pull_sheet`)
| ID | Input | Expected | Covers |
|---|---|---|---|
| GEN-1 | Appendix A (`tables` 5) | Beverages: `5 gal cambro` 5, `Drip trays` 5, `Trash bucket` check, `hot-cups` 120, `cold-cups` 120, `Cocktail napkins` check, `Creamer` check, `Stir sticks` 1, `Sugar` 1, `Lemon tongs` 1, `Lemons` check, `Tea packets` 1, `Honey packs` 1 (the `calculate_bev_item` order). Food Items: spoons, forks, knives, small plates, large plates 120 each, then `cocktail napkins` 120. Serving Utensils: `small tongs` 18, `large tongs` 2, `serving spoon` 5, `spreader/knives` 2, `honey bear` 2. Always: bus tubs check, towels check, black linens 11, black napkins 5, purple napkins 10. Check by hand empty. No notes. | AC-3 to AC-6 |
| GEN-2 | GEN-1 with `tables` None | Always: black linens and purple napkins qty None, black napkins 5; one note mentioning "tables" | AC-5 |
| GEN-3 | GEN-1's lines with Cascade Breakfast removed | identical Serving Utensils (the package line never counted) | AC-2 |
| GEN-4 | GEN-1's Beverages vs `calculate_bev_item("everything", [DrinkRequest("Coffee, decaf, tea, iced water & juice"), DrinkRequest("Orange juice")], 70).lines` | equal (supply, quantity, order) | AC-3 |
| GEN-5 | guest_count 50; `Fresh-brewed coffee` 70, no unit | coffee 3 gal → `5 gal cambro` 1; `hot-cups` 120 (cup base 70) | AC-3 |
| GEN-6 | guest_count 70; `Fresh-brewed coffee` 70 + `Lemonade` 30, no units | cambros for coffee 3 gal and lemonade 1 gal; `cold-cups` 120 | AC-3 |
| GEN-7 | `Iced water` 5 `Gallons` | `5 gal cambro` 1, `Drip trays` 1 | AC-2, AC-3 |
| GEN-17 | guest_count 50; `Oatmilk` 2 `Each` | Beverages lines == `calculate_bev_item("everything", [DrinkRequest("Oatmilk", 2, "each")], 50).lines` (today: `Oatmilk` 2, `Trash bucket` check, `Cocktail napkins` check); not in Check by hand | AC-2, AC-3 |
| GEN-8 | `Lemonade` 2 `Tray` | Check by hand, reason mentions the unit; no beverage line for it | AC-2 |
| GEN-9 | `Breakfast muffins` 6 Dozen + `Mystery stew` 3 Each | utensils for the muffins only; Mystery stew in Check by hand | AC-2, AC-3 |
| GEN-10 | `Breakfast muffins` 6 `Crates` + `Freshly cut fruit platter` 70 | the muffins in Check by hand with the tool's reason; utensils counted for the fruit platter | AC-2 |
| GEN-11 | event_type "Hot Breakfast" / "Deli Lunch" / "Plated Dinner" / "Evening Reception" | napkin line `cocktail napkins` / `dinner napkins` / `dinner napkins` / `cocktail napkins`, count = forks | AC-4 |
| GEN-12 | event_type None / "Brunch" | no napkin line; one note mentioning "meal" | AC-4 |
| GEN-13 | guest_count 15 (and other guest counts) | each of the five Food Items counts = `calculate_food_item(item, guests=G).count`; the napkin line's count = `calculate_food_item("forks", guests=G).count` (forks specifically, not another item) | AC-3, AC-4 |
| GEN-14 | food lines only (no drinks), tables 3 | Beverages empty; Always black napkins 0; black linens 7, purple napkins 6 | AC-5, AC-7 |
| GEN-15 | `lines` empty / only unknown lines | no exception; four boxes in `BOX_NAMES` order; Check by hand as expected | AC-7 |
| GEN-16 | Appendix A plus `Hot chocolate` 70 (no unit) | Hot chocolate in Check by hand; Beverages as GEN-1 | AC-2 |

### 6.3 FMT (formatter and CLI)
| ID | Input | Expected | Covers |
|---|---|---|---|
| FMT-1 | GEN-1's sheet | starts with the six header lines of §4.4; contains `- 5 gal cambro: 5`, `- Trash bucket: check`, `- black linens: 11`; box titles in `BOX_NAMES` order; no `Check by hand` | AC-8 |
| FMT-2 | GEN-2's sheet | contains `- black linens: ?` and a `  Note: ` line mentioning tables | AC-8 |
| FMT-3 | GEN-9's sheet | ends with a `Check by hand` section with `- Mystery stew, 3 Each: ...` | AC-8 |
| FMT-4 | qty `Fraction(3, 2)` in Check by hand; contract None | `1.5`; `BEO #: ` with nothing after it | AC-8 |
| FMT-5 | CLI on an Appendix A file | exit 0; stdout == `format_pull_sheet(generate_pull_sheet(read_beo(...)))` + newline; stderr empty | AC-9 |
| FMT-6 | CLI on a missing file / invalid JSON / `guest_count` 0 | exit 1; stderr starts `error: `; stdout empty | AC-9 |
| FMT-7 | fresh process: import `blc.sheet_generator`, then generate GEN-1 | no forbidden module loaded | AC-10 |

## Appendix A: the example BEO (`data/pull_sheet/beo_examples/IMG_1512.jpg` front, `IMG_1513.jpg` back)
```json
{
  "guest_count": 70, "event_type": "Hot Breakfast", "tables": 5,
  "contract": "00014068", "event_date": "2026-11-17", "start_time": "6:15 am",
  "location": "Health Sciences Building BB-1136",
  "lines": [
    {"description": "Organic, cage-free eggs scrambled with cheddar cheese", "qty": 70, "unit": "Each"},
    {"description": "Chicken-apple sausage links", "qty": 70, "unit": "Each"},
    {"description": "Roasted breakfast potatoes", "qty": 70, "unit": "Each"},
    {"description": "Breakfast muffins", "qty": 6, "unit": "Dozen"},
    {"description": "~Additional Items~", "qty": 0, "unit": null},
    {"description": "Cascade Breakfast", "qty": 70, "unit": "Packages"},
    {"description": "Butter croissants served with raspberry preserves", "qty": 70, "unit": null},
    {"description": "Freshly cut fruit platter", "qty": 70, "unit": null},
    {"description": "Creamy Greek yogurt w/ honey and granola", "qty": 70, "unit": null},
    {"description": "~Beverages~", "qty": 0, "unit": null},
    {"description": "Coffee, decaf, tea, iced water & juice", "qty": 70, "unit": null},
    {"description": "Orange juice", "qty": 70, "unit": null}
  ]
}
```
`tables` (5) and `location` come from the back page's Special Instructions: "Client is responsible for securing (5)-6ft tables … Bay Laurel will provide complimentary linen for these tables." Merging the two pages into one JSON is the job of the later photo step, not this spec.
