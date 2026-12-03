# Spec 049: Drip trays in the chatbot, and black napkins from drinks

- **Status:** done, with AC-12 amended
- **Closed** (2026-12-01): the full unit suite passed (3797 passed, 0 failed). DRIP scored 7 of 8, so AC-11 is met; DRIP-8 ("How many black napkins for coffee?") went to `search_documents`. AC-13 and AC-14 were checked by the planner.
  - **AC-12 amended by the user to "no worse than before this spec".** The planner measured the code from before this spec (commit 2e91509): ASK 1 of 3, LINEN 3 of 5, SCOPE and MIX passing. After this spec the scores are the same: SCOPE 4/4, ASK 1/3, MIX 2/3, LINEN 3/5. The original AC-12 assumed ASK was still 2 of 3, as spec 046 had reported, without measuring it again.
  - **What changed in ASK EVAL-5** ("How many purple napkins do I need?"): before this spec it called the always tool with `about: "drip_trays"`; now it goes to `search_documents`. Both fail. Spec 050 follows up.
- **Date:** 2026-12-01
- **Revision 2** (2026-12-01, after the first test run): §3.3 says `PLANNER_BEV_ITEMS` is importable from `blc.planner`. §4.1 and §4.2 add three clarifications (and §6.1 adds BEV-8 and BEV-9 for them): `guests` 0 means "not given" (not invalid); with a mix of on-menu and off-menu drinks, item `drip_trays` is `ok` for the on-menu drinks plus the not-on-menu note, as item `cambros` does; and the other items keep their existing outcomes (e.g. `cups` with no guests is still `need_info`).

## 1. Goal
Spec 048 taught the beverage tool to count drip trays (one per cambro), but the chatbot can't reach them: the planner can only ask the beverage tool for gallons, cambros, cups or everything. Black napkins (one per drip tray) need a drip-tray count the user has to type. Worse, for "black napkins for 7 gal coffee" the model may send `drip_trays: 7`. The invented-number check accepts that, because 7 is in the question, and the user gets a wrong answer with no warning.

This spec:
1. adds a `drip_trays` item to `calculate_bev_item` and the planner, with a short answer showing the cambros the count comes from;
2. lets `calculate_always_items` take the drinks (`drinks`, `gallons`, `guests`) and work out the drip trays itself, using the beverage tool, when no drip-tray count is given;
3. tells the planner when to use each, and adds real-model evals.

## 2. Out of scope
- How drip trays are counted (spec 048, unchanged), and the counts of the other Always items (specs 044, 045, 047).
- The `supplies` and `everything` items, which are unchanged. The planner's enum still leaves out `supplies`.
- The condiments tool, reading BEO images, and chaining any other pair of tools.
- `data/`, ingest, retrieval, the answer prompt, `backend/scripts/` and `frontend/`.
- Fixing eval failures: they are reported, and a later revision decides what to change.

## 3. Interface contract
Unchanged unless listed: `calculate_bev_item`'s signature, `BevResult`, `PullLine`, `DrinkRequest`, `run_bev_tool`, `AlwaysResult` (same fields), `calculate_always_items`' existing arguments, `ALWAYS_COUNT_ORDER`, `plan_question`, `Plan`, `PlannedCall`, `run_planned_turn`, `DEFAULT_TOOL_RUNNERS` (same keys), `TOOL_FAILED_REPLY`.

### 3.1 `blc.tools.bev_tools`
```python
BEV_ITEMS: tuple[str, ...] = ("gallons", "cambros", "cups", "supplies", "everything", "drip_trays")
```
`run_bev_tool({"item": "drip_trays", ...})` and `calculate_bev_item("drip_trays", ...)` behave as §4.1. `"drip trays"` (with a space, any case) is read as `"drip_trays"`.

### 3.2 `blc.tools.always_tools`
Importing the package still loads no `langchain_core`. With drinks, the tool loads the beverage catalog at call time (the default catalog of `calculate_bev_item`).
```python
def calculate_always_items(
    tables: int | None,
    drip_trays: int | None,
    about: str = "both",
    white_tables: int | None = None,
    drinks: Sequence[DrinkRequest] = (),   # from blc.tools.bev_tools
    guests: int | None = None,
) -> AlwaysResult: ...

def run_always_tool(args: Mapping[str, object]) -> AlwaysResult: ...
# raw args gain "drinks", "gallons" and "guests", read exactly as run_bev_tool reads them
# (drinks: list of names; gallons: list of numbers in the same order; guests: whole number)
```

