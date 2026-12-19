"""Frontend-to-backend integration adapter for BillWise AI (Gemini-only architecture).

Calls existing backend functions in modules/ with exact verified signatures,
applies official Telangana TGERC enrichment, and parses Gemini markdown
explanations into structured sections.
"""

import datetime
import re
import uuid
from typing import Callable, List, Optional, Tuple

from integrations.telangana_directory import enrich_investigation_with_telangana_tariffs
from modules.bill_analyzer import investigate_bill
from modules.bill_extractor import (
    ALLOWED_BILL_EXTENSIONS,
    extract_bill_with_gemini,
    validate_uploaded_file,
)
from modules.explainer import populate_ai_explanation_and_checklist
from modules.meter_reader import (
    ALLOWED_METER_EXTENSIONS,
    analyze_meter_photo_with_gemini,
)
from modules.models import (
    BillData,
    InvestigationContext,
    InvestigationResult,
    MeterPhotoAnalysis,
)
from modules.tariff_engine import list_known_providers

from frontend.state import BillRecord, format_billing_month


def get_provider_choices(utility_type: str) -> List[str]:
    """Return prioritized provider list (Telangana DISCOMs first for Electricity)."""
    base = list_known_providers(utility_type)
    if utility_type == "Electricity":
        return [
            "TGSPDCL (Southern Telangana)",
            "TGNPDCL (Northern Telangana)",
            *base,
            "Other / Custom Provider",
        ]
    return [*base, "Other / Custom Provider"]


def normalize_provider_selection(choice: str, custom_text: str) -> Optional[str]:
    """Normalize UI provider dropdown value into canonical provider name."""
    if choice.startswith("TGSPDCL"):
        return "TGSPDCL"
    if choice.startswith("TGNPDCL"):
        return "TGNPDCL"
    if choice == "Other / Custom Provider":
        return custom_text.strip() or None
    return choice.strip() or None


def run_staged_upload_investigation(
    utility_type: str,
    curr_file_tuple: Tuple[str, bytes],
    prev_file_tuple: Optional[Tuple[str, bytes]],
    meter_file_tuple: Optional[Tuple[str, bytes]],
    provider_override: Optional[str],
    consumer_category: Optional[str],
    locality_or_city: Optional[str],
    usage_notes: Optional[str],
    on_stage_update: Optional[Callable[[int, str], None]] = None,
) -> Tuple[Optional[BillRecord], List[str], Optional[str]]:
    """Execute the 5-stage bill upload and verification pipeline truthfully."""

    def _notify(step_num: int, msg: str) -> None:
        if on_stage_update:
            on_stage_update(step_num, msg)

    warnings: List[str] = []

    # STAGE 1 — Reading bill & file validation
    _notify(1, "Reading uploaded documents and validating file integrity...")
    c_name, c_bytes = curr_file_tuple
    ok_c, err_c, _ = validate_uploaded_file(c_name, c_bytes, ALLOWED_BILL_EXTENSIONS)
    if not ok_c:
        return None, warnings, f"Current bill validation failed: {err_c}"

    if prev_file_tuple:
        ok_p, err_p, _ = validate_uploaded_file(
            prev_file_tuple[0], prev_file_tuple[1], ALLOWED_BILL_EXTENSIONS
        )
        if not ok_p:
            return None, warnings, f"Previous bill validation failed: {err_p}"

    if meter_file_tuple:
        ok_m, err_m, _ = validate_uploaded_file(
            meter_file_tuple[0], meter_file_tuple[1], ALLOWED_METER_EXTENSIONS
        )
        if not ok_m:
            return None, warnings, f"Meter photograph validation failed: {err_m}"

    # STAGE 2 — Gemini Multimodal Extraction
    _notify(2, "Extracting structured billing fields and meter readings with Google Gemini...")
    curr_bill, missing_curr, extract_err = extract_bill_with_gemini(c_name, c_bytes, utility_type)
    if extract_err or curr_bill is None:
        return None, warnings, extract_err or "Could not extract data from the current bill."

    if provider_override and not curr_bill.utility_provider:
        curr_bill.utility_provider = provider_override
    elif provider_override in {"TGSPDCL", "TGNPDCL"}:
        curr_bill.utility_provider = provider_override

    if consumer_category and not curr_bill.consumer_category:
        curr_bill.consumer_category = consumer_category

    if missing_curr:
        warnings.append(
            f"Some fields were not visible on the current bill ({', '.join(missing_curr)}). "
            "You can review or edit them manually if needed."
        )

    prev_bill: Optional[BillData] = None
    if prev_file_tuple:
        p_bill, _, p_err = extract_bill_with_gemini(
            prev_file_tuple[0], prev_file_tuple[1], utility_type
        )
        if p_err:
            warnings.append(f"Previous bill could not be extracted cleanly: {p_err}")
        else:
            prev_bill = p_bill

    meter_analysis: Optional[MeterPhotoAnalysis] = None
    if meter_file_tuple:
        meter_analysis = analyze_meter_photo_with_gemini(
            meter_file_tuple[0], meter_file_tuple[1], utility_type
        )
        if meter_analysis.error:
            warnings.append(f"Meter photograph notice: {meter_analysis.error}")

    # STAGE 3 — Checking consumption & meter readings
    _notify(3, "Verifying meter reading differences and consumption changes...")
    ctx = InvestigationContext(
        utility_type=utility_type,
        utility_provider=curr_bill.utility_provider,
        consumer_category=curr_bill.consumer_category,
        state_or_region=locality_or_city or None,
        usage_changes=usage_notes or None,
    )
    result = investigate_bill(
        current_bill=curr_bill,
        previous_bill=prev_bill,
        meter_photo=meter_analysis,
        context=ctx,
    )

    # STAGE 4 — Analysing charges & official Telangana / provider tariffs
    _notify(4, "Evaluating charge breakdowns and official tariff slabs...")
    result = enrich_investigation_with_telangana_tariffs(curr_bill, prev_bill, result)

    # STAGE 5 — Preparing plain-language Gemini explanation
    _notify(5, "Preparing plain-language explanation and evidence checklist...")
    result = populate_ai_explanation_and_checklist(result)

    record = finalize_bill_record(
        curr_bill=curr_bill,
        prev_bill=prev_bill,
        meter_photo=meter_analysis,
        context=ctx,
        result=result,
        is_demo=False,
    )
    return record, warnings, None


