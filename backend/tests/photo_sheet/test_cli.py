"""Spec 054 section 6.3 (CLI-1 to CLI-7): the photos_to_sheet.py entry point. Unit tests with a scripted fake model."""
from __future__ import annotations

import json
import os

import pytest


def listing(path):
    return sorted(os.listdir(path))


def one_error_line(err):
    assert err.startswith("error: ")
    assert len(err.strip().splitlines()) == 1


def test_cli_has_main_and_reexports_builder(cli_module):
    """Covers: AC-6 (right), section 3.1. The entry point defines main() and re-exports build_vision_model."""
    assert callable(cli_module.main)
    assert callable(cli_module.build_vision_model)


# ---------------------------------------------------------------- CLI-1


def test_cli_1_stdout(cli_module, use_model, fake_llm_cls, ai_reply, a1, photo_files, workdir, expected_sheet_text, capsys):
    """Covers: AC-6 (right), CLI-1. Exit 0; stdout is format_photo_sheet + newline; stderr is empty."""
    use_model(fake_llm_cls(ai_reply(a1)))
    rc = cli_module.main(photo_files(2))
    out = capsys.readouterr()
    assert rc == 0
    assert out.out == expected_sheet_text(a1) + "\n"
    assert out.err == ""


def test_cli_1_no_file_written(cli_module, use_model, fake_llm_cls, ai_reply, a1, photo_files, workdir, tmp_path, capsys):
    """Covers: AC-6 (right), CLI-1. Without -o or --json no file is written (not even next to the photos)."""
    use_model(fake_llm_cls(ai_reply(a1)))
    paths = photo_files(2)
    cli_module.main(paths)
    assert listing(workdir) == []
    assert listing(tmp_path / "photos") == ["IMG_0.jpg", "IMG_1.jpg"]
    assert listing(tmp_path) == ["photos", "work"]


def test_cli_1_photos_sent_in_order(cli_module, use_model, fake_llm_cls, ai_reply, a1, photo_files, workdir, capsys):
    """Covers: AC-6 (right), CLI-1. The photos reach the model in command-line order, in one call."""
    import base64
    llm = fake_llm_cls(ai_reply(a1))
    use_model(llm)
    cli_module.main(photo_files(2))
    assert len(llm.invoke_calls) == 1
    text = repr(llm.invoke_calls[0][0])
    assert text.index(base64.b64encode(b"photo-0").decode()) < text.index(base64.b64encode(b"photo-1").decode())


def test_cli_1_single_photo(cli_module, use_model, fake_llm_cls, ai_reply, a1, photo_files, workdir, capsys):
    """Covers: AC-6 (boundary), CLI-1. One photo is enough: exit 0."""
    use_model(fake_llm_cls(ai_reply(a1)))
    assert cli_module.main(photo_files(1)) == 0


def test_cli_1_six_photos(cli_module, use_model, fake_llm_cls, ai_reply, a1, photo_files, workdir, capsys):
    """Covers: AC-6 (boundary), CLI-1. Six photos (MAX_PHOTOS) are accepted: exit 0."""
    use_model(fake_llm_cls(ai_reply(a1)))
    assert cli_module.main(photo_files(6)) == 0


# ---------------------------------------------------------------- CLI-2, 3, 4


def test_cli_2_output_file_and_json(cli_module, use_model, fake_llm_cls, ai_reply, a1, photo_files, workdir,
                                    expected_sheet_text, draft_json_text, tmp_path, capsys):
    """Covers: AC-6 (right), CLI-2. -o out/sheet.txt: sheet file, out/sheet.json holds the draft JSON, stdout empty."""
    use_model(fake_llm_cls(ai_reply(a1)))
    out_dir = tmp_path / "out"
    out_dir.mkdir()
    rc = cli_module.main(photo_files(2) + ["-o", str(out_dir / "sheet.txt")])
    out = capsys.readouterr()
    assert rc == 0
    assert (out_dir / "sheet.txt").read_text(encoding="utf-8") == expected_sheet_text(a1) + "\n"
    assert (out_dir / "sheet.json").read_text(encoding="utf-8") == draft_json_text(a1)
    assert out.out == ""
    assert out.err == ""
    assert listing(out_dir) == ["sheet.json", "sheet.txt"]


