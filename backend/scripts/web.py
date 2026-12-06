"""Web chat entry point (spec 032): serves the chat page and the streaming API."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

_SRC = str(Path(__file__).resolve().parent.parent / "src")
if _SRC not in sys.path:
    sys.path.insert(0, _SRC)

from blc.web import (  # noqa: E402
    ALLOWED_ROLES,
    ERROR_MESSAGE,
    LOGO_URL,
    MANIFEST_URL,
    MAX_QUESTION_CHARS,
    NO_PHOTO_SHEET_MESSAGE,
    PHOTO_ERROR_MESSAGE,
    PHOTO_SHEET_URL,
    Answerer,
    ChatTurn,
    PhotoSheetMaker,
    build_answerer,
    build_sheet_maker,
    create_app,
)
from blc.beo_vision import build_vision_model  # noqa: E402
from blc.llm import MissingApiKeyError  # noqa: E402

DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 8000

__all__ = [
    "ALLOWED_ROLES", "ERROR_MESSAGE", "LOGO_URL", "MANIFEST_URL", "MAX_QUESTION_CHARS",
    "NO_PHOTO_SHEET_MESSAGE", "PHOTO_ERROR_MESSAGE", "PHOTO_SHEET_URL", "PhotoSheetMaker",
    "Answerer", "ChatTurn", "build_answerer", "build_sheet_maker", "create_app", "main",
]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Bay Laurel Catering web chat")
    parser.add_argument("--host", default=DEFAULT_HOST)
    parser.add_argument("--port", type=int, default=DEFAULT_PORT)
    args = parser.parse_args(argv)

    import chat  # heavy imports (LangChain, Chroma) only when serving

    started = chat.start_stack()
    if started is None:
        return 1
    llm, store = started

    import uvicorn

    try:
        drink_catalog = chat.load_catalog()
    except (chat.RuleFileError, OSError):
        drink_catalog = None
    try:
        make_sheet = build_sheet_maker(build_vision_model())
    except MissingApiKeyError:
        make_sheet = None
    app = create_app(build_answerer(llm, store, drink_catalog), make_sheet)
    uvicorn.run(app, host=args.host, port=args.port)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