def finalize_bill_record(
    curr_bill: BillData,
    prev_bill: Optional[BillData],
    meter_photo: Optional[MeterPhotoAnalysis],
    context: Optional[InvestigationContext],
    result: Optional[InvestigationResult] = None,
    is_demo: bool = False,
) -> BillRecord:
    """Create or re-compute a complete BillRecord from verified BillData objects."""
    if result is None:
        result = investigate_bill(
            current_bill=curr_bill,
            previous_bill=prev_bill,
            meter_photo=meter_photo,
            context=context,
        )
        result = enrich_investigation_with_telangana_tariffs(curr_bill, prev_bill, result)
        result = populate_ai_explanation_and_checklist(result)

    month_lbl = format_billing_month(curr_bill)
    prov_lbl = curr_bill.utility_provider or f"{curr_bill.utility_type} Bill"
    return BillRecord(
        bill_id=f"bill-{uuid.uuid4().hex[:8]}",
        title=f"{prov_lbl} — {month_lbl}",
        billing_month=month_lbl,
        upload_date=datetime.date.today().strftime("%d %b %Y"),
        is_demo=is_demo,
        current_bill=curr_bill,
        previous_bill=prev_bill,
        meter_photo=meter_photo,
        context=context,
        result=result,
    )


def parse_explanation_sections(raw_markdown: Optional[str]) -> List[Tuple[str, str]]:
    """Parse Gemini's bold-headed markdown explanation into structured (heading, body) pairs."""
    if not raw_markdown or not raw_markdown.strip():
        return []

    pattern = re.compile(r"(?:^|\n)\s*(?:[-*#]+\s*)?\*\*([^*]+?\?)\*\*\s*:?\s*", re.MULTILINE)
    matches = list(pattern.finditer(raw_markdown))
    if not matches:
        return [("Plain-Language Summary", raw_markdown.strip())]

    sections: List[Tuple[str, str]] = []
    for idx, m in enumerate(matches):
        heading = m.group(1).strip()
        start = m.end()
        end = matches[idx + 1].start() if idx + 1 < len(matches) else len(raw_markdown)
        body = raw_markdown[start:end].strip().lstrip("-* ").strip()
        if body:
            sections.append((heading, body))
    return sections
