"""Spec 055 section 6.1 (API-1 to API-10): POST /api/pull-sheet."""
from __future__ import annotations

import pytest

from blc.beo_vision import MAX_PHOTO_BYTES, MAX_PHOTOS, PHOTO_TYPES, Photo, VisionError
from blc.photo_sheet import NO_SHEET_TITLE, format_photo_sheet
from blc.web import NO_PHOTO_SHEET_MESSAGE, PHOTO_ERROR_MESSAGE, PHOTO_SHEET_URL


def test_constants_values():
    """Covers: AC-1 (right). The three public strings have the spec's values."""
    assert PHOTO_SHEET_URL == "/api/pull-sheet"
    assert PHOTO_ERROR_MESSAGE == "Sorry, I couldn't read those photos. Please try again."
    assert NO_PHOTO_SHEET_MESSAGE == "Making pull sheets from photos isn't set up on this server."


# ---- API-1 / API-2

def test_api1_valid_request_body(make_client, fake_maker_cls, ok_result, photo_item, post_photos):
    """Covers: AC-1 (right), API-1. 200 with text, has_sheet, needs_checking, unread_lines, beo."""
    client = make_client(fake_maker_cls(ok_result))
    r = post_photos(client, [photo_item("a.jpg", "image/jpeg", b"one"), photo_item("b.png", "image/png", b"two")])
    assert r.status_code == 200
    body = r.json()
    assert body["text"] == format_photo_sheet(ok_result)
    assert body["has_sheet"] is True
    assert body["needs_checking"] is False
    assert body["unread_lines"] == 0
    assert body["beo"] == ok_result.draft.data
    assert set(body) == {"text", "has_sheet", "needs_checking", "unread_lines", "beo"}


def test_api2_maker_gets_decoded_photos_in_order(make_client, fake_maker_cls, ok_result, photo_item, post_photos):
    """Covers: AC-2 (right), API-2. Called once with Photo(name, decoded bytes, media_type) in request order."""
    maker = fake_maker_cls(ok_result)
    client = make_client(maker)
    post_photos(client, [photo_item("a.jpg", "image/jpeg", b"\x00\x01one"), photo_item("b.png", "image/png", b"two")])
    assert maker.calls == [[Photo("a.jpg", b"\x00\x01one", "image/jpeg"), Photo("b.png", b"two", "image/png")]]


def test_api2_order_is_request_order_not_sorted(make_client, fake_maker_cls, ok_result, photo_item, post_photos):
    """Covers: AC-2 (boundary). Names that sort the other way keep the request order."""
    maker = fake_maker_cls(ok_result)
    client = make_client(maker)
    post_photos(client, [photo_item("z.jpg", raw=b"z"), photo_item("a.jpg", raw=b"a")])
    assert [p.name for p in maker.calls[0]] == ["z.jpg", "a.jpg"]


@pytest.mark.parametrize("media_type", sorted(set(PHOTO_TYPES.values())))
def test_every_photo_type_accepted(media_type, make_client, fake_maker_cls, ok_result, photo_item, post_photos):
    """Covers: AC-1 (right). Each media type in PHOTO_TYPES' values is accepted."""
    maker = fake_maker_cls(ok_result)
    r = post_photos(make_client(maker), [photo_item("p", media_type, b"x")])
    assert r.status_code == 200
    assert maker.calls[0][0].media_type == media_type


# ---- API-3 / API-4

def test_api3_unread_line_needs_checking(make_client, fake_maker_cls, unread_result, photo_item, post_photos):
    """Covers: AC-1 (right), API-3. One unread line: has sheet, needs_checking true, unread_lines 1."""
    r = post_photos(make_client(fake_maker_cls(unread_result)), [photo_item()])
    body = r.json()
    assert r.status_code == 200
    assert body["has_sheet"] is True
    assert body["needs_checking"] is True
    assert body["unread_lines"] == 1
    assert body["text"] == format_photo_sheet(unread_result)


def test_api4_no_sheet_result(make_client, fake_maker_cls, nosheet_result, photo_item, post_photos):
    """Covers: AC-1 (right), API-4. A no-sheet result is still 200: has_sheet false, needs_checking true."""
    r = post_photos(make_client(fake_maker_cls(nosheet_result)), [photo_item()])
    body = r.json()
    assert r.status_code == 200
    assert body["has_sheet"] is False
    assert body["needs_checking"] is True
    assert body["unread_lines"] == len(nosheet_result.unread_lines)
    assert NO_SHEET_TITLE in body["text"]
    assert body["beo"] == nosheet_result.draft.data


# ---- API-5 / API-6 (400)