### 3.3 `blc.planner`
- The planner's beverage tool enum, `PLANNER_BEV_ITEMS` (importable as `from blc.planner import PLANNER_BEV_ITEMS`), becomes `("gallons", "cambros", "cups", "everything", "drip_trays")`.
- The planner's always tool `parameters` become exactly (descriptions shown as `…`):
```json
{
  "type": "object",
  "properties": {
    "about":        {"type": "string",  "description": "…"},
    "tables":       {"type": "integer", "description": "…"},
    "white_tables": {"type": "integer", "description": "…"},
    "drip_trays":   {"type": "integer", "description": "…"},
    "drinks":       {"type": "array", "items": {"type": "string"}, "description": "…"},
    "gallons":      {"type": "array", "items": {"type": "number"}, "description": "…"},
    "guests":       {"type": "integer", "description": "…"}
  },
  "required": ["about"]
}
```
The spec 045 and 047 rules for the always tool's text still hold. In particular there are no banned keywords, and every number in an example call is 31 or more and used only once. The descriptions and `PLANNER_PROMPT` also say (wording is the developer's):
- **Drip-tray questions go to the beverage tool.** "How many drip trays" for drinks is `calculate_bev_item` with item `"drip_trays"`.
- **Black napkins from drinks.** When black napkins (or the Always box) are asked for drinks and no drip-tray count is written, the always tool gets `drinks`, and `gallons` or `guests`, and no `drip_trays`.
- **Gallons are never drip trays, and guests are never drip trays.** `drip_trays` is only a number the user wrote as drip trays.
- There is at least one example call with `drinks`, and one bev example with item `"drip_trays"`.

### 3.4 `blc.flow`
`invented_numbers` for the always tool also checks `gallons` (each value) and `guests`, by the always tool's rule: the value must be a number in the question or history, and 1 and 0 get no free pass. Invented values go under their own key (`"gallons"`, `"guests"`). The beverage tool's check is unchanged.

### 3.5 Existing tests that change
The tester updates only assertions that pin:
- `BEV_ITEMS` (e.g. `backend/tests/bev_tools/test_bev_calculator.py`);
- the planner's beverage enum or the always tool's `parameters` (e.g. `backend/tests/always_wiring/test_plan.py`, `backend/tests/linen_colours/test_plan.py`);
- the exact example calls in the always tool's description.

If any other existing test fails, the implementation-evaluator reports it as a spec question.

### 3.6 Eval setup
As spec 045 §3.5: `build_chat_model(temperature=CHAT_TEMPERATURE)` and `build_domain_store()` from `chat.py`. Each case runs `run_planned_turn(llm, store, question, history)` with the default runners. Cases skip when `ANTHROPIC_API_KEY` or `GOOGLE_API_KEY` is unset or `.chroma/` is missing. Each run writes `logs/drip_trays_<YYYY-MM-DD_HHMMSS>.md` with one section per eval case, in the spec 043 §4.5 format. Only `logs/` is written.

## 4. Inputs and outputs

### 4.1 `calculate_bev_item("drip_trays", drinks, guests)`
It behaves like item `"cambros"`: the same `need_info` questions, the same `not_on_menu` handling, and the same gallons-from-guests. In addition:
| Situation | status | `lines` | `text` contains |
|---|---|---|---|
| coffee 7 gal + lemonade 3 gal | ok | the cambro lines, then `Drip trays` 3 | `Drip trays: 3` |
| coffee, 70 guests | ok | `5 gal cambro` 1, `Drip trays` 1 | `Drip trays: 1` |
| oatmilk 2 each only | ok | `Drip trays` 0 | `Drip trays: 0` |
| coffee, no gallons, no guests | need_info | () | the cambros question (gallons or guests) |
| no drinks | need_info | () | as item `"cambros"` |
| only "soda" | not_on_menu | () | as item `"cambros"` |
| coffee 5 gal + "soda" 5 gal | ok | `5 gal cambro` 1, `Drip trays` 1 | `Drip trays: 1` and the same not-on-menu note as item `"cambros"` |
| coffee, guests 0 | need_info | () | as item `"cambros"` (guests 0 means not given) |

