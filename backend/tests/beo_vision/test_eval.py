"""Spec 052 section 6.5 (EVAL-1, EVAL-2): real Haiku on the 5 golden BEOs of Appendix A.

Skipped without ANTHROPIC_API_KEY, without evals/beo_photos/*.json, or when a photo is missing
(data/pull_sheet/beo_examples/ is gitignored). Judged against thresholds, not per case.
"""
from __future__ import annotations

import difflib
import json
import os
import re
from fractions import Fraction
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
GOLD_DIR = ROOT / "evals" / "beo_photos"
PHOTO_DIR = ROOT / "data" / "pull_sheet" / "beo_examples"

pytestmark = pytest.mark.eval


def norm(text):
    return re.sub(r"\s+", " ", (text or "").lower()).strip()


def similar(a, b):
    return difflib.SequenceMatcher(None, norm(a), norm(b)).ratio()


def differences(model_data, expected_data):
    """Every field that differs between the model's BEO and the expected one (section 4.3)."""
    from blc.sheet_generator import BeoFormatError, generate_pull_sheet, read_beo

    diffs = []
    try:
        got = read_beo(model_data)
    except BeoFormatError as exc:
        return [f"model JSON rejected by read_beo: {exc}"]
    want = read_beo(expected_data)
    if got.guest_count != want.guest_count:
        diffs.append(f"guest_count: {got.guest_count} != {want.guest_count}")
    if got.tables != want.tables:
        diffs.append(f"tables: {got.tables} != {want.tables}")
    if (got.linen or "black") != (want.linen or "black"):
        diffs.append(f"linen: {got.linen!r} != {want.linen!r}")
    if (got.event_type or "").casefold() != (want.event_type or "").casefold():
        diffs.append(f"event_type: {got.event_type!r} != {want.event_type!r}")
    if len(got.lines) != len(want.lines):
        diffs.append(f"line count: {len(got.lines)} != {len(want.lines)}")
    else:
        for i, (g, w) in enumerate(zip(got.lines, want.lines)):
            if g.qty != w.qty:
                diffs.append(f"lines[{i}].qty: {g.qty} != {w.qty}")
            if (g.unit or "").casefold() != (w.unit or "").casefold() or (g.unit is None) != (w.unit is None):
                diffs.append(f"lines[{i}].unit: {g.unit!r} != {w.unit!r}")
            if similar(g.description, w.description) < 0.9:
                diffs.append(f"lines[{i}].description: {g.description!r} != {w.description!r}")
    if generate_pull_sheet(got).boxes != generate_pull_sheet(want).boxes:
        diffs.append("pull sheet boxes differ")
    return diffs


def wrong_qty_lines(model_data, expected_data):
    """Section 4.3 EVAL-2 pairing: after read_beo, each expected line is paired with the unpaired model line whose
    description matches best (ratio >= 0.9). A pair is wrong when the model qty is not null and differs."""
    from blc.sheet_generator import read_beo

    # read_beo rejects null qty/description, so mark them with placeholders; a null qty is never a wrong number.
    null_qty = 10**9 + 7
    patched = dict(model_data)
    patched["lines"] = [
        {**ln, "qty": null_qty if ln.get("qty") is None else ln["qty"],
         "description": ln.get("description") or "?"}
        for ln in (model_data.get("lines") or [])
    ]
    got_lines = list(read_beo(patched).lines)
    want_lines = list(read_beo(expected_data).lines)
    unpaired = list(range(len(got_lines)))
    wrong = []
    for w_idx, want in enumerate(want_lines):
        best, best_ratio = None, 0.0
        for g_idx in unpaired:
            ratio = similar(got_lines[g_idx].description, want.description)
            if ratio > best_ratio:
                best, best_ratio = g_idx, ratio
        if best is None or best_ratio < 0.9:
            continue
        unpaired.remove(best)
        got_qty = got_lines[best].qty
        if got_qty == null_qty:
            continue
        if Fraction(str(got_qty)) != Fraction(str(want.qty)):
            wrong.append((w_idx, got_qty, want.qty))
    return wrong


@pytest.fixture(scope="module")
def runs():
    """Run the real model once per golden BEO: list of (id, model data, expected data)."""
    try:
        from dotenv import load_dotenv
        load_dotenv(ROOT / ".env")
    except ImportError:
        pass
    if not (os.environ.get("ANTHROPIC_API_KEY") or "").strip():
        pytest.skip("ANTHROPIC_API_KEY is not set")
    files = sorted(GOLD_DIR.glob("*.json")) if GOLD_DIR.is_dir() else []
    if not files:
        pytest.skip("evals/beo_photos/ has no golden files")
    golds = [(f.stem, json.loads(f.read_text(encoding="utf-8"))) for f in files]
    for _id, gold in golds:
        for name in gold["photos"]:
            if not (PHOTO_DIR / name).is_file():
                pytest.skip(f"photo {name} is missing from data/pull_sheet/beo_examples/")
    if not (ROOT / "data" / "pull_sheet").is_dir():
        pytest.skip("data/pull_sheet/ is missing")
    from blc.beo_vision import build_vision_model, load_photo, read_beo_photos

    llm = build_vision_model()
    results = []
    for gold_id, gold in golds:
        photos = [load_photo(PHOTO_DIR / name) for name in gold["photos"]]
        draft = read_beo_photos(photos, llm)
        results.append((gold_id, draft.data, gold["expected"]))
    return results


def test_eval_1_at_least_four_pass(runs):
    """Covers: AC-9 (eval), EVAL-1. At least 4 of the 5 BEOs pass section 4.3; differences listed per BEO."""
    report = {gold_id: differences(model, expected) for gold_id, model, expected in runs}
    for gold_id, diffs in report.items():
        print(f"{gold_id}: {'PASS' if not diffs else 'FAIL'}")
        for d in diffs:
            print(f"    {d}")
    passed = sum(1 for d in report.values() if not d)
    assert len(runs) == 5, f"expected 5 golden BEOs, found {len(runs)}"
    assert passed >= 4, f"only {passed} of {len(runs)} BEOs passed: {report}"


def test_eval_2_no_wrong_quantities(runs):
    """Covers: AC-10 (eval), EVAL-2. No line has a qty that is a number different from the expected one."""
    total = 0
    for gold_id, model, expected in runs:
        wrong = wrong_qty_lines(model, expected)
        total += len(wrong)
        print(f"{gold_id}: {len(wrong)} wrong qty {wrong}")
    print(f"wrong quantities in total: {total}")
    assert total == 0, f"{total} lines have a wrong (non-null) qty"