@pytest.mark.parametrize(
    "raw",
    [b"not json", b"", b"[1, 2]", b"{}", b'{"photos": "x"}', b'{"photos": null}', b'{"photos": {}}', b'{"photos": []}'],
)
def test_api5_bad_body_400(raw, make_client, fake_maker_cls, ok_result):
    """Covers: AC-1 (wrong), AC-2 (wrong), API-5. Not JSON, no photos, not a list, empty list: 400, maker not called."""
    maker = fake_maker_cls(ok_result)
    r = make_client(maker).post(PHOTO_SHEET_URL, content=raw, headers={"content-type": "application/json"})
    assert r.status_code == 400
    assert r.json()["error"]
    assert maker.calls == []


def test_api5_seven_photos_400(make_client, fake_maker_cls, ok_result, photo_item, post_photos):
    """Covers: AC-1 (boundary), AC-2 (wrong), API-5. MAX_PHOTOS + 1 photos: 400, maker not called."""
    maker = fake_maker_cls(ok_result)
    r = post_photos(make_client(maker), [photo_item(f"{i}.jpg") for i in range(MAX_PHOTOS + 1)])
    assert r.status_code == 400
    assert r.json()["error"]
    assert maker.calls == []


def test_api8_six_photos_200(make_client, fake_maker_cls, ok_result, photo_item, post_photos):
    """Covers: AC-1 (boundary), AC-2 (boundary), API-8. MAX_PHOTOS photos: 200 and the maker gets all of them."""
    maker = fake_maker_cls(ok_result)
    r = post_photos(make_client(maker), [photo_item(f"{i}.jpg", raw=bytes([i + 1])) for i in range(MAX_PHOTOS)])
    assert r.status_code == 200
    assert len(maker.calls) == 1
    assert [p.name for p in maker.calls[0]] == [f"{i}.jpg" for i in range(MAX_PHOTOS)]


def test_one_photo_200(make_client, fake_maker_cls, ok_result, photo_item, post_photos):
    """Covers: AC-1 (boundary). The lower limit of one photo is accepted."""
    r = post_photos(make_client(fake_maker_cls(ok_result)), [photo_item()])
    assert r.status_code == 200


def _item(**over):
    base = {"name": "a.jpg", "media_type": "image/jpeg", "data": "YWJj"}
    base.update(over)
    return base


def _without(key):
    d = _item()
    del d[key]
    return d


BAD_ITEMS = [
    pytest.param(5, "photos[0]", id="item-int"),
    pytest.param("text", "photos[0]", id="item-string"),
    pytest.param([1], "photos[0]", id="item-list"),
    pytest.param(None, "photos[0]", id="item-null"),
    pytest.param(_item(name=""), "photos[0].name", id="name-empty"),
    pytest.param(_item(name="   "), "photos[0].name", id="name-blank"),
    pytest.param(_item(name=5), "photos[0].name", id="name-int"),
    pytest.param(_without("name"), "photos[0].name", id="name-missing"),
    pytest.param(_item(media_type="image/heic"), "photos[0].media_type", id="type-heic"),
    pytest.param(_item(media_type="text/plain"), "photos[0].media_type", id="type-text"),
    pytest.param(_item(media_type=""), "photos[0].media_type", id="type-empty"),
    pytest.param(_without("media_type"), "photos[0].media_type", id="type-missing"),
    pytest.param(_item(data="%%%"), "photos[0].data", id="data-not-base64"),
    pytest.param(_item(data=""), "photos[0].data", id="data-empty"),
    pytest.param(_item(data=12), "photos[0].data", id="data-int"),
    pytest.param(_without("data"), "photos[0].data", id="data-missing"),
]


@pytest.mark.parametrize("item,field", BAD_ITEMS)
def test_api6_bad_item_400_names_field(item, field, make_client, fake_maker_cls, ok_result, post_photos):
    """Covers: AC-1 (wrong), AC-2 (wrong), API-6. 400 whose error names the field; maker not called."""
    maker = fake_maker_cls(ok_result)
    r = post_photos(make_client(maker), [item])
    assert r.status_code == 400
    assert field in r.json()["error"]
    assert maker.calls == []


def test_api6_error_names_the_right_index(make_client, fake_maker_cls, ok_result, photo_item, post_photos):
    """Covers: AC-1 (wrong), API-6. A bad second photo is reported as photos[1], not photos[0]."""
    maker = fake_maker_cls(ok_result)
    r = post_photos(make_client(maker), [photo_item(), _item(data="%%%")])
    assert r.status_code == 400
    err = r.json()["error"]
    assert "photos[1].data" in err
    assert maker.calls == []


# ---- API-7 (413)

def test_api7_over_limit_413_names_photo(make_client, fake_maker_cls, ok_result, photo_item, post_photos):
    """Covers: AC-1 (wrong), AC-2 (wrong), API-7. MAX_PHOTO_BYTES + 1 decoded bytes: 413 naming the photo."""
    maker = fake_maker_cls(ok_result)
    big = photo_item("huge_photo.jpg", "image/jpeg", b"\x01" * (MAX_PHOTO_BYTES + 1))
    r = post_photos(make_client(maker), [big])
    assert r.status_code == 413
    assert "huge_photo.jpg" in r.json()["error"]
    assert maker.calls == []


