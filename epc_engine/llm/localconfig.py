"""Local LLM configuration (Phase 6A). Keys live in a git-ignored file on this machine, never in chat, code,
logs or reports.

    cp .env.example .env        # then edit .env locally; it is listed in .gitignore
    python scripts/check_llm_config.py

Only these names are read: LLM_PROVIDER, GROQ_API_KEY, GROQ_MODEL, GEMINI_API_KEY, GEMINI_MODEL.
A variable already set in the real environment wins. Functions here return variable NAMES and
"set"/"not set" only; no function returns or prints a value.
"""
from __future__ import annotations

import os
from pathlib import Path
from typing import MutableMapping, Optional

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_PATH = ROOT / ".env"
ALLOWED = ("LLM_PROVIDER", "GROQ_API_KEY", "GROQ_MODEL", "GEMINI_API_KEY", "GEMINI_MODEL")


def load_local_env(path: Optional[Path] = None, env: Optional[MutableMapping[str, str]] = None) -> list[str]:
    """Copy allowed, non-empty settings from the local file into env (without overriding). Returns names."""
    env = os.environ if env is None else env
    if path is None and os.environ.get("EPC_IGNORE_LOCAL_ENV") == "1":
        return []                       # set by the test suite: tests never see real local keys
    path = Path(path) if path else DEFAULT_PATH
    if not path.is_file():
        return []
    loaded = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        k, v = k.strip().removeprefix("export ").strip(), v.strip().strip('"').strip("'")
        if k in ALLOWED and v and not env.get(k):
            env[k] = v
            loaded.append(k)
    return loaded


def status(env: Optional[MutableMapping[str, str]] = None) -> dict[str, str]:
    env = os.environ if env is None else env
    return {k: ("set" if (env.get(k) or "").strip() else "not set") for k in ALLOWED}
