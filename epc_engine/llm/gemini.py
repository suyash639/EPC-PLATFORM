"""Gemini live provider (generateContent, JSON MIME type, temperature 0)."""
from __future__ import annotations

import json
from typing import Callable, Optional

import requests

from .base import LLMError, parse_json_text, redact, with_retries
from .groq import _retryable

URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"


class GeminiProvider:
    name = "gemini"
    is_live = True

    def __init__(self, api_key: str, model: str, *, timeout: float = 60,
                 post: Optional[Callable] = None, sleep: Optional[Callable[[float], None]] = None):
        self.api_key, self.model, self.timeout = api_key, model, timeout
        self._post = post or requests.post
        self._sleep = sleep

    def build_request(self, system: str, user: str) -> dict:
        return {"systemInstruction": {"parts": [{"text": system}]},
                "contents": [{"role": "user", "parts": [{"text": user}]}],
                "generationConfig": {"temperature": 0, "responseMimeType": "application/json"}}

    def _call(self, body: dict) -> dict:
        r = self._post(URL.format(model=self.model),
                       headers={"x-goog-api-key": self.api_key, "Content-Type": "application/json"},
                       data=json.dumps(body), timeout=self.timeout)
        r.raise_for_status()
        return r.json()

    def complete_json(self, system: str, user: str, schema: dict, meta: dict) -> dict:
        try:
            return self._complete_json(system, user)
        except LLMError as exc:                      # D51: the key never travels in an error message
            raise LLMError(redact(str(exc), self.api_key)) from None

    def _complete_json(self, system: str, user: str) -> dict:
        body = self.build_request(system, user)
        kw = {"retry_on": _retryable}
        if self._sleep:
            kw["sleep"] = self._sleep
        data = with_retries(lambda: self._call(body), **kw)
        try:
            text = "".join(p.get("text", "") for p in data["candidates"][0]["content"]["parts"])
        except (KeyError, IndexError, TypeError) as exc:
            raise LLMError(f"Unexpected Gemini response shape: {str(data)[:200]}") from exc
        return parse_json_text(text)