def test_api7_exactly_limit_200(make_client, fake_maker_cls, ok_result, photo_item, post_photos):
    """Covers: AC-1 (boundary), API-7. Exactly MAX_PHOTO_BYTES decoded bytes is accepted."""
    maker = fake_maker_cls(ok_result)
    exact = photo_item("exact.jpg", "image/jpeg", b"\x01" * MAX_PHOTO_BYTES)
    r = post_photos(make_client(maker), [exact])
    assert r.status_code == 200
    assert len(maker.calls[0][0].data) == MAX_PHOTO_BYTES


def test_api7_second_photo_too_big_names_it(make_client, fake_maker_cls, ok_result, photo_item, post_photos):
    """Covers: AC-1 (wrong), API-7. Only the oversized photo is named; the maker is not called."""
    maker = fake_maker_cls(ok_result)
    big = photo_item("second_big.png", "image/png", b"\x01" * (MAX_PHOTO_BYTES + 1))
    r = post_photos(make_client(maker), [photo_item("small_one.jpg"), big])
    assert r.status_code == 413
    err = r.json()["error"]
    assert "second_big.png" in err
    assert "small_one.jpg" not in err
    assert maker.calls == []


# ---- API-9 (502)

@pytest.mark.parametrize("exc", [VisionError("model said no: secret-detail"), RuntimeError("boom secret-detail"),
                                 ValueError("bad secret-detail")])
def test_api9_maker_raises_502(exc, make_client, fake_maker_cls, photo_item, post_photos):
    """Covers: AC-1 (wrong), API-9. Any exception from the maker: 502 with PHOTO_ERROR_MESSAGE, no detail leaked."""
    maker = fake_maker_cls(raises=exc)
    r = post_photos(make_client(maker), [photo_item()])
    assert r.status_code == 502
    assert r.json() == {"error": PHOTO_ERROR_MESSAGE}
    assert len(maker.calls) == 1


# ---- API-10 / AC-3

def test_api10_no_maker_503(make_client, photo_item, post_photos):
    """Covers: AC-3 (wrong), API-10. create_app(answer) alone: the endpoint answers 503 with NO_PHOTO_SHEET_MESSAGE."""
    r = post_photos(make_client(), [photo_item()])
    assert r.status_code == 503
    assert r.json() == {"error": NO_PHOTO_SHEET_MESSAGE}


def test_api10_no_maker_explicit_none_503(fake_answer, photo_item):
    """Covers: AC-3 (wrong). make_sheet=None passed explicitly gives the same 503."""
    from fastapi.testclient import TestClient

    from blc.web import create_app

    client = TestClient(create_app(fake_answer, None))
    r = client.post(PHOTO_SHEET_URL, json={"photos": [photo_item()]})
    assert r.status_code == 503
    assert r.json() == {"error": NO_PHOTO_SHEET_MESSAGE}


def test_api10_spec_032_routes_still_served_without_maker(make_client):
    """Covers: AC-3 (right), API-10. /, /app.js and /api/health answer 200 without a maker."""
    client = make_client()
    for path in ("/", "/app.js", "/api/health"):
        assert client.get(path).status_code == 200, path


def test_api10_chat_unchanged_with_or_without_maker(make_client, fake_maker_cls, ok_result):
    """Covers: AC-3 (right), API-10. /api/chat gives the same stream with and without a maker, and the maker is unused."""
    maker = fake_maker_cls(ok_result)
    without = make_client().post("/api/chat", json={"question": "hi"})
    with_maker = make_client(maker).post("/api/chat", json={"question": "hi"})
    assert without.status_code == with_maker.status_code == 200
    assert without.text == with_maker.text
    assert "hello" in with_maker.text
    assert maker.calls == []


def test_get_on_pull_sheet_not_a_success(make_client, fake_maker_cls, ok_result):
    """Covers: AC-1 (wrong). The endpoint is POST only: a GET is not a 200 and never calls the maker."""
    maker = fake_maker_cls(ok_result)
    r = make_client(maker).get(PHOTO_SHEET_URL)
    assert r.status_code != 200
    assert maker.calls == []


def test_maker_called_once_per_request(make_client, fake_maker_cls, ok_result, photo_item, post_photos):
    """Covers: AC-2 (right). Two valid requests make two calls, no state kept between them."""
    maker = fake_maker_cls(ok_result)
    client = make_client(maker)
    post_photos(client, [photo_item("one.jpg")])
    post_photos(client, [photo_item("two.jpg")])
    assert [[p.name for p in c] for c in maker.calls] == [["one.jpg"], ["two.jpg"]]
