"""LLM client interface with FakeLLMClient (tests) and GeminiLLMClient (live).

Owns structured JSON generation behind a swappable interface;
must never call live Gemini unless LLM_LIVE=1 is explicitly set.
"""

import os
from abc import ABC, abstractmethod
from collections.abc import Sequence
from typing import Any

import httpx
from pydantic import BaseModel

from app.core.config import settings


class LLMClient(ABC):
    """Abstract interface for structured JSON generation."""

    @abstractmethod
    def generate_json(
        self,
        prompt: str,
        schema: type[BaseModel],
        images: list[bytes] | None = None,
    ) -> str:
        """Return a JSON string conforming to schema."""


class FakeLLMClient(LLMClient):
    """Deterministic fake LLM client for offline tests."""

    def __init__(self, responses: Sequence[str]) -> None:
        self._responses = list(responses)
        self.prompts_received: list[str] = []

    def generate_json(
        self,
        prompt: str,
        schema: type[BaseModel],
        images: list[bytes] | None = None,
    ) -> str:
        """Record prompt and return the next queued fake response."""
        self.prompts_received.append(prompt)
        if not self._responses:
            raise RuntimeError("FakeLLMClient has no remaining responses")
        return self._responses.pop(0)


class GeminiLLMClient(LLMClient):
    """Gemini REST adapter gated by LLM_LIVE=1."""

    def __init__(
        self,
        *,
        api_key: str | None = None,
        model_name: str | None = None,
        timeout_seconds: float = 30.0,
    ) -> None:
        self._api_key = api_key or settings.gemini_api_key
        self._model_name = model_name or settings.gemini_model
        self._timeout = timeout_seconds

    def generate_json(
        self,
        prompt: str,
        schema: type[BaseModel],
        images: list[bytes] | None = None,
    ) -> str:
        """Call Gemini generateContent with JSON schema output when LLM_LIVE=1."""
        if os.environ.get("LLM_LIVE") != "1":
            raise RuntimeError("Live Gemini calls are disabled unless LLM_LIVE=1 is set")
        if not self._api_key:
            raise RuntimeError("GEMINI_API_KEY must be set for live Gemini calls")

        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{self._model_name}:generateContent?key={self._api_key}"
        )
        payload: dict[str, Any] = {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {
                "responseMimeType": "application/json",
                "responseSchema": schema.model_json_schema(),
            },
        }
        with httpx.Client(timeout=self._timeout) as client:
            resp = client.post(url, json=payload)
            resp.raise_for_status()
            data = resp.json()
        return str(data["candidates"][0]["content"]["parts"][0]["text"])