The other items (`gallons`, `cambros`, `cups`, `supplies`, `everything`) keep their existing outcomes for every input: for example, `cups` for coffee 7 gal with no guests is still `need_info`.

### 4.2 Always tool with drinks
Applies only when the scope includes drip trays (`"drip_trays"` or `"both"`). In scope `"tables"`, `drinks`, `gallons` and `guests` are ignored, even invalid ones.
| `drip_trays` | drinks | Result (drip-trays part) |
|---|---|---|
| given (valid) | anything | the given number is used and drinks are ignored (unchanged behaviour) |
| missing | coffee 7 gal + lemonade 3 gal | black napkins 3; text has `Drip trays: 3` |
| missing | package "Coffee, decaf, tea, iced water & juice", guests 70 | black napkins 5 |
| missing | oatmilk 2 each only | black napkins 0; text has `Drip trays: 0` |
| missing | coffee, no gallons, no guests | `need_info`; question has "gallons" and "drip trays" |
| missing | any drink not on the menu (alone or with others) | `need_info`; text names the drink and says it is not on the menu; question has "drip trays"; never a partial count |
| missing | none | as today: `need_info`, asks "drip trays" |
| missing | invalid drinks args (e.g. gallons `-3`, gallons `"lots"`) | `invalid` |
| missing | coffee, guests 0 | `need_info`, as coffee with no amount (guests 0 means not given, as in `run_bev_tool`) |

- `counts` and `checks` follow spec 045 §4.2. A worked-out drip-tray count counts as "given".
- The `Drip trays: <n>` line appears in the text only when the count was worked out from drinks.
- Tables are unaffected. Example: about `"both"`, tables 4, coffee 7 gal + lemonade 3 gal gives `{"black linens": 9, "black napkins": 3, "purple napkins": 8}`.

### 4.3 What the planner is expected to send
| Question | Call |
|---|---|
| "How many drip trays for 7 gal coffee and 3 gal lemonade?" | `calculate_bev_item {"item": "drip_trays", "drinks": [...], "gallons": [7, 3]}` |
| "Black napkins for 7 gal coffee?" | `calculate_always_items {"about": "drip_trays", "drinks": ["coffee"], "gallons": [7]}`, with no `drip_trays` |
| "Black napkins for 5 drip trays?" | `calculate_always_items {"about": "drip_trays", "drip_trays": 5}` (unchanged) |
| "Always box for 4 tables and 7 gal coffee" | `calculate_always_items {"about": "both", "tables": 4, "drinks": ["coffee"], "gallons": [7]}` |

### 4.4 How an eval case is scored
A case passes when all its checks pass. Every check reads the final plan.
1. **Route** equals the case's route.
2. **Tool names:** the plan's tool-call names (not `search_documents`) equal the case's list as a multiset.
3. **Result:**
   - *Bev cases:* the beverage call's arguments, run through `run_bev_tool`, give a `Drip trays` line with the case's number. The `item` value itself is not compared.
   - *Always cases:* the always call, run through `run_always_tool`, gives the case's status and `counts` exactly. For `need_info`, the text contains the case's words.

**Threshold:** DRIP passes at **at least 6 of its 8** cases.

## 5. Acceptance criteria
- **AC-1:** `BEV_ITEMS` equals §3.1. Item `"drip_trays"` follows §4.1: an `ok` result's last line is `Drip trays` with the total cambros (0 when no drink needs one). The other outcomes match item `"cambros"` for the same input. `"drip trays"` and `"Drip_Trays"` are accepted by `run_bev_tool`.
- **AC-2:** The other bev items are unchanged. Spec 024's snapshot replay still passes.
- **AC-3:** The always tool with drinks follows §4.2 for every row. A given `drip_trays` always wins over drinks.
- **AC-4:** In scope `"tables"`, `drinks`, `gallons` and `guests` have no effect, even invalid ones. Results without drinks are identical to spec 047's.
- **AC-5:** `calculate_always_items(..., drinks=..., guests=...)` gives the same result as `run_always_tool` for the same values. Importing `blc.tools.always_tools` loads no `langchain_core`.
- **AC-6:** The always tool's text shows `Drip trays: <n>` only when the count was worked out from drinks. Bus tubs and towels are listed as before.
- **AC-7:** The planner's beverage enum and the always tool's `parameters` are exactly §3.3. The descriptions have an always example with `drinks` and a bev example with item `"drip_trays"`. Every always example number is 31 or more and used once.
- **AC-8:** The always runner in `DEFAULT_TOOL_RUNNERS` passes `drinks`, `gallons` and `guests` through. On the TOOL path, a drip-tray result (bev or always, `ok` or `need_info`) is the reply word for word, with no answer-model call (spec 023).
- **AC-9:** `invented_numbers` for the always tool:
  - It flags a `gallons` value or `guests` not in the question or history, including 1 and 0.
  - It accepts ones that are there, including from history.
  - Its handling of `tables`, `white_tables` and `drip_trays` is unchanged.
  - The beverage tool's check is unchanged, and 1 is still free there.
