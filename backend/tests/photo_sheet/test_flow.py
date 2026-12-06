"""Spec 054 section 6.1 (FLOW-1 to FLOW-8): photos_to_pull_sheet. Unit tests with a scripted fake model."""
from __future__ import annotations

import pytest

from blc.photo_sheet import PhotoSheet, UnreadLine, photos_to_pull_sheet

NON_SECTION = [1, 2, 3, 4, 6, 7, 8, 9, 11, 12]  # A.1 line numbers that are not "~...~" rows


# ---------------------------------------------------------------- FLOW-1


def test_flow_1_sheet_equals_generator(run_flow, a1, sheet_for):
    """Covers: AC-1 (right), FLOW-1. Nothing unread: sheet == generate_pull_sheet(read_beo(draft.data))."""
    result, _ = run_flow(a1)
    assert isinstance(result, PhotoSheet)
    assert result.sheet is not None
    assert result.sheet == sheet_for(result.draft.data)


def test_flow_1_draft_is_the_read_data(run_flow, a1):
    """Covers: AC-1 (right), FLOW-1. The draft carries the model's BEO (A.1) and nothing unreadable."""
    result, _ = run_flow(a1)
    assert result.draft.data == a1
    assert result.draft.unreadable == ()


def test_flow_1_no_unread_and_no_problem(run_flow, a1):
    """Covers: AC-1 (right), FLOW-1. unread_lines is () and problem is None."""
    result, _ = run_flow(a1)
    assert result.unread_lines == ()
    assert result.problem is None


def test_flow_1_model_called_once(run_flow, a1):
    """Covers: AC-1 (boundary), FLOW-1. The model is bound once and invoked once."""
    _, llm = run_flow(a1)
    assert len(llm.invoke_calls) == 1
    assert len(llm.bind_calls) == 1


def test_flow_1_unread_lines_is_a_tuple(run_flow, a1):
    """Covers: AC-1 (right). unread_lines is a tuple, as the contract says."""
    result, _ = run_flow(a1)
    assert isinstance(result.unread_lines, tuple)


# ---------------------------------------------------------------- FLOW-2


def test_flow_2_unread_line(result_of, a1):
    """Covers: AC-2 (right), FLOW-2. Line 4 (Breakfast muffins) qty null gives one UnreadLine."""
    a1["lines"][3]["qty"] = None
    result = result_of(a1)
    assert result.unread_lines == (UnreadLine(4, "Breakfast muffins", None, "Dozen"),)


def test_flow_2_sheet_is_made_without_that_line(result_of, a1, without_lines, sheet_for, box_of):
    """Covers: AC-2 (right), FLOW-2. The sheet equals the sheet of A.1 without line 4; Serving Utensils too."""
    a1["lines"][3]["qty"] = None
    result = result_of(a1)
    reference = sheet_for(without_lines(a1, 4))
    assert result.sheet is not None
    assert box_of(result.sheet, "Serving Utensils") == box_of(reference, "Serving Utensils")
    assert result.sheet == reference
    assert result.problem is None


def test_flow_2_serving_utensils_differ_from_full_sheet(result_of, a1, sheet_for, box_of):
    """Covers: AC-2 (right), FLOW-2. Muffins really are left out: utensils differ from the full A.1 sheet."""
    a1_full = {**a1, "lines": [dict(x) for x in a1["lines"]]}
    a1["lines"][3]["qty"] = None
    result = result_of(a1)
    assert box_of(result.sheet, "Serving Utensils") != box_of(sheet_for(a1_full), "Serving Utensils")


def test_flow_2_not_in_check_by_hand(result_of, a1):
    """Covers: AC-2 (wrong), FLOW-2. An unread line is not listed in Check by hand."""
    a1["lines"][3]["qty"] = None
    result = result_of(a1)
    assert all(c.line.description != "Breakfast muffins" for c in result.sheet.check_by_hand)


def test_flow_2_first_line_boundary(result_of, a1):
    """Covers: AC-2 (boundary). The first line is number 1 (1-based)."""
    a1["lines"][0]["qty"] = None
    result = result_of(a1)
    assert [u.number for u in result.unread_lines] == [1]


def test_flow_2_last_line_boundary(result_of, a1):
    """Covers: AC-2 (boundary). The last line (12) is numbered 12."""
    a1["lines"][11]["qty"] = None
    result = result_of(a1)
    assert result.unread_lines == (UnreadLine(12, "Orange juice", None, None),)
    assert result.sheet is not None


# ---------------------------------------------------------------- FLOW-3


