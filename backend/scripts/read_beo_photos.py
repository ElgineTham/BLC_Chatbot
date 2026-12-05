"""BEO photo reader entry point and CLI (spec 052).

The code lives in src/blc/beo_vision/; this file makes it importable,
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

from blc.beo_vision import *  # noqa: E402,F401,F403
from blc.beo_vision import (  # noqa: E402
    PhotoError,
    VisionError,
    build_vision_model,
    load_photo,
    read_beo_photos,
)
from blc.llm import MissingApiKeyError  # noqa: E402


def _fail(exc: Exception) -> int:
    print(f"error: {' '.join(str(exc).split())}", file=sys.stderr)
    return 1


def main(argv: list[str] | None = None) -> int:
    """CLI: read_beo_photos.py PHOTO [PHOTO ...] [-o OUT]."""
    parser = argparse.ArgumentParser(description="Read the photos of one BEO into BEO JSON.")
    parser.add_argument("photos", metavar="PHOTO", nargs="+", type=Path)
    parser.add_argument("-o", "--output", metavar="OUT", type=Path)
    args = parser.parse_args(sys.argv[1:] if argv is None else argv)
    load_dotenv()
    try:
        photos = [load_photo(path) for path in args.photos]
        draft = read_beo_photos(photos, build_vision_model())
        text = json.dumps(draft.data, indent=2) + "\n"
        if args.output is not None:
            args.output.write_text(text, encoding="utf-8")
    except (PhotoError, ValueError, VisionError, MissingApiKeyError, OSError) as exc:
        return _fail(exc)
    if args.output is None:
        sys.stdout.write(text)
    if draft.unreadable:
        print(f"could not read: {', '.join(draft.unreadable)}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