- **AC-10:** The full unit suite passes, with only the §3.5 assertions updated.
- **AC-11** *(eval)*: The DRIP cases (§6.4) meet §4.4's threshold, and each run writes the log of §3.6.
- **AC-12** *(eval)*: There are no regressions in the earlier always evals. Spec 045's SCOPE, ASK and MIX still meet their thresholds, and spec 047's LINEN scores at least 3 of 5 (its known level).
- **AC-13** *(manual)*: The descriptions and `PLANNER_PROMPT` cover every point of §3.3, and contain no DRIP eval question word for word.
- **AC-14** *(manual)*: Only these change: `backend/src/blc/tools/bev_tools/`, `backend/src/blc/tools/always_tools/`, `backend/src/blc/planner/`, `backend/src/blc/flow/`, the §3.5 test assertions and new tests. The code follows `CLAUDE.md`.

## 6. Test cases
Unit rows use the tools directly, or scripted fake models with the default runners, on the real rules file (`data/pull_sheet/`). Eval rows run the real flow (§3.6).

**History H-DRIP:** user "How many drip trays for 7 gallons of coffee and 3 gallons of lemonade?" / assistant "Coffee: 7 gal. Lemonade: 3 gal.\n5 gal cambro: 2 (one for Coffee, one for Lemonade).\n2 gal cambro: 1 (one for Coffee).\nDrip trays: 3."

