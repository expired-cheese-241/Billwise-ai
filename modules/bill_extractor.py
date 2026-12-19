"""Multimodal utility bill extraction using pypdf, Pillow, and Google Gemini."""

import io
from typing import Any, Dict, List, Optional, Tuple

from google.genai import types
from PIL import Image, UnidentifiedImageError
from pypdf import PdfReader
from pypdf.errors import PdfReadError

from modules.gemini_client import generate_json_from_parts, is_gemini_configured
from modules.models import BillData

MAX_FILE_SIZE_BYTES = 15 * 1024 * 1024  # 15 MB
ALLOWED_BILL_EXTENSIONS = {"pdf", "jpg", "jpeg", "png"}

BILL_EXTRACTION_SYSTEM_PROMPT = """You are a precise utility bill data extraction assistant.
Extract ONLY the information that is clearly visible in the provided utility bill document.
CRITICAL RULES:
1. NEVER invent, guess, or estimate missing values. If a field is missing, unreadable, or ambiguous, return null.
2. Do NOT include personal customer names, street addresses, phone numbers, or full account numbers in your output.
3. Return a single JSON object with these exact keys:
{
  "utility_provider": string or null,
  "consumer_category": string or null,
  "billing_period_start": string (YYYY-MM-DD if clear, otherwise exact text) or null,
  "billing_period_end": string (YYYY-MM-DD if clear, otherwise exact text) or null,
  "billing_days": integer or null,
  "previous_meter_reading": number or null,
  "current_meter_reading": number or null,
  "consumption": number or null,
  "unit": string (e.g. "kWh", "m3", "gal", "L") or null,
  "total_amount_payable": number or null,
  "energy_or_water_charges": number or null,
  "fixed_charges": number or null,
  "taxes": number or null,
  "additional_charges": number or null,
  "arrears": number or null,
  "penalties_or_adjustments": number or null,
  "tariff_info": string or null,
  "reading_type": "Actual" | "Estimated" | null,
  "currency": string (3-letter code like "USD", "INR", "EUR", "GBP" if identifiable) or null,
  "extraction_notes": string (brief note on any unreadable or ambiguous fields) or null
}"""


def validate_uploaded_file(
    file_name: str, file_bytes: bytes, allowed_extensions: set
) -> Tuple[bool, Optional[str], str]:
    """Validate file extension, size, and readability.

    Returns:
        (is_valid, error_message, normalized_extension)
    """
    if not file_name or "." not in file_name:
        return False, "Uploaded file has no valid extension.", ""

    ext = file_name.rsplit(".", 1)[-1].lower()
    if ext not in allowed_extensions:
        allowed_str = ", ".join(sorted(e.upper() for e in allowed_extensions))
        return False, f"Unsupported file type '.{ext}'. Allowed types: {allowed_str}.", ext

    if not file_bytes or len(file_bytes) == 0:
        return False, "Uploaded file is empty.", ext

    if len(file_bytes) > MAX_FILE_SIZE_BYTES:
        return False, "File exceeds the 15 MB maximum upload limit.", ext

    if ext == "pdf":
        try:
            reader = PdfReader(io.BytesIO(file_bytes))
            if len(reader.pages) == 0:
                return False, "The uploaded PDF contains no pages.", ext
        except (PdfReadError, Exception):
            return False, "The uploaded PDF is corrupted, encrypted, or unreadable.", ext
    else:
        try:
            with Image.open(io.BytesIO(file_bytes)) as img:
                img.verify()
        except (UnidentifiedImageError, Exception):
            return False, "The uploaded image file is corrupted or unreadable.", ext

    return True, None, ext


def _extract_pdf_text_snippet(file_bytes: bytes, max_chars: int = 8000) -> str:
    """Extract embedded text from PDF pages as supplementary context for Gemini."""
    try:
        reader = PdfReader(io.BytesIO(file_bytes))
        chunks: List[str] = []
        for page in reader.pages[:6]:
            text = page.extract_text() or ""
            if text.strip():
                chunks.append(text.strip())
        combined = "\n---\n".join(chunks)
        return combined[:max_chars]
    except Exception:
        return ""


def _safe_float(val: Any) -> Optional[float]:
    if val is None or isinstance(val, bool):
        return None
    if isinstance(val, (int, float)):
        return float(val)
    if isinstance(val, str):
        cleaned = val.replace(",", "").strip()
        try:
            return float(cleaned)
        except ValueError:
            return None
    return None


