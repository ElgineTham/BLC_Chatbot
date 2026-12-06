"""Spec 055 section 6.2 (WIRE-1 to WIRE-3): build_sheet_maker and web.py's main."""
from __future__ import annotations

import builtins
import sys

import pytest

import chat
from blc.photo_sheet import photos_to_pull_sheet

# ---- WIRE-1 / AC-4


def test_wire1_building_makes_no_model_call(a1, ai_reply, fake_llm_cls):
    """Covers: AC-4 (right), WIRE-1. build_sheet_maker(llm) binds and invokes nothing."""
    from blc.web import build_sheet_maker

    llm = fake_llm_cls(ai_reply(a1))
    maker = build_sheet_maker(llm)
    assert callable(maker)
    assert llm.bind_calls == []
    assert llm.invoke_calls == []


def test_wire1_result_equals_photos_to_pull_sheet(need_rules, a1, ai_reply, fake_llm_cls, two_photos):
    """Covers: AC-4 (right), WIRE-1. The maker's result equals photos_to_pull_sheet(photos, llm); one model call."""
    from blc.web import build_sheet_maker

    llm = fake_llm_cls(ai_reply(a1))
    got = build_sheet_maker(llm)(two_photos)
    expected = photos_to_pull_sheet(two_photos, fake_llm_cls(ai_reply(a1)))
    assert got == expected
    assert len(llm.invoke_calls) == 1


def test_wire1_unread_reply_passes_through(need_rules, a1, ai_reply, fake_llm_cls, two_photos):
    """Covers: AC-4 (right). A reply with an unread line gives the same result as the direct call."""
    from blc.web import build_sheet_maker

    a1["lines"][3]["qty"] = None
    got = build_sheet_maker(fake_llm_cls(ai_reply(a1)))(two_photos)
    expected = photos_to_pull_sheet(two_photos, fake_llm_cls(ai_reply(a1)))
    assert got == expected
    assert len(got.unread_lines) == 1


def test_wire1_wrong_photo_count_propagates(a1, ai_reply, fake_llm_cls):
    """Covers: AC-4 (wrong). Zero photos raise what photos_to_pull_sheet raises (ValueError), no model call."""
    from blc.web import build_sheet_maker

    llm = fake_llm_cls(ai_reply(a1))
    with pytest.raises(ValueError):
        build_sheet_maker(llm)([])
    assert llm.invoke_calls == []


# ---- WIRE-2 / WIRE-3 (AC-5)


@pytest.fixture
def run_main(monkeypatch, tmp_path):
    """run_main(vision) -> (rc, create_app_calls, uvicorn_calls). `vision` is the build_vision_model stand-in.

    The chat model, embeddings and a seeded store are faked so web.main reaches create_app and uvicorn.run;
    create_app and uvicorn.run are replaced by recorders, so no server starts.
    """
    import ingest
    import web
    from langchain_chroma import Chroma
    from langchain_core.embeddings import DeterministicFakeEmbedding

    def make_embeddings():
        return DeterministicFakeEmbedding(size=768)

    persist = tmp_path / "chroma_ok"
    store = Chroma(
        collection_name=ingest.COLLECTION_NAME,
        embedding_function=make_embeddings(),
        persist_directory=str(persist),
    )
    meta = {"source": "data/x.md", "category": "x", "domain": "x", "chunk_index": 0, "embed_model": chat.EMBED_MODEL}
    store.add_texts(["The coffee urn is kept in the back kitchen next to the cream."], metadatas=[meta], ids=["s1"])

    def no_input(*a, **k):
        raise AssertionError("input() must not be read")

    monkeypatch.setattr(sys, "argv", ["web.py"])
    monkeypatch.setattr(builtins, "input", no_input)
    monkeypatch.setattr(chat, "load_catalog", lambda *a, **k: object(), raising=False)
    monkeypatch.setattr(chat, "CHROMA_DIR", persist)
    monkeypatch.setattr(chat, "build_embeddings", lambda *a, **k: make_embeddings())
    monkeypatch.setattr(chat, "build_chat_model", lambda *a, **k: object())

    def _run(vision):
        app_calls, server_calls = [], []
        sentinel = object()

        def spy_app(answer, make_sheet=None):
            app_calls.append({"answer": answer, "make_sheet": make_sheet})
            return sentinel

        monkeypatch.setattr(web, "build_vision_model", vision)
        monkeypatch.setattr(web, "create_app", spy_app)
        monkeypatch.setattr("uvicorn.run", lambda *a, **k: server_calls.append((a, k)))
        rc = web.main([])
        return rc, app_calls, server_calls

    return _run


def test_wire2_main_passes_callable_maker(run_main, fake_llm_cls, ai_reply, a1):
    """Covers: AC-5 (right), WIRE-2. create_app gets a callable make_sheet and the server is started."""
    rc, app_calls, server_calls = run_main(lambda: fake_llm_cls(ai_reply(a1)))
    assert rc in (0, None)
    assert len(app_calls) == 1
    assert callable(app_calls[0]["make_sheet"])
    assert len(server_calls) == 1


def test_wire2_maker_uses_the_built_vision_model(need_rules, run_main, fake_llm_cls, ai_reply, a1, two_photos):
    """Covers: AC-5 (right), WIRE-2. The make_sheet main passes reads photos with build_vision_model()'s model."""
    llm = fake_llm_cls(ai_reply(a1))
    _, app_calls, _ = run_main(lambda: llm)
    got = app_calls[0]["make_sheet"](two_photos)
    assert got == photos_to_pull_sheet(two_photos, fake_llm_cls(ai_reply(a1)))
    assert len(llm.invoke_calls) == 1


def test_wire3_missing_key_passes_none_and_still_serves(run_main):
    """Covers: AC-5 (wrong), WIRE-3. MissingApiKeyError from build_vision_model: make_sheet None, server still started."""
    from blc.llm import MissingApiKeyError

    def no_key():
        raise MissingApiKeyError("ANTHROPIC_API_KEY is not set")

    rc, app_calls, server_calls = run_main(no_key)
    assert rc in (0, None)
    assert len(app_calls) == 1
    assert app_calls[0]["make_sheet"] is None
    assert len(server_calls) == 1


def test_wire3_missing_key_prints_no_traceback(run_main, capsys):
    """Covers: AC-5 (wrong), WIRE-3. The missing vision key is not an error exit: no Traceback on stderr."""
    from blc.llm import MissingApiKeyError

    def no_key():
        raise MissingApiKeyError("ANTHROPIC_API_KEY is not set")

    run_main(no_key)
    assert "Traceback" not in capsys.readouterr().err
