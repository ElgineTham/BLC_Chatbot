"""Spec 049 section 6.3 WIRE-3 to WIRE-7 (AC-8, AC-9): the always runner, replies on the TOOL path, and the
invented-number check for gallons and guests. Unit: scripted fake models, default runners, real rules."""
from __future__ import annotations

import pytest

from blc.flow import DEFAULT_TOOL_RUNNERS, ToolOutput, invented_numbers
from blc.tools.always_tools import run_always_tool

ALWAYS = "calculate_always_items"
BEV = "calculate_bev_item"
Q7 = "How many black napkins for 7 gallons of coffee?"


# ---------------------------------------------------------------- AC-8: the runner passes the drink arguments

def test_ac8_runner_passes_drinks_gallons_guests():
    """Covers: AC-8 (right). The always runner gives run_always_tool's status and text for drinks plus gallons,
    and for drinks plus guests (the text shows the worked-out count, so the arguments got through)."""
    for args, line in (({"about": "drip_trays", "drinks": ["coffee"], "gallons": [7]}, "Drip trays: 2"),
                       ({"about": "drip_trays", "drinks": ["coffee"], "guests": 70}, "Drip trays: 1")):
        out = DEFAULT_TOOL_RUNNERS[ALWAYS](args)
        expected = run_always_tool(args)
        assert isinstance(out, ToolOutput)
        assert (out.status, out.text) == (expected.status, expected.text)
        assert out.status == "ok" and line in out.text


def test_ac8_runner_keys_unchanged():
    """Covers: AC-8 (boundary). DEFAULT_TOOL_RUNNERS has the same five keys as before."""
    assert set(DEFAULT_TOOL_RUNNERS) == {BEV, "scale_recipe", "calculate_food_item", "calculate_serving_utensils",
                                         ALWAYS}


# ---------------------------------------------------------------- WIRE-3 (AC-8): always call, drinks

def test_wire_3_reply_is_the_tool_text(run):
    """Covers: AC-8 (right), WIRE-3. Always call about drip_trays, drinks coffee, gallons 7: the reply is the
    tool's text word for word ('Black napkins: 2'); the answer model is not called."""
    args = {"about": "drip_trays", "drinks": ["coffee"], "gallons": [7]}
    r = run("Black napkins for 7 gallons of coffee?", [[(ALWAYS, args)]])
    text = run_always_tool(args).text
    assert r.outcome.plan.route == "TOOL"
    assert r.outcome.tools[0].status == "ok"
    assert r.outcome.reply == text
    assert "Black napkins: 2" in r.outcome.reply
    assert r.llm.stream_calls == []
    assert r.outcome.answered_by_model is False
    assert r.tokens == [text]
    assert r.outcome.retried is False


def test_wire_3_need_info_reply_is_the_question(run):
    """Covers: AC-8 (wrong), WIRE-3. Always call with coffee and no amount: the need_info question is the reply
    (it asks for gallons and drip trays); no answer-model call."""
    args = {"about": "drip_trays", "drinks": ["coffee"]}
    r = run("How many black napkins for coffee?", [[(ALWAYS, args)]])
    text = run_always_tool(args).text
    assert r.outcome.tools[0].status == "need_info"
    assert r.outcome.reply == text
    assert "gallons" in r.outcome.reply.casefold()
    assert r.llm.stream_calls == []
    assert r.outcome.answered_by_model is False
    assert r.outcome.history[-1] == {"role": "assistant", "content": text}


def test_wire_3_not_on_menu_reply_is_the_tool_text(run):
    """Covers: AC-8 (wrong), WIRE-3. Extra: a drink off the menu gives the tool's need_info text as the reply."""
    args = {"about": "drip_trays", "drinks": ["hot chocolate"], "gallons": [3]}
    r = run("Black napkins for 3 gallons of hot chocolate?", [[(ALWAYS, args)]])
    assert r.outcome.tools[0].status == "need_info"
    assert r.outcome.reply == run_always_tool(args).text
    assert "hot chocolate" in r.outcome.reply.casefold()
    assert r.llm.stream_calls == []


def test_wire_3_guests_reply_is_the_tool_text(run):
    """Covers: AC-8 (right), WIRE-3. Extra: drinks plus guests 70 reaches the tool and the reply is its text."""
    args = {"about": "both", "tables": 4, "drinks": ["coffee"], "guests": 70}
    r = run("Always box for 4 tables and coffee for 70 guests?", [[(ALWAYS, args)]])
    text = run_always_tool(args).text
    assert r.outcome.reply == text
    assert "Black napkins: 1" in text
    assert r.llm.stream_calls == []


# ---------------------------------------------------------------- WIRE-4 (AC-8): bev call, item drip_trays

