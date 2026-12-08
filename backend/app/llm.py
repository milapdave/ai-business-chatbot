"""Thin LLM client. OpenAI and Gemini share one code path: Gemini exposes an
OpenAI-compatible endpoint, so only base_url, key and model change."""

from __future__ import annotations

from typing import Any, Protocol

from .config import Settings

GEMINI_BASE_URL = "https://generativelanguage.googleapis.com/v1beta/openai/"


class LLMNotConfigured(RuntimeError):
    pass


class LLMClient(Protocol):
    def complete(self, messages: list[dict], tools: list[dict]) -> dict:
        """Return an assistant message dict: {"content": str|None, "tool_calls": [{"id","name","arguments"}]}"""


class OpenAICompatibleClient:
    def __init__(self, settings: Settings):
        from openai import OpenAI

        provider = settings.llm_provider.lower()
        if provider == "gemini":
            key, model, base_url = settings.gemini_api_key, settings.gemini_model, GEMINI_BASE_URL
        elif provider == "openai":
            key, model, base_url = settings.openai_api_key, settings.openai_model, None
        else:
            raise LLMNotConfigured(f"Unknown LLM_PROVIDER '{settings.llm_provider}' (use openai or gemini)")
        if not key:
            raise LLMNotConfigured(f"No API key set for provider '{provider}'. Add it to backend/.env")
        self.model = model
        self.client = OpenAI(api_key=key, base_url=base_url, timeout=60, max_retries=2)

    def complete(self, messages: list[dict], tools: list[dict]) -> dict:
        resp = self.client.chat.completions.create(
            model=self.model, messages=messages, tools=tools, tool_choice="auto", temperature=0.3
        )
        msg = resp.choices[0].message
        calls: list[dict[str, Any]] = []
        for tc in msg.tool_calls or []:
            call = {"id": tc.id, "name": tc.function.name, "arguments": tc.function.arguments or "{}"}
            # Gemini attaches a "thought signature" to each tool call that must be sent back
            # unchanged on the next request, or it rejects the conversation with a 400.
            extra = (tc.model_extra or {}).get("extra_content")
            if extra:
                call["extra_content"] = extra
            calls.append(call)
        return {"content": msg.content, "tool_calls": calls}


_client: LLMClient | None = None


def get_llm(settings: Settings) -> LLMClient:
    global _client
    if _client is None:
        _client = OpenAICompatibleClient(settings)
    return _client


def set_llm(client: LLMClient | None) -> None:
    """Override the client (used by tests)."""
    global _client
    _client = client
