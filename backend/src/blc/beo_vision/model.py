"""Builds the Claude vision model for BEO photos (spec 052). Reads only os.environ."""

from __future__ import annotations

from langchain_core.language_models import BaseChatModel

from blc.llm.clients import ANTHROPIC_API_VERSION, CHAT_API_KEY_ENV, _api_key

VISION_MODEL: str = "claude-haiku-4-5"
MAX_OUTPUT_TOKENS: int = 8192


def build_vision_model() -> BaseChatModel:
    """Claude VISION_MODEL at temperature 0. Raises MissingApiKeyError without the key. No network call."""
    from langchain_anthropic import ChatAnthropic

    key = _api_key(CHAT_API_KEY_ENV, "get a key in the Claude Console")
    return ChatAnthropic(
        model=VISION_MODEL,
        temperature=0,
        api_key=key,
        max_tokens=MAX_OUTPUT_TOKENS,
        default_headers={"anthropic-version": ANTHROPIC_API_VERSION},
    )
