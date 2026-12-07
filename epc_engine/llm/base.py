"""Provider-agnostic interface. Live providers and demo mode implement the same protocol.

Rule (D31): a live provider error is raised as LLMError and recorded as 'extraction failed' on that
clause. Nothing in this package ever substitutes demo data for a failed live call.
"""
from __future__ import annotations

import json
import re
import time
from typing import Any, Callable, Optional, Protocol


class LLMError(RuntimeError):
    """A provider call failed (network, HTTP, invalid JSON)."""


class NotAvailableInDemo(LookupError):
    """Demo mode has no reference extraction for this exact clause text (E13). Nothing is invented."""


class ConfigError(RuntimeError):
    """Provider requested but not configured. Never falls back to demo."""


class LLMProvider(Protocol):
    name: str          # "demo" | "groq" | "gemini"
    model: str
    is_live: bool

    def complete_json(self, system: str, user: str, schema: dict, meta: dict) -> dict: ...


def redact(message: str, *secrets: str) -> str:
    """Remove secret values (API keys) from a message before it can reach the UI, a log or a report (D51)."""
    out = str(message)
    for s in secrets:
        if s and len(s) >= 4:
            out = out.replace(s, "[REDACTED]")
    return out


def parse_json_text(text: str) -> Any:
    """Parse model output that should be JSON; tolerate ```json fences only."""
    t = text.strip()
    m = re.match(r"^```(?:json)?\s*(.*?)\s*```$", t, re.S)
    if m:
        t = m.group(1)
    try:
        return json.loads(t)
    except json.JSONDecodeError as exc:
        raise LLMError(f"Model did not return valid JSON: {exc}") from exc


def with_retries(fn: Callable[[], Any], *, attempts: int = 3, base_delay: float = 1.0,
                 retry_on: Callable[[Exception], bool] = lambda e: True,
                 sleep: Callable[[float], None] = time.sleep,
                 delay_for: Optional[Callable[[Exception], Optional[float]]] = None) -> Any:
    """Retry fn. delay_for(exc) may return the wait the provider asked for (e.g. a rate-limit reset)."""
    last: Optional[Exception] = None
    for i in range(attempts):
        try:
            return fn()
        except Exception as exc:  # noqa: BLE001 - re-raised below
            last = exc
            if i == attempts - 1 or not retry_on(exc):
                break
            asked = delay_for(exc) if delay_for else None
            sleep(asked if asked is not None else base_delay * (2 ** i))
    raise LLMError(f"Provider call failed after {attempts} attempt(s): {last}") from last
