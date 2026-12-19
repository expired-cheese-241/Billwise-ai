"""Data models and schema definitions for BillWise AI."""

from dataclasses import dataclass, field, asdict
from typing import Optional, List, Dict, Any


@dataclass
class BillData:
    """Structured representation of an extracted or manually entered utility bill."""

    utility_type: str = "Electricity"
    utility_provider: Optional[str] = None
    consumer_category: Optional[str] = None
    billing_period_start: Optional[str] = None
    billing_period_end: Optional[str] = None
    billing_days: Optional[int] = None
    previous_meter_reading: Optional[float] = None
    current_meter_reading: Optional[float] = None
    consumption: Optional[float] = None
    unit: str = "kWh"
    total_amount_payable: Optional[float] = None
    energy_or_water_charges: Optional[float] = None
    fixed_charges: Optional[float] = None
    taxes: Optional[float] = None
    additional_charges: Optional[float] = None
    arrears: Optional[float] = None
    penalties_or_adjustments: Optional[float] = None
    tariff_info: Optional[str] = None
    reading_type: Optional[str] = None  # "Actual", "Estimated", or None
    currency: str = "USD"
    extraction_notes: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class MeterPhotoAnalysis:
    """Structured output from Gemini Vision analysis of a meter photograph."""

    visible_reading: Optional[float] = None
    meter_type: Optional[str] = None
    unit: Optional[str] = None
    is_clearly_visible: bool = False
    is_blurry_or_ambiguous: bool = True
    confidence_note: str = ""
    photo_date_note: Optional[str] = None
    raw_observations: str = ""
    error: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class InvestigationContext:
    """Additional household and regional context provided by the user."""

    utility_type: str = "Electricity"
    utility_provider: Optional[str] = None
    consumer_category: Optional[str] = None
    state_or_region: Optional[str] = None
    billing_period_note: Optional[str] = None
    usage_changes: Optional[str] = None
    season_note: Optional[str] = None
    meter_multiplier: float = 1.0
    meter_multiplier_verified: bool = False
    meter_rollover_verified: bool = False
    meter_max_digits: Optional[int] = None


@dataclass
class FindingItem:
    """A single structured finding from the Python investigation engine."""

    category: str
    title: str
    status: str  # "ok", "warning", "discrepancy", "incomplete"
    detail: str
    evidence: Optional[str] = None


@dataclass
class InvestigationResult:
    """Complete output of the Python bill investigation engine."""

    verdict: str  # "LIKELY CORRECT", "POSSIBLE BILLING ERROR", "NEEDS VERIFICATION"
    verdict_summary: str
    utility_type: str
    currency: str
    unit: str

    # Consumption metrics
    prev_consumption: Optional[float] = None
    curr_consumption: Optional[float] = None
    consumption_diff: Optional[float] = None
    consumption_pct_change: Optional[float] = None

    # Amount metrics
    prev_amount: Optional[float] = None
    curr_amount: Optional[float] = None
    amount_diff: Optional[float] = None
    amount_pct_change: Optional[float] = None

    # Billing period metrics
    prev_days: Optional[int] = None
    curr_days: Optional[int] = None
    daily_avg_prev: Optional[float] = None
    daily_avg_curr: Optional[float] = None

    # Meter reading checks
    reading_diff_calculated: Optional[float] = None
    reading_vs_billed_diff: Optional[float] = None
    meter_photo_reading: Optional[float] = None
    meter_photo_vs_bill_diff: Optional[float] = None

    # Tariff verification
    tariff_verification_status: str = "incomplete"  # "verified", "discrepancy", "incomplete"
    expected_energy_charge: Optional[float] = None
    billed_energy_charge: Optional[float] = None
    tariff_note: str = ""

    # Detailed lists
    findings: List[FindingItem] = field(default_factory=list)
    supporting_evidence: List[str] = field(default_factory=list)
    missing_evidence: List[str] = field(default_factory=list)
    charge_breakdown_prev: Dict[str, float] = field(default_factory=dict)
    charge_breakdown_curr: Dict[str, float] = field(default_factory=dict)

    # AI Explanation & Checklist (populated in Step 8 & 9)
    ai_explanation: Optional[str] = None
    ai_explanation_error: Optional[str] = None
    document_checklist: List[Dict[str, str]] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        data = asdict(self)
        data["findings"] = [asdict(f) for f in self.findings]
        return data