def _safe_int(val: Any) -> Optional[int]:
    if val is None or isinstance(val, bool):
        return None
    if isinstance(val, int):
        return val
    if isinstance(val, float):
        return int(round(val))
    if isinstance(val, str):
        try:
            return int(float(val.strip()))
        except ValueError:
            return None
    return None


def _safe_str(val: Any) -> Optional[str]:
    if val is None:
        return None
    text = str(val).strip()
    return text if text and text.lower() not in {"null", "none", "n/a", "unavailable"} else None


def parse_bill_json(
    raw: Dict[str, Any], utility_type: str
) -> Tuple[BillData, List[str]]:
    """Validate and normalize Gemini JSON output into a BillData object."""
    default_unit = "kWh" if utility_type == "Electricity" else "m3"
    reading_type = _safe_str(raw.get("reading_type"))
    if reading_type:
        rt_lower = reading_type.lower()
        if "est" in rt_lower:
            reading_type = "Estimated"
        elif "act" in rt_lower:
            reading_type = "Actual"
        else:
            reading_type = None

    bill = BillData(
        utility_type=utility_type,
        utility_provider=_safe_str(raw.get("utility_provider")),
        consumer_category=_safe_str(raw.get("consumer_category")),
        billing_period_start=_safe_str(raw.get("billing_period_start")),
        billing_period_end=_safe_str(raw.get("billing_period_end")),
        billing_days=_safe_int(raw.get("billing_days")),
        previous_meter_reading=_safe_float(raw.get("previous_meter_reading")),
        current_meter_reading=_safe_float(raw.get("current_meter_reading")),
        consumption=_safe_float(raw.get("consumption")),
        unit=_safe_str(raw.get("unit")) or default_unit,
        total_amount_payable=_safe_float(raw.get("total_amount_payable")),
        energy_or_water_charges=_safe_float(raw.get("energy_or_water_charges")),
        fixed_charges=_safe_float(raw.get("fixed_charges")),
        taxes=_safe_float(raw.get("taxes")),
        additional_charges=_safe_float(raw.get("additional_charges")),
        arrears=_safe_float(raw.get("arrears")),
        penalties_or_adjustments=_safe_float(raw.get("penalties_or_adjustments")),
        tariff_info=_safe_str(raw.get("tariff_info")),
        reading_type=reading_type,
        currency=_safe_str(raw.get("currency")) or "USD",
        extraction_notes=_safe_str(raw.get("extraction_notes")),
    )

    missing_key_fields: List[str] = []
    if bill.consumption is None:
        missing_key_fields.append("Consumption")
    if bill.total_amount_payable is None:
        missing_key_fields.append("Total Amount Payable")
    if bill.previous_meter_reading is None or bill.current_meter_reading is None:
        missing_key_fields.append("Meter Readings")

    return bill, missing_key_fields


def extract_bill_with_gemini(
    file_name: str,
    file_bytes: bytes,
    utility_type: str,
) -> Tuple[Optional[BillData], List[str], Optional[str]]:
    """Extract structured bill fields from an uploaded PDF or image using Gemini.

    Returns:
        (BillData or None, list_of_missing_key_fields, error_message or None)
    """
    is_valid, err, ext = validate_uploaded_file(file_name, file_bytes, ALLOWED_BILL_EXTENSIONS)
    if not is_valid:
        return None, [], err

    if not is_gemini_configured():
        return (
            None,
            [],
            "Gemini API key is not configured. Add GEMINI_API_KEY in .env or Streamlit secrets, "
            "or enter bill details manually.",
        )

    mime_map = {
        "pdf": "application/pdf",
        "jpg": "image/jpeg",
        "jpeg": "image/jpeg",
        "png": "image/png",
    }
    mime_type = mime_map[ext]

    parts: List[Any] = [
        f"Extract all billing details from this {utility_type.lower()} utility bill. "
        "Leave any unavailable or unreadable field as null.",
        types.Part.from_bytes(data=file_bytes, mime_type=mime_type),
    ]

    if ext == "pdf":
        text_hint = _extract_pdf_text_snippet(file_bytes)
        if text_hint:
            parts.append(
                f"Embedded PDF text (use alongside visual layout for accuracy):\n{text_hint}"
            )

    raw_json, api_err = generate_json_from_parts(
        parts=parts,
        system_instruction=BILL_EXTRACTION_SYSTEM_PROMPT,
    )
    if api_err or raw_json is None:
        return None, [], api_err or "Failed to extract bill data."

    bill, missing_fields = parse_bill_json(raw_json, utility_type)
    return bill, missing_fields, None
