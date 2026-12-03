"""Spec 049 section 6.3 WIRE-1 and WIRE-2 (AC-7): the planner's beverage enum, the always tool's parameters and the
example calls in the descriptions. Unit: no model."""
from __future__ import annotations

import ast
import json
import re
from collections import Counter

from langchain_core.utils.function_calling import convert_to_openai_tool

import blc.planner as planner
from blc.planner import PLANNER_BEV_TOOL, PLANNER_PROMPT, PLANNER_TOOLS
from blc.tools.always_tools import ALWAYS_TOOL_NAME

FORBIDDEN_KEYS = {"anyOf", "oneOf", "allOf", "$ref", "$defs", "default", "title", "enum"}
MIN_EXAMPLE_NUMBER = 31
EXPECTED_ENUM = ["gallons", "cambros", "cups", "everything", "drip_trays"]


def _always_fn():
    matches = [t for t in PLANNER_TOOLS if t.name == ALWAYS_TOOL_NAME]
    assert len(matches) == 1
    return convert_to_openai_tool(matches[0])["function"]


def _bev_fn():
    return convert_to_openai_tool(PLANNER_BEV_TOOL)["function"]


def _keys(node):
    if isinstance(node, dict):
        for k, v in node.items():
            yield k
            yield from _keys(v)
    elif isinstance(node, list):
        for v in node:
            yield from _keys(v)


def _strip_descriptions(node):
    if isinstance(node, dict):
        return {k: _strip_descriptions(v) for k, v in node.items() if k != "description"}
    if isinstance(node, list):
        return [_strip_descriptions(v) for v in node]
    return node


def _descriptions(fn):
    """The tool description plus every property description, including nested ones (each once)."""
    parts = [fn["description"]]

    def walk(node):
        if isinstance(node, dict):
            if isinstance(node.get("description"), str):
                parts.append(node["description"])
            for v in node.values():
                walk(v)
        elif isinstance(node, list):
            for v in node:
                walk(v)

    walk(fn["parameters"])
    return "\n".join(parts)


def _example_calls(text):
    """Top-level {...} blocks of the text that parse as a dict with an 'about' key (JSON or Python syntax)."""
    out, depth, start = [], 0, None
    for i, ch in enumerate(text):
        if ch == "{":
            if depth == 0:
                start = i
            depth += 1
        elif ch == "}" and depth:
            depth -= 1
            if depth == 0:
                block = text[start:i + 1]
                for parse in (json.loads, ast.literal_eval):
                    try:
                        val = parse(block)
                    except Exception:
                        continue
                    if isinstance(val, dict) and "about" in val:
                        out.append(val)
                    break
    return out


def _numbers(value):
    """Every number inside an example value, lists included (booleans are not numbers)."""
    if isinstance(value, bool):
        return []
    if isinstance(value, (int, float)):
        return [value]
    if isinstance(value, (list, tuple)):
        return [n for v in value for n in _numbers(v)]
    if isinstance(value, dict):
        return [n for v in value.values() for n in _numbers(v)]
    return []


def _item_enum(fn):
    item = fn["parameters"]["properties"]["item"]
    if "enum" in item:
        return item["enum"]
    for key in ("anyOf", "allOf", "oneOf"):
        for sub in item.get(key, []):
            if "enum" in sub:
                return sub["enum"]
    raise AssertionError(f"no enum found for item: {item}")


# ---------------------------------------------------------------- WIRE-1 (AC-7)

def test_wire_1_planner_bev_items_constant():
    """Covers: AC-7 (right), WIRE-1. PLANNER_BEV_ITEMS is the five names of spec 049 section 3.3, in order."""
    assert tuple(planner.PLANNER_BEV_ITEMS) == tuple(EXPECTED_ENUM)


def test_wire_1_bev_tool_enum_is_exact():
    """Covers: AC-7 (right, wrong), WIRE-1. The beverage tool's item enum is exactly the five names; supplies
    stays out."""
    enum = _item_enum(_bev_fn())
    assert list(enum) == EXPECTED_ENUM
    assert "supplies" not in enum


def test_wire_1_bev_tool_other_properties_unchanged():
    """Covers: AC-7 (boundary), WIRE-1. Extra: the beverage tool still has exactly item, drinks, gallons and
    guests, with item required."""
    params = _bev_fn()["parameters"]
    assert set(params["properties"]) == {"item", "drinks", "gallons", "guests"}
    assert params["required"] == ["item"]


def test_wire_1_always_parameters_exact():
    """Covers: AC-7 (right), WIRE-1. Stripped of descriptions, the always tool's parameters equal section 3.3."""
    expected = {
        "type": "object",
        "properties": {
            "about": {"type": "string"},
            "tables": {"type": "integer"},
            "white_tables": {"type": "integer"},
            "drip_trays": {"type": "integer"},
            "drinks": {"type": "array", "items": {"type": "string"}},
            "gallons": {"type": "array", "items": {"type": "number"}},
            "guests": {"type": "integer"},
        },
        "required": ["about"],
    }
    assert _strip_descriptions(_always_fn()["parameters"]) == expected


