"""Helpers for spec 049 (drip trays wiring): the 8 DRIP eval cases (spec 6.4), the pure scorer (spec 4.4) and the eval
log writer and report (spec 3.6, format of spec 043 4.5). Nothing here runs a model or needs the network.
"""
from __future__ import annotations

import time
from collections import Counter
from datetime import datetime

from blc.tools.always_tools import run_always_tool
from blc.tools.bev_tools import run_bev_tool

ALWAYS = "calculate_always_items"
BEV = "calculate_bev_item"
SEARCH = "search_documents"

AREA = "DRIP"
AREA_SIZE = 8
THRESHOLD = 6

H_DRIP = [
    {"role": "user", "content": "How many drip trays for 7 gallons of coffee and 3 gallons of lemonade?"},
    {"role": "assistant",
     "content": "Coffee: 7 gal. Lemonade: 3 gal.\n5 gal cambro: 2 (one for Coffee, one for Lemonade).\n"
                "2 gal cambro: 1 (one for Coffee).\nDrip trays: 3."},
]


def _bev_case(cid, question, trays):
    return {"id": cid, "area": AREA, "route": "TOOL", "question": question, "history": None, "tools": [BEV],
            "kind": "bev", "trays": trays, "always": None}


def _always_case(cid, question, status, counts, history=None, words=()):
    return {"id": cid, "area": AREA, "route": "TOOL", "question": question, "history": history,
            "tools": [ALWAYS], "kind": "always", "trays": None,
            "always": {"status": status, "counts": counts, "words": tuple(words)}}


_CASES = [
    _bev_case("DRIP-1", "How many drip trays do I need for 7 gallons of coffee and 3 gallons of lemonade?", 3),
    _bev_case("DRIP-2", "Drip trays for 70 guests of coffee?", 1),
    _always_case("DRIP-3", "How many black napkins for 7 gallons of coffee?", "ok", {"black napkins": 2}),
    _always_case("DRIP-4", "Black napkins for 5 drip trays?", "ok", {"black napkins": 5}),
    _always_case("DRIP-5", "What goes in the Always box for 4 tables, 7 gallons of coffee and 3 gallons of iced tea?",
                 "ok", {"black linens": 9, "black napkins": 3, "purple napkins": 8}),
    _always_case("DRIP-6", "How many black napkins do I need?", "ok", {"black napkins": 3}, history=H_DRIP),
    _always_case("DRIP-7",
                 "How many black napkins for the coffee, decaf, tea, iced water & juice package for 70 guests?",
                 "ok", {"black napkins": 5}),
    _always_case("DRIP-8", "How many black napkins for coffee?", "need_info", {}, words=("gallons",)),
]

CASES = {c["id"]: c for c in _CASES}
CASE_IDS = [c["id"] for c in _CASES]


# --------------------------------------------------------------------------
# The scorer (spec 4.4): pure function of a case and the final Plan
# --------------------------------------------------------------------------

def _tray_quantity(result):
    for line in result.lines:
        if line.supply == "Drip trays":
            return line.quantity
    return None


def _result_ok(case, plan):
    if case["kind"] == "bev":
        calls = [c for c in plan.calls if c.name == BEV]
        if not calls:
            return False
        return _tray_quantity(run_bev_tool(calls[0].args)) == case["trays"]
    expected = case["always"]
    calls = [c for c in plan.calls if c.name == ALWAYS]
    if not calls:
        return False
    result = run_always_tool(calls[0].args)
    if result.status != expected["status"] or result.counts != expected["counts"]:
        return False
    if expected["status"] == "need_info":
        text = result.text.casefold()
        return all(w.casefold() in text for w in expected["words"])
    return True


def score_case(case, plan):
    """Set of failed checks: a subset of {"route", "tools", "result"}. Empty means pass."""
    failed = set()
    if plan.route != case["route"]:
        failed.add("route")
    names = Counter(c.name for c in plan.calls if c.name != SEARCH)
    if names != Counter(case["tools"]):
        failed.add("tools")
    if not _result_ok(case, plan):
        failed.add("result")
    return failed


# --------------------------------------------------------------------------
# The eval log (spec 3.6 / spec 043 4.5) and the report
# --------------------------------------------------------------------------

SUBSECTIONS = ("### Input", "### Planner", "### Tools", "### Retrieved", "### Answer", "### Verdict")
PREVIEW = 120


