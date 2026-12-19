"""Pure Python bill investigation engine for BillWise AI.

All mathematical calculations, comparisons, and verdict rules live here.
AI is never used to perform arithmetic.
"""

from typing import Dict, List, Optional

from modules.models import (
    BillData,
    FindingItem,
    InvestigationContext,
    InvestigationResult,
    MeterPhotoAnalysis,
)
from modules.tariff_engine import verify_tariff


def _pct_change(prev: Optional[float], curr: Optional[float]) -> Optional[float]:
    if prev is None or curr is None or prev == 0:
        return None
    return round(((curr - prev) / prev) * 100.0, 2)


def _build_charge_breakdown(bill: Optional[BillData]) -> Dict[str, float]:
    """Extract non-null charge components for visualization."""
    if not bill:
        return {}
    components: Dict[str, float] = {}
    mapping = [
        ("Energy / Usage", bill.energy_or_water_charges),
        ("Fixed Charges", bill.fixed_charges),
        ("Taxes", bill.taxes),
        ("Additional Charges", bill.additional_charges),
        ("Arrears", bill.arrears),
        ("Penalties / Adjustments", bill.penalties_or_adjustments),
    ]
    for label, val in mapping:
        if val is not None and val > 0:
            components[label] = round(float(val), 2)
    return components


