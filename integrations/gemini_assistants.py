"""Gemini-powered assistants reusing the official modules.gemini_client wrapper.

Provides:
1. LET GEMINI ROAST YOUR BILL (playful, respectful humour on real bill figures)
2. Formal Complaint Letter Generator (evidence-based, non-accusatory grievance draft)
3. Ask Your Bill Conversational Assistant (plain-language Q&A grounded in verified data)
"""

import json
from typing import Any, Dict, List, Optional, Tuple

from config.settings import resolve_gemini_model
from modules.gemini_client import generate_text, is_gemini_configured
from modules.models import BillData, InvestigationResult


def _build_grounding_context(
    bill: BillData,
    result: InvestigationResult,
    previous_bill: Optional[BillData] = None,
) -> Dict[str, Any]:
    """Assemble verified JSON context for Gemini assistants (zero PII)."""
    return {
        "utility_type": bill.utility_type,
        "utility_provider": bill.utility_provider,
        "consumer_category": bill.consumer_category,
        "billing_period_start": bill.billing_period_start,
        "billing_period_end": bill.billing_period_end,
        "billing_days": bill.billing_days,
        "reading_type": bill.reading_type,
        "currency": result.currency,
        "unit": result.unit,
        "current_bill": {
            "previous_reading": bill.previous_meter_reading,
            "current_reading": bill.current_meter_reading,
            "consumption": bill.consumption,
            "total_payable": bill.total_amount_payable,
            "energy_or_water_charges": bill.energy_or_water_charges,
            "fixed_charges": bill.fixed_charges,
            "taxes": bill.taxes,
            "additional_charges": bill.additional_charges,
            "arrears": bill.arrears,
            "penalties_or_adjustments": bill.penalties_or_adjustments,
        },
        "previous_bill_summary": {
            "consumption": result.prev_consumption,
            "total_payable": result.prev_amount,
            "billing_days": result.prev_days,
        }
        if previous_bill or result.prev_amount is not None
        else None,
        "investigation_verdict": result.verdict,
        "verdict_summary": result.verdict_summary,
        "consumption_pct_change": result.consumption_pct_change,
        "amount_pct_change": result.amount_pct_change,
        "tariff_verification": {
            "status": result.tariff_verification_status,
            "expected_energy_charge": result.expected_energy_charge,
            "note": result.tariff_note,
        },
        "findings": [
            {"category": f.category, "title": f.title, "status": f.status, "detail": f.detail}
            for f in result.findings
        ],
    }


def generate_bill_roast(
    bill: BillData,
    result: InvestigationResult,
    previous_bill: Optional[BillData] = None,
) -> Tuple[Optional[str], Optional[str]]:
    """Generate a warm, witty, respectful roast of the utility bill figures."""
    if not is_gemini_configured():
        return None, "Gemini API key is not configured."

    ctx = _build_grounding_context(bill, result, previous_bill)
    system_instruction = """You are the witty, good-natured comedian inside BillWise AI ('LET GEMINI ROAST YOUR BILL').
Write a short, punchy, genuinely funny 2-paragraph roast (plus 3 one-liner 'Charge Superlatives') poking gentle fun at the numbers on this utility bill.

STRICT RULES:
1. Use ONLY the actual numbers in the supplied JSON (kWh/units, percentage jump, AC weather, arrears, fixed charges, or estimated readings). Never invent figures.
2. NEVER accuse the utility company of fraud, theft, or crime, and keep the humour warm, family-friendly, and respectful.
3. Keep it under 190 words so it reads like a sharp editorial comedy column."""

    prompt = f"Roast this utility bill based on its verified data:\n{json.dumps(ctx, indent=2)}"
    return generate_text(
        prompt=prompt,
        system_instruction=system_instruction,
        model=resolve_gemini_model("fast"),
        temperature=0.7,
    )


def generate_complaint_letter(
    bill: BillData,
    result: InvestigationResult,
    authority_name: Optional[str] = None,
    service_number_placeholder: str = "[Insert Service / USC Account Number]",
    consumer_notes: Optional[str] = None,
) -> Tuple[Optional[str], Optional[str]]:
    """Draft a formal, factual billing review / meter inspection request letter."""
    if not is_gemini_configured():
        return None, "Gemini API key is not configured."

    ctx = _build_grounding_context(bill, result)
    target_authority = authority_name or (
        f"The Assistant Engineer / Customer Service Centre, {bill.utility_provider or 'Utility Provider'}"
    )
    system_instruction = """You are a consumer utility documentation specialist.
Draft a polite, formal, evidence-based billing review request letter that a household can review, fill in their account placeholders, and submit to their utility provider.

STRICT RULES:
1. Remain calm, factual, and respectful—NEVER accuse the utility of fraud.
2. Cite the exact readings, consumption figures, billing dates, and identified discrepancies from the JSON data.
3. Use clear placeholders like [Consumer Name], [Service / USC Number], and [Contact Phone] rather than inventing personal details.
4. Request a specific, reasonable action (e.g., physical meter re-read, itemized arrears statement, or slab calculation clarification)."""

    prompt = (
        f"Addressed To: {target_authority}\n"
        f"Account Placeholder: {service_number_placeholder}\n"
        f"Additional Consumer Context: {consumer_notes or 'None'}\n\n"
        f"Verified Investigation Data:\n{json.dumps(ctx, indent=2)}"
    )
    return generate_text(
        prompt=prompt,
        system_instruction=system_instruction,
        model=resolve_gemini_model("complex"),
        temperature=0.2,
    )


def ask_your_bill(
    question: str,
    chat_history: List[Dict[str, str]],
    bill: BillData,
    result: InvestigationResult,
) -> Tuple[Optional[str], Optional[str]]:
    """Answer a household member's follow-up question strictly grounded in their bill."""
    if not is_gemini_configured():
        return None, "Gemini API key is not configured."
    clean_q = (question or "").strip()
    if not clean_q:
        return None, "Please enter a question about your bill."

    ctx = _build_grounding_context(bill, result)
    history_lines = [
        f"{msg['role'].upper()}: {msg['content']}" for msg in chat_history[-6:]
    ]
    history_block = "\n".join(history_lines) if history_lines else "No prior messages."

    system_instruction = """You are 'Ask Your Bill', BillWise AI's friendly household billing assistant.
Answer the user's question in 2–5 short, plain-language sentences using ONLY the verified bill and investigation data provided.
If the bill does not contain a piece of information, say so honestly rather than guessing."""

    prompt = (
        f"Verified Bill & Investigation JSON:\n{json.dumps(ctx, indent=2)}\n\n"
        f"Recent Conversation:\n{history_block}\n\n"
        f"Household Question: {clean_q}"
    )
    return generate_text(
        prompt=prompt,
        system_instruction=system_instruction,
        model=resolve_gemini_model("fast"),
        temperature=0.2,
    )
