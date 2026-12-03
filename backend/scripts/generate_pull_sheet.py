"""Pull sheet generator entry point and CLI (spec 051).

The code lives in src/blc/sheet_generator/; this file makes it importable,
re-exports the public interface and runs main().
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

_SRC = str(Path(__file__).resolve().parent.parent / "src")
if _SRC not in sys.path:
    sys.path.insert(0, _SRC)

from blc.sheet_generator import *  # noqa: E402,F401,F403
from blc.sheet_generator import (  # noqa: E402
    BeoFormatError,
    format_pull_sheet,
    generate_pull_sheet,
    read_beo,
)
from blc.tools.bev_tools import RuleFileError  # noqa: E402
from blc.tools.food_tools import FoodRulesError  # noqa: E402
from blc.tools.serv_tools import ServRulesError  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    """CLI: generate_pull_sheet.py BEO_JSON."""
    parser = argparse.ArgumentParser(description="Pull sheet from a structured BEO (JSON).")
    parser.add_argument("beo_json", metavar="BEO_JSON", type=Path)
    args = parser.parse_args(sys.argv[1:] if argv is None else argv)
    try:
        text = args.beo_json.read_text(encoding="utf-8")
        output = format_pull_sheet(generate_pull_sheet(read_beo(text)))
    except (BeoFormatError, RuleFileError, FoodRulesError, ServRulesError, OSError,
            UnicodeDecodeError) as exc:
        message = " ".join(str(exc).split())
        print(f"error: {message}", file=sys.stderr)
        return 1
    print(output)
    return 0


if __name__ == "__main__":
    sys.exit(main())
