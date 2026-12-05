# Spec 052: BEO photo reader (photos → BEO JSON)

- **Status:** done
- **Closed** (2026-12-04): every AC met. 103 unit tests and 2 eval tests passed; the full unit suite passed (4110 passed, 3 skipped, 0 failed). Real Haiku eval: 5 of 5 BEOs pass, 0 wrong numbers (run twice). AC-11 checked by the planner. The first test audit failed (no golden files, EVAL-2 pairing undefined) and led to Revision 1; the planner wrote `evals/beo_photos/` with the user's approval.
- **Date:** 2026-12-04
- **Revised** (2026-12-04): Revision 1 after the test audit. The planner wrote `evals/beo_photos/` from Appendix A (user's choice; agents may not write `evals/`). §4.3 gives the EVAL-2 line pairing. §4.2 covers missing line keys, a null `lines` and section rows with a number. §3.1 says how the CLI gets its model.

## 1. Goal
The end goal: a user photographs a BEO and gets a pull sheet. Spec 051 built the second half (BEO JSON → pull sheet). This spec builds the first half: a vision model (Claude Haiku) reads the photos of one BEO, usually its front and back pages, and writes the BEO JSON that spec 051's `read_beo` accepts.

The two steps stay separate commands, so a person can look at the JSON and fix it before the sheet is made:
```
read_beo_photos.py IMG_1512.jpg IMG_1513.jpg -o beo.json
generate_pull_sheet.py beo.json
```
A value the model cannot read is left `null` and reported, never guessed. An eval on 5 real BEOs, checked by a person, measures whether Haiku is good enough.

## 2. Out of scope
- One command from photos to sheet, the chatbot, and the web page. These are left for later.
- Changes to `blc.sheet_generator` (spec 051) or its `BeoOrder`. That includes linen colour: "complimentary **white** linen" (IMG_1518) is still read as `tables` only.
- Several BEOs in one call ("BEO Series 1 of 2" is not joined across contracts). Any Special Instructions other than the table count.
- HEIC photos (the iPhone default), resizing, rotating or cropping photos. Photos are sent as they are.
- A second provider (Gemini) and retries.

## 3. Interface contract
New package `backend/src/blc/beo_vision/`. Everything is importable as `from blc.beo_vision import ...`. It may import `blc.sheet_generator`.

```python
VISION_MODEL: str = "claude-haiku-4-5"
BEO_TOOL_NAME: str = "record_beo"
MAX_PHOTOS: int = 6
MAX_PHOTO_BYTES: int = 5 * 1024 * 1024
PHOTO_TYPES: dict[str, str] = {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png", ".webp": "image/webp"}

class PhotoError(ValueError):
    """A photo can't be used. The message names the file."""

class VisionError(RuntimeError):
    """The model call failed, or the reply had no usable record_beo call."""

@dataclass(frozen=True)
class Photo:
    name: str          # file name, used in messages
    data: bytes
    media_type: str    # one of PHOTO_TYPES' values

@dataclass(frozen=True)
class BeoDraft:
    data: dict[str, object]       # JSON-ready; spec 051 §4.1 shape; key order: §4.2
    unreadable: tuple[str, ...]   # paths of required values left null, e.g. "guest_count", "lines[3].qty"

def load_photo(path: str | Path) -> Photo:
    """Reads one file. Raises PhotoError: missing or unreadable file, a suffix not in
    PHOTO_TYPES (case-insensitive; the message says to export as JPEG for .heic),
    an empty file, or more than MAX_PHOTO_BYTES bytes."""

def read_beo_photos(photos: Sequence[Photo], llm: BaseChatModel) -> BeoDraft:
    """One BEO, its pages in order. Raises ValueError for 0 or more than MAX_PHOTOS photos,
    before any model call. Raises VisionError if llm raises, or the reply has no tool
    call named BEO_TOOL_NAME, or that call's arguments are not an object."""

def build_vision_model() -> BaseChatModel:
    """Claude VISION_MODEL, temperature 0. Raises blc.llm.MissingApiKeyError when
    ANTHROPIC_API_KEY is unset or blank. No network call."""
```
`read_beo_photos` calls `llm.bind_tools(...)` once, with one tool named `BEO_TOOL_NAME` and `tool_choice=BEO_TOOL_NAME`, and invokes the bound model once. The invoked messages carry every photo's bytes, base64-encoded, in photo order. The tool's input schema and the prompt wording are the developer's.

### 3.1 CLI `backend/scripts/read_beo_photos.py`
```
read_beo_photos.py PHOTO [PHOTO ...] [-o OUT]
main(argv: list[str] | None = None) -> int
```
- Loads `.env` like `chat.py`. Re-exports `build_vision_model` and calls it by that module-level name, so tests can replace `read_beo_photos.build_vision_model`.
- `-o OUT` may come before or after the photos. Photos go to the model in command-line order.
- Writes `json.dumps(draft.data, indent=2)` plus a newline to `OUT`, or to stdout without `-o`.
- **Exit 0:** nothing unreadable.
- **Exit 2:** the JSON is still written, and stderr gets one line `could not read: <path>, <path>, ...` (paths in `unreadable` order).
- **Exit 1:** `PhotoError`, the `ValueError` for photo count, `VisionError`, `MissingApiKeyError` or an error writing `OUT`. stderr gets one line starting `error: `; nothing goes to stdout and `OUT` is not created.

## 4. Inputs and outputs

### 4.1 What the model fills in
The fields of spec 051 §4.1. Any value may be `null`. The prompt asks for: the guest count (the Guaranteed Count when it differs from the Guest Count), the event type, the contract number, the event date as `YYYY-MM-DD`, the start time as printed (e.g. `"9:30 am"`), the location as `"<Building>, <Room>"`, the table count from the Special Instructions ("(3)-6ft tables" → 3), and every row of the Menu Selections table in order. The table may continue onto the next page (IMG_1518). Faint text showing through from the next sheet is not part of the page.

### 4.2 `BeoDraft.data`
- **Keys, in this order:** `guest_count`, `event_type`, `tables`, `contract`, `event_date`, `start_time`, `location`, `lines`. Each line has `description`, `qty`, `unit`. Keys the model adds are dropped. A missing key becomes `null`; a missing or `null` `lines` becomes `[]`. A missing line key becomes `null` (so a missing `description` or `qty` is unreadable).
- **Section rows:** a line whose description is `~` or starts and ends with `~` (e.g. `~Beverages~`) and whose `qty` is `null` gets `qty` 0. It is not unreadable. A section row with a number keeps that number.
- **Numbers:** a whole-number float becomes an int (`70.0` → `70`). A numeric string stays as the model gave it (spec 051's `read_beo` accepts it).
- **`unreadable`:** the paths of `guest_count`, and of every `lines[i].description` and `lines[i].qty` that is `null`, in this order: `guest_count` first, then by line index, description before qty. `tables` and the header strings may be `null` without being unreadable (spec 051 handles them).
- When `unreadable` is empty, `blc.sheet_generator.read_beo(draft.data)` does not raise for any reply whose values have the right types.

### 4.3 Eval golden set
`evals/beo_photos/` holds one JSON file per BEO: `{"photos": ["IMG_1512.jpg", "IMG_1513.jpg"], "expected": {...}}`. The photos are in `data/pull_sheet/beo_examples/`, which is gitignored, so the eval skips when a photo is missing. The expected values are in Appendix A, checked against the paper by the user.

A BEO **passes** when, after `read_beo` on both the model's JSON and the expected JSON:
- `guest_count` and `tables` are equal, and `event_type` is equal ignoring case;
- the lines (qty-0 lines dropped by `read_beo`) have the same count and order, each with an equal `qty` and an equal `unit` ignoring case (`None` = `None`), and a description that matches closely (`difflib.SequenceMatcher` ratio ≥ 0.9 after lower-casing and collapsing whitespace);
- `generate_pull_sheet` gives equal `boxes` for both.

**EVAL-2 line pairing:** each expected line (after `read_beo`) is paired with the unpaired model line whose description matches best, if that ratio is ≥ 0.9. A pair is a **wrong number** when the model's `qty` is not null and differs from the expected `qty`. Unpaired lines are not counted for EVAL-2 (they already fail EVAL-1).

## 5. Acceptance criteria
- **AC-1:** `load_photo` follows §3: a `Photo` with the file name, bytes and media type for each `PHOTO_TYPES` suffix in any case; `PhotoError` naming the file for each listed problem. `.heic` gives a message containing "JPEG".
- **AC-2:** `read_beo_photos` raises `ValueError` for 0 or `MAX_PHOTOS + 1` photos without calling the model.
- **AC-3:** The model is bound once with a single tool named `BEO_TOOL_NAME` and `tool_choice=BEO_TOOL_NAME`, invoked once, and the invoked messages contain each photo's base64 bytes in photo order.
- **AC-4:** `BeoDraft.data` follows §4.2: key order, extra keys dropped, missing keys become null, section rows get qty 0, whole floats become ints.
- **AC-5:** `unreadable` follows §4.2, and when it is empty `read_beo(draft.data)` succeeds.
- **AC-6:** `VisionError` when the model raises, replies with no tool call, calls another tool name, or gives non-object arguments.
- **AC-7:** The CLI follows §3.1 (exit codes 0, 2 and 1, stdout or `-o`, the stderr line, no `OUT` file on exit 1). With a scripted fake model, `generate_pull_sheet.py` on the exit-0 output prints a sheet.
- **AC-8:** `build_vision_model()` uses `VISION_MODEL` at temperature 0 and raises `MissingApiKeyError` without the key; importing `blc.beo_vision` makes no network call and reads no file.
- **AC-9** *(eval)*: On the 5 BEOs of Appendix A with the real Haiku, at least 4 pass (§4.3). The report lists, for each BEO, every field that differs.
- **AC-10** *(eval)*: On the same 5 BEOs, no line's `qty` is a number different from the expected one. A misread must come back `null` (unreadable), not as a wrong number. Reported, with a threshold of 0 wrong numbers.
- **AC-11** *(manual)*: Only the new package, the new entry point, new tests and `evals/beo_photos/` change. Modules split by job per `CLAUDE.md`; file reading only in `load_photo` and the CLI.
- **AC-12:** The full unit suite passes. Unit tests use a scripted fake chat model and need no key or network.

## 6. Test cases
Unit rows use small byte strings as photos and a scripted fake chat model that records `bind_tools` and `invoke` arguments and returns a fixed `AIMessage` with `tool_calls`.

### 6.1 PHOTO (`load_photo`, photo count)
| ID | Input | Expected | Covers |
|---|---|---|---|
| PHOTO-1 | `a.jpg`, `b.JPEG`, `c.png`, `d.webp` with bytes | `Photo` with name, same bytes, media types `image/jpeg`, `image/jpeg`, `image/png`, `image/webp` | AC-1 |
| PHOTO-2 | missing file; a directory | `PhotoError` naming the path | AC-1 |
| PHOTO-3 | `x.heic`; `x.gif`; `x.txt` | `PhotoError`; the `.heic` message contains "JPEG" | AC-1 |
| PHOTO-4 | empty `a.jpg`; `MAX_PHOTO_BYTES + 1` bytes; exactly `MAX_PHOTO_BYTES` | error; error; loads | AC-1 |
| PHOTO-5 | `read_beo_photos([], fake)`; `MAX_PHOTOS + 1` photos; `MAX_PHOTOS` photos | `ValueError` and no model call; same; one call | AC-2 |

### 6.2 CALL (model call)
| ID | Input | Expected | Covers |
|---|---|---|---|
| CALL-1 | 2 photos, fake reply with a full record | one `bind_tools` with one tool named `record_beo` and `tool_choice="record_beo"`; one invoke | AC-3 |
| CALL-2 | photos with bytes `b"front"`, `b"back"` | base64 of both in the invoked messages, front before back | AC-3 |
| CALL-3 | fake raises; reply text only; reply calls `other_tool`; `record_beo` with args `[1]` | `VisionError` each | AC-6 |

### 6.3 DRAFT (`BeoDraft`)
| ID | Fake `record_beo` arguments | Expected | Covers |
|---|---|---|---|
| DRAFT-1 | Appendix A's 1512 expected JSON, keys shuffled | `data` equal to it with §4.2 key order; `unreadable` `()`; `read_beo(data)` succeeds | AC-4, AC-5 |
| DRAFT-2 | adds `"customer": "X"` and a line key `"price": 1` | both dropped | AC-4 |
| DRAFT-3 | no `tables`, no `location`, no `lines` | those keys present as `null`, `null`, `[]` | AC-4 |
| DRAFT-4 | lines `~Beverages~` qty null, `~` qty null, `Coffee` qty null | qty 0, 0, null; `unreadable` `("lines[2].qty",)` | AC-4, AC-5 |
| DRAFT-5 | `guest_count` null; line 1 description null; line 1 qty null | `unreadable` `("guest_count", "lines[1].description", "lines[1].qty")` | AC-5 |
| DRAFT-6 | `guest_count` 70.0; qty 3.0; qty 1.5 | 70; 3; 1.5 (all numbers) | AC-4 |
| DRAFT-7 | `tables` null, `event_type` null | `unreadable` `()`; `read_beo` succeeds | AC-5 |
| DRAFT-8 | `lines` null; a line `{"description": "Coffee"}`; `~Extras~` qty 2 | `lines` `[]`; that line's qty and unit null, `unreadable` has its qty path; `~Extras~` keeps 2 | AC-4, AC-5 |

### 6.4 CLI
| ID | Input | Expected | Covers |
|---|---|---|---|
| CLI-1 | 2 photos, fake reply complete, no `-o` | exit 0; stdout is the JSON + newline; stderr empty | AC-7 |
| CLI-2 | same with `-o out.json` | exit 0; file holds the JSON; stdout empty | AC-7 |
| CLI-3 | fake reply with `guest_count` null | exit 2; JSON written; stderr `could not read: guest_count` | AC-7 |
| CLI-4 | missing photo; `.heic`; 7 photos; fake raises; no API key | exit 1; stderr starts `error: `; stdout empty; no `-o` file | AC-7, AC-8 |
| CLI-5 | CLI-2's file through `generate_pull_sheet.py` | exit 0 and a sheet | AC-7 |
| CLI-6 | import `blc.beo_vision`; `build_vision_model()` with the key unset or blank | no network and no file read on import; `MissingApiKeyError` | AC-8 |

### 6.5 EVAL (real Haiku; `@pytest.mark.eval`; skip without the key or the photos)
| ID | Input | Expected | Covers |
|---|---|---|---|
| EVAL-1 | the 5 BEOs of Appendix A | ≥ 4 pass (§4.3); per-BEO differences reported | AC-9 |
| EVAL-2 | same run | 0 wrong numbers under the §4.3 pairing; count reported | AC-10 |

## Appendix A: golden set (drafted by the planner from the photos; approved by the user with the spec on 2026-12-04)
Qty-0 lines are written as on the paper; `read_beo` drops them. A blank Qty cell on a section row is written as 0.

**A.1 `00014068`, photos `IMG_1512.jpg`, `IMG_1513.jpg`:** spec 051 Appendix A, with `"start_time": "6:15 am"`. Back page shows text through from the next sheet.

**A.2 `00013917`, photos `IMG_1517.jpg`, `IMG_1518.jpg`.** The menu table continues on the back page; the linen is white.
```json
{"guest_count": 100, "event_type": "Cold Lunch", "tables": 4, "contract": "00013917",
 "event_date": "2026-11-17", "start_time": "11:30 am", "location": "Husky Union Building, HUB 334",
 "lines": [
  {"description": "*Allergen present: Vegan, Gluten Free, Dairy-free, Celiac, Peanuts, Shellfish, Barley. NO Fish, NO Pork.", "qty": 0, "unit": null},
  {"description": "Specialty sandwich", "qty": 10, "unit": "Each"},
  {"description": "Individual gluten free/vegan cookie", "qty": 10, "unit": "Each"},
  {"description": "~", "qty": 0, "unit": null},
  {"description": "Medium market fresh fruit tray: cantaloupe, grapes, honeydew, pineapple, seedless watermelon, and a variety of seasonally available selections", "qty": 1, "unit": "Each"},
  {"description": "Large market fresh fruit tray: cantaloupe, grapes, honeydew, pineapple, seedless watermelon, and a variety of seasonally available selections", "qty": 1, "unit": "Each"},
  {"description": "Classic deli sandwiches prepared on sliced deli whole wheat, sourdough, and rye breads with lettuce, tomato, cheese, Dijon mustard and mayonnaise on the side. Our selection includes turkey, roast beef, ham, and vegetarian.", "qty": 50, "unit": "Each"},
  {"description": "Husky wrap platter: a selection of sandwich wraps with leaf lettuce, tomato, and appropriate spread on spinach, tomato, and garlic herb tortillas. Our selection includes turkey, roast beef, ham, and vegetarian.", "qty": 50, "unit": "Each"},
  {"description": "Quinoa-chickpea tabbouleh salad with cucumber, tomato, red onion, parsley, lemon juice, and olive oil on a bed of romaine lettuce. (VG,GF) 15-20 entrée-sized or 30-40 side portions", "qty": 3, "unit": "Each"},
  {"description": "~Desserts~", "qty": 0, "unit": null},
  {"description": "Chocolate brownies (petite)", "qty": 4, "unit": "Dozen"},
  {"description": "House baked cookie assortment", "qty": 5, "unit": "Dozen"},
  {"description": "~Beverages~", "qty": 0, "unit": null},
  {"description": "Iced tea with lemon wedges", "qty": 5, "unit": "Gallon"},
  {"description": "Iced water", "qty": 4, "unit": "Gallon"}
 ]}
```

**A.3 `00012457`, photos `IMG_1522.jpg`, `IMG_1523.jpg`.** Section rows have a blank Qty.
```json
{"guest_count": 55, "event_type": "AM Break", "tables": 3, "contract": "00012457",
 "event_date": "2026-11-18", "start_time": "9:00 am", "location": "UW Tower, UW Tower 4th Floor Mezzanine",
 "lines": [
  {"description": "*Allergen present: (3) gluten, (1) hazelnuts & pinenuts, (1) cilantro, (2) vegan pref.", "qty": 0, "unit": null},
  {"description": "Whole fresh fruit", "qty": 3, "unit": "Dozen"},
  {"description": "Assorted flavored Greek yogurts", "qty": 38, "unit": "Each"},
  {"description": "~", "qty": 0, "unit": null},
  {"description": "Gluten free vegan pastry", "qty": 8, "unit": "Each"},
  {"description": "Fruit danish assortment", "qty": 2, "unit": "Dozen"},
  {"description": "Assorted bagels with cream cheese", "qty": 2, "unit": "Dozen"},
  {"description": "Plant-based herb cream cheese", "qty": 1, "unit": "Each"},
  {"description": "~Beverages~", "qty": 0, "unit": null},
  {"description": "Fresh-brewed coffee", "qty": 3, "unit": "Gallon"},
  {"description": "Fresh-brewed decaffeinated coffee", "qty": 1, "unit": "Gallon"},
  {"description": "Hot water with an assortment of black, green, and herbal tea bags", "qty": 1, "unit": "Gallon"},
  {"description": "Iced water", "qty": 3, "unit": "Gallon"}
 ]}
```

**A.4 `00012468`, photos `IMG_1527.jpg`, `IMG_1528.jpg`.** The back page shows another BEO's menu faintly through the paper.
```json
{"guest_count": 100, "event_type": "AM Break", "tables": 3, "contract": "00012468",
 "event_date": "2026-11-19", "start_time": "9:45 am", "location": "UW Tower, UW Tower 4th Floor Mezzanine",
 "lines": [
  {"description": "*Allergen present: (3) gluten, (1) hazelnuts & pinenuts, (1) cilantro, (2) vegan pref.", "qty": 0, "unit": null},
  {"description": "Vegan Yogurt - coconut vanilla", "qty": 17, "unit": "Each"},
  {"description": "Creamy 100% natural Greek-style yogurt with nutty granola, fresh berries, and honey on the side", "qty": 68, "unit": "Each"},
  {"description": "Gluten free vegan pastry", "qty": 8, "unit": "Each"},
  {"description": "Breakfast muffins", "qty": 5, "unit": "Dozen"},
  {"description": "Trail mix", "qty": 60, "unit": "Bags"},
  {"description": "White cheddar popcorn (bags)", "qty": 5, "unit": "Dozen"},
  {"description": "~Beverages~", "qty": 0, "unit": null},
  {"description": "Fresh-brewed coffee", "qty": 4, "unit": "Gallon"},
  {"description": "Fresh-brewed decaffeinated coffee", "qty": 1, "unit": "Gallon"},
  {"description": "Hot water with an assortment of black, green, and herbal tea bags", "qty": 2, "unit": "Gallon"},
  {"description": "Iced water", "qty": 3, "unit": "Gallon"}
 ]}
```

**A.5 `00013810`, photos `IMG_1530.jpg`, `IMG_1531.jpg`.** The table count is at the top of the back page; the back page shows another BEO's menu faintly.
```json
{"guest_count": 100, "event_type": "Cold Breakfast", "tables": 3, "contract": "00013810",
 "event_date": "2026-11-20", "start_time": "9:30 am", "location": "Allen Library, Allen Peterson Room",
 "lines": [
  {"description": "*Allergen present: Gluten Free, Vegan", "qty": 0, "unit": null},
  {"description": "Gluten free vegan pastry", "qty": 20, "unit": "Each"},
  {"description": "~", "qty": 0, "unit": null},
  {"description": "Butter croissants served with raspberry preserves", "qty": 3, "unit": "Dozen"},
  {"description": "Assorted bagels with cream cheese", "qty": 4, "unit": "Dozen"},
  {"description": "Medium market fresh fruit tray: cantaloupe, grapes, honeydew, pineapple, seedless watermelon, and a variety of seasonally available selections", "qty": 2, "unit": "Each"},
  {"description": "~Beverages~", "qty": 0, "unit": null},
  {"description": "Fresh-brewed coffee", "qty": 5, "unit": "Gallon"},
  {"description": "Hot water with an assortment of black, green, and herbal tea bags", "qty": 2, "unit": "Gallon"}
 ]}
```