def test_cli_2_json_is_the_draft(cli_module, use_model, fake_llm_cls, ai_reply, a1, photo_files, workdir, tmp_path,
                                 capsys):
    """Covers: AC-6 (right), CLI-2. The JSON beside the sheet parses back to the draft data (A.1)."""
    use_model(fake_llm_cls(ai_reply(a1)))
    cli_module.main(photo_files(2) + ["-o", str(tmp_path / "sheet.txt")])
    assert json.loads((tmp_path / "sheet.json").read_text(encoding="utf-8")) == a1


def test_cli_2_option_before_photos(cli_module, use_model, fake_llm_cls, ai_reply, a1, photo_files, workdir,
                                    expected_sheet_text, tmp_path, capsys):
    """Covers: AC-6 (boundary), CLI-2. -o may come before the photos."""
    use_model(fake_llm_cli := fake_llm_cls(ai_reply(a1)))
    rc = cli_module.main(["-o", str(tmp_path / "s.txt")] + photo_files(2))
    assert rc == 0
    assert (tmp_path / "s.txt").read_text(encoding="utf-8") == expected_sheet_text(a1) + "\n"
    assert (tmp_path / "s.json").exists()
    assert len(fake_llm_cli.invoke_calls) == 1


def test_cli_3_explicit_json_path(cli_module, use_model, fake_llm_cls, ai_reply, a1, photo_files, workdir,
                                  draft_json_text, tmp_path, capsys):
    """Covers: AC-6 (right), CLI-3. -o sheet.txt --json beo.json: JSON in beo.json, no sheet.json."""
    use_model(fake_llm_cls(ai_reply(a1)))
    out_dir = tmp_path / "o"
    out_dir.mkdir()
    rc = cli_module.main(photo_files(2) + ["-o", str(out_dir / "sheet.txt"), "--json", str(out_dir / "beo.json")])
    capsys.readouterr()
    assert rc == 0
    assert (out_dir / "beo.json").read_text(encoding="utf-8") == draft_json_text(a1)
    assert not (out_dir / "sheet.json").exists()
    assert listing(out_dir) == ["beo.json", "sheet.txt"]


def test_cli_4_json_without_o(cli_module, use_model, fake_llm_cls, ai_reply, a1, photo_files, workdir,
                              expected_sheet_text, draft_json_text, capsys):
    """Covers: AC-6 (right), CLI-4. --json beo.json without -o: sheet on stdout, JSON in beo.json."""
    use_model(fake_llm_cls(ai_reply(a1)))
    rc = cli_module.main(photo_files(2) + ["--json", "beo.json"])
    out = capsys.readouterr()
    assert rc == 0
    assert out.out == expected_sheet_text(a1) + "\n"
    assert (workdir / "beo.json").read_text(encoding="utf-8") == draft_json_text(a1)
    assert listing(workdir) == ["beo.json"]


def test_cli_sheet_path_ending_in_json_writes_nothing_extra(cli_module, use_model, fake_llm_cls, ai_reply, a1,
                                                            photo_files, workdir, expected_sheet_text, capsys):
    """Covers: AC-6 (boundary). -o sheet.json without --json: only that one file, holding the sheet text."""
    use_model(fake_llm_cls(ai_reply(a1)))
    rc = cli_module.main(photo_files(2) + ["-o", "sheet.json"])
    capsys.readouterr()
    assert rc == 0
    assert listing(workdir) == ["sheet.json"]
    assert (workdir / "sheet.json").read_text(encoding="utf-8") == expected_sheet_text(a1) + "\n"


# ---------------------------------------------------------------- CLI-5, 6


def test_cli_5_unread_line_exit_2(cli_module, use_model, fake_llm_cls, ai_reply, a1, photo_files, workdir,
                                  expected_sheet_text, capsys):
    """Covers: AC-6 (right), CLI-5. An unread line: exit 2, the sheet is still written, one stderr line."""
    a1["lines"][3]["qty"] = None
    use_model(fake_llm_cls(ai_reply(a1)))
    rc = cli_module.main(photo_files(2))
    out = capsys.readouterr()
    assert rc == 2
    assert out.out == expected_sheet_text(a1) + "\n"
    assert out.err == "needs checking: 1 unread line(s)\n"


