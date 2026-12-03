"""Spec 051 section 6.3 FMT-5 to FMT-7 (AC-9, AC-10): the CLI entry point and the import boundary."""
from __future__ import annotations

import json
import subprocess
import sys

import pytest

import generate_pull_sheet as cli
from blc.sheet_generator import format_pull_sheet, generate_pull_sheet, read_beo

SCRIPT = cli.__file__


@pytest.fixture
def beo_file(tmp_path, appendix_dict):
    p = tmp_path / "beo.json"
    p.write_text(json.dumps(appendix_dict), encoding="utf-8")
    return p


def test_cli_reexports_the_public_names():
    """Covers: AC-9 (right), section 3.2. The entry point re-exports the section 3.1 names and defines main."""
    import blc.sheet_generator as pkg
    for name in ("BOX_NAMES", "CHECK", "UNKNOWN", "BeoFormatError", "BeoLine", "BeoOrder", "SheetLine", "SheetBox",
                 "CheckByHand", "PullSheet", "read_beo", "generate_pull_sheet", "format_pull_sheet"):
        assert getattr(cli, name) is getattr(pkg, name)
    assert callable(cli.main)


# ---------------------------------------------------------------- FMT-5

def test_fmt_5_success(need_data, beo_file, appendix_dict, capsys):
    """Covers: AC-9 (right), FMT-5. Exit 0; stdout is the formatted sheet plus a newline; stderr is empty."""
    rc = cli.main([str(beo_file)])
    out = capsys.readouterr()
    expected = format_pull_sheet(generate_pull_sheet(read_beo(appendix_dict)))
    assert rc == 0
    assert out.out == expected + "\n"
    assert out.err == ""


def test_fmt_5_script_run_as_process(need_data, beo_file, appendix_dict):
    """Covers: AC-9 (right), FMT-5. Running the script as a process prints the same text and exits 0."""
    proc = subprocess.run([sys.executable, SCRIPT, str(beo_file)], capture_output=True, text=True, timeout=180)
    assert proc.returncode == 0, proc.stderr
    assert proc.stdout == format_pull_sheet(generate_pull_sheet(read_beo(appendix_dict))) + "\n"
    assert proc.stderr == ""


# ---------------------------------------------------------------- FMT-6

def one_error_line(err):
    assert err.startswith("error: ")
    assert len(err.strip().splitlines()) == 1


def test_fmt_6_missing_file(tmp_path, capsys):
    """Covers: AC-9 (wrong), FMT-6. A missing file: exit 1, one 'error: ' line on stderr, nothing on stdout."""
    rc = cli.main([str(tmp_path / "nope.json")])
    out = capsys.readouterr()
    assert rc == 1
    assert out.out == ""
    one_error_line(out.err)


def test_fmt_6_invalid_json(tmp_path, capsys):
    """Covers: AC-9 (wrong), FMT-6. Invalid JSON: exit 1, 'error: ' on stderr, stdout empty."""
    p = tmp_path / "bad.json"
    p.write_text("this is not json", encoding="utf-8")
    rc = cli.main([str(p)])
    out = capsys.readouterr()
    assert rc == 1
    assert out.out == ""
    one_error_line(out.err)


def test_fmt_6_guest_count_zero(tmp_path, capsys, appendix_dict):
    """Covers: AC-9 (wrong, boundary), FMT-6. guest_count 0: exit 1; the error names guest_count."""
    appendix_dict["guest_count"] = 0
    p = tmp_path / "zero.json"
    p.write_text(json.dumps(appendix_dict), encoding="utf-8")
    rc = cli.main([str(p)])
    out = capsys.readouterr()
    assert rc == 1
    assert out.out == ""
    one_error_line(out.err)
    assert "guest_count" in out.err


def test_fmt_6_directory_is_unreadable(tmp_path, capsys):
    """Covers: AC-9 (wrong). A path that is a directory is an unreadable file: exit 1, error on stderr only."""
    rc = cli.main([str(tmp_path)])
    out = capsys.readouterr()
    assert rc == 1
    assert out.out == ""
    one_error_line(out.err)


def test_fmt_6_script_run_as_process(tmp_path):
    """Covers: AC-9 (wrong), FMT-6. As a process, a missing file exits 1 with 'error: ' on stderr, stdout empty."""
    proc = subprocess.run([sys.executable, SCRIPT, str(tmp_path / "nope.json")],
                          capture_output=True, text=True, timeout=180)
    assert proc.returncode == 1
    assert proc.stdout == ""
    one_error_line(proc.stderr)


def test_cli_empty_lines_file_succeeds(need_data, tmp_path, capsys):
    """Covers: AC-9 (boundary). A valid BEO with no lines prints a sheet and exits 0."""
    p = tmp_path / "empty.json"
    p.write_text(json.dumps({"guest_count": 10, "lines": []}), encoding="utf-8")
    assert cli.main([str(p)]) == 0
    out = capsys.readouterr()
    assert out.out.startswith("Pull sheet\n")
    assert out.err == ""


# ---------------------------------------------------------------- FMT-7 / AC-10

def test_fmt_7_import_loads_no_forbidden_module(forbidden_run):
    """Covers: AC-10 (right), FMT-7. Importing blc.sheet_generator loads no langchain*, langgraph, chromadb or ollama."""
    rep = forbidden_run("import blc.sheet_generator\n")
    assert rep["forbidden"] == []


def test_fmt_7_generate_loads_no_forbidden_module(need_data, forbidden_run, appendix_dict):
    """Covers: AC-10 (right), FMT-7. Reading, generating and formatting the example loads none of them either."""
    code = (
        "import json\n"
        "from blc.sheet_generator import read_beo, generate_pull_sheet, format_pull_sheet\n"
        "text = format_pull_sheet(generate_pull_sheet(read_beo(json.loads(%r))))\n"
        "assert 'Pull sheet' in text\n" % (json.dumps(appendix_dict),)
    )
    assert forbidden_run(code)["forbidden"] == []


def test_ac_10_import_reads_no_file(forbidden_run):
    """Covers: AC-10 (right). Importing the package opens no data file through open() or Path reads."""
    code = (
        "import builtins, pathlib\n"
        "CALLS = []\n"
        "_open = builtins.open\n"
        "def _spy_open(*a, **k):\n"
        "    CALLS.append(str(a[0]) if a else '')\n"
        "    return _open(*a, **k)\n"
        "builtins.open = _spy_open\n"
        "for _n in ('read_text', 'read_bytes', 'open'):\n"
        "    _orig = getattr(pathlib.Path, _n)\n"
        "    def _mk(_orig=_orig, _n=_n):\n"
        "        def _spy(self, *a, **k):\n"
        "            CALLS.append(str(self))\n"
        "            return _orig(self, *a, **k)\n"
        "        return _spy\n"
        "    setattr(pathlib.Path, _n, _mk())\n"
        "import blc.sheet_generator\n"
        "builtins.open = _open\n"
        "REPORT_EXTRA = {'opened': [c for c in CALLS if 'data' in c or c.endswith(('.md', '.json'))]}\n"
    )
    rep = forbidden_run(code)
    assert rep["opened"] == []
