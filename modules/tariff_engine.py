"""Python tariff calculation and verification engine for BillWise AI.

Never fabricates tariff rates. Uses verified sample tariff schedules when
matching a known demo provider, and clearly marks tariff verification as
incomplete when official provider rates are unavailable.
"""

import json
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

TARIFF_DATA_PATH = Path(__file__).resolve().parent.parent / "data" / "sample_tariffs.json"


def load_tariff_catalog(path: Path = TARIFF_DATA_PATH) -> Dict[str, Any]:
    """Load the tariff JSON catalog from disk."""
    if not path.exists():
        return {}
    with path.open("r", encoding="utf-8") as fh:
        return json.load(fh)


def list_known_providers(utility_type: str = "Electricity") -> List[str]:
    """Return provider names available in the sample tariff catalog."""
    catalog = load_tariff_catalog()
    section = catalog.get(utility_type.lower(), {})
    return list(section.keys())


def calculate_slab_charge(consumption: float, slabs: List[Dict[str, Any]]) -> float:
    """Calculate progressive slab-based energy/water charge in Python."""
    if consumption <= 0:
        return 0.0

    remaining = float(consumption)
    total_charge = 0.0
    prev_upper = 0.0

    sorted_slabs = sorted(slabs, key=lambda s: float(s.get("min_units", 0)))
    for slab in sorted_slabs:
        if remaining <= 0:
            break
        max_u = slab.get("max_units")
        rate = float(slab.get("rate_per_unit", 0.0))

        if max_u is None:
            units_in_slab = remaining
        else:
            slab_width = max(0.0, float(max_u) - prev_upper)
            units_in_slab = min(remaining, slab_width)
            prev_upper = float(max_u)

        total_charge += units_in_slab * rate
        remaining -= units_in_slab

    return round(total_charge, 2)


def verify_tariff(
    utility_type: str,
    provider: Optional[str],
    consumption: Optional[float],
    billed_energy_charge: Optional[float],
    billed_fixed_charge: Optional[float] = None,
) -> Tuple[str, Optional[float], str]:
    """Verify billed energy/water charges against available tariff schedule.

    Returns:
        (status, expected_energy_charge, explanation_note)
        status is one of: "verified", "discrepancy", "incomplete"
    """
    if consumption is None:
        return "incomplete", None, "Consumption value is missing; cannot verify tariff calculation."

    if not provider:
        return (
            "incomplete",
            None,
            "Utility provider is unspecified; tariff verification is incomplete.",
        )

    catalog = load_tariff_catalog()
    section = catalog.get(utility_type.lower(), {})

    matched_key = None
    for key in section:
        if key.lower() == provider.strip().lower():
            matched_key = key
            break

    if not matched_key:
        return (
            "incomplete",
            None,
            f"Official tariff schedule for '{provider}' is not in the local database. "
            "Tariff verification is incomplete (rates are never fabricated).",
        )

    schedule = section[matched_key]
    slabs = schedule.get("slabs", [])
    expected_energy = calculate_slab_charge(consumption, slabs)
    currency = schedule.get("currency", "USD")

    if billed_energy_charge is None:
        return (
            "incomplete",
            expected_energy,
            f"Using synthetic demo tariff for '{matched_key}', expected energy charge for "
            f"{consumption:.1f} units is {currency} {expected_energy:.2f}, but billed energy "
            "charge was not itemized on the bill.",
        )

    diff = abs(billed_energy_charge - expected_energy)
    tolerance = max(2.0, expected_energy * 0.05)

    fixed_note = ""
    expected_fixed = schedule.get("fixed_charge_per_month")
    if expected_fixed is not None and billed_fixed_charge is not None:
        if abs(billed_fixed_charge - float(expected_fixed)) > 1.0:
            fixed_note = (
                f" Note: Billed fixed charge ({currency} {billed_fixed_charge:.2f}) differs from "
                f"schedule fixed charge ({currency} {float(expected_fixed):.2f})."
            )

    if diff <= tolerance:
        return (
            "verified",
            expected_energy,
            f"Energy charge ({currency} {billed_energy_charge:.2f}) aligns with the "
            f"slab-based calculation ({currency} {expected_energy:.2f}) for '{matched_key}' "
            "(synthetic demo tariff)." + fixed_note,
        )

    return (
        "discrepancy",
        expected_energy,
        f"Billed energy charge ({currency} {billed_energy_charge:.2f}) differs from the "
        f"expected slab calculation ({currency} {expected_energy:.2f}) by {currency} {diff:.2f} "
        f"for '{matched_key}' (synthetic demo tariff)." + fixed_note,
    )
