"""Shared fakes and fixtures for spec 049 (drip trays in the chatbot, black napkins from drinks).

Unit tests: scripted fake models and a fake store, the default runners (DEFAULT_TOOL_RUNNERS) and the real
beverage rules under data/pull_sheet/. No Chroma, no network.
Plain data and pure functions (eval cases, scorer, log writer) live in drip_helpers.py.

Fixtures: real_catalog (the real data/pull_sheet catalog), run (one planned turn with scripted planner replies),
bev (run_bev_tool wrapper), alw (run_always_tool wrapper), eval_ready / eval_llm / eval_store (eval only).
"""
from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

import pytest
from langchain_core.documents import Document  # noqa: F401  (kept for parity with the other wiring suites)
from langchain_core.messages import AIMessage, AIMessageChunk

HERE = Path(__file__).resolve().parent
BACKEND = HERE.parents[1]
REPO = HERE.parents[2]
for _p in (str(HERE), str(BACKEND / "scripts"), str(BACKEND / "src")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

PKG = "Coffee, decaf, tea, iced water & juice"


# --------------------------------------------------------------------------
# Scripted fake model: the planner (bind_tools + invoke) and the answerer (stream)
# --------------------------------------------------------------------------

class FakeBound:
    def __init__(self, parent):
        self.parent = parent

    def invoke(self, messages, *args, **kwargs):
        self.parent.invoke_calls.append(messages)
        n = len(self.parent.invoke_calls)
        if n > len(self.parent.plan_replies):
            raise AssertionError(f"planner called {n} times; only {len(self.parent.plan_replies)} scripted")
        return self.parent.plan_replies[n - 1]


class FakeLLM:
    """plan_replies: one reply per planner call, in order (a call past the script raises)."""

    def __init__(self, plan_replies=(), pieces=("Answer.",)):
        self.plan_replies = list(plan_replies)
        self.pieces = list(pieces)
        self.bind_calls = []
        self.invoke_calls = []
        self.stream_calls = []

    def bind_tools(self, tools, *args, **kwargs):
        self.bind_calls.append(tools)
        return FakeBound(self)

    def invoke(self, *args, **kwargs):
        raise AssertionError("invoke called on the unbound model")

    def stream(self, messages, *args, **kwargs):
        self.stream_calls.append(messages)
        return (AIMessageChunk(content=p) for p in self.pieces)


class FakeStore:
    """Satisfies DocumentStore; returns no chunks."""

    def __init__(self, results=None):
        self.results = dict(results or {})
        self.calls = []

    def similarity_search(self, query, k):
        self.calls.append((query, k))
        return list(self.results.get(query, []))


def ai(*calls, content=""):
    return AIMessage(content=content,
                     tool_calls=[{"name": n, "args": a, "id": f"call_{i}"} for i, (n, a) in enumerate(calls, 1)])


@pytest.fixture(scope="session")
def real_catalog():
    from blc.pull_sheet import load_catalog

    return load_catalog(REPO / "data" / "pull_sheet")


@pytest.fixture
def bev(real_catalog):
    """run_bev_tool(args, catalog) on the real catalog; checks the return type."""
    from blc.tools.bev_tools import BevResult, run_bev_tool

    def _run(args):
        result = run_bev_tool(args, real_catalog)
        assert isinstance(result, BevResult)
        return result

    return _run


@pytest.fixture
def alw():
    """run_always_tool wrapper that also checks the return type."""
    from blc.tools.always_tools import AlwaysResult, run_always_tool

    def _run(args):
        result = run_always_tool(args)
        assert isinstance(result, AlwaysResult)
        return result

    return _run


@pytest.fixture
def run():
    """run(question, plans, history=None, pieces=...) -> namespace with outcome, llm, store, tokens.

    plans: one entry per scripted planner reply; each entry is a list of (name, args).
    Uses the default tool runners."""

    def _run(question, plans, history=None, pieces=("Answer.",)):
        from blc.flow import DEFAULT_TOOL_RUNNERS, run_planned_turn

        llm = FakeLLM([ai(*p) for p in plans], pieces)
        store = FakeStore()
        tokens = []
        outcome = run_planned_turn(llm, store, question, history, tool_runners=DEFAULT_TOOL_RUNNERS,
                                   on_token=tokens.append)
        return SimpleNamespace(outcome=outcome, llm=llm, store=store, tokens=tokens)

    return _run


# --------------------------------------------------------------------------
# Eval environment: skip, do not fail
# --------------------------------------------------------------------------

@pytest.fixture(scope="session")
def eval_ready():
    """Skips unless ANTHROPIC_API_KEY and GOOGLE_API_KEY are set."""
    import os

    from dotenv import load_dotenv

    load_dotenv()
    if not os.environ.get("ANTHROPIC_API_KEY", "").strip():
        pytest.skip("ANTHROPIC_API_KEY is not set; the chat model runs on Claude.")
    if not os.environ.get("GOOGLE_API_KEY", "").strip():
        pytest.skip("GOOGLE_API_KEY is not set; embeddings run on Gemini.")
    return True


@pytest.fixture(scope="session")
def eval_store(eval_ready):
    """build_domain_store() from chat.py; skips when .chroma/ is missing."""
    from chat import CHROMA_DIR, build_domain_store

    if not Path(CHROMA_DIR).exists():
        pytest.skip(f"Chroma store not found at {CHROMA_DIR}: run ingest.py first.")
    return build_domain_store()


@pytest.fixture(scope="session")
def eval_llm(eval_ready):
    """The real chat model, warmed up once."""
    from chat import CHAT_TEMPERATURE, build_chat_model

    llm = build_chat_model(temperature=CHAT_TEMPERATURE)
    llm.invoke("Reply with one word: ready")
    return llm