def investigate_bill(
    current_bill: BillData,
    previous_bill: Optional[BillData] = None,
    meter_photo: Optional[MeterPhotoAnalysis] = None,
    context: Optional[InvestigationContext] = None,
) -> InvestigationResult:
    """Run deterministic Python checks on utility bills and meter evidence."""
    ctx = context or InvestigationContext(utility_type=current_bill.utility_type)
    provider = ctx.utility_provider or current_bill.utility_provider
    currency = current_bill.currency or "USD"
    unit = current_bill.unit or ("kWh" if current_bill.utility_type == "Electricity" else "m3")

    findings: List[FindingItem] = []
    supporting_evidence: List[str] = []
    missing_evidence: List[str] = []

    # ------------------------------------------------------------------
    # A. Consumption Comparison
    # ------------------------------------------------------------------
    prev_cons = previous_bill.consumption if previous_bill else None
    curr_cons = current_bill.consumption
    cons_diff = (
        round(curr_cons - prev_cons, 2)
        if (curr_cons is not None and prev_cons is not None)
        else None
    )
    cons_pct = _pct_change(prev_cons, curr_cons)

    if previous_bill is None:
        missing_evidence.append("Previous utility bill (needed for historical consumption & rate comparison)")
        findings.append(
            FindingItem(
                category="Consumption",
                title="Previous Bill Not Provided",
                status="incomplete",
                detail="Cannot compute month-over-month consumption change without a previous bill.",
            )
        )
    elif cons_diff is not None and cons_pct is not None:
        if cons_pct >= 50.0:
            findings.append(
                FindingItem(
                    category="Consumption",
                    title="Significant Consumption Spike",
                    status="warning",
                    detail=(
                        f"Billed consumption rose from {prev_cons:.1f} {unit} to {curr_cons:.1f} {unit} "
                        f"(+{cons_diff:.1f} {unit}, +{cons_pct:.1f}%)."
                    ),
                    evidence=f"Previous bill: {prev_cons:.1f} {unit}; Current bill: {curr_cons:.1f} {unit}.",
                )
            )
        elif cons_pct <= 10.0:
            findings.append(
                FindingItem(
                    category="Consumption",
                    title="Consumption Remained Stable",
                    status="ok",
                    detail=(
                        f"Consumption changed modestly from {prev_cons:.1f} {unit} to {curr_cons:.1f} {unit} "
                        f"({cons_diff:+.1f} {unit}, {cons_pct:+.1f}%)."
                    ),
                    evidence=f"Previous bill: {prev_cons:.1f} {unit}; Current bill: {curr_cons:.1f} {unit}.",
                )
            )
        else:
            findings.append(
                FindingItem(
                    category="Consumption",
                    title="Moderate Consumption Increase",
                    status="ok",
                    detail=(
                        f"Consumption increased from {prev_cons:.1f} {unit} to {curr_cons:.1f} {unit} "
                        f"(+{cons_diff:.1f} {unit}, +{cons_pct:.1f}%)."
                    ),
                )
            )
        supporting_evidence.append(
            f"Billed consumption comparison: {prev_cons:.1f} {unit} -> {curr_cons:.1f} {unit} ({cons_pct:+.1f}%)."
        )
    else:
        missing_evidence.append("Consumption values on one or both bills")

    # ------------------------------------------------------------------
    # B. Billing Amount Comparison
    # ------------------------------------------------------------------
    prev_amt = previous_bill.total_amount_payable if previous_bill else None
    curr_amt = current_bill.total_amount_payable
    amt_diff = (
        round(curr_amt - prev_amt, 2)
        if (curr_amt is not None and prev_amt is not None)
        else None
    )
    amt_pct = _pct_change(prev_amt, curr_amt)

    if amt_diff is not None and amt_pct is not None:
        supporting_evidence.append(
            f"Total bill amount: {currency} {prev_amt:.2f} -> {currency} {curr_amt:.2f} ({amt_pct:+.1f}%)."
        )
        if cons_pct is not None and amt_pct > 40.0 and cons_pct < 15.0:
            findings.append(
                FindingItem(
                    category="Billing Amount",
                    title="Bill Jumped Despite Flat Consumption",
                    status="warning",
                    detail=(
                        f"Total bill increased by {amt_pct:.1f}% ({currency} {amt_diff:+.2f}) "
                        f"while consumption only changed by {cons_pct:+.1f}%."
                    ),
                    evidence="Non-consumption charges, tariff changes, or arrears likely drove the increase.",
                )
            )
        else:
            findings.append(
                FindingItem(
                    category="Billing Amount",
                    title="Bill Amount Comparison",
                    status="ok" if amt_pct < 40 else "warning",
                    detail=(
                        f"Total payable changed from {currency} {prev_amt:.2f} to "
                        f"{currency} {curr_amt:.2f} ({amt_diff:+.2f}, {amt_pct:+.1f}%)."
                    ),
                )
            )

    # ------------------------------------------------------------------
    # C. Meter Reading Verification
    # ------------------------------------------------------------------
    reading_diff_calc: Optional[float] = None
    reading_vs_billed_diff: Optional[float] = None

    if (
        current_bill.current_meter_reading is not None
        and current_bill.previous_meter_reading is not None
    ):
        raw_diff = current_bill.current_meter_reading - current_bill.previous_meter_reading
        if raw_diff < 0 and ctx.meter_rollover_verified and ctx.meter_max_digits:
            rollover_base = 10 ** ctx.meter_max_digits
            raw_diff = (rollover_base - current_bill.previous_meter_reading) + current_bill.current_meter_reading

        multiplier = ctx.meter_multiplier if ctx.meter_multiplier_verified else 1.0
        reading_diff_calc = round(raw_diff * multiplier, 2)

        if curr_cons is not None:
            reading_vs_billed_diff = round(curr_cons - reading_diff_calc, 2)
            if abs(reading_vs_billed_diff) > max(2.0, reading_diff_calc * 0.02):
                findings.append(
                    FindingItem(
                        category="Meter Reading",
                        title="Meter Reading Difference Does Not Match Billed Consumption",
                        status="discrepancy",
                        detail=(
                            f"Meter reading difference is {reading_diff_calc:.1f} {unit} "
                            f"({current_bill.previous_meter_reading:.1f} -> {current_bill.current_meter_reading:.1f}), "
                            f"but billed consumption is {curr_cons:.1f} {unit} "
                            f"(difference of {reading_vs_billed_diff:+.1f} {unit})."
                        ),
                        evidence="Arithmetic mismatch between printed meter readings and billed units.",
                    )
                )
            else:
                findings.append(
                    FindingItem(
                        category="Meter Reading",
                        title="Meter Reading Math Verified",
                        status="ok",
                        detail=(
                            f"Billed consumption ({curr_cons:.1f} {unit}) matches the meter reading "
                            f"difference ({reading_diff_calc:.1f} {unit})."
                        ),
                    )
                )
    else:
        missing_evidence.append("Previous and current meter readings on the current bill")

    # Reading type check (Estimated vs Actual)
    if current_bill.reading_type == "Estimated":
        findings.append(
            FindingItem(
                category="Meter Reading",
                title="Bill Based on Estimated Reading",
                status="warning",
                detail=(
                    "The current bill is marked as an Estimated reading rather than an Actual meter read. "
                    "Estimated bills can overstate or understate actual usage."
                ),
                evidence="Reading Type: Estimated",
            )
        )

    # Meter Photograph Comparison (Supporting Evidence)
    photo_reading: Optional[float] = None
    photo_vs_bill_diff: Optional[float] = None
    if meter_photo is None:
        missing_evidence.append("Photograph of the physical utility meter")
        findings.append(
            FindingItem(
                category="Meter Photo",
                title="No Meter Photograph Provided",
                status="incomplete",
                detail="No meter photograph was uploaded to cross-check the billed meter reading.",
            )
        )
    elif meter_photo.error or not meter_photo.is_clearly_visible or meter_photo.visible_reading is None:
        missing_evidence.append("Clear, readable photograph of the utility meter")
        findings.append(
            FindingItem(
                category="Meter Photo",
                title="Meter Photograph Unclear or Unreadable",
                status="incomplete",
                detail=meter_photo.error or meter_photo.confidence_note,
            )
        )
    else:
        photo_reading = meter_photo.visible_reading
        supporting_evidence.append(
            f"Meter photo supporting evidence: {photo_reading:.1f} {meter_photo.unit or unit} "
            f"({meter_photo.meter_type or 'meter'}). Note: Photos are supporting evidence, not official proof."
        )
        if current_bill.current_meter_reading is not None:
            photo_vs_bill_diff = round(current_bill.current_meter_reading - photo_reading, 2)
            # If billed reading is significantly higher than photo reading (e.g. > 10 units),
            # that is a strong discrepancy indicator since meters count upward.
            if photo_vs_bill_diff > 10.0:
                findings.append(
                    FindingItem(
                        category="Meter Photo",
                        title="Billed Reading Exceeds Meter Photograph Reading",
                        status="discrepancy",
                        detail=(
                            f"Current bill states a meter reading of {current_bill.current_meter_reading:.1f} {unit}, "
                            f"which is {photo_vs_bill_diff:.1f} {unit} HIGHER than the {photo_reading:.1f} {unit} "
                            "visible in your meter photograph."
                        ),
                        evidence=(
                            f"Meter photo ({meter_photo.photo_date_note or 'date unspecified'}) shows "
                            f"{photo_reading:.1f} {meter_photo.unit or unit} vs billed {current_bill.current_meter_reading:.1f} {unit}."
                        ),
                    )
                )
            else:
                findings.append(
                    FindingItem(
                        category="Meter Photo",
                        title="Meter Photograph Consistent With Bill",
                        status="ok",
                        detail=(
                            f"Meter photograph reading ({photo_reading:.1f} {unit}) is consistent with "
                            f"the billed reading ({current_bill.current_meter_reading:.1f} {unit}), "
                            "accounting for normal usage after the billing end date."
                        ),
                    )
                )

    # ------------------------------------------------------------------
    # D. Tariff Verification
    # ------------------------------------------------------------------
    tariff_status, expected_energy, tariff_note = verify_tariff(
        utility_type=current_bill.utility_type,
        provider=provider,
        consumption=curr_cons,
        billed_energy_charge=current_bill.energy_or_water_charges,
        billed_fixed_charge=current_bill.fixed_charges,
    )
    if tariff_status == "incomplete":
        missing_evidence.append(f"Official tariff schedule for {provider or 'your utility provider'}")
    findings.append(
        FindingItem(
            category="Tariff",
            title=(
                "Tariff Calculation Verified"
                if tariff_status == "verified"
                else "Tariff Rate Mismatch Detected"
                if tariff_status == "discrepancy"
                else "Tariff Verification Incomplete"
            ),
            status="ok" if tariff_status == "verified" else tariff_status,
            detail=tariff_note,
        )
    )

    # ------------------------------------------------------------------
    # E. Billing Period Comparison
    # ------------------------------------------------------------------
    prev_days = previous_bill.billing_days if previous_bill else None
    curr_days = current_bill.billing_days
    daily_prev = round(prev_cons / prev_days, 2) if (prev_cons is not None and prev_days) else None
    daily_curr = round(curr_cons / curr_days, 2) if (curr_cons is not None and curr_days) else None

    if prev_days and curr_days:
        day_diff = curr_days - prev_days
        if day_diff >= 4:
            findings.append(
                FindingItem(
                    category="Billing Period",
                    title="Longer Billing Cycle Detected",
                    status="warning",
                    detail=(
                        f"Current billing period is {curr_days} days vs {prev_days} days previously "
                        f"(+{day_diff} extra days), which naturally increases total billed usage."
                    ),
                    evidence=f"Daily average usage: {daily_prev} -> {daily_curr} {unit}/day.",
                )
            )
            supporting_evidence.append(f"Billing cycle lengthened from {prev_days} to {curr_days} days.")
        else:
            findings.append(
                FindingItem(
                    category="Billing Period",
                    title="Billing Cycle Length Normal",
                    status="ok",
                    detail=f"Current cycle ({curr_days} days) is comparable to previous cycle ({prev_days} days).",
                )
            )

    # ------------------------------------------------------------------
    # F. Additional Charges, Arrears & Penalties
    # ------------------------------------------------------------------
    arrears_val = current_bill.arrears or 0.0
    penalty_val = current_bill.penalties_or_adjustments or 0.0
    extra_val = current_bill.additional_charges or 0.0
    non_usage_surcharges = round(arrears_val + penalty_val + extra_val, 2)

    if non_usage_surcharges > 0:
        detail_parts = []
        if arrears_val > 0:
            detail_parts.append(f"Arrears: {currency} {arrears_val:.2f}")
        if penalty_val > 0:
            detail_parts.append(f"Penalties/Adjustments: {currency} {penalty_val:.2f}")
        if extra_val > 0:
            detail_parts.append(f"Additional Charges: {currency} {extra_val:.2f}")

        # Flag as discrepancy if arrears/penalties are a major driver while consumption is flat
        is_flat_spike = (
            cons_pct is not None
            and cons_pct < 15.0
            and curr_amt is not None
            and non_usage_surcharges >= (curr_amt * 0.25)
        )
        findings.append(
            FindingItem(
                category="Additional Charges",
                title="Significant Arrears / Penalties / Extra Charges"
                if is_flat_spike
                else "Additional Non-Usage Charges Present",
                status="discrepancy" if is_flat_spike else "warning",
                detail=(
                    f"Bill includes {currency} {non_usage_surcharges:.2f} in non-usage charges "
                    f"({', '.join(detail_parts)})."
                ),
                evidence="Verify payment receipts and provider breakdown for these line items.",
            )
        )
        supporting_evidence.append(f"Non-usage charges total {currency} {non_usage_surcharges:.2f}: {', '.join(detail_parts)}.")

    # ------------------------------------------------------------------
    # G. Seasonality & Household Usage Context
    # ------------------------------------------------------------------
    if ctx.usage_changes or ctx.season_note:
        notes = " ".join(filter(None, [ctx.usage_changes, ctx.season_note]))
        findings.append(
            FindingItem(
                category="Context & Seasonality",
                title="Household / Seasonal Context Provided",
                status="ok",
                detail=f"Reported context: {notes}",
                evidence="User-provided household usage or seasonal context.",
            )
        )
        supporting_evidence.append(f"Household context: {notes}")

    # ------------------------------------------------------------------
    # Verdict Decision Logic
    # ------------------------------------------------------------------
    has_discrepancy = any(f.status == "discrepancy" for f in findings)
    has_prev_bill = previous_bill is not None and prev_cons is not None
    is_estimated = current_bill.reading_type == "Estimated"

    if has_discrepancy:
        verdict = "POSSIBLE BILLING ERROR"
        verdict_summary = (
            "One or more concrete discrepancies were detected in the meter reading math, "
            "meter photo comparison, tariff calculation, or non-usage charges."
        )
    elif not has_prev_bill or is_estimated or (tariff_status == "incomplete" and not (ctx.usage_changes or ctx.season_note)):
        verdict = "NEEDS VERIFICATION"
        verdict_summary = (
            "There is not enough verified historical, meter, or tariff evidence to confirm "
            "whether the bill increase is accurate."
        )
    else:
        verdict = "LIKELY CORRECT"
        verdict_summary = (
            "Available meter readings, billing calculations, and usage context are consistent "
            "with the billed amount."
        )

    return InvestigationResult(
        verdict=verdict,
        verdict_summary=verdict_summary,
        utility_type=current_bill.utility_type,
        currency=currency,
        unit=unit,
        prev_consumption=prev_cons,
        curr_consumption=curr_cons,
        consumption_diff=cons_diff,
        consumption_pct_change=cons_pct,
        prev_amount=prev_amt,
        curr_amount=curr_amt,
        amount_diff=amt_diff,
        amount_pct_change=amt_pct,
        prev_days=prev_days,
        curr_days=curr_days,
        daily_avg_prev=daily_prev,
        daily_avg_curr=daily_curr,
        reading_diff_calculated=reading_diff_calc,
        reading_vs_billed_diff=reading_vs_billed_diff,
        meter_photo_reading=photo_reading,
        meter_photo_vs_bill_diff=photo_vs_bill_diff,
        tariff_verification_status=tariff_status,
        expected_energy_charge=expected_energy,
        billed_energy_charge=current_bill.energy_or_water_charges,
        tariff_note=tariff_note,
        findings=findings,
        supporting_evidence=supporting_evidence,
        missing_evidence=missing_evidence,
        charge_breakdown_prev=_build_charge_breakdown(previous_bill),
        charge_breakdown_curr=_build_charge_breakdown(current_bill),
    )
