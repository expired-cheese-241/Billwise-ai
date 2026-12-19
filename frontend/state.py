"""Centralized Streamlit session state, BillRecord wrapper, and local session auth."""

import datetime
import re
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

import streamlit as st

from integrations.telangana_directory import enrich_investigation_with_telangana_tariffs
from modules.bill_analyzer import investigate_bill
from modules.explainer import build_document_checklist
from modules.models import (
    BillData,
    InvestigationContext,
    InvestigationResult,
    MeterPhotoAnalysis,
)
from modules.sample_data import SYNTHETIC_SCENARIOS

EMAIL_REGEX = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]{2,}$")


@dataclass
class BillRecord:
    """Frontend session wrapper around backend BillData and InvestigationResult."""

    bill_id: str
    title: str
    billing_month: str
    upload_date: str
    is_demo: bool
    current_bill: BillData
    previous_bill: Optional[BillData]
    meter_photo: Optional[MeterPhotoAnalysis]
    context: Optional[InvestigationContext]
    result: InvestigationResult
    roast_text: Optional[str] = None
    complaint_letter: Optional[str] = None
    chat_history: List[Dict[str, str]] = field(default_factory=list)


def format_billing_month(bill: BillData) -> str:
    """Derive a clean human-readable billing month label from BillData dates."""
    raw = bill.billing_period_end or bill.billing_period_start
    if not raw:
        return "Period Unspecified"
    try:
        dt = datetime.date.fromisoformat(raw[:10])
        return dt.strftime("%b %Y")
    except ValueError:
        return raw


def _build_telangana_demo_record() -> BillRecord:
    """Create a realistic, clearly labelled TGSPDCL Telangana demo record using TGERC LT-I slabs."""
    curr = BillData(
        utility_type="Electricity",
        utility_provider="TGSPDCL",
        consumer_category="LT-I Domestic",
        billing_period_start="2025-05-01",
        billing_period_end="2025-05-31",
        billing_days=31,
        previous_meter_reading=4120.0,
        current_meter_reading=4355.0,
        consumption=235.0,
        unit="kWh",
        total_amount_payable=1424.50,
        energy_or_water_charges=1289.50,
        fixed_charges=30.00,
        taxes=25.00,
        additional_charges=80.00,
        arrears=0.0,
        penalties_or_adjustments=0.0,
        tariff_info="TGERC LT-I(B)(ii) (>200 units: 0-200 @ INR 5.10, 201-300 @ INR 7.70)",
        reading_type="Actual",
        currency="INR",
        extraction_notes="Synthetic Telangana TGSPDCL demonstration bill.",
    )
    prev = BillData(
        utility_type="Electricity",
        utility_provider="TGSPDCL",
        consumer_category="LT-I Domestic",
        billing_period_start="2025-04-01",
        billing_period_end="2025-04-30",
        billing_days=30,
        previous_meter_reading=3940.0,
        current_meter_reading=4120.0,
        consumption=180.0,
        unit="kWh",
        total_amount_payable=819.00,
        energy_or_water_charges=724.00,
        fixed_charges=30.00,
        taxes=15.00,
        additional_charges=50.00,
        arrears=0.0,
        penalties_or_adjustments=0.0,
        tariff_info="TGERC LT-I(B)(i) (101-200 units: 0-100 @ INR 3.40, 101-200 @ INR 4.80)",
        reading_type="Actual",
        currency="INR",
        extraction_notes="Synthetic Telangana TGSPDCL previous bill.",
    )
    ctx = InvestigationContext(
        utility_type="Electricity",
        utility_provider="TGSPDCL",
        consumer_category="LT-I Domestic",
        state_or_region="Hyderabad, Telangana",
        usage_changes="May peak summer cooling pushed household usage above 200 units.",
    )
    res = investigate_bill(current_bill=curr, previous_bill=prev, meter_photo=None, context=ctx)
    res = enrich_investigation_with_telangana_tariffs(curr, prev, res)
    res.document_checklist = build_document_checklist(res)

    return BillRecord(
        bill_id="demo-tgspdcl-1",
        title="TGSPDCL Hyderabad May Slab Jump (Demo)",
        billing_month=format_billing_month(curr),
        upload_date="Demo Dataset",
        is_demo=True,
        current_bill=curr,
        previous_bill=prev,
        meter_photo=None,
        context=ctx,
        result=res,
    )


