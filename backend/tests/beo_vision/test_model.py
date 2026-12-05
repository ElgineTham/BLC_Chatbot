"""Spec 052 AC-8 and CLI-6: build_vision_model and the import boundary. Unit tests, no network."""
from __future__ import annotations

import socket

import pytest
from langchain_anthropic import ChatAnthropic
from langchain_core.language_models import BaseChatModel

from blc.beo_vision import VISION_MODEL, build_vision_model
from blc.llm import MissingApiKeyError

BLANKS = ["", " ", "   ", "\t", "\n  \t"]


@pytest.fixture
def block_network(monkeypatch):
    def _refuse(*a, **k):
        raise AssertionError("network call attempted")
    monkeypatch.setattr(socket.socket, "connect", _refuse)
    monkeypatch.setattr(socket, "create_connection", _refuse)


def test_vision_model_constant():
    """Covers: AC-8 (right), section 3. VISION_MODEL is claude-haiku-4-5."""
    assert VISION_MODEL == "claude-haiku-4-5"


def test_build_returns_claude_haiku(monkeypatch, block_network):
    """Covers: AC-8 (right), CLI-6. With the key set: a ChatAnthropic on VISION_MODEL at temperature 0, no network."""
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-a")
    model = build_vision_model()
    assert isinstance(model, BaseChatModel)
    assert isinstance(model, ChatAnthropic)
    assert model.model == VISION_MODEL
    assert model.temperature == 0


def test_build_one_character_key(monkeypatch, block_network):
    """Covers: AC-8 (boundary). Any non-blank key is enough."""
    monkeypatch.setenv("ANTHROPIC_API_KEY", "k")
    assert isinstance(build_vision_model(), ChatAnthropic)


def test_build_unset_key_raises(monkeypatch):
    """Covers: AC-8 (wrong), CLI-6. An unset key raises MissingApiKeyError."""
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    with pytest.raises(MissingApiKeyError):
        build_vision_model()


@pytest.mark.parametrize("blank", BLANKS)
def test_build_blank_key_raises(monkeypatch, blank):
    """Covers: AC-8 (boundary, wrong), CLI-6. Empty and whitespace-only keys raise MissingApiKeyError."""
    monkeypatch.setenv("ANTHROPIC_API_KEY", blank)
    with pytest.raises(MissingApiKeyError):
        build_vision_model()


def test_key_not_in_repr(monkeypatch):
    """Covers: AC-8 (right). The key value does not appear in repr or str of the model."""
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-secret-xyz")
    model = build_vision_model()
    assert "sk-ant-secret-xyz" not in repr(model)
    assert "sk-ant-secret-xyz" not in str(model)


def test_import_makes_no_network_call_and_reads_no_data_file(forbidden_run):
    """Covers: AC-8 (right), CLI-6. Importing blc.beo_vision opens no network connection and reads no data file."""
    code = (
        "import builtins, pathlib, socket\n"
        "CALLS = []\n"
        "NET = []\n"
        "def _refuse(*a, **k):\n"
        "    NET.append('net')\n"
        "    raise OSError('network blocked')\n"
        "socket.socket.connect = _refuse\n"
        "socket.create_connection = _refuse\n"
        "_open = builtins.open\n"
        "def _spy_open(*a, **k):\n"
        "    CALLS.append(str(a[0]) if a else '')\n"
        "    return _open(*a, **k)\n"
        "builtins.open = _spy_open\n"
        "for _n in ('read_text', 'read_bytes', 'open'):\n"
        "    _orig = getattr(pathlib.Path, _n)\n"
        "    def _mk(_orig=_orig):\n"
        "        def _spy(self, *a, **k):\n"
        "            CALLS.append(str(self))\n"
        "            return _orig(self, *a, **k)\n"
        "        return _spy\n"
        "    setattr(pathlib.Path, _n, _mk())\n"
        "import blc.beo_vision\n"
        "builtins.open = _open\n"
        "REPORT_EXTRA = {'net': NET, 'opened': [c for c in CALLS if '/data/' in c or '/evals/' in c "
        "or c.endswith(('.jpg', '.jpeg', '.png', '.webp', '.env'))]}\n"
    )
    rep = forbidden_run(code, env_extra={"ANTHROPIC_API_KEY": ""})
    assert rep["net"] == []
    assert rep["opened"] == []


def test_import_exposes_contract_names():
    """Covers: AC-8 (right), section 3. Every contract name is importable from blc.beo_vision."""
    import blc.beo_vision as pkg
    for name in ("VISION_MODEL", "BEO_TOOL_NAME", "MAX_PHOTOS", "MAX_PHOTO_BYTES", "PHOTO_TYPES", "PhotoError",
                 "VisionError", "Photo", "BeoDraft", "load_photo", "read_beo_photos", "build_vision_model"):
        assert hasattr(pkg, name), name