def test_cli_5_two_unread_lines_count(cli_module, use_model, fake_llm_cls, ai_reply, a1, photo_files, workdir, capsys):
    """Covers: AC-6 (boundary), CLI-5. The stderr line counts the unread lines."""
    a1["lines"][1]["description"] = None
    a1["lines"][10]["qty"] = None
    use_model(fake_llm_cls(ai_reply(a1)))
    rc = cli_module.main(photo_files(2))
    assert rc == 2
    assert capsys.readouterr().err == "needs checking: 2 unread line(s)\n"


def test_cli_5_exit_2_with_o_writes_everything(cli_module, use_model, fake_llm_cls, ai_reply, a1, photo_files,
                                               workdir, expected_sheet_text, draft_json_text, tmp_path, capsys):
    """Covers: AC-6 (right), CLI-5. Exit 2 with -o: sheet and JSON written, stdout empty, stderr one line."""
    a1["lines"][3]["qty"] = None
    use_model(fake_llm_cls(ai_reply(a1)))
    rc = cli_module.main(photo_files(2) + ["-o", str(tmp_path / "sheet.txt")])
    out = capsys.readouterr()
    assert rc == 2
    assert out.out == ""
    assert out.err == "needs checking: 1 unread line(s)\n"
    assert (tmp_path / "sheet.txt").read_text(encoding="utf-8") == expected_sheet_text(a1) + "\n"
    assert (tmp_path / "sheet.json").read_text(encoding="utf-8") == draft_json_text(a1)


def test_cli_6_no_sheet(cli_module, use_model, fake_llm_cls, ai_reply, a1, photo_files, workdir, expected_sheet_text,
                        tmp_path, capsys):
    """Covers: AC-6 (right), CLI-6. guest_count null with -o: exit 2; sheet file has the no-sheet text; sheet.json written."""
    a1["guest_count"] = None
    use_model(fake_llm_cls(ai_reply(a1)))
    rc = cli_module.main(photo_files(2) + ["-o", str(tmp_path / "sheet.txt")])
    out = capsys.readouterr()
    assert rc == 2
    text = (tmp_path / "sheet.txt").read_text(encoding="utf-8")
    assert text == expected_sheet_text(a1) + "\n"
    assert "No pull sheet: guest_count could not be read" in text
    assert (tmp_path / "sheet.json").exists()
    assert out.out == ""
    assert out.err.startswith("needs checking: no pull sheet")


def test_cli_6_stderr_line_has_the_problem(cli_module, use_model, fake_llm_cls, ai_reply, a1, photo_files, workdir,
                                           capsys):
    """Covers: AC-6 (right), CLI-6. The stderr line is 'needs checking: no pull sheet (<problem>)', one line."""
    a1["guest_count"] = None
    use_model(fake_llm_cls(ai_reply(a1)))
    rc = cli_module.main(photo_files(2))
    out = capsys.readouterr()
    assert rc == 2
    assert out.err == "needs checking: no pull sheet (guest_count could not be read)\n"
    assert "No pull sheet: " in out.out


def test_cli_6_format_error_no_sheet(cli_module, use_model, fake_llm_cls, ai_reply, a1, photo_files, workdir, capsys):
    """Covers: AC-6 (right). tables -1: exit 2, stderr names tables, the output has the no-sheet line."""
    a1["tables"] = -1
    use_model(fake_llm_cls(ai_reply(a1)))
    rc = cli_module.main(photo_files(2))
    out = capsys.readouterr()
    assert rc == 2
    assert out.err.startswith("needs checking: no pull sheet (")
    assert "tables" in out.err
    assert len(out.err.strip().splitlines()) == 1
    assert "No pull sheet: " in out.out


# ---------------------------------------------------------------- CLI-7


@pytest.fixture
def good_model(use_model, fake_llm_cls, ai_reply, a1):
    llm = fake_llm_cls(ai_reply(a1))
    use_model(llm)
    return llm


