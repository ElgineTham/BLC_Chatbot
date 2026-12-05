"""Spec 052 section 6.4 (CLI-1 to CLI-5): the read_beo_photos.py entry point. Unit tests with a scripted fake model."""
from __future__ import annotations

import copy
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]


def expected_text(data):
    return json.dumps(data, indent=2) + "\n"


def one_error_line(err):
    assert err.startswith("error: ")
    assert len(err.strip().splitlines()) == 1


def test_cli_has_main(cli_module):
    """Covers: AC-7 (right), section 3.1. The entry point defines main()."""
    assert callable(cli_module.main)


# ---------------------------------------------------------------- CLI-1


def test_cli_1_stdout(cli_module, use_model, fake_llm_cls, ai_reply, expected_1512, photo_files, capsys):
    """Covers: AC-7 (right), CLI-1. Exit 0; stdout is the JSON plus a newline; stderr is empty."""
    use_model(fake_llm_cls(ai_reply(expected_1512)))
    rc = cli_module.main(photo_files(2))
    out = capsys.readouterr()
    assert rc == 0
    assert out.out == expected_text(expected_1512)
    assert out.err == ""


def test_cli_1_stdout_is_valid_json(cli_module, use_model, fake_llm_cls, ai_reply, expected_1512, photo_files, capsys):
    """Covers: AC-7 (right), CLI-1. What reaches stdout parses back to the draft data."""
    use_model(fake_llm_cls(ai_reply(expected_1512)))
    cli_module.main(photo_files(2))
    assert json.loads(capsys.readouterr().out) == expected_1512


def test_cli_1_photos_sent_in_argument_order(cli_module, use_model, fake_llm_cls, ai_reply, expected_1512,
                                             photo_files, capsys):
    """Covers: AC-7 (right), AC-3. The CLI passes its photos to the model in command-line order."""
    import base64
    llm = fake_llm_cls(ai_reply(expected_1512))
    use_model(llm)
    paths = photo_files(2)
    cli_module.main(paths)
    text = repr(llm.invoke_calls[0][0])
    first = base64.b64encode(b"photo-0").decode()
    second = base64.b64encode(b"photo-1").decode()
    assert text.index(first) < text.index(second)


def test_cli_1_single_photo(cli_module, use_model, fake_llm_cls, ai_reply, expected_1512, photo_files, capsys):
    """Covers: AC-7 (boundary). One photo is enough: exit 0."""
    use_model(fake_llm_cls(ai_reply(expected_1512)))
    assert cli_module.main(photo_files(1)) == 0


def test_cli_1_six_photos(cli_module, use_model, fake_llm_cls, ai_reply, expected_1512, photo_files, capsys):
    """Covers: AC-7 (boundary). MAX_PHOTOS (6) photos are accepted: exit 0."""
    use_model(fake_llm_cls(ai_reply(expected_1512)))
    assert cli_module.main(photo_files(6)) == 0


def test_cli_1_normalises_model_output(cli_module, use_model, fake_llm_cls, ai_reply, expected_1512, photo_files,
                                       capsys):
    """Covers: AC-7 (right), AC-4. The written JSON is draft.data: key order fixed, extras dropped."""
    args = {k: expected_1512[k] for k in reversed(list(expected_1512))}
    args["customer"] = "X"
    use_model(fake_llm_cls(ai_reply(args)))
    assert cli_module.main(photo_files(2)) == 0
    assert capsys.readouterr().out == expected_text(expected_1512)


# ---------------------------------------------------------------- CLI-2


def test_cli_2_output_file(cli_module, use_model, fake_llm_cls, ai_reply, expected_1512, photo_files, tmp_path, capsys):
    """Covers: AC-7 (right), CLI-2. With -o the file holds the JSON; stdout is empty."""
    use_model(fake_llm_cls(ai_reply(expected_1512)))
    out_path = tmp_path / "out.json"
    rc = cli_module.main(photo_files(2) + ["-o", str(out_path)])
    out = capsys.readouterr()
    assert rc == 0
    assert out_path.read_text(encoding="utf-8") == expected_text(expected_1512)
    assert out.out == ""
    assert out.err == ""


