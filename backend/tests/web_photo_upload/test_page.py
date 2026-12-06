"""Spec 055 section 6.3 (PAGE-1 to PAGE-3): the static page files."""
from __future__ import annotations

import re
from html.parser import HTMLParser
from pathlib import Path

import pytest

FRONTEND_DIR = Path(__file__).resolve().parents[3] / "frontend"


class _Tags(HTMLParser):
    def __init__(self):
        super().__init__()
        self.tags = []  # (tag, {attr: value or None})

    def handle_starttag(self, tag, attrs):
        self.tags.append((tag, dict(attrs)))

    handle_startendtag = handle_starttag


def _tags(html):
    p = _Tags()
    p.feed(html)
    return p.tags


@pytest.fixture
def index_html(make_client):
    r = make_client().get("/")
    assert r.status_code == 200
    return r.text


@pytest.fixture
def app_js(make_client):
    r = make_client().get("/app.js")
    assert r.status_code == 200
    return r.text


def test_page1_photo_button(index_html):
    """Covers: AC-6 (right), PAGE-1. A button id=photo-button with aria-label "Add BEO photos"."""
    buttons = [a for t, a in _tags(index_html) if t == "button" and a.get("id") == "photo-button"]
    assert len(buttons) == 1
    assert buttons[0].get("aria-label") == "Add BEO photos"


def test_page1_photo_input(index_html):
    """Covers: AC-6 (right), PAGE-1. An input id=photo-input, type=file, accept=image/*, multiple."""
    inputs = [a for t, a in _tags(index_html) if t == "input" and a.get("id") == "photo-input"]
    assert len(inputs) == 1
    attrs = inputs[0]
    assert attrs.get("type") == "file"
    assert attrs.get("accept") == "image/*"
    assert "multiple" in attrs


def test_page1_ids_are_unique(index_html):
    """Covers: AC-6 (boundary). photo-button and photo-input each appear once as an id."""
    ids = [a.get("id") for _, a in _tags(index_html)]
    assert ids.count("photo-button") == 1
    assert ids.count("photo-input") == 1


def test_page2_app_js_posts_to_endpoint_and_makes_jpeg(app_js):
    """Covers: AC-6 (right), PAGE-2. app.js mentions /api/pull-sheet and image/jpeg."""
    assert "/api/pull-sheet" in app_js
    assert "image/jpeg" in app_js


def test_page2_app_js_keeps_chat_endpoint(app_js):
    """Covers: AC-6 (right), AC-3. The chat call is still there."""
    assert "/api/chat" in app_js


def test_page3_only_three_page_files():
    """Covers: AC-6 (wrong), PAGE-3. The only html/js/css files in frontend/ are index.html, app.js, style.css."""
    found = sorted(p.name for p in FRONTEND_DIR.rglob("*") if p.is_file() and p.suffix in {".html", ".js", ".css"})
    assert found == ["app.js", "index.html", "style.css"]


def test_page3_no_other_site_sources_in_html():
    """Covers: AC-6 (wrong), PAGE-3. No script, stylesheet/font link, img or source points at http(s)://."""
    html = (FRONTEND_DIR / "index.html").read_text(encoding="utf-8")
    for tag, attrs in _tags(html):
        if tag == "script":
            assert not re.match(r"\s*(https?:)?//", attrs.get("src") or ""), attrs
        if tag == "link":
            assert not re.match(r"\s*(https?:)?//", attrs.get("href") or ""), attrs
        if tag in ("img", "source", "iframe"):
            assert not re.match(r"\s*(https?:)?//", attrs.get("src") or ""), attrs


def test_page3_no_other_site_urls_in_css():
    """Covers: AC-6 (wrong), PAGE-3. style.css has no @import or url() to another site (no web fonts)."""
    css = (FRONTEND_DIR / "style.css").read_text(encoding="utf-8")
    assert not re.search(r"url\(\s*['\"]?\s*(https?:)?//", css, re.I)
    assert not re.search(r"@import\s+(url\(\s*)?['\"]?\s*(https?:)?//", css, re.I)


def test_page3_no_other_site_imports_in_js():
    """Covers: AC-6 (wrong), PAGE-3. app.js loads no script from another site (import or importScripts)."""
    js = (FRONTEND_DIR / "app.js").read_text(encoding="utf-8")
    assert not re.search(r"importScripts\(\s*['\"]\s*(https?:)?//", js)
    assert not re.search(r"\bimport\b[^;\n]*['\"]\s*https?://", js)
    assert not re.search(r"createElement\(\s*['\"]script['\"]", js)
