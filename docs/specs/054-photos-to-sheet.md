# Spec 054: Photos to pull sheet in one step

- **Status:** done
- **Closed** (2026-12-05): every AC met. 84 tests in `backend/tests/photo_sheet/` and the full unit suite passed (4380 passed, 3 skipped, 0 failed). The planner checked AC-7. The first implementation created missing folders, which led to Revision 1 (the user chose an error). A real run on IMG_1530/1531 made a correct sheet except linen read as "white" where the BEO names no colour. That is the spec 053 known limit, now seen on a second BEO; the check block shows it.
- **Date:** 2026-12-05
- **Revised** (2026-12-05): Revision 1. §3.1 states that a missing output folder is an error (the user's choice) and that no file is left behind when a write fails.

## 1. Goal
Today a BEO becomes a pull sheet in two commands: `read_beo_photos.py` (spec 052) and then `generate_pull_sheet.py` (spec 051). A person can check the JSON in between. This spec adds one shared function and one command that go from photos straight to the sheet. They reuse those steps and add no new reading or counting.

The JSON check disappears, so two things replace it:
- **A "please check" block** at the top of the sheet lists the values the sheet depends on most (guests, tables, linen, event type), so staff compare four values with the paper instead of reading JSON.
- **Lines the model could not read** go to a "Could not read from the photo" section, and the rest of the sheet is still made. Nothing is guessed.

The function is meant to be reused later by the web page (a later spec).

## 2. Out of scope
- The web page, the API and photo upload. HEIC support.
- Changes to the reading (spec 052), the sheet (specs 051 and 053) or any tool.
- New evals. The spec 052 photo eval already compares the sheets made from the photos.
- Retrying the model, or editing values interactively.

## 3. Interface contract
New package `backend/src/blc/photo_sheet/`. Everything is importable as `from blc.photo_sheet import ...`.

```python
CHECK_TITLE: str = "Read from the photo, please check:"
UNREAD_TITLE: str = "Could not read from the photo"
NO_SHEET_TITLE: str = "No pull sheet:"

@dataclass(frozen=True)
class UnreadLine:
    number: int                 # 1-based position in the BEO's lines (draft.data["lines"])
    description: str | None     # None when the description could not be read
    qty: object | None          # the model's value; None when it could not be read
    unit: str | None

@dataclass(frozen=True)
class PhotoSheet:
    draft: BeoDraft                       # spec 052, unchanged
    sheet: PullSheet | None               # None when no sheet could be made
    unread_lines: tuple[UnreadLine, ...]  # in BEO order
    problem: str | None                   # set exactly when sheet is None; names the field

def photos_to_pull_sheet(photos: Sequence[Photo], llm: BaseChatModel) -> PhotoSheet:
    """Reads the photos with read_beo_photos, then makes the sheet. Raises what
    read_beo_photos raises (ValueError for the photo count, VisionError). Never raises
    BeoFormatError: that becomes `problem`."""

def format_photo_sheet(result: PhotoSheet) -> str:
    """The check block, then format_pull_sheet(result.sheet) or the no-sheet line,
    then the unread lines (§4.2)."""
```

### 3.1 CLI `backend/scripts/photos_to_sheet.py`
```
photos_to_sheet.py PHOTO [PHOTO ...] [-o SHEET] [--json BEO_JSON]
main(argv: list[str] | None = None) -> int
```
- Loads `.env` like `read_beo_photos.py`. It re-exports `build_vision_model` and calls it by that module-level name, so tests can replace `photos_to_sheet.build_vision_model`.
- Writes `format_photo_sheet(result)` plus a newline to `SHEET`, or to stdout without `-o`.
- Writes the draft JSON (`json.dumps(result.draft.data, indent=2)` plus a newline) to `BEO_JSON` if given. Otherwise, when `-o SHEET` is given, it writes it next to the sheet as `SHEET` with the suffix `.json` (`sheet.txt` → `sheet.json`). Without `-o` or `--json`, no JSON file is written. When the sheet path itself ends in `.json` and no `--json` is given, nothing extra is written.
- **Exit 0:** a sheet with no unread lines.
- **Exit 2:** a sheet with unread lines, or no sheet. Everything is still written, and stderr gets one line: `needs checking: <n> unread line(s)` or `needs checking: no pull sheet (<problem>)`.
- **Exit 1:** the same errors as `read_beo_photos.py` (photo, photo count, model, API key, writing a file). stderr gets one `error: ` line, nothing goes to stdout, and no file is created.
- **Folders are not created.** A `-o` or `--json` path whose folder does not exist is a write error (exit 1), as in `read_beo_photos.py`. If one of the two files cannot be written, neither is left on disk. (CLI-2's `out/` folder exists before the run.)

## 4. Inputs and outputs

### 4.1 From draft to sheet
- **Unread lines:** each line of `draft.data["lines"]` whose description or qty path is in `draft.unreadable` becomes an `UnreadLine`. It is left out of the order the sheet is made from. All other lines, and all other fields, are used as they are.
- **`guest_count` unreadable:** no sheet. `problem` is `"guest_count could not be read"`, and `unread_lines` still lists any unread lines.
- **`read_beo` raises `BeoFormatError`** on what is left (e.g. `tables` -1): no sheet, and `problem` is the error's message, which names the field.
- **Otherwise:** `sheet = generate_pull_sheet(read_beo(<data without the unread lines>))`.

### 4.2 `format_photo_sheet` text
```
Read from the photo, please check:
- Guests: 70
- Tables: 5
- Linen: not stated (black)
- Event type: Hot Breakfast

Pull sheet
BEO #: 00014068
...

Could not read from the photo
- line 4: Fresh fruit platter, qty ?, Each
- line 7: ?, 5 Dozen
```
- **Check block:** always first, with these four lines in this order. The values come from `draft.data`. A `null` shows as `?`, except linen: `null` shows `not stated (black)`, and `"white"`/`"black"` show as they are.
- **Then the sheet:** exactly `format_pull_sheet(result.sheet)`. With no sheet, the line is `No pull sheet: <problem>` instead.
- **Unread section:** present only when there are unread lines. One line per `UnreadLine`: `- line <number>: <description or ?>, <qty or "qty ?">, <unit>`. The unit part is left out when `unit` is null.
- Sections are separated by one blank line.

## 5. Acceptance criteria
- **AC-1:** With a model reply that has nothing unread, `photos_to_pull_sheet` returns `sheet == generate_pull_sheet(read_beo(draft.data))`, `unread_lines == ()` and `problem is None`. The model is called once.
- **AC-2:** Unread lines follow §4.1. They are listed in BEO order with their 1-based number, they are absent from every box and from Check by hand, and the other lines are counted as usual.
- **AC-3:** An unreadable `guest_count`, or a `BeoFormatError`, gives `sheet` None and a `problem` naming the field (§4.1). The function does not raise.
- **AC-4:** Errors from reading the photos (`ValueError` for the photo count, `VisionError`) propagate unchanged.
- **AC-5:** `format_photo_sheet` follows §4.2 exactly. That covers the check block's values (including `?` and the linen wording), the sheet text, the no-sheet line, and the unread section and when it appears.
- **AC-6:** The CLI follows §3.1: exit codes 0, 2 and 1; stdout or `-o`; the JSON file rule; the stderr line; no files and no stdout on exit 1.
- **AC-7** *(manual)*: Only the new package, the new entry point and new tests change. The package holds no reading or counting rules of its own: it only calls specs 051, 052 and 053's functions.
- **AC-8:** The full unit suite passes. Every test uses a scripted fake model and needs no key or network.

## 6. Test cases
Fake model replies are `record_beo` tool calls, built as in spec 052's tests. "A.1" means spec 051's Appendix A JSON (spec 052 A.1) used as the model's reply.

### 6.1 FLOW (`photos_to_pull_sheet`)
| ID | Fake reply | Expected | Covers |
|---|---|---|---|
| FLOW-1 | A.1 | sheet equals `generate_pull_sheet(read_beo(A.1))`; no unread lines; `problem` None; one model call | AC-1 |
| FLOW-2 | A.1 with line 4 (`Breakfast muffins`) qty null | `unread_lines` == (`UnreadLine(4, "Breakfast muffins", None, "Dozen")`,); Serving Utensils equal to the sheet of A.1 without that line; not in Check by hand | AC-2 |
| FLOW-3 | A.1 with line 2 description null, and line 11 qty null | two `UnreadLine`s, numbers 2 and 11, in that order | AC-2 |
| FLOW-4 | A.1 with every non-section line's qty null | sheet made; Beverages and Serving Utensils empty; Food Items and Always still there | AC-2 |
| FLOW-5 | A.1 with `guest_count` null | sheet None; `problem` contains `guest_count` | AC-3 |
| FLOW-6 | A.1 with `guest_count` null and line 4 qty null | sheet None; one unread line | AC-3 |
| FLOW-7 | A.1 with `tables` -1 | sheet None; `problem` contains `tables` | AC-3 |
| FLOW-8 | 0 photos; fake raises; reply without a `record_beo` call | `ValueError`; `VisionError`; `VisionError` | AC-4 |

### 6.2 FMT (`format_photo_sheet`)
| ID | Result | Expected | Covers |
|---|---|---|---|
| FMT-1 | FLOW-1's | starts with `CHECK_TITLE` then `- Guests: 70`, `- Tables: 5`, `- Linen: not stated (black)`, `- Event type: Hot Breakfast`; then one blank line and exactly `format_pull_sheet(sheet)`; no `UNREAD_TITLE` | AC-5 |
| FMT-2 | FLOW-1 with `linen` "white" | `- Linen: white` | AC-5 |
| FMT-3 | `tables` null, `event_type` null | `- Tables: ?`, `- Event type: ?` | AC-5 |
| FMT-4 | FLOW-2's | ends with `UNREAD_TITLE` and `- line 4: Breakfast muffins, qty ?, Dozen` | AC-5 |
| FMT-5 | FLOW-3's | `- line 2: ?, 70, Each` (A.1 line 2's qty and unit), then the line 11 line | AC-5 |
| FMT-6 | unread line with unit null | no trailing `, ` part for the unit | AC-5 |
| FMT-7 | FLOW-5's | check block with `- Guests: ?`; then `No pull sheet: ` and the problem; no `Pull sheet` header | AC-5 |

### 6.3 CLI
| ID | Input | Expected | Covers |
|---|---|---|---|
| CLI-1 | 2 photos, reply A.1, no options | exit 0; stdout == `format_photo_sheet(...)` + newline; stderr empty; no file written | AC-6 |
| CLI-2 | same with `-o out/sheet.txt` | exit 0; sheet file; `out/sheet.json` holds the draft JSON; stdout empty | AC-6 |
| CLI-3 | `-o sheet.txt --json beo.json` | JSON in `beo.json`, no `sheet.json` | AC-6 |
| CLI-4 | `--json beo.json`, no `-o` | sheet on stdout; JSON in `beo.json` | AC-6 |
| CLI-5 | reply FLOW-2 | exit 2; sheet written; stderr `needs checking: 1 unread line(s)` | AC-6 |
| CLI-6 | reply FLOW-5 with `-o sheet.txt` | exit 2; sheet file has the no-sheet text; `sheet.json` written; stderr starts `needs checking: no pull sheet` | AC-6 |
| CLI-7 | missing photo; `.heic`; 7 photos; fake raises; missing key (builder raises `MissingApiKeyError`) | exit 1; one `error: ` line; stdout empty; no sheet or JSON file | AC-6 |