def test_cli_2_long_option_before_photos(cli_module, use_model, fake_llm_cls, ai_reply, expected_1512, photo_files,
                                         tmp_path, capsys):
    """Covers: AC-7 (boundary). -o may come before the photos."""
    use_model(fake_llm_cls(ai_reply(expected_1512)))
    out_path = tmp_path / "first.json"
    rc = cli_module.main(["-o", str(out_path)] + photo_files(2))
    assert rc == 0
    assert json.loads(out_path.read_text(encoding="utf-8")) == expected_1512


# ---------------------------------------------------------------- CLI-3


def test_cli_3_unreadable_guest_count(cli_module, use_model, fake_llm_cls, ai_reply, expected_1512, photo_files,
                                      capsys):
    """Covers: AC-7 (right), CLI-3. guest_count null: exit 2, JSON still written, stderr names guest_count."""
    args = copy.deepcopy(expected_1512)
    args["guest_count"] = None
    use_model(fake_llm_cls(ai_reply(args)))
    rc = cli_module.main(photo_files(2))
    out = capsys.readouterr()
    assert rc == 2
    assert json.loads(out.out) == args
    assert out.err.strip() == "could not read: guest_count"
    assert len(out.err.strip().splitlines()) == 1


def test_cli_3_several_paths_in_order(cli_module, use_model, fake_llm_cls, ai_reply, expected_1512, photo_files,
                                      capsys):
    """Covers: AC-7 (right), CLI-3. The stderr line lists every path, comma separated, in unreadable order."""
    args = copy.deepcopy(expected_1512)
    args["guest_count"] = None
    args["lines"][1]["qty"] = None
    args["lines"][3]["description"] = None
    use_model(fake_llm_cls(ai_reply(args)))
    rc = cli_module.main(photo_files(2))
    out = capsys.readouterr()
    assert rc == 2
    assert out.err.strip() == "could not read: guest_count, lines[1].qty, lines[3].description"


def test_cli_3_exit_2_with_output_file(cli_module, use_model, fake_llm_cls, ai_reply, expected_1512, photo_files,
                                       tmp_path, capsys):
    """Covers: AC-7 (right), CLI-3. Exit 2 with -o still writes the file; stdout stays empty."""
    args = copy.deepcopy(expected_1512)
    args["lines"][0]["qty"] = None
    use_model(fake_llm_cls(ai_reply(args)))
    out_path = tmp_path / "partial.json"
    rc = cli_module.main(photo_files(2) + ["-o", str(out_path)])
    out = capsys.readouterr()
    assert rc == 2
    assert out.out == ""
    assert json.loads(out_path.read_text(encoding="utf-8")) == args
    assert out.err.strip() == "could not read: lines[0].qty"


# ---------------------------------------------------------------- CLI-4


@pytest.fixture
def good_model(use_model, fake_llm_cls, ai_reply, expected_1512):
    llm = fake_llm_cls(ai_reply(expected_1512))
    use_model(llm)
    return llm


def check_exit_1(cli_module, argv, capsys, out_path):
    rc = cli_module.main(argv + ["-o", str(out_path)])
    out = capsys.readouterr()
    assert rc == 1
    assert out.out == ""
    one_error_line(out.err)
    assert not out_path.exists()
    # Same without -o: nothing on stdout either.
    rc = cli_module.main(argv)
    out = capsys.readouterr()
    assert rc == 1
    assert out.out == ""
    one_error_line(out.err)


def test_cli_4_missing_photo(cli_module, good_model, photo_files, tmp_path, capsys):
    """Covers: AC-7 (wrong), CLI-4. A missing photo: exit 1, one 'error: ' line, no stdout, no OUT file."""
    argv = photo_files(1) + [str(tmp_path / "missing.jpg")]
    check_exit_1(cli_module, argv, capsys, tmp_path / "out.json")
    assert good_model.invoke_calls == []


