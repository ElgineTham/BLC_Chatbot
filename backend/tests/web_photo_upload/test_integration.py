"""Spec 055 section 6.4 (REAL-1, AC-7): real Haiku through POST /api/pull-sheet. Skipped without the key or photos."""
from __future__ import annotations

import base64
import os
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[3]
PHOTO_DIR = ROOT / "data" / "pull_sheet" / "beo_examples"
NAMES = ["IMG_1512.jpg", "IMG_1513.jpg"]


def _load_env():
    try:
        from dotenv import load_dotenv

        load_dotenv(ROOT / ".env")
    except ImportError:
        pass


@pytest.mark.integration
def test_real1_two_photos_make_a_sheet():
    """Covers: AC-7 (right), REAL-1. Real key and photos: 200; text has CHECK_TITLE, "Pull sheet", "- Guests: 70"."""
    _load_env()
    if not (os.environ.get("ANTHROPIC_API_KEY") or "").strip():
        pytest.skip("ANTHROPIC_API_KEY is not set")
    if not all((PHOTO_DIR / n).is_file() for n in NAMES):
        pytest.skip("BEO example photos are missing")

    from blc.beo_vision import build_vision_model
    from blc.photo_sheet import CHECK_TITLE
    from blc.web import PHOTO_SHEET_URL, build_sheet_maker, create_app
    from web import ChatTurn

    def fake_answer(question, history, on_token):
        return ChatTurn(reply="x", history=[])

    client = TestClient(create_app(fake_answer, build_sheet_maker(build_vision_model())))
    photos = [
        {"name": n, "media_type": "image/jpeg", "data": base64.b64encode((PHOTO_DIR / n).read_bytes()).decode("ascii")}
        for n in NAMES
    ]
    r = client.post(PHOTO_SHEET_URL, json={"photos": photos})
    assert r.status_code == 200, r.text
    text = r.json()["text"]
    assert CHECK_TITLE in text
    assert "Pull sheet" in text
    assert "- Guests: 70" in text
