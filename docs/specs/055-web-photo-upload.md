# Spec 055: BEO photo upload on the web page

- **Status:** done
- **Closed** (2026-12-05): every AC met. 66 tests in `backend/tests/web_photo_upload/` pass, and the full unit suite passed (4446 passed, 3 skipped, 0 failed). The integration test (AC-7) passed with real Haiku on IMG_1512 + IMG_1513. The planner checked AC-9 by reading the diff: only `blc/web/` (new `photo_request.py` and `sheet_maker.py`), `scripts/web.py`, `frontend/` and new tests changed, with no new dependency. The user checked AC-8 in the browser ("It works!"). Notes for later: `app.js` is now 436 lines (guideline about 250), and the WIRE tests reach into chat startup internals rather than patching `chat.start_stack`.
- **Date:** 2026-12-05

## 1. Goal
Staff can make a pull sheet from the web chat page. A camera button next to the message box lets them pick 1 to 6 photos of one BEO. The page shrinks each photo to a JPEG and sends it. Laurel replies in the chat with the pull sheet: the "please check" block, the sheet, and any lines it could not read. The server uses spec 054's `photos_to_pull_sheet` unchanged, so the page and the command always give the same sheet. The chatbot planner is not involved.

## 2. Out of scope
- The linen misread (spec 053's known limit): the page shows whatever the check block says.
- Adding the photo turn to the chat history. A follow-up question doesn't see the sheet, and the sheet is not kept after a page reload.
- Downloading or printing the sheet. Editing values on the page.
- New Python dependencies: the upload is JSON with base64 photos, not a multipart form. HEIC decoding on the server.
- Changes to specs 051 to 054's packages, the planner, the tools, or `/api/chat`.

## 3. Interface contract

### 3.1 `blc.web` (all importable from `blc.web`)
```python
PHOTO_SHEET_URL: str = "/api/pull-sheet"
PHOTO_ERROR_MESSAGE: str = "Sorry, I couldn't read those photos. Please try again."
NO_PHOTO_SHEET_MESSAGE: str = "Making pull sheets from photos isn't set up on this server."

PhotoSheetMaker = Callable[[Sequence[Photo]], PhotoSheet]   # Photo: spec 052, PhotoSheet: spec 054

def create_app(answer: Answerer, make_sheet: PhotoSheetMaker | None = None) -> FastAPI:
    """As spec 032, plus POST PHOTO_SHEET_URL. make_sheet None → that endpoint answers 503."""

def build_sheet_maker(llm: BaseChatModel) -> PhotoSheetMaker:
    """photos → photos_to_pull_sheet(photos, llm). No model call until it is used."""
```

### 3.2 `POST /api/pull-sheet`
Request body (JSON):
```json
{"photos": [{"name": "IMG_1512.jpg", "media_type": "image/jpeg", "data": "<base64>"}]}
```
| Situation | Status | Body |
|---|---|---|
| valid | 200 | `{"text": format_photo_sheet(result), "has_sheet": bool, "needs_checking": bool, "unread_lines": int, "beo": result.draft.data}` |
| body not JSON; `photos` missing or not a list; 0 or more than `MAX_PHOTOS` photos; an item not an object; `name` not a non-blank string; `media_type` not one of `PHOTO_TYPES`' values; `data` not valid base64 or empty after decoding | 400 | `{"error": "<what is wrong>"}`, naming the field (e.g. `photos[1].data`) |
| a decoded photo larger than `MAX_PHOTO_BYTES` | 413 | `{"error": ...}` naming the photo |
| `make_sheet` is None | 503 | `{"error": NO_PHOTO_SHEET_MESSAGE}` |
| `make_sheet` raises anything | 502 | `{"error": PHOTO_ERROR_MESSAGE}` |

- `has_sheet` is `result.sheet is not None`.
- `needs_checking` is `not has_sheet or unread_lines > 0`.
- `unread_lines` is `len(result.unread_lines)`.
- `make_sheet` is called once, with `Photo(name, decoded bytes, media_type)` in request order, and never on a 4xx.

### 3.3 `backend/scripts/web.py`
`main` passes `build_sheet_maker(build_vision_model())` to `create_app`. If `build_vision_model` raises `MissingApiKeyError`, it passes `None` and the chat still starts.

### 3.4 Page (`frontend/`)
- **Elements:** `index.html` has a button `id="photo-button"` with `aria-label="Add BEO photos"` inside the composer, and a hidden `<input type="file" id="photo-input" accept="image/*" multiple>`.
- **Shrinking:** before upload, each photo is redrawn in the browser as `image/jpeg`, at most 2000 px on its long side (smaller photos keep their size).
- **Wording is the developer's.** No framework, no build step, and nothing loaded from other sites (spec 032 AC-19).

## 4. Inputs and outputs
| Action on the page | Result |
|---|---|
| tap the camera button | file picker for images (on a phone: camera or library), several allowed |
| pick photos | thumbnails above the message box, each removable; more than 6 → only the first 6 kept, plus a short note |
| send with photos attached | the user message shows the thumbnails. Laurel is in the thinking state with a "reading the BEO" text until the reply. The reply shows `text` in a monospace block with a Copy button. When `needs_checking`, a one-line warning sits above it. The thumbnails are then cleared. |
| send with photos and typed text | the photos go; the typed text stays in the box, unsent |
| a photo the browser can't open | no upload; Laurel says which photo couldn't be opened and suggests a JPEG |
| 4xx or 5xx reply | Laurel shows the `error` text in the oops state; thumbnails are kept so the user can retry |
| send with no photos | the chat, unchanged |

## 5. Acceptance criteria
- **AC-1:** `POST /api/pull-sheet` follows §3.2 for every row: status codes, body keys and values. The `error` names the field for 400 and the photo for 413.
- **AC-2:** `make_sheet` gets the decoded photos in order, with the request's names and media types, exactly once per valid request. It is never called for a 4xx.
- **AC-3:** `create_app(answer)` without `make_sheet` still serves everything from spec 032 unchanged, and `/api/pull-sheet` gives 503. `/api/chat` behaves as before with or without `make_sheet`.
- **AC-4:** `build_sheet_maker(llm)` returns a function whose result equals `photos_to_pull_sheet(photos, llm)` for a scripted fake model. Building it makes no model call.
- **AC-5:** `web.py`'s `main` wires the maker as §3.3, including `None` when the key is missing. Unit tests patch the builders; they never start a server.
- **AC-6:** The page has the §3.4 elements, and `app.js` posts to `PHOTO_SHEET_URL`. No new file is loaded from another site, and `index.html`/`app.js`/`style.css` stay the only page files (plus `assets/`).
- **AC-7** *(integration)*: With the real key and photos `IMG_1512.jpg` + `IMG_1513.jpg` as JPEG base64, `POST /api/pull-sheet` on `create_app(fake_answer, build_sheet_maker(build_vision_model()))` gives 200, and `text` contains `CHECK_TITLE`, `Pull sheet` and `- Guests: 70`. It is skipped without the key or the photos.
- **AC-8** *(manual, real browser)*: The planner checks §4 in Chrome on the Mac, including that each uploaded photo is a JPEG of at most 2000 px. The planner also checks an iPhone photo if available, via the phone on the same network (`--host 0.0.0.0`).
- **AC-9** *(manual)*: Only `backend/src/blc/web/`, `backend/scripts/web.py`, `frontend/` and new tests change, with no new dependency in `pyproject.toml`. The structure follows `CLAUDE.md`.
- **AC-10:** The full unit suite passes. The spec 032 and 034 web tests are unchanged and pass.

## 6. Test cases
API rows use FastAPI's `TestClient` on `create_app(fake_answer, fake_maker)`. `fake_maker` records its calls and returns a fixed `PhotoSheet`, made with `photos_to_pull_sheet` and spec 052's scripted fake model replying with spec 051's Appendix A.

### 6.1 API
| ID | Request / setup | Expected | Covers |
|---|---|---|---|
| API-1 | 2 photos (jpeg, png), valid base64 | 200; `text == format_photo_sheet(result)`; `has_sheet` true; `needs_checking` false; `unread_lines` 0; `beo` == draft data | AC-1 |
| API-2 | same | maker called once with 2 `Photo`s: names, bytes and media types as sent, in order | AC-2 |
| API-3 | maker returns a result with 1 unread line | `needs_checking` true; `unread_lines` 1 | AC-1 |
| API-4 | maker returns a no-sheet result | `has_sheet` false; `needs_checking` true; `text` contains `NO_SHEET_TITLE` | AC-1 |
| API-5 | body `not json`; `{}`; `{"photos": "x"}`; `{"photos": []}`; 7 photos | 400 each; `error` present; maker not called | AC-1, AC-2 |
| API-6 | item `5`; `name` "" or missing; `media_type` "image/heic" or "text/plain"; `data` "%%%" or "" | 400; `error` names the field (e.g. `photos[0].media_type`); maker not called | AC-1, AC-2 |
| API-7 | one photo of `MAX_PHOTO_BYTES + 1` decoded bytes; one of exactly `MAX_PHOTO_BYTES` | 413 naming it; 200 | AC-1 |
| API-8 | 6 photos | 200; maker gets 6 | AC-1, AC-2 |
| API-9 | maker raises `VisionError`; raises `RuntimeError` | 502; `error == PHOTO_ERROR_MESSAGE` | AC-1 |
| API-10 | `create_app(fake_answer)` with no maker | `/api/pull-sheet` 503 with `NO_PHOTO_SHEET_MESSAGE`; `/`, `/app.js`, `/api/health`, `/api/chat` as spec 032 | AC-3 |

### 6.2 WIRE
| ID | Input | Expected | Covers |
|---|---|---|---|
| WIRE-1 | `build_sheet_maker(fake)` | no model call when built; calling it with 2 photos equals `photos_to_pull_sheet(photos, fake)` | AC-4 |
| WIRE-2 | `web.main([])` with `chat.start_stack`, `build_vision_model`, `uvicorn.run` and `create_app` patched | `create_app` gets a callable `make_sheet` | AC-5 |
| WIRE-3 | same, `build_vision_model` raising `MissingApiKeyError` | `create_app` gets `make_sheet=None`; `main` still serves | AC-5 |

### 6.3 PAGE (static)
| ID | Check | Expected | Covers |
|---|---|---|---|
| PAGE-1 | `GET /` | contains `id="photo-button"` with `aria-label="Add BEO photos"`, and an `input` with `id="photo-input"`, `type="file"`, `accept="image/*"` and `multiple` | AC-6 |
| PAGE-2 | `GET /app.js` | contains `/api/pull-sheet` and `image/jpeg` | AC-6 |
| PAGE-3 | page files | no `http://` or `https://` script, style or font sources; the file list in `frontend/` is unchanged apart from edits | AC-6 |

### 6.4 REAL
| ID | Check | Expected | Covers |
|---|---|---|---|
| REAL-1 *(integration)* | AC-7 | 200; text has the check title, `Pull sheet`, `- Guests: 70` | AC-7 |
| REAL-2 *(manual)* | Chrome on the Mac: 2 photos → send | thumbnails, thinking state, sheet with Copy; Copy puts the text on the clipboard | AC-8 |
| REAL-3 *(manual)* | 7 photos picked; remove one thumbnail; photos plus typed text | 6 kept plus a note; removed photo not sent; text stays in the box | AC-8 |
| REAL-4 *(manual)* | network tab | each photo sent as JPEG, long side ≤ 2000 px | AC-8 |
| REAL-5 *(manual)* | server started without the key | camera send shows the 503 message in the oops state; chat still works | AC-8 |
| REAL-6 *(manual, if available)* | iPhone Safari on the same network, a camera photo | sheet appears | AC-8 |
