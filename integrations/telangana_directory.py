"""Official Telangana (TGSPDCL & TGNPDCL) consumer directory and TGERC LT-I tariff engine."""

import json
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from modules.models import BillData, FindingItem, InvestigationResult
from modules.tariff_engine import calculate_slab_charge

DATA_PATH = Path(__file__).resolve().parent.parent / "data" / "telangana_utilities.json"


def load_telangana_catalog() -> Dict[str, Any]:
    """Load verified Telangana DISCOM contacts and TGERC LT-I Domestic tariff data."""
    if not DATA_PATH.exists():
        return {}
    with DATA_PATH.open("r", encoding="utf-8") as fh:
        return json.load(fh)


def match_telangana_provider(provider_name: Optional[str]) -> Optional[str]:
    """Return canonical 'TGSPDCL' or 'TGNPDCL' if provider_name matches aliases."""
    if not provider_name:
        return None
    cleaned = provider_name.strip().lower()
    catalog = load_telangana_catalog()
    for code, info in catalog.get("providers", {}).items():
        if code.lower() in cleaned:
            return code
        for alias in info.get("aliases", []):
            if alias.lower() in cleaned:
                return code
    return None


def get_telangana_provider_info(provider_code: str) -> Optional[Dict[str, Any]]:
    """Return full official contact & procedure dictionary for TGSPDCL or TGNPDCL."""
    catalog = load_telangana_catalog()
    return catalog.get("providers", {}).get(provider_code.upper())


def calculate_tgerc_lt1_charge(consumption_kwh: float) -> Tuple[float, str, List[Dict[str, Any]]]:
    """Calculate TGERC LT-I Domestic energy charge using the 3-bracket category rule.

    Returns:
        (expected_energy_inr, sub_category_label, applied_slabs)
    """
    catalog = load_telangana_catalog()
    lt1 = catalog.get("lt1_domestic_tariffs", {})
    brackets = lt1.get("brackets", [])

    chosen_bracket = None
    for bracket in brackets:
        max_total = bracket.get("max_total_units")
        if max_total is None or consumption_kwh <= float(max_total):
            chosen_bracket = bracket
            break

    if not chosen_bracket:
        return 0.0, "Unknown LT-I Bracket", []

    slabs = chosen_bracket.get("slabs", [])
    charge = calculate_slab_charge(consumption_kwh, slabs)
    return charge, chosen_bracket.get("sub_category", "LT-I Domestic"), slabs


def enrich_investigation_with_telangana_tariffs(
    current_bill: BillData,
    previous_bill: Optional[BillData],
    result: InvestigationResult,
) -> InvestigationResult:
    """Apply TGERC LT-I Domestic tariff verification when provider is TGSPDCL or TGNPDCL."""
    code = match_telangana_provider(current_bill.utility_provider)
    if not code or current_bill.utility_type != "Electricity" or current_bill.consumption is None:
        return result

    expected_inr, sub_cat, _ = calculate_tgerc_lt1_charge(current_bill.consumption)
    result.expected_energy_charge = expected_inr

    # Detect telescopic threshold jump (crossing 100 or 200 units vs previous bill)
    threshold_note = ""
    if previous_bill and previous_bill.consumption is not None:
        _, prev_sub_cat, _ = calculate_tgerc_lt1_charge(previous_bill.consumption)
        if prev_sub_cat != sub_cat:
            threshold_note = (
                f" Crossing from {prev_sub_cat.split(' ')[0]} into {sub_cat.split(' ')[0]} "
                "re-prices earlier units at higher TGERC category rates."
            )

    billed_energy = current_bill.energy_or_water_charges
    if billed_energy is None:
        result.tariff_verification_status = "incomplete"
        result.tariff_note = (
            f"TGERC {sub_cat} expected energy charge for {current_bill.consumption:.0f} kWh "
            f"is INR {expected_inr:,.2f}, but itemized energy charge was not listed on the bill."
            + threshold_note
        )
    else:
        diff = abs(billed_energy - expected_inr)
        tolerance = max(15.0, expected_inr * 0.06)
        if diff <= tolerance:
            result.tariff_verification_status = "verified"
            result.tariff_note = (
                f"Billed energy charge (INR {billed_energy:,.2f}) matches official TGERC {sub_cat} "
                f"calculation (INR {expected_inr:,.2f}) for {code}." + threshold_note
            )
        else:
            result.tariff_verification_status = "discrepancy"
            result.tariff_note = (
                f"Billed energy charge (INR {billed_energy:,.2f}) differs from TGERC {sub_cat} "
                f"calculation (INR {expected_inr:,.2f}) by INR {diff:,.2f} for {code}." + threshold_note
            )

    # Update the Tariff finding item in result.findings so backend & UI stay 100% consistent
    updated_findings: List[FindingItem] = []
    for f in result.findings:
        if f.category == "Tariff":
            updated_findings.append(
                FindingItem(
                    category="Tariff",
                    title=(
                        f"{code} TGERC Tariff Verified"
                        if result.tariff_verification_status == "verified"
                        else f"{code} TGERC Tariff Mismatch"
                        if result.tariff_verification_status == "discrepancy"
                        else f"{code} TGERC Estimate Ready (Energy Line Unitemized)"
                    ),
                    status="ok"
                    if result.tariff_verification_status == "verified"
                    else result.tariff_verification_status,
                    detail=result.tariff_note,
                    evidence=f"TGERC Retail Supply Tariff Schedule — {sub_cat}",
                )
            )
        else:
            updated_findings.append(f)
    result.findings = updated_findings

    # Remove 'Official tariff schedule...' from missing_evidence if now verified
    if result.tariff_verification_status == "verified":
        result.missing_evidence = [
            m for m in result.missing_evidence if "official tariff schedule" not in m.lower()
        ]
        # Re-evaluate NEEDS VERIFICATION -> LIKELY CORRECT if all other checks passed
        has_discrepancy = any(f.status == "discrepancy" for f in result.findings)
        has_prev = previous_bill is not None and previous_bill.consumption is not None
        is_est = current_bill.reading_type == "Estimated"
        if not has_discrepancy and has_prev and not is_est:
            result.verdict = "LIKELY CORRECT"
            result.verdict_summary = (
                f"Meter readings and official {code} TGERC {sub_cat.split(' ')[0]} slab rates "
                "explain and match the billed amount."
            )
        elif has_discrepancy:
            result.verdict = "POSSIBLE BILLING ERROR"

    return result