def test_flow_3_two_unread_lines_in_order(result_of, a1):
    """Covers: AC-2 (right), FLOW-3. Line 2 description null and line 11 qty null: two lines, 2 then 11."""
    a1["lines"][1]["description"] = None
    a1["lines"][10]["qty"] = None
    result = result_of(a1)
    assert [u.number for u in result.unread_lines] == [2, 11]
    assert result.unread_lines[0] == UnreadLine(2, None, 70, "Each")
    assert result.unread_lines[1] == UnreadLine(11, PKG_NAME, None, None)


def test_flow_3_sheet_without_both(result_of, a1, without_lines, sheet_for):
    """Covers: AC-2 (right), FLOW-3. The other lines are counted as usual."""
    a1["lines"][1]["description"] = None
    a1["lines"][10]["qty"] = None
    result = result_of(a1)
    assert result.sheet == sheet_for(without_lines(a1, 2, 11))


def test_flow_3_beo_order_not_reading_order(result_of, a1):
    """Covers: AC-2 (boundary). Lines are listed in BEO order, whichever gap comes first."""
    a1["lines"][10]["qty"] = None
    a1["lines"][2]["description"] = None
    a1["lines"][7]["qty"] = None
    result = result_of(a1)
    assert [u.number for u in result.unread_lines] == [3, 8, 11]


def test_flow_3_line_with_both_description_and_qty_null(result_of, a1):
    """Covers: AC-2 (boundary). A line with both description and qty null is one UnreadLine, not two."""
    a1["lines"][3]["description"] = None
    a1["lines"][3]["qty"] = None
    result = result_of(a1)
    assert result.unread_lines == (UnreadLine(4, None, None, "Dozen"),)


def test_flow_3_null_unit_alone_is_not_unread(result_of, a1):
    """Covers: AC-2 (wrong). A null unit does not make a line unread (A.1 has such lines)."""
    result = result_of(a1)
    assert result.unread_lines == ()


# ---------------------------------------------------------------- FLOW-4


def test_flow_4_all_quantities_unread(result_of, a1, box_of):
    """Covers: AC-2 (boundary), FLOW-4. Every non-section qty null: sheet still made, drinks and utensils empty."""
    for n in NON_SECTION:
        a1["lines"][n - 1]["qty"] = None
    result = result_of(a1)
    assert result.sheet is not None
    assert result.problem is None
    assert [u.number for u in result.unread_lines] == NON_SECTION
    assert box_of(result.sheet, "Beverages").lines == ()
    assert box_of(result.sheet, "Serving Utensils").lines == ()


def test_flow_4_food_items_and_always_remain(result_of, a1, box_of):
    """Covers: AC-2 (right), FLOW-4. Food Items and Always are still filled in from the guest and table counts."""
    for n in NON_SECTION:
        a1["lines"][n - 1]["qty"] = None
    result = result_of(a1)
    assert len(box_of(result.sheet, "Food Items").lines) > 0
    assert len(box_of(result.sheet, "Always").lines) > 0


def test_flow_4_section_rows_are_not_unread(result_of, a1):
    """Covers: AC-2 (wrong), FLOW-4. Section rows (qty 0, never unreadable) never appear as unread lines."""
    for n in NON_SECTION:
        a1["lines"][n - 1]["qty"] = None
    result = result_of(a1)
    assert {5, 10}.isdisjoint(u.number for u in result.unread_lines)


# ---------------------------------------------------------------- FLOW-5, 6, 7


def test_flow_5_guest_count_unreadable(result_of, a1):
    """Covers: AC-3 (wrong), FLOW-5. guest_count null: no sheet, problem names guest_count, no raise."""
    a1["guest_count"] = None
    result = result_of(a1)
    assert result.sheet is None
    assert "guest_count" in result.problem


def test_flow_5_problem_text(result_of, a1):
    """Covers: AC-3 (right), FLOW-5. The problem is exactly 'guest_count could not be read' (section 4.1)."""
    a1["guest_count"] = None
    assert result_of(a1).problem == "guest_count could not be read"


def test_flow_5_no_unread_lines_when_only_guest_count(result_of, a1):
    """Covers: AC-3 (boundary), FLOW-5. With only guest_count null, unread_lines is empty."""
    a1["guest_count"] = None
    assert result_of(a1).unread_lines == ()


def test_flow_6_guest_count_and_unread_line(result_of, a1):
    """Covers: AC-3 (wrong), FLOW-6. guest_count null plus line 4 qty null: no sheet, still one unread line."""
    a1["guest_count"] = None
    a1["lines"][3]["qty"] = None
    result = result_of(a1)
    assert result.sheet is None
    assert result.problem == "guest_count could not be read"
    assert result.unread_lines == (UnreadLine(4, "Breakfast muffins", None, "Dozen"),)