def test_cli_4_heic_photo(cli_module, good_model, photo_files, tmp_path, capsys):
    """Covers: AC-7 (wrong), CLI-4. A .heic photo: exit 1 with a JPEG hint, nothing on stdout, no OUT file."""
    heic = tmp_path / "IMG_1.heic"
    heic.write_bytes(b"heic")
    argv = photo_files(1) + [str(heic)]
    rc = cli_module.main(argv + ["-o", str(tmp_path / "out.json")])
    out = capsys.readouterr()
    assert rc == 1
    assert out.out == ""
    one_error_line(out.err)
    assert "JPEG" in out.err
    assert not (tmp_path / "out.json").exists()


def test_cli_4_seven_photos(cli_module, good_model, photo_files, tmp_path, capsys):
    """Covers: AC-7 (wrong, boundary), CLI-4. 7 photos: exit 1, no model call, no OUT file."""
    check_exit_1(cli_module, photo_files(7), capsys, tmp_path / "out.json")
    assert good_model.invoke_calls == []


def test_cli_4_model_raises(cli_module, use_model, fake_llm_cls, photo_files, tmp_path, capsys):
    """Covers: AC-7 (wrong), CLI-4. The model raising: exit 1, one 'error: ' line, no stdout, no OUT file."""
    use_model(fake_llm_cls(raises=RuntimeError("boom")))
    check_exit_1(cli_module, photo_files(2), capsys, tmp_path / "out.json")


def test_cli_4_reply_without_tool_call(cli_module, use_model, fake_llm_cls, photo_files, tmp_path, capsys):
    """Covers: AC-7 (wrong), AC-6. A text-only reply: exit 1, nothing written."""
    from langchain_core.messages import AIMessage
    use_model(fake_llm_cls(AIMessage(content="no")))
    check_exit_1(cli_module, photo_files(2), capsys, tmp_path / "out.json")


def test_cli_4_no_api_key(cli_module, monkeypatch, photo_files, tmp_path, capsys):
    """Covers: AC-7 (wrong), AC-8 (wrong), CLI-4. MissingApiKeyError from the model builder: exit 1, no OUT file."""
    import blc.beo_vision as pkg
    from blc.llm import MissingApiKeyError

    def _raise():
        raise MissingApiKeyError("ANTHROPIC_API_KEY is not set")

    monkeypatch.setattr(pkg, "build_vision_model", _raise)
    monkeypatch.setattr(cli_module, "build_vision_model", _raise, raising=False)
    check_exit_1(cli_module, photo_files(2), capsys, tmp_path / "out.json")


def test_cli_4_unwritable_output(cli_module, good_model, photo_files, tmp_path, capsys):
    """Covers: AC-7 (wrong). An OUT path in a folder that does not exist: exit 1, stdout empty."""
    rc = cli_module.main(photo_files(2) + ["-o", str(tmp_path / "no_such_dir" / "out.json")])
    out = capsys.readouterr()
    assert rc == 1
    assert out.out == ""
    one_error_line(out.err)


# ---------------------------------------------------------------- CLI-5


def test_cli_5_output_feeds_generate_pull_sheet(cli_module, use_model, fake_llm_cls, ai_reply, expected_1512,
                                                photo_files, tmp_path, capsys):
    """Covers: AC-7 (right), CLI-5. The exit-0 file goes through generate_pull_sheet.py: exit 0 and a sheet."""
    if not (ROOT / "data" / "pull_sheet").is_dir():
        pytest.skip("data/pull_sheet/ is missing")
    import generate_pull_sheet as gen_cli
    use_model(fake_llm_cls(ai_reply(expected_1512)))
    out_path = tmp_path / "beo.json"
    assert cli_module.main(photo_files(2) + ["-o", str(out_path)]) == 0
    capsys.readouterr()
    rc = gen_cli.main([str(out_path)])
    out = capsys.readouterr()
    assert rc == 0
    assert out.out.startswith("Pull sheet\n")
    assert "BEO #: 00014068" in out.out
    assert out.err == ""