def test_wire_1_only_about_is_required():
    """Covers: AC-7 (wrong), WIRE-1. drinks, gallons and guests are not required."""
    assert _always_fn()["parameters"]["required"] == ["about"]


def test_wire_1_no_forbidden_keywords():
    """Covers: AC-7 (wrong), WIRE-1. Spec 045 rules hold: no anyOf, oneOf, allOf, $ref, $defs, default, title or
    enum anywhere in the always tool's parameters."""
    seen = set(_keys(_always_fn()["parameters"]))
    assert not (FORBIDDEN_KEYS & seen), FORBIDDEN_KEYS & seen


def test_wire_1_every_property_has_a_description():
    """Covers: AC-7 (boundary), WIRE-1. The tool and each of its seven properties carry a non-blank description."""
    fn = _always_fn()
    props = fn["parameters"]["properties"]
    assert len(props) == 7
    for d in [fn["description"]] + [p.get("description") for p in props.values()]:
        assert isinstance(d, str) and d.strip()


def test_wire_1_always_tool_still_last_of_six():
    """Covers: AC-7 (boundary), WIRE-1. Extra: the tool list is unchanged in size and the always tool is last."""
    assert len(PLANNER_TOOLS) == 6
    assert PLANNER_TOOLS[-1].name == ALWAYS_TOOL_NAME


# ---------------------------------------------------------------- WIRE-2 (AC-7)

def test_wire_2_always_example_with_drinks():
    """Covers: AC-7 (right), WIRE-2. At least one always example call has a 'drinks' key and no 'drip_trays' key."""
    calls = _example_calls(_descriptions(_always_fn()))
    assert any("drinks" in c and "drip_trays" not in c for c in calls), calls


def test_wire_2_always_drinks_example_has_gallons_or_guests():
    """Covers: AC-7 (right), WIRE-2. Extra: an always example with drinks also gives gallons or guests."""
    calls = _example_calls(_descriptions(_always_fn()))
    assert any("drinks" in c and ("gallons" in c or "guests" in c) for c in calls), calls


def test_wire_2_still_three_scopes_and_a_left_out_number():
    """Covers: AC-7 (right), WIRE-2. Spec 045 rules still hold: examples for tables, drip_trays and both, one with
    a number left out."""
    calls = _example_calls(_descriptions(_always_fn()))
    assert len(calls) >= 3
    assert {c.get("about") for c in calls} >= {"tables", "drip_trays", "both"}
    assert any("tables" not in c or "drip_trays" not in c for c in calls)


def test_wire_2_always_example_numbers_at_least_31():
    """Covers: AC-7 (boundary), WIRE-2. Every number in every always example call, list items included, is 31 or
    more."""
    calls = _example_calls(_descriptions(_always_fn()))
    numbers = [n for c in calls for key, v in c.items() if key != "about" for n in _numbers(v)]
    assert numbers
    assert all(n >= MIN_EXAMPLE_NUMBER for n in numbers), numbers


def test_wire_2_always_example_numbers_used_once():
    """Covers: AC-7 (wrong), WIRE-2. No number appears twice across all the always example calls."""
    calls = _example_calls(_descriptions(_always_fn()))
    counts = Counter(n for c in calls for key, v in c.items() if key != "about" for n in _numbers(v))
    assert {n: k for n, k in counts.items() if k > 1} == {}


def test_wire_2_bev_example_with_drip_trays():
    """Covers: AC-7 (right), WIRE-2. The beverage tool's descriptions contain an example with item 'drip_trays'."""
    text = _descriptions(_bev_fn())
    assert re.search(r"""item["']?\s*[:=]\s*["']?drip_trays""", text, re.IGNORECASE), text


def test_wire_2_bev_still_has_no_supplies_example():
    """Covers: AC-7 (wrong), WIRE-2. Extra: no beverage example uses item 'supplies' (it stays out of the enum)."""
    text = _descriptions(_bev_fn())
    assert not re.search(r"""item["']?\s*[:=]\s*["']?supplies""", text, re.IGNORECASE)


def test_wire_2_prompt_still_names_both_tools():
    """Covers: AC-7 (boundary), WIRE-2. Extra: PLANNER_PROMPT still mentions calculate_always_items and
    calculate_bev_item."""
    assert "calculate_always_items" in PLANNER_PROMPT
    assert "calculate_bev_item" in PLANNER_PROMPT


def test_wire_2_checkers_can_fail():
    """Covers: WIRE-2 (boundary). The example parser and number helper detect a small and a repeated number in
    made-up text."""
    calls = _example_calls('{"about": "both", "drinks": ["x"], "gallons": [9, 40]} and '
                           '{"about": "both", "guests": 40}')
    assert len(calls) == 2
    nums = [n for c in calls for k, v in c.items() if k != "about" for n in _numbers(v)]
    assert any(n < MIN_EXAMPLE_NUMBER for n in nums)
    assert Counter(nums)[40] == 2
