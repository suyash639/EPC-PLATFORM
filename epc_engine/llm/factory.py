"""Choose the provider from environment variables (D3, D31).

LLM_PROVIDER unset or 'demo'  -> DemoProvider (labelled everywhere as reference extractions)
LLM_PROVIDER=groq|gemini      -> live provider; missing key or model raises ConfigError.
There is no automatic fallback from a requested live provider to demo mode.
"""
from __future__ import annotations

import os
from typing import Mapping, Optional

from .base import ConfigError
from .demo import DemoProvider
from .gemini import GeminiProvider
from .groq import GroqProvider


def get_provider(name: Optional[str] = None, env: Optional[Mapping[str, str]] = None):
    env = os.environ if env is None else env
    choice = (name or env.get("LLM_PROVIDER") or "demo").strip().lower()
    if choice == "demo":
        return DemoProvider()
    if choice in ("groq", "gemini"):
        key = (env.get(f"{choice.upper()}_API_KEY") or "").strip()
        model = (env.get(f"{choice.upper()}_MODEL") or "").strip()
        missing = [n for n, v in ((f"{choice.upper()}_API_KEY", key), (f"{choice.upper()}_MODEL", model)) if not v]
        if missing:
            raise ConfigError(f"LLM_PROVIDER={choice} but {', '.join(missing)} not set. Live mode cannot run; "
                              f"it will NOT fall back to demo mode. Set the variables or choose demo explicitly.")
        return (GroqProvider if choice == "groq" else GeminiProvider)(key, model)
    raise ConfigError(f"Unknown LLM_PROVIDER '{choice}'. Use demo, groq or gemini.")


def provider_label(p) -> str:
    if not p.is_live:
        return "DEMO: hand-authored reference extractions for the Appendix B sample (not model output)"
    return f"LIVE: {p.name} / {p.model} (AI drafts; every item needs human approval)"