def test_flow_7_negative_tables(result_of, a1):
    """Covers: AC-3 (wrong), FLOW-7. tables -1: BeoFormatError becomes problem; no sheet; no raise."""
    a1["tables"] = -1
    result = result_of(a1)
    assert result.sheet is None
    assert "tables" in result.problem


def test_flow_7_problem_is_a_plain_string(result_of, a1):
    """Covers: AC-3 (right), FLOW-7. problem is a non-empty str."""
    a1["tables"] = -1
    result = result_of(a1)
    assert isinstance(result.problem, str) and result.problem.strip()


def test_flow_7_fractional_tables(result_of, a1):
    """Covers: AC-3 (wrong), FLOW-7. tables 2.5 is also a format error naming tables."""
    a1["tables"] = 2.5
    result = result_of(a1)
    assert result.sheet is None
    assert "tables" in result.problem


def test_flow_7_format_error_with_unread_line(result_of, a1):
    """Covers: AC-3 (boundary), AC-2. A format error does not hide the unread lines."""
    a1["tables"] = -1
    a1["lines"][3]["qty"] = None
    result = result_of(a1)
    assert result.sheet is None
    assert [u.number for u in result.unread_lines] == [4]


def test_sheet_and_problem_are_exclusive(result_of, a1):
    """Covers: AC-1 (right), AC-3 (right), section 3. problem is set exactly when sheet is None."""
    ok = result_of(a1)
    assert ok.sheet is not None and ok.problem is None
    a1["guest_count"] = None
    bad = result_of(a1)
    assert bad.sheet is None and bad.problem is not None


def test_null_tables_still_makes_sheet(result_of, a1):
    """Covers: AC-3 (wrong). Null tables and event_type are not problems (spec 051 handles them)."""
    a1["tables"] = None
    a1["event_type"] = None
    result = result_of(a1)
    assert result.sheet is not None
    assert result.problem is None


# ---------------------------------------------------------------- FLOW-8


def test_flow_8_zero_photos(fake_llm_cls, ai_reply, a1):
    """Covers: AC-4 (wrong), FLOW-8. 0 photos: ValueError, and the model is not called."""
    llm = fake_llm_cls(ai_reply(a1))
    with pytest.raises(ValueError):
        photos_to_pull_sheet([], llm)
    assert llm.invoke_calls == []


def test_flow_8_too_many_photos(fake_llm_cls, ai_reply, a1):
    """Covers: AC-4 (boundary), FLOW-8. 7 photos (MAX_PHOTOS + 1): ValueError, no model call."""
    from blc.beo_vision import MAX_PHOTOS, Photo
    llm = fake_llm_cls(ai_reply(a1))
    photos = [Photo(f"p{i}.jpg", b"x", "image/jpeg") for i in range(MAX_PHOTOS + 1)]
    with pytest.raises(ValueError):
        photos_to_pull_sheet(photos, llm)
    assert llm.invoke_calls == []


def test_flow_8_max_photos_accepted(fake_llm_cls, ai_reply, a1):
    """Covers: AC-4 (boundary). MAX_PHOTOS photos are accepted."""
    from blc.beo_vision import MAX_PHOTOS, Photo
    llm = fake_llm_cls(ai_reply(a1))
    photos = [Photo(f"p{i}.jpg", b"x", "image/jpeg") for i in range(MAX_PHOTOS)]
    assert photos_to_pull_sheet(photos, llm).sheet is not None


def test_flow_8_model_raises(fake_llm_cls, two_photos):
    """Covers: AC-4 (wrong), FLOW-8. The model raising gives VisionError."""
    from blc.beo_vision import VisionError
    with pytest.raises(VisionError):
        photos_to_pull_sheet(two_photos, fake_llm_cls(raises=RuntimeError("boom")))


def test_flow_8_reply_without_record_beo(fake_llm_cls, two_photos):
    """Covers: AC-4 (wrong), FLOW-8. A reply with no record_beo call gives VisionError."""
    from blc.beo_vision import VisionError
    from langchain_core.messages import AIMessage
    with pytest.raises(VisionError):
        photos_to_pull_sheet(two_photos, fake_llm_cls(AIMessage(content="no")))


def test_flow_8_other_tool_name(fake_llm_cls, ai_reply, a1, two_photos):
    """Covers: AC-4 (wrong). A call to a different tool name gives VisionError."""
    from blc.beo_vision import VisionError
    with pytest.raises(VisionError):
        photos_to_pull_sheet(two_photos, fake_llm_cls(ai_reply(a1, name="other_tool")))


PKG_NAME = "Coffee, decaf, tea, iced water & juice"
