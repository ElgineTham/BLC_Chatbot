"""Spec 053 section 6.3 (DRAFT-L1 to DRAFT-L3, AC-6): `linen` in BeoDraft.data. Unit tests, fake record_beo model."""
from __future__ import annotations

import json

import pytest

from blc.sheet_generator import read_beo

KEYS = ["guest_count", "event_type", "tables", "linen", "contract", "event_date", "start_time", "location", "lines"]


def record(**over):
    """A small complete record; keyword overrides replace top-level values."""
    base = {
        "guest_count": 50, "event_type": "AM Break", "tables": 3, "linen": "white", "contract": "00012457",
        "event_date": "2026-11-18", "start_time": "9:00 am", "location": "UW Tower, 4th Floor",
        "lines": [{"description": "Coffee", "qty": 3, "unit": "Gallon"}],
    }
    base.update(over)
    return base


def without(args, *keys):
    return {k: v for k, v in args.items() if k not in keys}


# ---------------------------------------------------------------- DRAFT-L1


def test_draft_l1_white_capitalised(draft_of):
    """Covers: AC-6 (right), DRAFT-L1. 'White' becomes 'white', and linen sits right after tables."""
    draft = draft_of(record(linen="White"))
    assert draft.data["linen"] == "white"
    keys = list(draft.data)
    assert keys == KEYS
    assert keys.index("linen") == keys.index("tables") + 1


@pytest.mark.parametrize("given,stored", [("white", "white"), ("WHITE", "white"), ("black", "black"),
                                           ("Black", "black"), ("BLACK", "black")])
def test_draft_l1_colours_lower_cased(draft_of, given, stored):
    """Covers: AC-6 (right), DRAFT-L1. 'black' and 'white' in any case are kept, lower case."""
    assert draft_of(record(linen=given)).data["linen"] == stored


def test_draft_l1_shuffled_args_still_ordered(draft_of):
    """Covers: AC-6 (boundary), DRAFT-L1. Model keys in any order come out with linen after tables."""
    shuffled = {k: record()[k] for k in reversed(KEYS)}
    assert list(shuffled) != KEYS
    assert list(draft_of(shuffled).data) == KEYS


def test_draft_l1_json_round_trip(draft_of):
    """Covers: AC-6 (right). data with linen survives a JSON round trip, in the same key order."""
    draft = draft_of(record(linen="White"))
    again = json.loads(json.dumps(draft.data))
    assert again == draft.data
    assert list(again) == KEYS


# ---------------------------------------------------------------- DRAFT-L2


def test_draft_l2_purple_becomes_null(draft_of):
    """Covers: AC-6 (wrong), DRAFT-L2. A colour that is not black or white becomes null; unreadable unchanged."""
    draft = draft_of(record(linen="purple"))
    assert draft.data["linen"] is None
    assert draft.unreadable == ()


def test_draft_l2_missing_becomes_null(draft_of):
    """Covers: AC-6 (boundary), DRAFT-L2. A missing linen key gives a null linen, still after tables."""
    draft = draft_of(without(record(), "linen"))
    assert "linen" in draft.data
    assert draft.data["linen"] is None
    assert list(draft.data) == KEYS
    assert draft.unreadable == ()


def test_draft_l2_null_stays_null(draft_of):
    """Covers: AC-6 (boundary), DRAFT-L2. A null linen stays null and is not unreadable."""
    draft = draft_of(record(linen=None))
    assert draft.data["linen"] is None
    assert draft.unreadable == ()


@pytest.mark.parametrize("value", ["", "  ", "grey", "whitish", "white linen", 1, True, ["white"]])
def test_draft_l2_other_values_become_null(draft_of, value):
    """Covers: AC-6 (wrong), DRAFT-L2. Anything that is not black or white becomes null."""
    assert draft_of(record(linen=value)).data["linen"] is None


def test_draft_l2_empty_record_has_null_linen(draft_of):
    """Covers: AC-6 (boundary). An empty model record still gives the linen key (null) in the right place."""
    draft = draft_of({})
    assert list(draft.data) == KEYS
    assert draft.data["linen"] is None


def test_draft_l2_unreadable_never_lists_linen(draft_of):
    """Covers: AC-6 (wrong), DRAFT-L2. Even with unreadable guest_count and qty, no entry mentions linen."""
    lines = [{"description": "Coffee", "qty": None, "unit": "Gallon"}]
    for linen in ("purple", None, "white"):
        draft = draft_of(record(linen=linen, guest_count=None, lines=lines))
        assert draft.unreadable == ("guest_count", "lines[0].qty")
        assert not any("linen" in u for u in draft.unreadable)
    missing = draft_of(without(record(guest_count=None, lines=lines), "linen"))
    assert not any("linen" in u for u in missing.unreadable)


def test_draft_l2_empty_record_unreadable_has_no_linen(draft_of):
    """Covers: AC-6 (boundary). The empty record lists only guest_count as unreadable."""
    assert draft_of({}).unreadable == ("guest_count",)


# ---------------------------------------------------------------- DRAFT-L3


def test_draft_l3_read_beo_gets_white(draft_of):
    """Covers: AC-6 (right), DRAFT-L3. read_beo(draft.data) for the white record gives linen 'white'."""
    order = read_beo(draft_of(record(linen="White")).data)
    assert order.linen == "white"


def test_draft_l3_null_linen_reads_as_none(draft_of):
    """Covers: AC-6 (right), DRAFT-L3. A null draft linen reads as None, and so does a purple one."""
    assert read_beo(draft_of(record(linen=None)).data).linen is None
    assert read_beo(draft_of(record(linen="purple")).data).linen is None


def test_draft_l3_black_reads_as_black(draft_of):
    """Covers: AC-6 (right). A black draft linen reads as 'black'."""
    assert read_beo(draft_of(record(linen="Black")).data).linen == "black"