def _yn(flag):
    return "yes" if flag else "no"


def _plan_lines(label, plan):
    out = [f"- {label}: route {plan.route}"]
    for c in plan.calls:
        out.append(f"  - call: {c.name} {c.args}")
    return out


def _history_lines(history):
    if not history:
        return ["- history: none"]
    return ["- history:"] + [f"  - {h['role']}: {h['content']}" for h in history]


def _source(chunk):
    meta = getattr(chunk, "metadata", None) or {}
    return meta.get("source") or "unknown"


def _header(case):
    return [f"## {case['id']}", ""]


def section_lines(case, outcome, failed, first, total):
    out = _header(case)
    out += ["### Input", f"- id: {case['id']}", f"- area: {case['area']}", f"- question: {case['question']}"]
    out += _history_lines(case["history"]) + [""]
    out += ["### Planner"] + _plan_lines("first plan", outcome.first_plan)
    if outcome.rejected:
        out.append("- rejected:")
        out += [f"  - {r.name} {r.args} invented {r.invented}" for r in outcome.rejected]
    else:
        out.append("- rejected: none")
    out.append(f"- retried: {_yn(outcome.retried)}")
    out += _plan_lines("final plan", outcome.plan) + [""]
    out.append("### Tools")
    if not outcome.tools:
        out.append("none")
    for t in outcome.tools:
        out += [f"- name: {t.name}", f"  - arguments: {t.args}", f"  - status: {t.status}", f"  - text: {t.text}"]
    out += ["", "### Retrieved"]
    if not outcome.searches:
        out.append("none")
    for s in outcome.searches:
        out.append(f"- query: {s.query}")
        if not s.chunks:
            out.append("  - no chunks")
        for ch in s.chunks:
            out.append(f"  - {_source(ch)}: {ch.page_content[:PREVIEW].replace(chr(10), ' ')}")
    out += ["", "### Answer", outcome.reply, "", f"- answered_by_model: {_yn(outcome.answered_by_model)}",
            f"- time to first piece: {'none' if first is None else f'{first:.2f}s'}",
            f"- total time: {total:.2f}s", ""]
    verdict = "pass" if not failed else "fail"
    out += ["### Verdict", f"- {verdict}: failed checks {', '.join(sorted(failed)) or '-'}", ""]
    return out


def run_case(case, run_turn):
    """Run, score, format and report-line one case inside one error handler. A case that raises while it
    runs or while its section is built is recorded as an error and counts as failed."""
    r = {"case": case, "outcome": None, "failed": None, "error": None, "first": None, "total": 0.0,
         "section": [], "line": ""}
    first, start = [], time.perf_counter()

    def on_token(piece):
        if not first:
            first.append(time.perf_counter() - start)

    try:
        outcome = run_turn(case, on_token)
        failed = score_case(case, outcome.plan)
        total = time.perf_counter() - start
        section = section_lines(case, outcome, failed, first[0] if first else None, total)
        line = (f"{case['id']}: {'pass' if not failed else 'fail'} failed={','.join(sorted(failed)) or '-'} "
                f"route={outcome.plan.route}")
        r.update(outcome=outcome, failed=failed, first=first[0] if first else None, total=total,
                 section=section, line=line)
    except Exception as exc:  # recorded; the run goes on
        msg = " ".join(f"{type(exc).__name__}: {exc}".split())
        r.update(error=msg, failed=None, total=time.perf_counter() - start,
                 section=_header(case) + [f"- Error: {msg}", ""],
                 line=f"{case['id']}: fail (error: {msg})")
    return r


def build_report(results, log_path=None):
    passed = sum(1 for r in results if r["error"] is None and not r["failed"])
    lines = [r["line"] for r in results] + ["", f"{AREA}: {passed} of {len(results)} passed"]
    if log_path is not None:
        lines.append(f"log: {log_path}")
    return "\n".join(lines)


def write_log(results, report, log_dir):
    log_dir.mkdir(parents=True, exist_ok=True)
    path = log_dir / f"drip_trays_{datetime.now().strftime('%Y-%m-%d_%H%M%S')}.md"
    lines = ["# Drip trays eval", ""]
    for r in results:
        lines += r["section"]
    lines += ["## Report", "", report, ""]
    path.write_text("\n".join(lines), encoding="utf-8")
    return path
