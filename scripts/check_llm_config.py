"""Report which live-provider settings are configured. Prints names and set/not set only, never values.

    python scripts/check_llm_config.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from epc_engine.llm.localconfig import DEFAULT_PATH, load_local_env, status  # noqa: E402

loaded = load_local_env()
print(f"Local file {DEFAULT_PATH.name}: {'found' if DEFAULT_PATH.is_file() else 'not found'}"
      + (f" (read: {', '.join(loaded)})" if loaded else ""))
for k, v in status().items():
    print(f"  {k:15} {v}")
s = status()
for p in ("groq", "gemini"):
    ready = s[f"{p.upper()}_API_KEY"] == "set" and s[f"{p.upper()}_MODEL"] == "set"
    print(f"{p}: {'ready for live evaluation' if ready else 'NOT configured: live evaluation will report NOT RUN'}")
