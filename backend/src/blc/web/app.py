"""The FastAPI app: chat API plus the static page."""

from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from fastapi.concurrency import run_in_threadpool
from fastapi.staticfiles import StaticFiles

from blc.photo_sheet import format_photo_sheet
from blc.web.answerer import Answerer
from blc.web.photo_request import PHOTO_SHEET_URL, PhotoTooLarge, parse_photo_request
from blc.web.requests import BadRequest, parse_chat_request
from blc.web.sheet_maker import PhotoSheetMaker
from blc.web.stream import stream_answer

FRONTEND_DIR = Path(__file__).resolve().parents[4] / "frontend"
LOGO_URL = "/assets/blc_logo.png"
MANIFEST_URL = "/manifest.webmanifest"
NDJSON = "application/x-ndjson"
PHOTO_ERROR_MESSAGE = "Sorry, I couldn't read those photos. Please try again."
NO_PHOTO_SHEET_MESSAGE = "Making pull sheets from photos isn't set up on this server."


def create_app(answer: Answerer, make_sheet: PhotoSheetMaker | None = None) -> FastAPI:
    """The web app (API + page). `answer` is called only from POST /api/chat,
    `make_sheet` only from POST PHOTO_SHEET_URL (503 when None)."""
    app = FastAPI()

    @app.get("/")
    def index() -> FileResponse:
        return FileResponse(FRONTEND_DIR / "index.html", media_type="text/html")

    @app.get("/style.css")
    def stylesheet() -> FileResponse:
        return FileResponse(FRONTEND_DIR / "style.css", media_type="text/css")

    @app.get("/app.js")
    def script() -> FileResponse:
        return FileResponse(FRONTEND_DIR / "app.js", media_type="text/javascript")

    @app.get("/api/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.get(MANIFEST_URL)
    def manifest() -> FileResponse:
        return FileResponse(
            FRONTEND_DIR / "manifest.webmanifest", media_type="application/manifest+json"
        )

    @app.post("/api/chat")
    async def chat(request: Request):
        try:
            body = await request.json()
            question, history = parse_chat_request(body)
        except (BadRequest, ValueError) as exc:
            message = str(exc) if isinstance(exc, BadRequest) else "Body must be JSON."
            return JSONResponse({"error": message}, status_code=400)
        return StreamingResponse(stream_answer(answer, question, history), media_type=NDJSON)

    @app.post(PHOTO_SHEET_URL)
    async def pull_sheet(request: Request):
        if make_sheet is None:
            return JSONResponse({"error": NO_PHOTO_SHEET_MESSAGE}, status_code=503)
        try:
            photos = parse_photo_request(await request.json())
        except PhotoTooLarge as exc:
            return JSONResponse({"error": str(exc)}, status_code=413)
        except (BadRequest, ValueError) as exc:
            message = str(exc) if isinstance(exc, BadRequest) else "Body must be JSON."
            return JSONResponse({"error": message}, status_code=400)
        try:
            result = await run_in_threadpool(make_sheet, photos)
            text = format_photo_sheet(result)
        except Exception:
            return JSONResponse({"error": PHOTO_ERROR_MESSAGE}, status_code=502)
        unread = len(result.unread_lines)
        has_sheet = result.sheet is not None
        return {
            "text": text,
            "has_sheet": has_sheet,
            "needs_checking": not has_sheet or unread > 0,
            "unread_lines": unread,
            "beo": result.draft.data,
        }

    app.mount("/assets", StaticFiles(directory=FRONTEND_DIR / "assets"), name="assets")
    return app
