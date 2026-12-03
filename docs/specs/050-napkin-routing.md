# Spec 050: Napkin and linen routing (forced tool call)

- **Status:** draft
- **Date:** 2026-12-01

## 1. Goal
Three kinds of question go wrong in the chatbot today:
- **"How many purple napkins do I need?", "How many linens?" and "How many white linens do I need?"** The planner model writes a text reply asking for the number itself instead of calling a tool. `plan_question` turns that text into a document search, and the user gets "I don't know". This is the known limit of spec 047, and it fails spec 045's EVAL-5 and spec 047's LINEN-1 and LINEN-5.
- **"How many black napkins for coffee?"** (spec 049's DRIP-8). With no amount, the planner chooses `search_documents`.
- Spec 047 found that forcing a tool call on its own sends purple napkins to `about: "drip_trays"`.

The planner probes of 2026-12-01 (real Haiku) showed the fix. All three changes together sent every case above to the always tool with the right scope, while document questions ("Where are the lemons kept?", "Do I need napkins with the coffee?", "Are cocktail napkins needed for lemonade?") still went to search:
1. `plan_question` forces a tool call (`tool_choice="any"`);
2. the always tool's description says purple napkins are always about tables;
3. `PLANNER_PROMPT` gets one example of black napkins for a drink with no amount.

## 2. Out of scope
- Changing the "Napkins asked about with a drink …" prompt line. The probes showed that rewording it had no effect.
- Spec 045's EVAL-7 ("Always items for 4 tables?" sent as `about: "tables"`), spec 045's EVAL-10, and the planner suite's failing T5, T9, M2 and M7. These are known limits, left for later.
- Tools, flow, the invented-number check, retrieval, prompts other than `PLANNER_PROMPT`, `data/`, `backend/scripts/`, `frontend/`.
- New eval cases. This spec re-runs the existing eval suites.

## 3. Interface contract
Unchanged: `plan_question`'s signature, `Plan`, `PlannedCall`, `PLANNER_TOOLS`, `PLAN_ROUTES`, every tool schema, and the fallback (a reply with no usable tool call still becomes `Plan("DOCS", (search_documents {"query": question},), True)`).

### 3.1 `blc.planner.plan_question`
```python
PLANNER_TOOL_CHOICE: str = "any"   # importable from blc.planner
# plan_question binds the model exactly once per call:
#   llm.bind_tools(list(PLANNER_TOOLS), tool_choice=PLANNER_TOOL_CHOICE)
```

### 3.2 Text (wording is the developer's)
- **Always tool description:** one sentence saying purple napkins are always about tables. A purple-napkin question is `about: "tables"`, or `"both"` by the existing step 1 (Always items, Always box, pull sheet), and never `"drip_trays"`. Black napkins stay `"drip_trays"`.
- **`PLANNER_PROMPT` examples:** one new example line, in the existing `"question" -> tool {args}` format, for black napkins for a drink with no amount → `calculate_always_items {"about": "drip_trays", "drinks": [<drink>]}` with no `gallons`, `guests` or `drip_trays`. The drink is not coffee. The question is no eval question word for word, and its numbers follow spec 047's rule (no number, or 31 or more and used once).
- Nothing else in the prompt or the descriptions changes.

## 4. Inputs and outputs
| Input | Output / effect |
|---|---|
| any question to `plan_question` | the model is bound once, with `list(PLANNER_TOOLS)` and `tool_choice="any"` |
| model reply with tool calls | as today |
| model reply with no tool call, or only unknown tool names | fallback as today |

**Measured baseline (code before this spec, 2026-12-01) and targets:**
| Suite (area) | Baseline | Target |
|---|---|---|
| always_wiring ASK | 1/3 | ≥ 2/3 (its threshold) |
| linen_colours LINEN | 3/5 | ≥ 4/5 (its threshold) |
| drip_tray_wiring DRIP | 7/8 | ≥ 7/8 |
| always_wiring SCOPE, MIX | 4/4, 2/3 | no worse |
| planner TOOL, BOTH | 8/10, 8/10 | no worse (≥ 8/10 each) |
| planner DOCS; planner_prompt; planned_flow; mixed_questions; food_wiring; serv_wiring; napkin_knowledge | all pass | all still pass |

## 5. Acceptance criteria
- **AC-1:** `PLANNER_TOOL_CHOICE == "any"`, importable from `blc.planner`. Each `plan_question` call calls `llm.bind_tools` exactly once, with `list(PLANNER_TOOLS)` and the keyword argument `tool_choice="any"`, and invokes the bound model once.
- **AC-2:** The fallback is unchanged. A fake reply with no tool calls, or only unknown names, gives `Plan("DOCS", (PlannedCall("search_documents", {"query": <question>}),), True)`. A reply with an always call keeps its name and arguments.
- **AC-3:** The planner's always-tool `parameters` and every other tool's schema are unchanged (spec 049 §3.3).
- **AC-4** *(eval)*: always_wiring ASK ≥ 2/3, with EVAL-5 passing.
- **AC-5** *(eval)*: linen_colours LINEN ≥ 4/5.
- **AC-6** *(eval)*: drip_tray_wiring DRIP ≥ 7/8. Whether DRIP-8 passes is reported.
- **AC-7** *(eval)*: No regression against the §4 baseline for every other suite and area listed there.
- **AC-8** *(manual)*: The §3.2 sentence and example exist, follow its rules, and contain no eval question word for word. Nothing else in `PLANNER_PROMPT` or the descriptions changed.
- **AC-9** *(manual)*: Only `backend/src/blc/planner/` and new tests change.
- **AC-10:** The full unit suite passes.

## 6. Test cases
Unit rows use a scripted fake chat model that records `bind_tools`' arguments. Eval rows are the existing suites, re-run by the implementation-evaluator against the §4 table.

### 6.1 BIND
| ID | Input | Expected | Covers |
|---|---|---|---|
| BIND-1 | `PLANNER_TOOL_CHOICE` | `"any"`; importable from `blc.planner` | AC-1 |
| BIND-2 | `plan_question(fake, "How many purple napkins do I need?")` | `bind_tools` called once, tools == `list(PLANNER_TOOLS)`, kwargs include `tool_choice="any"`; bound model invoked once | AC-1 |
| BIND-3 | two questions in a row on the same fake | two binds, each with `tool_choice="any"` | AC-1 |
| BIND-4 | fake reply: text only, no tool calls | DOCS fallback with the question as the query; `fallback` True | AC-2 |
| BIND-5 | fake reply: only an unknown tool name | DOCS fallback | AC-2 |
| BIND-6 | fake reply: `calculate_always_items {"about": "tables"}` | route TOOL; call kept exactly; `fallback` False | AC-2 |
| BIND-7 | always tool `parameters` via `convert_to_openai_tool` | equal to spec 049 §3.3 | AC-3 |

### 6.2 EVAL (existing suites; real model)
| ID | Suite | Expected | Covers |
|---|---|---|---|
| EVAL-A *(eval)* | always_wiring | ASK ≥ 2/3 with EVAL-5 passing; SCOPE 4/4; MIX ≥ 2/3 | AC-4, AC-7 |
| EVAL-B *(eval)* | linen_colours | LINEN ≥ 4/5 | AC-5 |
| EVAL-C *(eval)* | drip_tray_wiring | DRIP ≥ 7/8; DRIP-8 reported | AC-6 |
| EVAL-D *(eval)* | planner | TOOL ≥ 8/10, BOTH ≥ 8/10, DOCS passes | AC-7 |
| EVAL-E *(eval)* | planner_prompt, planned_flow, mixed_questions, food_wiring, serv_wiring, napkin_knowledge | all pass | AC-7 |
