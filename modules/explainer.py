"""Gemini plain-language explanation and document checklist generator."""

import json
from typing import Dict, List

from modules.gemini_client import generate_text, is_gemini_configured
from modules.models import InvestigationResult

EXPLANATION_SYSTEM_PROMPT = """You are BillWise AI, a helpful and objective household utility billing advisor.
Your job is to explain the Python investigation results to a non-technical household member in simple, clear, reassuring language.

STRICT RULES:
1. Base your explanation ONLY on the verified findings and numbers provided in the JSON payload.
2. NEVER invent new calculations, tariff rates, or findings that are not in the payload.
3. If the verdict is LIKELY CORRECT, clearly explain why the bill appears accurate and do NOT encourage a false complaint.
4. Use clear headings matching these exact 7 questions:
   - **What changed?**
   - **Why did the bill increase?**
   - **Which factor contributed most?**
   - **What evidence supports the findings?**
   - **Is there a possible billing error?**
   - **What information is still missing?**
   - **What should the household do next?**
"""


def build_document_checklist(result: InvestigationResult) -> List[Dict[str, str]]:
    """Generate a tailored evidence checklist or cost-saving guidance based on verdict."""
    if result.verdict == "LIKELY CORRECT":
        return [
            {
                "item": "Review Slab & Fixed Charges",
                "category": "Understanding Your Bill",
                "description": (
                    "Check how progressive tariff slabs apply when monthly usage crosses into a higher tier."
                ),
            },
            {
                "item": "Track Weekly Meter Readings",
                "category": "Consumption Monitoring",
                "description": (
                    "Take a quick weekly photo of your meter to spot high-draw appliances (AC, water heater, pump) early."
                ),
            },
            {
                "item": "Optimize Peak Appliance Usage",
                "category": "Reducing Consumption",
                "description": (
                    "Set AC thermostats to 24-25°C (75-77°F), clean filters, and check for standby loads or water leaks."
                ),
            },
            {
                "item": "Keep Current & Previous Bills Archived",
                "category": "Record Keeping",
                "description": (
                    "Save PDFs of your bills for 12 months so seasonal comparisons are easy next year."
                ),
            },
        ]

    checklist: List[Dict[str, str]] = [
        {
            "item": "Current Utility Bill (Full Copy)",
            "category": "Provider-Specific Official Requirement (Commonly Required)",
            "description": "Required by virtually all utility providers to reference the disputed invoice number and billing dates.",
        },
        {
            "item": "Consumer Account Number & Registered ID",
            "category": "Provider-Specific Official Requirement (Commonly Required)",
            "description": "Needed by customer support or billing grievance portals to locate your service connection.",
        },
        {
            "item": "Clear, Date-Stamped Meter Photograph",
            "category": "Generally Useful Supporting Evidence",
            "description": "Shows the physical meter reading and serial number; helpful supporting evidence alongside an official re-read request.",
        },
        {
            "item": "Previous 2–3 Utility Bills",
            "category": "Generally Useful Supporting Evidence",
            "description": "Demonstrates your household's normal baseline consumption and prior meter readings.",
        },
    ]

    # Add payment receipts if arrears or penalties are present
    has_arrears_or_penalty = any(
        f.category == "Additional Charges" for f in result.findings
    )
    if has_arrears_or_penalty:
        checklist.append(
            {
                "item": "Payment Receipts / Bank Transaction Confirmations",
                "category": "Generally Useful Supporting Evidence",
                "description": "Crucial if the bill includes disputed arrears, carried-forward balances, or late-payment penalties.",
            }
        )

    checklist.extend(
        [
            {
                "item": "Previous Complaint Ticket / Reference Numbers",
                "category": "Provider-Specific Official Requirement (If Escalating)",
                "description": "Required if you have already contacted support and are escalating to a supervisor or ombudsman.",
            },
            {
                "item": "Supporting Correspondence (Emails / SMS / Chat Logs)",
                "category": "Generally Useful Supporting Evidence",
                "description": "Helpful timeline of meter-read requests, outage notices, or billing adjustments.",
            },
        ]
    )

    return checklist


def populate_ai_explanation_and_checklist(result: InvestigationResult) -> InvestigationResult:
    """Attach Gemini plain-language explanation and tailored checklist to InvestigationResult."""
    result.document_checklist = build_document_checklist(result)

    if not is_gemini_configured():
        result.ai_explanation = None
        result.ai_explanation_error = (
            "Gemini API key is not configured. Deterministic Python calculations and findings "
            "above are complete, but AI plain-language explanation requires GEMINI_API_KEY."
        )
        return result

    payload = {
        "verdict": result.verdict,
        "verdict_summary": result.verdict_summary,
        "utility_type": result.utility_type,
        "currency": result.currency,
        "unit": result.unit,
        "consumption": {
            "previous": result.prev_consumption,
            "current": result.curr_consumption,
            "difference": result.consumption_diff,
            "percent_change": result.consumption_pct_change,
        },
        "billing_amount": {
            "previous": result.prev_amount,
            "current": result.curr_amount,
            "difference": result.amount_diff,
            "percent_change": result.amount_pct_change,
        },
        "billing_days": {
            "previous": result.prev_days,
            "current": result.curr_days,
        },
        "meter_checks": {
            "reading_diff_calculated": result.reading_diff_calculated,
            "reading_vs_billed_diff": result.reading_vs_billed_diff,
            "meter_photo_reading": result.meter_photo_reading,
            "meter_photo_vs_bill_diff": result.meter_photo_vs_bill_diff,
        },
        "tariff_verification": {
            "status": result.tariff_verification_status,
            "expected_energy_charge": result.expected_energy_charge,
            "billed_energy_charge": result.billed_energy_charge,
            "note": result.tariff_note,
        },
        "findings": [
            {
                "category": f.category,
                "title": f.title,
                "status": f.status,
                "detail": f.detail,
            }
            for f in result.findings
        ],
        "supporting_evidence": result.supporting_evidence,
        "missing_evidence": result.missing_evidence,
    }

    prompt = (
        "Explain the following verified utility bill investigation findings to the household:\n\n"
        f"{json.dumps(payload, indent=2)}"
    )

    text, err = generate_text(
        prompt=prompt,
        system_instruction=EXPLANATION_SYSTEM_PROMPT,
        temperature=0.25,
    )
    if err:
        result.ai_explanation = None
        result.ai_explanation_error = err
    else:
        result.ai_explanation = text
        result.ai_explanation_error = None

    return result
