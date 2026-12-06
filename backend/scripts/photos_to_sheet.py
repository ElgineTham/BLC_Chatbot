"""BEO photos to pull sheet entry point and CLI (spec 054).

The code lives in src/blc/photo_sheet/; this file makes it importable,
re-exports the public interface and runs main().
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

_SRC = str(Path(__file__).resolve().parent.parent / "src")
if _SRC not in sys.path:
    sys.path.insert(0, _SRC)

from dotenv import load_dotenv  # noqa: E402

from blc.beo_vision import (  # noqa: E402
    PhotoError,
    VisionError,
    build_vision_model,
    load_photo,
)
from blc.llm import MissingApiKeyError  # noqa: E402
from blc.photo_sheet import *  # noqa: E402,F401,F403
from blc.photo_sheet import format_photo_sheet, photos_to_pull_sheet  # noqa: E402


def _fail(exc: Exception) -> int:
    print(f"error: {' '.join(str(exc).split())}", file=sys.stderr)
    return 1


def _json_path(args: argparse.Namespace) -> Path | None:
    if args.json is not None:
        return args.json
    if args.output is not None and args.output.suffix != ".json":
        return args.output.with_suffix(".json")
    return None


def _write_all(targets: tuple[tuple[Path | None, str], ...]) -> None:
    """Write every file, or leave none of them on disk. Folders are not created."""
    written: list[Path] = []
    try:
        for path, content in targets:
            if path is not None:
                written.append(path)
                path.write_text(content, encoding="utf-8")
    except OSError:
        for path in written:
            path.unlink(missing_ok=True)
        raise


def main(argv: list[str] | None = None) -> int:
    """CLI: photos_to_sheet.py PHOTO [PHOTO ...] [-o SHEET] [--json BEO_JSON]."""
    parser = argparse.ArgumentParser(description="Read BEO photos and make the pull sheet.")
    parser.add_argument("photos", metavar="PHOTO", nargs="+", type=Path)
    parser.add_argument("-o", "--output", metavar="SHEET", type=Path)
    parser.add_argument("--json", metavar="BEO_JSON", type=Path)
    args = parser.parse_args(sys.argv[1:] if argv is None else argv)
    load_dotenv()
    json_path = _json_path(args)
    try:
        photos = [load_photo(path) for path in args.photos]
        result = photos_to_pull_sheet(photos, build_vision_model())
        text = format_photo_sheet(result) + "\n"
        draft_text = json.dumps(result.draft.data, indent=2) + "\n"
        _write_all(((args.output, text), (json_path, draft_text)))
    except (PhotoError, ValueError, VisionError, MissingApiKeyError, OSError) as exc:
        return _fail(exc)
    if args.output is None:
        sys.stdout.write(text)
    if result.sheet is None:
        print(f"needs checking: no pull sheet ({result.problem})", file=sys.stderr)
        return 2
    if result.unread_lines:
        print(f"needs checking: {len(result.unread_lines)} unread line(s)", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
