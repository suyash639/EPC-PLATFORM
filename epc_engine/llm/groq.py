"""Groq live provider (OpenAI-compatible chat completions, JSON mode, temperature 0)."""
from __future__ import annotations

import json
from typing import Callable, Optional

import requests

from .base import LLMError, parse_json_text, redact, with_retries

URL = "https://api.groq.com/openai/v1/chat/completions"


def _retryable(exc: Exception) -> bool:
    if isinstance(exc, requests.HTTPError) and exc.response is not None:
        return exc.response.status_code == 429 or exc.response.status_code >= 500
    return isinstance(exc, (requests.ConnectionError, requests.Timeout))


MAX_RATE_WAIT = 90.0      # seconds; never wait longer than this for one rate-limit reset


def _seconds(v: str) -> Optional[float]:
    """Parse '52.3s', '1m4.5s', '120ms' or a plain number of seconds (Retry-After)."""
    import re
    v = (v or "").strip()
    if not v:
        return None
    try:
        return float(v)
    except ValueError:
        pass
    m = re.fullmatch(r"(?:(\d+)m(?!s))?(?:([\d.]+)s)?(?:([\d.]+)ms)?", v)
    if not m or not any(m.groups()):
        return None
    mins, secs, ms = m.groups()
    return int(mins or 0) * 60 + float(secs or 0) + float(ms or 0) / 1000


def _rate_limit_wait(exc: Exception) -> Optional[float]:
    """On HTTP 429, wait as long as Groq says (Retry-After or token reset), capped at MAX_RATE_WAIT."""
    if not (isinstance(exc, requests.HTTPError) and exc.response is not None
            and exc.response.status_code == 429):
        return None
    h = getattr(exc.response, "headers", None) or {}
    for k in ("retry-after", "x-ratelimit-reset-tokens", "x-ratelimit-reset-requests"):
        w = _seconds(h.get(k, ""))
        if w is not None:
            return min(w + 1.0, MAX_RATE_WAIT)
    return None


class GroqProvider:
    name = "groq"
    is_live = True

    def __init__(self, api_key: str, model: str, *, timeout: float = 60,
                 post: Optional[Callable] = None, sleep: Optional[Callable[[float], None]] = None):
        self.api_key, self.model, self.timeout = api_key, model, timeout
        self._post = post or requests.post
        self._sleep = sleep

    def build_request(self, system: str, user: str) -> dict:
        return {"model": self.model, "temperature": 0, "response_format": {"type": "json_object"},
                "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]}

    def _call(self, body: dict) -> dict:
        r = self._post(URL, headers={"Authorization": f"Bearer {self.api_key}",
                                     "Content-Type": "application/json"},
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
        kw = {"retry_on": _retryable, "delay_for": _rate_limit_wait, "attempts": 6}
        if self._sleep:
            kw["sleep"] = self._sleep
        data = with_retries(lambda: self._call(body), **kw)
        try:
            text = data["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError) as exc:
            raise LLMError(f"Unexpected Groq response shape: {str(data)[:200]}") from exc
        return parse_json_text(text)