def test_wire_4_bev_reply_is_the_tool_text(run, bev):
    """Covers: AC-8 (right), WIRE-4. Beverage call, item drip_trays, coffee 7 gal: the reply is the tool's text
    word for word; the answer model is not called."""
    args = {"item": "drip_trays", "drinks": ["coffee"], "gallons": [7]}
    r = run("How many drip trays for 7 gallons of coffee?", [[(BEV, args)]])
    text = bev(args).text
    assert r.outcome.plan.route == "TOOL"
    assert r.outcome.tools[0].status == "ok"
    assert r.outcome.reply == text
    assert "Drip trays: 2" in r.outcome.reply
    assert r.llm.stream_calls == []
    assert r.outcome.answered_by_model is False
    assert r.tokens == [text]


def test_wire_4_bev_need_info_reply_is_the_question(run, bev):
    """Covers: AC-8 (wrong), WIRE-4. Beverage drip_trays call with coffee and no amount: the need_info question
    is the reply; no answer-model call."""
    args = {"item": "drip_trays", "drinks": ["coffee"]}
    r = run("How many drip trays for coffee?", [[(BEV, args)]])
    assert r.outcome.tools[0].status == "need_info"
    assert r.outcome.reply == bev(args).text
    assert r.llm.stream_calls == []
    assert r.outcome.answered_by_model is False


# ---------------------------------------------------------------- WIRE-5 (AC-9): gallons

def _g(values, question, history=None, **extra):
    args = {"about": "drip_trays", "drinks": ["coffee"], "gallons": values, **extra}
    return invented_numbers(ALWAYS, args, question, history)


def test_wire_5_gallons_not_in_question_flagged():
    """Covers: AC-9 (wrong), WIRE-5. gallons [7] with no 7 in the question is flagged under 'gallons'."""
    assert _g([7], "Black napkins for coffee?") == {"gallons": (7,)}


def test_wire_5_gallons_in_question_accepted():
    """Covers: AC-9 (right), WIRE-5. gallons [7] with '7 gallons' in the question is not flagged."""
    assert _g([7], Q7) == {}


def test_wire_5_gallons_in_history_accepted():
    """Covers: AC-9 (right), WIRE-5. 7 said only in an earlier user turn is accepted."""
    history = [{"role": "user", "content": "We need 7 gallons of coffee."},
               {"role": "assistant", "content": "Noted."}]
    assert _g([7], "How many black napkins do I need?", history) == {}
    assert _g([7], "How many black napkins do I need?") == {"gallons": (7,)}


def test_wire_5_only_the_invented_gallons_reported():
    """Covers: AC-9 (boundary), WIRE-5. gallons [7, 3] with only 7 in the question: just 3 is reported."""
    args = {"about": "drip_trays", "drinks": ["coffee", "lemonade"], "gallons": [7, 3]}
    assert invented_numbers(ALWAYS, args, "Black napkins for 7 gallons of coffee and some lemonade?") == {
        "gallons": (3,)}


def test_wire_5_both_given_accepted():
    """Covers: AC-9 (right), WIRE-5. gallons [7, 3] with both numbers in the question is not flagged."""
    args = {"about": "drip_trays", "drinks": ["coffee", "lemonade"], "gallons": [7, 3]}
    assert invented_numbers(ALWAYS, args, "Black napkins for 7 gallons of coffee and 3 of lemonade?") == {}


@pytest.mark.parametrize("value", [1, 0])
def test_wire_5_gallons_one_and_zero_get_no_free_pass(value):
    """Covers: AC-9 (boundary), WIRE-5. gallons 1 and 0 are flagged when the question has no such number."""
    assert _g([value], "Black napkins for coffee?") == {"gallons": (value,)}


@pytest.mark.parametrize("value", [1, 0])
def test_wire_5_gallons_one_and_zero_accepted_when_given(value):
    """Covers: AC-9 (boundary), WIRE-5. gallons 1 or 0 is accepted when the question has it."""
    assert _g([value], f"Black napkins for {value} gallons of coffee?") == {}


def test_wire_5_no_gallons_nothing_to_check():
    """Covers: AC-9 (boundary), WIRE-5. Extra: drinks alone (no gallons, no guests) have nothing to flag."""
    args = {"about": "drip_trays", "drinks": ["coffee"]}
    assert invented_numbers(ALWAYS, args, "Black napkins for coffee?") == {}


# ---------------------------------------------------------------- WIRE-6 (AC-9): guests

def test_wire_6_guests_one_flagged_without_one():
    """Covers: AC-9 (boundary), WIRE-6. guests 1 with no 1 in the question is flagged under 'guests'."""
    args = {"about": "drip_trays", "drinks": ["coffee"], "guests": 1}
    assert invented_numbers(ALWAYS, args, "Black napkins for coffee?") == {"guests": (1,)}


def test_wire_6_guests_70_accepted():
    """Covers: AC-9 (right), WIRE-6. guests 70 with 70 in the question is not flagged."""
    args = {"about": "drip_trays", "drinks": ["coffee"], "guests": 70}
    assert invented_numbers(ALWAYS, args, "Black napkins for coffee for 70 guests?") == {}