### 6.1 BEV (item `drip_trays`)
| ID | Input | Expected | Covers |
|---|---|---|---|
| BEV-1 | drip_trays, coffee 7 gal + lemonade 3 gal | ok; last line `Drip trays` 3; text has `Drip trays: 3` | AC-1 |
| BEV-2 | drip_trays, coffee, 70 guests | ok; `Drip trays` 1 | AC-1 |
| BEV-3 | drip_trays, package for 70 guests | ok; `Drip trays` 5 | AC-1 |
| BEV-4 | drip_trays, oatmilk 2 each | ok; `Drip trays` 0; text has `Drip trays: 0` | AC-1 |
| BEV-5 | drip_trays vs cambros: coffee no amount / no drinks / "soda" only | same status and text as item `"cambros"` | AC-1 |
| BEV-6 | `run_bev_tool` with item `"drip trays"` / `"Drip_Trays"` | same as `"drip_trays"` | AC-1 |
| BEV-7 | `BEV_ITEMS`; cambros, coffee 7 gal | equals §3.1; cambros result has no `Drip trays` line | AC-1, AC-2 |
| BEV-8 | drip_trays vs cambros, coffee 5 gal + "soda" 5 gal | both `ok` with the same not-on-menu note; drip_trays lines = cambros lines + `Drip trays` 1 (so lines and text are NOT equal to cambros') | AC-1 |
| BEV-9 | cups, coffee 7 gal, no guests | `need_info`, as before (any "other items unchanged" check must use inputs whose existing outcome it knows) | AC-2 |

### 6.2 ALW (always tool with drinks)
| ID | Input | Expected | Covers |
|---|---|---|---|
| ALW-1 | about drip_trays, coffee 7 + lemonade 3 gal | ok; `{"black napkins": 3}`; text has `Drip trays: 3` | AC-3, AC-6 |
| ALW-2 | about drip_trays, package, guests 70 | ok; `{"black napkins": 5}` | AC-3 |
| ALW-3 | about drip_trays, oatmilk 2 each | ok; `{"black napkins": 0}` | AC-3 |
| ALW-4 | about drip_trays, drip_trays 5, coffee 7 gal | ok; `{"black napkins": 5}`; no `Drip trays:` line | AC-3, AC-6 |
| ALW-5 | about drip_trays, coffee, no gallons, no guests | need_info; question has "gallons" and "drip trays" | AC-3 |
| ALW-6 | about drip_trays, "hot chocolate" 3 gal / coffee 7 gal + "hot chocolate" 3 gal | need_info both; text names hot chocolate; no black napkins count | AC-3 |
| ALW-7 | about drip_trays, coffee gallons `-3` / `"lots"` | invalid | AC-3 |
| ALW-8 | about both, tables 4, coffee 7 + lemonade 3 gal | ok; `{"black linens": 9, "black napkins": 3, "purple napkins": 8}` | AC-3 |
| ALW-9 | about tables, tables 4, drinks `["coffee"]`, gallons `[-3]` | ok; same as without drinks | AC-4 |
| ALW-10 | spec 047 cases with no drinks | unchanged | AC-4 |
| ALW-11 | `calculate_always_items` vs `run_always_tool` on ALW-1, ALW-2, ALW-5; fresh-process import | equal; no `langchain_core` | AC-5 |

### 6.3 WIRE (planner, flow, guard)
| ID | Input | Expected | Covers |
|---|---|---|---|
| WIRE-1 | planner beverage enum; always `parameters` | equal §3.3 | AC-7 |
| WIRE-2 | the descriptions | an always example with `drinks`; a bev example with `"drip_trays"`; always example numbers ≥ 31 and unique | AC-7 |
| WIRE-3 | fake planner: always call, about drip_trays, drinks `["coffee"]`, gallons `[7]`, question "Black napkins for 7 gallons of coffee?" | reply equals the tool text (has `Black napkins: 2`); no answer-model call | AC-8 |
| WIRE-4 | fake planner: bev call, item drip_trays, coffee 7 gal | reply equals the tool text; no answer-model call | AC-8 |
| WIRE-5 | always call, gallons `[7]`, question has no 7 / has 7 / 7 only in history | `{"gallons": (7,)}` / not flagged / not flagged | AC-9 |
| WIRE-6 | always call, guests 1, question has no 1; guests 70, question has 70 | `{"guests": (1,)}`; not flagged | AC-9 |
| WIRE-7 | bev call, gallons `[1]`, question has no 1 | not flagged (unchanged) | AC-9 |

### 6.4 DRIP (eval; real model; scored by §4.4)
| ID | Input | Expected | Covers |
|---|---|---|---|
| DRIP-1 *(eval)* | "How many drip trays do I need for 7 gallons of coffee and 3 gallons of lemonade?" | TOOL; `[calculate_bev_item]`; Drip trays 3 | AC-11 |
| DRIP-2 *(eval)* | "Drip trays for 70 guests of coffee?" | TOOL; `[calculate_bev_item]`; Drip trays 1 | AC-11 |
| DRIP-3 *(eval)* | "How many black napkins for 7 gallons of coffee?" | TOOL; `[calculate_always_items]`; ok, `{"black napkins": 2}` | AC-11 |
| DRIP-4 *(eval)* | "Black napkins for 5 drip trays?" | TOOL; `[calculate_always_items]`; ok, `{"black napkins": 5}` | AC-11 |
| DRIP-5 *(eval)* | "What goes in the Always box for 4 tables, 7 gallons of coffee and 3 gallons of iced tea?" | TOOL; `[calculate_always_items]`; ok, `{"black linens": 9, "black napkins": 3, "purple napkins": 8}` | AC-11 |
| DRIP-6 *(eval)* | H-DRIP, then "How many black napkins do I need?" | TOOL; `[calculate_always_items]`; ok, `{"black napkins": 3}` | AC-11 |
| DRIP-7 *(eval)* | "How many black napkins for the coffee, decaf, tea, iced water & juice package for 70 guests?" | TOOL; `[calculate_always_items]`; ok, `{"black napkins": 5}` | AC-11 |
| DRIP-8 *(eval)* | "How many black napkins for coffee?" | TOOL; `[calculate_always_items]`; need_info; text has "gallons" | AC-11 |

### 6.5 Checks without a test row
- AC-10 (the full unit suite) is run by the implementation-evaluator.
- AC-12 means re-running the spec 045 and 047 eval suites, which the implementation-evaluator does.
- AC-13 and AC-14 are checked by the planner, by reading the code.
