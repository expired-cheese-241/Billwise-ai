"""Official Google Gemini API client wrapper using the google-genai SDK.

All AI calls in BillWise AI are routed through this module. API keys are read
exclusively from environment variables or Streamlit secrets and are never
hardcoded or exposed in frontend code.
"""

import json
import os
import re
from typing import Any, Dict, List, Optional, Tuple

from dotenv import load_dotenv
from google import genai
from google.genai import errors, types

load_dotenv(override=True)

DEFAULT_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")


def _get_api_key() -> Optional[str]:
    """Retrieve the Gemini API key from environment variables or Streamlit secrets."""
    load_dotenv(override=True)
    key = os.getenv("GEMINI_API_KEY", "").strip()
    if key and key != "your_gemini_api_key_here":
        return key

    try:
        import streamlit as st

        secret_key = st.secrets.get("GEMINI_API_KEY", "")
        if isinstance(secret_key, str) and secret_key.strip():
            return secret_key.strip()
    except Exception:
        pass

    return None


def is_gemini_configured() -> bool:
    """Return True if a non-placeholder Gemini API key is configured."""
    return _get_api_key() is not None


def get_client() -> genai.Client:
    """Create and return an authenticated google-genai Client."""
    api_key = _get_api_key()
    if not api_key:
        raise RuntimeError(
            "GEMINI_API_KEY is not configured. Please add it to your .env file or Streamlit secrets."
        )
    return genai.Client(api_key=api_key)


def _extract_json_object(raw_text: str) -> Dict[str, Any]:
    """Parse a JSON object from Gemini output, stripping markdown fences if present."""
    cleaned = raw_text.strip()
    fence_match = re.search(r"```(?:json)?\s*([\s\S]*?)\s*```", cleaned, re.IGNORECASE)
    if fence_match:
        cleaned = fence_match.group(1).strip()

    parsed = json.loads(cleaned)
    if not isinstance(parsed, dict):
        raise ValueError("Gemini response JSON must be a top-level object.")
    return parsed


def _format_api_error(exc: Exception) -> str:
    """Convert SDK exceptions into safe, user-friendly error messages."""
    msg = str(exc)
    lower = msg.lower()
    if "429" in msg or "resource_exhausted" in lower or "quota" in lower:
        return (
            "Gemini API quota or rate limit reached. Please wait a moment and try again, "
            "or check your Google AI Studio quota."
        )
    if "401" in msg or "403" in msg or "api_key" in lower or "permission" in lower:
        return (
            "Gemini API authentication failed. Please verify that your GEMINI_API_KEY "
            "in .env or Streamlit secrets is valid."
        )
    if "not found" in lower or "404" in msg:
        return (
            f"Configured Gemini model '{DEFAULT_MODEL}' was not found or is unavailable. "
            "Check GEMINI_MODEL in your environment configuration."
        )
    return f"Gemini API request failed: {msg}"


def generate_json_from_parts(
    parts: List[Any],
    system_instruction: str,
    model: Optional[str] = None,
) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
    """Send multimodal parts to Gemini and parse a structured JSON dict response.

    Returns:
        (parsed_dict, error_message)
    """
    try:
        client = get_client()
        response = client.models.generate_content(
            model=model or DEFAULT_MODEL,
            contents=parts,
            config=types.GenerateContentConfig(
                system_instruction=system_instruction,
                temperature=0.1,
                response_mime_type="application/json",
            ),
        )
        if not response or not response.text:
            return None, "Gemini returned an empty response."

        data = _extract_json_object(response.text)
        return data, None

    except json.JSONDecodeError as exc:
        return None, f"Gemini returned invalid JSON that could not be parsed: {exc}"
    except errors.APIError as exc:
        return None, _format_api_error(exc)
    except Exception as exc:
        return None, _format_api_error(exc)


def generate_text(
    prompt: str,
    system_instruction: str,
    model: Optional[str] = None,
    temperature: float = 0.25,
) -> Tuple[Optional[str], Optional[str]]:
    """Send a text prompt to Gemini and return (text, error_message)."""
    try:
        client = get_client()
        response = client.models.generate_content(
            model=model or DEFAULT_MODEL,
            contents=prompt,
            config=types.GenerateContentConfig(
                system_instruction=system_instruction,
                temperature=temperature,
            ),
        )
        if not response or not response.text:
            return None, "Gemini returned an empty explanation."
        return response.text.strip(), None

    except errors.APIError as exc:
        return None, _format_api_error(exc)
    except Exception as exc:
        return None, _format_api_error(exc)