def test_wire_6_guests_not_in_question_flagged():
    """Covers: AC-9 (wrong), WIRE-6. guests 70 with no 70 anywhere is flagged."""
    args = {"about": "drip_trays", "drinks": ["coffee"], "guests": 70}
    assert invented_numbers(ALWAYS, args, "Black napkins for coffee?") == {"guests": (70,)}


def test_wire_6_guests_from_history_accepted():
    """Covers: AC-9 (right), WIRE-6. guests 70 said in an earlier user turn is accepted."""
    args = {"about": "drip_trays", "drinks": ["coffee"], "guests": 70}
    history = [{"role": "user", "content": "The event has 70 guests."},
               {"role": "assistant", "content": "Noted."}]
    assert invented_numbers(ALWAYS, args, "Black napkins for the coffee?", history) == {}


def test_wire_6_gallons_and_guests_each_under_own_key():
    """Covers: AC-9 (wrong), WIRE-6. Both invented: each reported under its own key."""
    args = {"about": "drip_trays", "drinks": ["coffee"], "gallons": [7], "guests": 70}
    assert invented_numbers(ALWAYS, args, "Black napkins for coffee?") == {"gallons": (7,), "guests": (70,)}


# ---------------------------------------------------------------- AC-9: unchanged checks

def test_ac9_tables_and_drip_trays_unchanged():
    """Covers: AC-9 (right, wrong). tables, white_tables and drip_trays are checked as before, alongside gallons."""
    q = "Always box for 4 tables and 7 gallons of coffee?"
    ok = {"about": "both", "tables": 4, "drinks": ["coffee"], "gallons": [7]}
    assert invented_numbers(ALWAYS, ok, q) == {}
    bad = {"about": "both", "tables": 5, "drip_trays": 9, "drinks": ["coffee"], "gallons": [7]}
    assert invented_numbers(ALWAYS, bad, q) == {"tables": (5,), "drip_trays": (9,)}
    assert invented_numbers(ALWAYS, {"about": "tables", "tables": 1}, "Linens?") == {"tables": (1,)}


def test_ac9_about_and_drinks_names_never_flagged():
    """Covers: AC-9 (boundary). 'about' and the drink names are never flagged."""
    args = {"about": "drip_trays", "drinks": ["coffee"], "gallons": [7]}
    assert set(invented_numbers(ALWAYS, args, "Black napkins?")) == {"gallons"}


def test_wire_7_bev_gallons_one_still_free():
    """Covers: AC-9 (boundary), WIRE-7. Beverage call with gallons [1] and no 1 in the question is not flagged."""
    args = {"item": "drip_trays", "drinks": ["coffee"], "gallons": [1]}
    assert invented_numbers(BEV, args, "How many drip trays for the coffee?") == {}


def test_wire_7_bev_other_invented_gallons_still_flagged():
    """Covers: AC-9 (wrong), WIRE-7. The beverage check still flags a gallons value that is not in the question
    (not 1)."""
    args = {"item": "drip_trays", "drinks": ["coffee"], "gallons": [9]}
    assert "gallons" in invented_numbers(BEV, args, "How many drip trays for the coffee?")


def test_wire_7_bev_given_gallons_accepted():
    """Covers: AC-9 (right), WIRE-7. Beverage call with gallons from the question is not flagged."""
    args = {"item": "drip_trays", "drinks": ["coffee", "lemonade"], "gallons": [7, 3]}
    assert invented_numbers(BEV, args, "How many drip trays for 7 gallons of coffee and 3 gallons of lemonade?") == {}


# ---------------------------------------------------------------- AC-9 in a full turn

def test_ac9_invented_gallons_twice_dropped_then_asks(run):
    """Covers: AC-9 (wrong). The planner twice sends gallons [7] for a question with no 7: retried; the final call
    has no 'gallons' key; the tool asks (need_info) instead of answering with the invented 7."""
    bad = {"about": "drip_trays", "drinks": ["coffee"], "gallons": [7]}
    r = run("How many black napkins for coffee?", [[(ALWAYS, bad)], [(ALWAYS, bad)]])
    o = r.outcome
    assert len(r.llm.invoke_calls) == 2
    assert o.retried is True
    assert o.rejected[0].invented == {"gallons": (7,)}
    assert "gallons" not in o.plan.calls[0].args
    assert o.tools[0].status == "need_info"
    assert "Drip trays: 2" not in o.reply
    assert r.llm.stream_calls == []


def test_ac9_invented_gallons_retry_fixes_it(run):
    """Covers: AC-9 (right). First plan invents gallons, second plan drops them: the tool runs on the second
    plan's arguments."""
    bad = {"about": "drip_trays", "drinks": ["coffee"], "gallons": [7]}
    good = {"about": "drip_trays", "drinks": ["coffee"]}
    r = run("How many black napkins for coffee?", [[(ALWAYS, bad)], [(ALWAYS, good)]])
    assert r.outcome.retried is True
    assert r.outcome.plan.calls[0].args == good
    assert r.outcome.reply == run_always_tool(good).text