def check_exit_1(cli_module, argv, capsys, workdir):
    """Exit 1 with -o and --json (nothing created), and with neither (nothing on stdout)."""
    rc = cli_module.main(argv + ["-o", "sheet.txt", "--json", "beo.json"])
    out = capsys.readouterr()
    assert rc == 1
    assert out.out == ""
    one_error_line(out.err)
    assert listing(workdir) == []
    rc = cli_module.main(argv)
    out = capsys.readouterr()
    assert rc == 1
    assert out.out == ""
    one_error_line(out.err)
    assert listing(workdir) == []
    # -o alone must not leave sheet.json behind either.
    rc = cli_module.main(argv + ["-o", "only.txt"])
    capsys.readouterr()
    assert rc == 1
    assert listing(workdir) == []


def test_cli_7_missing_photo(cli_module, good_model, photo_files, workdir, tmp_path, capsys):
    """Covers: AC-6 (wrong), CLI-7. A missing photo: exit 1, one 'error: ' line, no stdout, no files."""
    check_exit_1(cli_module, photo_files(1) + [str(tmp_path / "missing.jpg")], capsys, workdir)
    assert good_model.invoke_calls == []


def test_cli_7_heic(cli_module, good_model, photo_files, workdir, tmp_path, capsys):
    """Covers: AC-6 (wrong), CLI-7. A .heic photo: exit 1, error line, no stdout, no files."""
    heic = tmp_path / "IMG_1.heic"
    heic.write_bytes(b"heic")
    check_exit_1(cli_module, photo_files(1) + [str(heic)], capsys, workdir)


def test_cli_7_seven_photos(cli_module, good_model, photo_files, workdir, capsys):
    """Covers: AC-6 (wrong, boundary), CLI-7. Seven photos: exit 1, no model call, no files."""
    check_exit_1(cli_module, photo_files(7), capsys, workdir)
    assert good_model.invoke_calls == []


def test_cli_7_model_raises(cli_module, use_model, fake_llm_cls, photo_files, workdir, capsys):
    """Covers: AC-6 (wrong), CLI-7. The model raising: exit 1, error line, no stdout, no files."""
    use_model(fake_llm_cls(raises=RuntimeError("boom")))
    check_exit_1(cli_module, photo_files(2), capsys, workdir)


def test_cli_7_reply_without_tool_call(cli_module, use_model, fake_llm_cls, photo_files, workdir, capsys):
    """Covers: AC-6 (wrong), CLI-7. A text-only reply (VisionError): exit 1, nothing written."""
    from langchain_core.messages import AIMessage
    use_model(fake_llm_cls(AIMessage(content="no")))
    check_exit_1(cli_module, photo_files(2), capsys, workdir)


def test_cli_7_missing_api_key(cli_module, monkeypatch, photo_files, workdir, capsys):
    """Covers: AC-6 (wrong), CLI-7. MissingApiKeyError from the builder: exit 1, error line, no files."""
    from blc.llm import MissingApiKeyError

    def _raise():
        raise MissingApiKeyError("ANTHROPIC_API_KEY is not set")

    monkeypatch.setattr(cli_module, "build_vision_model", _raise)
    check_exit_1(cli_module, photo_files(2), capsys, workdir)


def test_cli_7_unwritable_sheet_creates_no_json(cli_module, good_model, photo_files, workdir, tmp_path, capsys):
    """Covers: AC-6 (wrong). -o in a folder that does not exist: exit 1, no stdout, and --json is not created."""
    rc = cli_module.main(photo_files(2) + ["-o", str(tmp_path / "no_such_dir" / "sheet.txt"), "--json", "beo.json"])
    out = capsys.readouterr()
    assert rc == 1
    assert out.out == ""
    one_error_line(out.err)
    assert listing(workdir) == []


def test_cli_7_unwritable_json_creates_no_sheet(cli_module, good_model, photo_files, workdir, tmp_path, capsys):
    """Covers: AC-6 (wrong). --json in a missing folder: exit 1, no stdout, the sheet file is not created."""
    rc = cli_module.main(photo_files(2) + ["-o", "sheet.txt", "--json", str(tmp_path / "no_such_dir" / "beo.json")])
    out = capsys.readouterr()
    assert rc == 1
    assert out.out == ""
    one_error_line(out.err)
    assert listing(workdir) == []
