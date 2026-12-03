"""Spec 049 section 6.4 DRIP (AC-11): eval of the real planned flow (real Claude model, real Gemini embeddings, real
.chroma/), scored by section 4.4, with the run log of section 3.6.

Marked eval; skips (does not fail) when ANTHROPIC_API_KEY or GOOGLE_API_KEY is unset or .chroma/ is missing.
The run writes only logs/drip_trays_<timestamp>.md. A case that raises is recorded and counted as failed.
AC-12 (no regression in the spec 045 and 047 evals) is re-run by the implementation-evaluator, not here.
"""
from __future__ import annotations

import os
import re
from pathlib import Path

import pytest

import drip_helpers as dh

pytestmark = pytest.mark.eval

ROOT = Path(__file__).resolve().parents[3]
LOG_DIR = ROOT / "logs"
WATCHED = ("data", "evals", "backend/scripts", "backend/src", "docs", "backend/tests", "frontend")


def _snapshot():
    """Names and mtimes of every file outside logs/ that the eval must not write (ignoring caches)."""
    snap = {}
    for top in WATCHED:
        for dirpath, dirnames, filenames in os.walk(ROOT / top):
            dirnames[:] = [d for d in dirnames if d != "__pycache__"]
            for f in filenames:
                p = Path(dirpath) / f
                snap[str(p)] = p.stat().st_mtime_ns
    return snap


@pytest.fixture(scope="module")
def eval_run(eval_llm, eval_store):
    """Run the 8 cases once through run_planned_turn, write the log and print the report."""
    from blc.flow import run_planned_turn

    before = _snapshot()

    def run_turn(case, on_token):
        history = [dict(h) for h in case["history"]] if case["history"] else None
        return run_planned_turn(eval_llm, eval_store, case["question"], history, on_token=on_token)

    results = [dh.run_case(dh.CASES[cid], run_turn) for cid in dh.CASE_IDS]
    placeholder = dh.build_report(results)
    path = dh.write_log(results, placeholder, LOG_DIR)
    report = dh.build_report(results, log_path=path)
    path.write_text(path.read_text(encoding="utf-8").replace(placeholder, report), encoding="utf-8")
    print("\n" + report)
    return {"results": {r["case"]["id"]: r for r in results}, "report": report, "path": path,
            "before": before, "after": _snapshot()}


def _passed(r):
    return r["error"] is None and not r["failed"]


def test_drip_area_meets_threshold(eval_run):
    """Covers: AC-11 (right), DRIP-1 to DRIP-8. At least 6 of the 8 DRIP cases pass."""
    rs = eval_run["results"]
    assert len(rs) == dh.AREA_SIZE
    bad = {cid: (r["error"] or sorted(r["failed"])) for cid, r in rs.items() if not _passed(r)}
    passed = len(rs) - len(bad)
    assert passed >= dh.THRESHOLD, f"DRIP {passed}/{dh.AREA_SIZE}; failed: {bad}"


# ---------------------------------------------------------------- the run log (section 3.6)

def _sections(text):
    """[(case id, section text)] for the case headings, in file order."""
    parts = re.split(r"(?m)^## (?=DRIP-\d)", text)[1:]
    return [(p.splitlines()[0].strip(), p) for p in parts]


def test_log_file_exists_in_logs_with_timestamped_name(eval_run):
    """Covers: AC-11 (right). logs/drip_trays_<YYYY-MM-DD_HHMMSS>.md exists."""
    path = eval_run["path"]
    assert path.exists() and path.parent == LOG_DIR
    assert re.fullmatch(r"drip_trays_\d{4}-\d{2}-\d{2}_\d{6}\.md", path.name)


def test_log_has_8_sections_in_case_order(eval_run):
    """Covers: AC-11 (right). One section per eval case, in case order."""
    text = eval_run["path"].read_text(encoding="utf-8")
    assert [cid for cid, _ in _sections(text)] == dh.CASE_IDS
    assert len(dh.CASE_IDS) == 8


def test_log_every_section_has_all_six_subsections(eval_run):
    """Covers: AC-11 (right). Each section has the six sub-sections of spec 043 4.5 (or is recorded as an error)."""
    text = eval_run["path"].read_text(encoding="utf-8")
    for cid, sec in _sections(text):
        if eval_run["results"][cid]["error"] is not None:
            assert "Error" in sec, cid
            continue
        for h in dh.SUBSECTIONS:
            assert h in sec, (cid, h)


def test_log_follow_up_shows_history(eval_run):
    """Covers: AC-11 (right). The follow-up case (DRIP-6) shows each history turn verbatim."""
    text = eval_run["path"].read_text(encoding="utf-8")
    seen = 0
    for cid, sec in _sections(text):
        for h in dh.CASES[cid]["history"] or []:
            seen += 1
            assert f"{h['role']}: {h['content']}" in sec, (cid, h["role"])
    assert seen == 2


def test_log_nothing_written_outside_logs(eval_run):
    """Covers: AC-11 (boundary). No file under data/, evals/, backend/scripts, backend/src, docs/, backend/tests or
    frontend/ was created, removed or changed by the run."""
    assert eval_run["before"] == eval_run["after"]