def _build_demo_records() -> List[BillRecord]:
    """Build clearly labelled demonstration BillRecords (Telangana + 4 backend scenarios)."""
    records: List[BillRecord] = [_build_telangana_demo_record()]
    short_titles = [
        "July–Aug Summer Cycle (Demo)",
        "August Meter Discrepancy (Demo)",
        "August Arrears & Surcharges (Demo)",
        "August Estimated Rural Bill (Demo)",
    ]
    for idx, (_, sc) in enumerate(SYNTHETIC_SCENARIOS.items()):
        curr: BillData = sc["current_bill"]
        prev: Optional[BillData] = sc["previous_bill"]
        meter: Optional[MeterPhotoAnalysis] = sc["meter_photo"]
        ctx: Optional[InvestigationContext] = sc["context"]

        res = investigate_bill(
            current_bill=curr,
            previous_bill=prev,
            meter_photo=meter,
            context=ctx,
        )
        res.document_checklist = build_document_checklist(res)

        title = short_titles[idx] if idx < len(short_titles) else f"Sample Bill {idx + 1} (Demo)"
        records.append(
            BillRecord(
                bill_id=f"demo-{idx + 1}",
                title=title,
                billing_month=format_billing_month(curr),
                upload_date="Demo Dataset",
                is_demo=True,
                current_bill=curr,
                previous_bill=prev,
                meter_photo=meter,
                context=ctx,
                result=res,
            )
        )
    return records


def init_app_state() -> None:
    """Initialize all frontend session state keys idempotently."""
    defaults = {
        "authenticated": False,
        "auth_mode": "login",
        "user_profile": {
            "uid": "local-demo-uid",
            "name": "Household Member",
            "email": "",
            "is_demo_session": True,
        },
        "local_accounts": {
            "household@billwise.demo": {
                "password": "password123",
                "name": "Aarav & Family",
            }
        },
        "theme_mode": "light",
        "active_screen": "dashboard",
        "selected_bill_id": None,
        "bill_records": [],
        "demo_seeded": False,
        "settings_tab": "profile",
        "upload_draft": None,
    }
    for key, val in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = val


def ensure_demo_bills_loaded() -> None:
    """Seed demonstration bills once when requested or entering demo household mode."""
    if not st.session_state.get("demo_seeded", False):
        existing_ids = {r.bill_id for r in st.session_state["bill_records"]}
        for rec in _build_demo_records():
            if rec.bill_id not in existing_ids:
                st.session_state["bill_records"].append(rec)
        st.session_state["demo_seeded"] = True
        if st.session_state["bill_records"] and not st.session_state["selected_bill_id"]:
            st.session_state["selected_bill_id"] = st.session_state["bill_records"][0].bill_id


def validate_email(email: str) -> Optional[str]:
    """Return an error string if email format is invalid, else None."""
    cleaned = (email or "").strip()
    if not cleaned:
        return "Please enter your email address."
    if not EMAIL_REGEX.match(cleaned):
        return "Please enter a valid email address (for example, name@example.com)."
    return None


def authenticate_local_user(email: str, password: str) -> Tuple[bool, Optional[str]]:
    """Authenticate against the local browser-session store."""
    err = validate_email(email)
    if err:
        return False, err
    if not password:
        return False, "Please enter your password."
    if len(password) < 6:
        return False, "Password must be at least 6 characters long."

    key = email.strip().lower()
    accounts: Dict[str, Dict[str, str]] = st.session_state["local_accounts"]
    if key not in accounts:
        return (
            False,
            "No household profile found for this email in the current session. "
            "Switch to 'Create Account' or click 'Continue with Demo Household'.",
        )
    if accounts[key]["password"] != password:
        return False, "Incorrect password. Please try again."

    st.session_state["authenticated"] = True
    st.session_state["user_profile"] = {
        "uid": f"dev-{key}",
        "name": accounts[key].get("name") or key.split("@")[0].title(),
        "email": key,
        "is_demo_session": True,
    }
    ensure_demo_bills_loaded()
    st.session_state["active_screen"] = "dashboard"
    return True, None


