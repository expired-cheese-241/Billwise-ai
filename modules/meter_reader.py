"""Meter photograph analysis using Google Gemini Vision."""

from typing import Any, Dict, List, Optional, Tuple

from google.genai import types

from modules.bill_extractor import _safe_float, _safe_str, validate_uploaded_file
from modules.gemini_client import generate_json_from_parts, is_gemini_configured
from modules.models import MeterPhotoAnalysis

ALLOWED_METER_EXTENSIONS = {"jpg", "jpeg", "png"}

METER_ANALYSIS_SYSTEM_PROMPT = """You are a utility meter reading vision assistant.
Inspect the provided photograph of an electricity or water meter.
CRITICAL RULES:
1. Only report a visible_reading if digits are genuinely readable. If blurry,glared, cropped, or ambiguous, set visible_reading to null and is_blurry_or_ambiguous to true.
2. Never guess obscured digits.
3. Return a single JSON object with these exact keys:
{
  "visible_reading": number or null,
  "meter_type": string (e.g. "Digital Smart Meter", "Electromechanical Dial", "Analog Water Meter") or null,
  "unit": string (e.g. "kWh", "m3", "gal") or null,
  "is_clearly_visible": boolean,
  "is_blurry_or_ambiguous": boolean,
  "confidence_note": string,
  "raw_observations": string
}"""


def parse_meter_json(raw: Dict[str, Any]) -> MeterPhotoAnalysis:
    """Validate and normalize Gemini meter vision JSON into MeterPhotoAnalysis."""
    visible_reading = _safe_float(raw.get("visible_reading"))
    is_clear = bool(raw.get("is_clearly_visible", False)) and visible_reading is not None
    is_blurry = bool(raw.get("is_blurry_or_ambiguous", not is_clear))

    return MeterPhotoAnalysis(
        visible_reading=visible_reading,
        meter_type=_safe_str(raw.get("meter_type")),
        unit=_safe_str(raw.get("unit")),
        is_clearly_visible=is_clear,
        is_blurry_or_ambiguous=is_blurry,
        confidence_note=_safe_str(raw.get("confidence_note"))
        or ("Reading extracted clearly." if is_clear else "Meter display is unclear or ambiguous."),
        raw_observations=_safe_str(raw.get("raw_observations")) or "",
        error=None,
    )


def analyze_meter_photo_with_gemini(
    file_name: str,
    file_bytes: bytes,
    utility_type: str,
    photo_date_note: Optional[str] = None,
) -> MeterPhotoAnalysis:
    """Analyze a meter photograph using Gemini Vision and return MeterPhotoAnalysis."""
    is_valid, err, ext = validate_uploaded_file(file_name, file_bytes, ALLOWED_METER_EXTENSIONS)
    if not is_valid:
        return MeterPhotoAnalysis(
            is_clearly_visible=False,
            is_blurry_or_ambiguous=True,
            confidence_note="Invalid meter image file.",
            error=err,
        )

    if not is_gemini_configured():
        return MeterPhotoAnalysis(
            is_clearly_visible=False,
            is_blurry_or_ambiguous=True,
            confidence_note="Gemini API key not configured.",
            error=(
                "Gemini API key is not configured. Add GEMINI_API_KEY in .env or "
                "Streamlit secrets to analyze meter photographs."
            ),
        )

    mime_type = "image/jpeg" if ext in {"jpg", "jpeg"} else "image/png"
    parts: List[Any] = [
        f"Analyze this {utility_type.lower()} meter photograph and extract the visible reading.",
        types.Part.from_bytes(data=file_bytes, mime_type=mime_type),
    ]

    raw_json, api_err = generate_json_from_parts(
        parts=parts,
        system_instruction=METER_ANALYSIS_SYSTEM_PROMPT,
    )
    if api_err or raw_json is None:
        return MeterPhotoAnalysis(
            is_clearly_visible=False,
            is_blurry_or_ambiguous=True,
            confidence_note="AI vision analysis failed.",
            error=api_err or "Could not analyze meter photograph.",
        )

    analysis = parse_meter_json(raw_json)
    analysis.photo_date_note = photo_date_note
    return analysis
