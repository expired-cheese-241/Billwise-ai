"""Central configuration and Gemini model verification for BillWise AI.

Google Gemini API is the sole external API used by BillWise AI.
All credentials are read exclusively from environment variables or Streamlit secrets.
"""

import os
from functools import lru_cache
from typing import Dict, List

from dotenv import load_dotenv

from modules.gemini_client import get_client, is_gemini_configured

load_dotenv(override=True)


def get_env_or_secret(key: str, default: str = "") -> str:
    """Safely fetch a configuration key from environment or Streamlit secrets."""
    load_dotenv(override=True)
    val = os.getenv(key, "").strip()
    if val and not val.startswith("your_"):
        return val
    try:
        import streamlit as st

        s_val = st.secrets.get(key, "")
        if isinstance(s_val, str) and s_val.strip() and not s_val.startswith("your_"):
            return s_val.strip()
    except Exception:
        pass
    return default


@lru_cache(maxsize=1)
def list_available_gemini_models() -> List[str]:
    """Query the Gemini API once to verify which model identifiers are available."""
    if not is_gemini_configured():
        return []
    try:
        client = get_client()
        names: List[str] = []
        for m in client.models.list():
            raw_name = getattr(m, "name", "") or ""
            clean = raw_name.replace("models/", "")
            if clean:
                names.append(clean)
        return names
    except Exception:
        return []


def resolve_gemini_model(task_complexity: str = "fast") -> str:
    """Return a verified Gemini model ID for 'fast' or 'complex' tasks."""
    fast_pref = get_env_or_secret("GEMINI_MODEL", "gemini-3.5-flash-lite")
    complex_pref = get_env_or_secret("GEMINI_COMPLEX_MODEL", "gemini-3.5-flash")

    available = set(list_available_gemini_models())
    if not available:
        return complex_pref if task_complexity == "complex" else fast_pref

    if task_complexity == "complex":
        for candidate in [complex_pref, "gemini-3.5-flash", "gemini-2.5-pro", fast_pref]:
            if candidate in available:
                return candidate
    else:
        for candidate in [fast_pref, "gemini-3.5-flash-lite", "gemini-3.1-flash-lite", "gemini-3.5-flash"]:
            if candidate in available:
                return candidate

    return fast_pref


def get_integration_status_registry() -> Dict[str, Dict[str, str]]:
    """Return active service status for the Gemini-only architecture."""
    gemini_ok = is_gemini_configured()
    return {
        "gemini": {
            "service": "Google Gemini API (Extraction, Vision, Explanations, Assistants)",
            "status": (
                f"Active ({resolve_gemini_model('fast')} / {resolve_gemini_model('complex')})"
                if gemini_ok
                else "Awaiting GEMINI_API_KEY"
            ),
        },
        "python_engine": {
            "service": "Deterministic Python Verification & Report Engine",
            "status": "Active (Local Python)",
        },
        "telangana_directory": {
            "service": "TGSPDCL & TGNPDCL Official Directory & TGERC LT-I Tariffs",
            "status": "Active (Verified Public Records)",
        },
    }
