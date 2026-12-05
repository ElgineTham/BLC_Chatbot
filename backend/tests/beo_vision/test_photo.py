"""Spec 052 section 6.1 (PHOTO-1 to PHOTO-5): load_photo and the photo count. Unit tests, no network."""
from __future__ import annotations

import os
from pathlib import Path

import pytest

from blc.beo_vision import (
    MAX_PHOTO_BYTES,
    MAX_PHOTOS,
    PHOTO_TYPES,
    Photo,
    PhotoError,
    load_photo,
    read_beo_photos,
)


def test_contract_constants():
    """Covers: AC-1 (right), section 3. The documented limits and suffix table."""
    assert MAX_PHOTOS == 6
    assert MAX_PHOTO_BYTES == 5 * 1024 * 1024
    assert PHOTO_TYPES == {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png", ".webp": "image/webp"}


def test_photo_error_is_value_error():
    """Covers: AC-1 (right), section 3. PhotoError is a ValueError."""
    assert issubclass(PhotoError, ValueError)


# ---------------------------------------------------------------- PHOTO-1


@pytest.mark.parametrize("name,media", [
    ("a.jpg", "image/jpeg"), ("b.JPEG", "image/jpeg"), ("c.png", "image/png"), ("d.webp", "image/webp"),
    ("e.JPG", "image/jpeg"), ("f.PnG", "image/png"), ("g.WEBP", "image/webp"), ("h.jpeg", "image/jpeg"),
])
def test_photo_1_supported_suffixes(tmp_path, name, media):
    """Covers: AC-1 (right), PHOTO-1. Name, bytes and media type for every suffix, any case."""
    p = tmp_path / name
    p.write_bytes(b"\x89bytes-" + name.encode())
    photo = load_photo(p)
    assert isinstance(photo, Photo)
    assert photo.name == name
    assert photo.data == b"\x89bytes-" + name.encode()
    assert photo.media_type == media


def test_photo_1_accepts_str_path(tmp_path):
    """Covers: AC-1 (right), PHOTO-1. A str path works like a Path."""
    p = tmp_path / "a.jpg"
    p.write_bytes(b"xyz")
    assert load_photo(str(p)).data == b"xyz"
    assert load_photo(str(p)).name == "a.jpg"


# ---------------------------------------------------------------- PHOTO-2


def test_photo_2_missing_file(tmp_path):
    """Covers: AC-1 (wrong), PHOTO-2. A missing file raises PhotoError naming the file."""
    with pytest.raises(PhotoError) as exc:
        load_photo(tmp_path / "nope.jpg")
    assert "nope.jpg" in str(exc.value)


def test_photo_2_directory(tmp_path):
    """Covers: AC-1 (wrong), PHOTO-2. A directory (even with a photo suffix) raises PhotoError naming it."""
    d = tmp_path / "folder.jpg"
    d.mkdir()
    with pytest.raises(PhotoError) as exc:
        load_photo(d)
    assert "folder.jpg" in str(exc.value)


@pytest.mark.skipif(not hasattr(os, "geteuid") or os.geteuid() == 0, reason="permissions not enforced for root")
def test_photo_2_unreadable_file(tmp_path):
    """Covers: AC-1 (wrong), PHOTO-2. A file that cannot be read raises PhotoError naming it."""
    p = tmp_path / "locked.jpg"
    p.write_bytes(b"data")
    p.chmod(0)
    try:
        with pytest.raises(PhotoError) as exc:
            load_photo(p)
        assert "locked.jpg" in str(exc.value)
    finally:
        p.chmod(0o600)


# ---------------------------------------------------------------- PHOTO-3


def test_photo_3_heic_message_says_jpeg(tmp_path):
    """Covers: AC-1 (wrong), PHOTO-3. .heic raises PhotoError naming the file and mentioning JPEG."""
    p = tmp_path / "x.heic"
    p.write_bytes(b"data")
    with pytest.raises(PhotoError) as exc:
        load_photo(p)
    assert "x.heic" in str(exc.value)
    assert "JPEG" in str(exc.value)


def test_photo_3_heic_uppercase(tmp_path):
    """Covers: AC-1 (wrong), PHOTO-3. The suffix check is case-insensitive for .HEIC too."""
    p = tmp_path / "X.HEIC"
    p.write_bytes(b"data")
    with pytest.raises(PhotoError) as exc:
        load_photo(p)
    assert "JPEG" in str(exc.value)


@pytest.mark.parametrize("name", ["x.gif", "x.txt", "noext", "x.jpg.txt", "x.bmp", "x.pdf"])
def test_photo_3_other_suffixes_rejected(tmp_path, name):
    """Covers: AC-1 (wrong), PHOTO-3. Suffixes outside PHOTO_TYPES raise PhotoError naming the file."""
    p = tmp_path / name
    p.write_bytes(b"data")
    with pytest.raises(PhotoError) as exc:
        load_photo(p)
    assert name in str(exc.value)


# ---------------------------------------------------------------- PHOTO-4


def test_photo_4_empty_file(tmp_path):
    """Covers: AC-1 (wrong, boundary), PHOTO-4. An empty file raises PhotoError naming it."""
    p = tmp_path / "a.jpg"
    p.write_bytes(b"")
    with pytest.raises(PhotoError) as exc:
        load_photo(p)
    assert "a.jpg" in str(exc.value)


def test_photo_4_one_byte_loads(tmp_path):
    """Covers: AC-1 (boundary), PHOTO-4. A one-byte file is not empty and loads."""
    p = tmp_path / "a.png"
    p.write_bytes(b"x")
    assert load_photo(p).data == b"x"


def test_photo_4_too_big(tmp_path):
    """Covers: AC-1 (wrong, boundary), PHOTO-4. MAX_PHOTO_BYTES + 1 bytes raises PhotoError naming the file."""
    p = tmp_path / "big.jpg"
    p.write_bytes(b"\0" * (MAX_PHOTO_BYTES + 1))
    with pytest.raises(PhotoError) as exc:
        load_photo(p)
    assert "big.jpg" in str(exc.value)


def test_photo_4_exactly_max_loads(tmp_path):
    """Covers: AC-1 (boundary), PHOTO-4. Exactly MAX_PHOTO_BYTES bytes loads."""
    p = tmp_path / "max.jpg"
    p.write_bytes(b"\0" * MAX_PHOTO_BYTES)
    photo = load_photo(p)
    assert len(photo.data) == MAX_PHOTO_BYTES


# ---------------------------------------------------------------- PHOTO-5


def _photos(n):
    return [Photo(f"p{i}.jpg", b"b%d" % i, "image/jpeg") for i in range(n)]


def test_photo_5_zero_photos(fake_llm_cls, ai_reply, expected_1512):
    """Covers: AC-2 (wrong, boundary), PHOTO-5. No photos: ValueError and no model call."""
    llm = fake_llm_cls(ai_reply(expected_1512))
    with pytest.raises(ValueError):
        read_beo_photos([], llm)
    assert llm.bind_calls == []
    assert llm.invoke_calls == []


def test_photo_5_too_many_photos(fake_llm_cls, ai_reply, expected_1512):
    """Covers: AC-2 (wrong, boundary), PHOTO-5. MAX_PHOTOS + 1 photos: ValueError and no model call."""
    llm = fake_llm_cls(ai_reply(expected_1512))
    with pytest.raises(ValueError):
        read_beo_photos(_photos(MAX_PHOTOS + 1), llm)
    assert llm.bind_calls == []
    assert llm.invoke_calls == []


def test_photo_5_max_photos_ok(fake_llm_cls, ai_reply, expected_1512):
    """Covers: AC-2 (boundary), PHOTO-5. Exactly MAX_PHOTOS photos: one model call."""
    llm = fake_llm_cls(ai_reply(expected_1512))
    read_beo_photos(_photos(MAX_PHOTOS), llm)
    assert len(llm.invoke_calls) == 1


def test_photo_5_one_photo_ok(fake_llm_cls, ai_reply, expected_1512):
    """Covers: AC-2 (boundary), PHOTO-5. A single photo is allowed."""
    llm = fake_llm_cls(ai_reply(expected_1512))
    read_beo_photos(_photos(1), llm)
    assert len(llm.invoke_calls) == 1
