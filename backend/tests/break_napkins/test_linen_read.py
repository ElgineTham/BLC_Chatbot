"""Spec 053 section 6.2 LINEN-1 to LINEN-3 (AC-4): `linen` in read_beo, BeoOrder and LINEN_COLOURS. Unit tests."""
from __future__ import annotations

import json

import pytest

from blc.sheet_generator import LINEN_COLOURS, BeoFormatError, BeoLine, BeoOrder, read_beo


def beo(appendix_dict, **over):
    data = appendix_dict
    data.update(over)
    return data


def test_linen_colours_constant():
    """Covers: AC-4 (right), section 3.2. LINEN_COLOURS is exactly ("black", "white")."""
    assert LINEN_COLOURS == ("black", "white")


def test_beo_order_linen_default_none_and_frozen():
    """Covers: AC-4 (boundary), section 3.2. BeoOrder.linen defaults to None and is a frozen field."""
    import dataclasses

    order = BeoOrder(guest_count=10, lines=())
    assert order.linen is None
    assert BeoOrder(guest_count=10, lines=(), linen="white").linen == "white"
    with pytest.raises(dataclasses.FrozenInstanceError):
        order.linen = "white"


# ---------------------------------------------------------------- LINEN-1


@pytest.mark.parametrize("given,stored", [
    ("white", "white"),
    ("White", "white"),
    (" WHITE ", "white"),
    ("black", "black"),
    ("Black", "black"),
    ("  BLACK", "black"),
])
def test_linen_1_accepted_colours(appendix_dict, given, stored):
    """Covers: AC-4 (right), LINEN-1. A colour ignoring case and spaces is stored lower case."""
    assert read_beo(beo(appendix_dict, linen=given)).linen == stored


def test_linen_1_from_json_text(appendix_dict):
    """Covers: AC-4 (right), LINEN-1. The same holds for JSON text input."""
    text = json.dumps(beo(appendix_dict, linen=" WHITE "))
    assert read_beo(text).linen == "white"


def test_linen_1_other_fields_unchanged(appendix_dict):
    """Covers: AC-4 (right). Adding linen changes nothing else in the order."""
    plain = read_beo(appendix_dict)
    with_linen = read_beo(beo(dict(appendix_dict), linen="white"))
    assert plain.linen is None
    assert plain.guest_count == with_linen.guest_count
    assert plain.tables == with_linen.tables
    assert plain.lines == with_linen.lines
    assert plain.event_type == with_linen.event_type


# ---------------------------------------------------------------- LINEN-2


@pytest.mark.parametrize("value", [None, "", "   "])
def test_linen_2_null_and_blank_become_none(appendix_dict, value):
    """Covers: AC-4 (boundary), LINEN-2. null, "" and blank give None."""
    assert read_beo(beo(appendix_dict, linen=value)).linen is None


def test_linen_2_missing_is_none(appendix_dict):
    """Covers: AC-4 (boundary), LINEN-2. A missing linen key gives None."""
    assert "linen" not in appendix_dict
    assert read_beo(appendix_dict).linen is None


# ---------------------------------------------------------------- LINEN-3


@pytest.mark.parametrize("value", ["purple", 1, True, "whitee", "white linen", "grey", 1.5, ["white"]])
def test_linen_3_invalid_values(appendix_dict, value):
    """Covers: AC-4 (wrong), LINEN-3. Another colour, a number, a boolean or a list raises BeoFormatError naming
    linen."""
    with pytest.raises(BeoFormatError) as exc:
        read_beo(beo(appendix_dict, linen=value))
    assert "linen" in str(exc.value)


def test_linen_3_invalid_from_json_text(appendix_dict):
    """Covers: AC-4 (wrong), LINEN-3. The error also comes from JSON text input."""
    with pytest.raises(BeoFormatError) as exc:
        read_beo(json.dumps(beo(appendix_dict, linen="purple")))
    assert "linen" in str(exc.value)


def test_linen_3_invalid_linen_does_not_hide_other_error_names(appendix_dict):
    """Covers: AC-4 (boundary). A bad guest_count is still reported by its own name when linen is fine."""
    with pytest.raises(BeoFormatError) as exc:
        read_beo(beo(appendix_dict, linen="white", guest_count=0))
    assert "guest_count" in str(exc.value)