def register_local_user(
    name: str, email: str, password: str, confirm_password: str
) -> Tuple[bool, Optional[str]]:
    """Register a household profile in the local browser-session store."""
    clean_name = (name or "").strip()
    if not clean_name:
        return False, "Please enter a household or member name."
    err = validate_email(email)
    if err:
        return False, err
    if not password or len(password) < 6:
        return False, "Choose a password of at least 6 characters."
    if password != confirm_password:
        return False, "Passwords do not match."

    key = email.strip().lower()
    accounts: Dict[str, Dict[str, str]] = st.session_state["local_accounts"]
    if key in accounts:
        return False, "An account with this email already exists in this session. Please sign in."

    accounts[key] = {"password": password, "name": clean_name}
    st.session_state["authenticated"] = True
    st.session_state["user_profile"] = {
        "uid": f"dev-{key}",
        "name": clean_name,
        "email": key,
        "is_demo_session": True,
    }
    ensure_demo_bills_loaded()
    st.session_state["active_screen"] = "dashboard"
    return True, None


def enter_demo_household() -> None:
    """Sign directly into the clearly labelled demo household session."""
    st.session_state["authenticated"] = True
    st.session_state["user_profile"] = {
        "uid": "demo-household-uid",
        "name": "Demo Household",
        "email": "household@billwise.demo",
        "is_demo_session": True,
    }
    ensure_demo_bills_loaded()
    st.session_state["active_screen"] = "dashboard"


def logout_user() -> None:
    """End the current session and return to the login screen."""
    st.session_state["authenticated"] = False
    st.session_state["active_screen"] = "dashboard"


def add_bill_record(record: BillRecord, retain_consent: bool = True) -> str:
    """Add an analysed BillRecord to active browser session history when consented."""
    st.session_state["selected_bill_id"] = record.bill_id
    if retain_consent:
        st.session_state["bill_records"].insert(0, record)
        return "Saved to your active browser-session bill ledger."
    st.session_state["bill_records"].insert(0, record)
    return "Loaded for immediate inspection in this browser session."


def remove_bill_record(bill_id: str) -> str:
    """Delete a bill record from active session state."""
    st.session_state["bill_records"] = [
        r for r in st.session_state["bill_records"] if r.bill_id != bill_id
    ]
    if st.session_state.get("selected_bill_id") == bill_id:
        remaining = st.session_state["bill_records"]
        st.session_state["selected_bill_id"] = remaining[0].bill_id if remaining else None
    return "Removed bill from your session ledger."


def clear_all_account_data() -> str:
    """Clear all stored bills in the active session."""
    st.session_state["bill_records"] = []
    st.session_state["selected_bill_id"] = None
    st.session_state["upload_draft"] = None
    return "Cleared all bill records from your active browser session."


def update_local_email(new_email: str) -> Tuple[bool, Optional[str]]:
    """Update the active session user's email address with validation."""
    err = validate_email(new_email)
    if err:
        return False, err
    clean_new = new_email.strip().lower()
    old_email = st.session_state["user_profile"].get("email", "").lower()
    accounts: Dict[str, Dict[str, str]] = st.session_state["local_accounts"]

    if clean_new != old_email and clean_new in accounts:
        return False, "Another profile in this session already uses that email."

    if old_email in accounts:
        record = accounts.pop(old_email)
        accounts[clean_new] = record
    else:
        accounts[clean_new] = {
            "password": "password123",
            "name": st.session_state["user_profile"].get("name", "Household"),
        }

    st.session_state["user_profile"]["email"] = clean_new
    return True, None


def update_local_password(
    current_pw: str, new_pw: str, confirm_pw: str
) -> Tuple[bool, Optional[str]]:
    """Update the active session user's password in local session state."""
    email = st.session_state["user_profile"].get("email", "").lower()
    accounts: Dict[str, Dict[str, str]] = st.session_state["local_accounts"]

    if email in accounts and accounts[email]["password"] != current_pw:
        return False, "Current password is incorrect."
    if not new_pw or len(new_pw) < 6:
        return False, "New password must be at least 6 characters long."
    if new_pw != confirm_pw:
        return False, "New passwords do not match."

    if email in accounts:
        accounts[email]["password"] = new_pw
    return True, None


def get_selected_bill() -> Optional[BillRecord]:
    """Return currently selected BillRecord or the first available bill."""
    records: List[BillRecord] = st.session_state.get("bill_records", [])
    if not records:
        return None
    sel_id = st.session_state.get("selected_bill_id")
    for rec in records:
        if rec.bill_id == sel_id:
            return rec
    return records[0]


def navigate_to(
    screen: str, bill_id: Optional[str] = None, settings_tab: Optional[str] = None
) -> None:
    """Update active route and optional selected bill ID or settings section."""
    st.session_state["active_screen"] = screen
    if bill_id is not None:
        st.session_state["selected_bill_id"] = bill_id
    if settings_tab is not None:
        st.session_state["settings_tab"] = settings_tab
