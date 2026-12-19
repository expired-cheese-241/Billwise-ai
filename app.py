"""BillWise AI — Household Utility Bill Investigation Platform.

Streamlit frontend orchestrating document upload, Gemini AI extraction,
meter photo analysis, deterministic Python verification, Plotly charts,
and downloadable PDF investigation reports.
"""

import datetime
from typing import Any, Dict, List, Optional

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from modules.bill_analyzer import investigate_bill
from modules.bill_extractor import extract_bill_with_gemini
from modules.explainer import populate_ai_explanation_and_checklist
from modules.gemini_client import is_gemini_configured
from modules.meter_reader import analyze_meter_photo_with_gemini
from modules.models import (
    BillData,
    InvestigationContext,
    InvestigationResult,
    MeterPhotoAnalysis,
)
from modules.report_generator import generate_pdf_report
from modules.sample_data import SYNTHETIC_SCENARIOS
from modules.tariff_engine import list_known_providers

# -----------------------------------------------------------------------------
# Page Configuration & Custom Fintech SaaS Styling
# -----------------------------------------------------------------------------
st.set_page_config(
    page_title="BillWise AI — Utility Bill Investigation",
    page_icon="⚡",
    layout="wide",
    initial_sidebar_state="expanded",
)

CUSTOM_CSS = """
<style>
    .stApp {
        background-color: #F8FAFC;
        color: #0F172A;
    }
    section[data-testid="stSidebar"] {
        background-color: #0F172A;
        color: #F8FAFC;
    }
    section[data-testid="stSidebar"] * {
        color: #E2E8F0;
    }
    section[data-testid="stSidebar"] .stRadio label {
        padding: 0.45rem 0.6rem;
        border-radius: 8px;
        transition: background-color 0.2s ease;
    }
    .bw-card {
        background-color: #FFFFFF;
        border: 1px solid #E2E8F0;
        border-radius: 12px;
        padding: 1.25rem 1.5rem;
        box-shadow: 0 2px 8px rgba(15, 23, 42, 0.04);
        margin-bottom: 1rem;
    }
    .bw-hero {
        background: linear-gradient(135deg, #1E3A8A 0%, #2563EB 100%);
        color: #FFFFFF;
        border-radius: 14px;
        padding: 1.75rem 2rem;
        margin-bottom: 1.5rem;
        box-shadow: 0 6px 20px rgba(30, 58, 138, 0.18);
    }
    .bw-hero h1 {
        color: #FFFFFF !important;
        margin: 0 0 0.35rem 0;
        font-size: 2rem;
        font-weight: 700;
    }
    .bw-hero p {
        color: #DBEAFE;
        margin: 0;
        font-size: 1.05rem;
    }
    .bw-kpi {
        background-color: #FFFFFF;
        border: 1px solid #E2E8F0;
        border-radius: 12px;
        padding: 1rem 1.15rem;
        box-shadow: 0 2px 6px rgba(15, 23, 42, 0.04);
    }
    .bw-kpi-label {
        font-size: 0.8rem;
        font-weight: 600;
        text-transform: uppercase;
        letter-spacing: 0.04em;
        color: #64748B;
        margin-bottom: 0.25rem;
    }
    .bw-kpi-value {
        font-size: 1.5rem;
        font-weight: 700;
        color: #0F172A;
    }
    .bw-kpi-sub {
        font-size: 0.82rem;
        color: #475569;
        margin-top: 0.2rem;
    }
    .bw-badge-green {
        background-color: #DCFCE7;
        color: #166534;
        border: 1px solid #86EFAC;
        border-radius: 8px;
        padding: 0.9rem 1.2rem;
    }
    .bw-badge-amber {
        background-color: #FEF3C7;
        color: #92400E;
        border: 1px solid #FCD34D;
        border-radius: 8px;
        padding: 0.9rem 1.2rem;
    }
    .bw-badge-red {
        background-color: #FEE2E2;
        color: #991B1B;
        border: 1px solid #FCA5A5;
        border-radius: 8px;
        padding: 0.9rem 1.2rem;
    }
    .bw-finding {
        border-radius: 10px;
        padding: 0.9rem 1.1rem;
        margin-bottom: 0.7rem;
        border-left: 5px solid #94A3B8;
        background-color: #FFFFFF;
        border-top: 1px solid #E2E8F0;
        border-right: 1px solid #E2E8F0;
        border-bottom: 1px solid #E2E8F0;
    }
    .bw-finding-ok { border-left-color: #16A34A; }
    .bw-finding-warning { border-left-color: #D97706; }
    .bw-finding-discrepancy { border-left-color: #DC2626; }
    .bw-finding-incomplete { border-left-color: #64748B; }
</style>
"""
st.markdown(CUSTOM_CSS, unsafe_allow_html=True)


# -----------------------------------------------------------------------------
# Session State Initialization
# -----------------------------------------------------------------------------
def _init_state() -> None:
    defaults: Dict[str, Any] = {
        "nav_page": "Dashboard",
        "history": [],
        "current_bill": None,
        "previous_bill": None,
        "meter_photo": None,
        "context": None,
        "latest_result": None,
        "is_synthetic_run": False,
        "extraction_warnings": [],
    }
    for key, val in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = val


_init_state()


# -----------------------------------------------------------------------------
# Helper Rendering Functions
# -----------------------------------------------------------------------------
def _render_kpi(label: str, value: str, sub: str = "") -> None:
    st.markdown(
        f"""
        <div class="bw-kpi">
            <div class="bw-kpi-label">{label}</div>
            <div class="bw-kpi-value">{value}</div>
            <div class="bw-kpi-sub">{sub}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def _render_verdict_banner(result: InvestigationResult) -> None:
    if result.verdict == "LIKELY CORRECT":
        css_cls = "bw-badge-green"
        icon = "✅"
    elif result.verdict == "POSSIBLE BILLING ERROR":
        css_cls = "bw-badge-red"
        icon = "🚨"
    else:
        css_cls = "bw-badge-amber"
        icon = "⚠️"

    st.markdown(
        f"""
        <div class="{css_cls}">
            <div style="font-size:1.25rem;font-weight:700;margin-bottom:0.25rem;">
                {icon} Investigation Verdict: {result.verdict}
            </div>
            <div style="font-size:0.96rem;">{result.verdict_summary}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def _save_to_history(result: InvestigationResult, label: str, is_synthetic: bool) -> None:
    entry = {
        "timestamp": datetime.datetime.now().strftime("%Y-%m-%d %H:%M"),
        "label": label,
        "utility_type": result.utility_type,
        "verdict": result.verdict,
        "prev_amount": result.prev_amount,
        "curr_amount": result.curr_amount,
        "amount_pct_change": result.amount_pct_change,
        "currency": result.currency,
        "is_synthetic": is_synthetic,
        "result": result,
    }
    st.session_state["history"].insert(0, entry)


def _render_charts(result: InvestigationResult) -> None:
    col1, col2 = st.columns(2)

    with col1:
        if result.curr_consumption is not None:
            labels = []
            values = []
            colors = []
            if result.prev_consumption is not None:
                labels.append("Previous Bill")
                values.append(result.prev_consumption)
                colors.append("#64748B")
            labels.append("Current Bill")
            values.append(result.curr_consumption)
            colors.append("#1E3A8A")

            fig_cons = go.Figure(
                data=[
                    go.Bar(
                        x=labels,
                        y=values,
                        marker_color=colors,
                        text=[f"{v:.1f} {result.unit}" for v in values],
                        textposition="auto",
                    )
                ]
            )
            fig_cons.update_layout(
                title=f"Consumption Comparison ({result.unit})",
                yaxis_title=result.unit,
                template="plotly_white",
                height=340,
                margin=dict(l=20, r=20, t=45, b=20),
            )
            st.plotly_chart(fig_cons, use_container_width=True)
        else:
            st.info("Consumption data is unavailable for charting.")

    with col2:
        if result.curr_amount is not None:
            labels = []
            values = []
            colors = []
            if result.prev_amount is not None:
                labels.append("Previous Bill")
                values.append(result.prev_amount)
                colors.append("#64748B")
            labels.append("Current Bill")
            values.append(result.curr_amount)
            colors.append("#2563EB")

            fig_amt = go.Figure(
                data=[
                    go.Bar(
                        x=labels,
                        y=values,
                        marker_color=colors,
                        text=[f"{result.currency} {v:.2f}" for v in values],
                        textposition="auto",
                    )
                ]
            )
            fig_amt.update_layout(
                title=f"Bill Amount Comparison ({result.currency})",
                yaxis_title=result.currency,
                template="plotly_white",
                height=340,
                margin=dict(l=20, r=20, t=45, b=20),
            )
            st.plotly_chart(fig_amt, use_container_width=True)
        else:
            st.info("Bill amount data is unavailable for charting.")

    # Charge breakdown chart where sufficient data exists
    if result.charge_breakdown_curr:
        categories = sorted(
            set(result.charge_breakdown_curr.keys())
            | set(result.charge_breakdown_prev.keys())
        )
        fig_break = go.Figure()
        if result.charge_breakdown_prev:
            fig_break.add_trace(
                go.Bar(
                    name="Previous Bill",
                    x=categories,
                    y=[result.charge_breakdown_prev.get(c, 0.0) for c in categories],
                    marker_color="#94A3B8",
                )
            )
        fig_break.add_trace(
            go.Bar(
                name="Current Bill",
                x=categories,
                y=[result.charge_breakdown_curr.get(c, 0.0) for c in categories],
                marker_color="#1E3A8A",
            )
        )
        fig_break.update_layout(
            barmode="group",
            title=f"Itemized Charge Breakdown ({result.currency})",
            yaxis_title=result.currency,
            template="plotly_white",
            height=340,
            margin=dict(l=20, r=20, t=45, b=20),
        )
        st.plotly_chart(fig_break, use_container_width=True)


def _render_results_dashboard(result: InvestigationResult, is_synthetic: bool) -> None:
    if is_synthetic:
        st.info(
            "🧪 **Synthetic Demo Mode:** You are viewing results generated from synthetic sample data "
            "for demonstration purposes. They do not represent real customer bills or official utility tariffs."
        )

    _render_verdict_banner(result)
    st.write("")

    # Top KPI Row
    c1, c2, c3, c4, c5 = st.columns(5)
    with c1:
        _render_kpi(
            "Previous Bill",
            f"{result.currency} {result.prev_amount:.2f}" if result.prev_amount is not None else "N/A",
            f"{result.prev_days} days" if result.prev_days else "Cycle N/A",
        )
    with c2:
        _render_kpi(
            "Current Bill",
            f"{result.currency} {result.curr_amount:.2f}" if result.curr_amount is not None else "N/A",
            f"{result.curr_days} days" if result.curr_days else "Cycle N/A",
        )
    with c3:
        _render_kpi(
            "Bill Increase",
            f"{result.amount_pct_change:+.1f}%" if result.amount_pct_change is not None else "N/A",
            f"{result.currency} {result.amount_diff:+.2f}" if result.amount_diff is not None else "No baseline",
        )
    with c4:
        _render_kpi(
            "Prev. Consumption",
            f"{result.prev_consumption:.1f} {result.unit}" if result.prev_consumption is not None else "N/A",
            f"{result.daily_avg_prev:.1f} {result.unit}/day" if result.daily_avg_prev else "",
        )
    with c5:
        _render_kpi(
            "Curr. Consumption",
            f"{result.curr_consumption:.1f} {result.unit}" if result.curr_consumption is not None else "N/A",
            f"{result.consumption_pct_change:+.1f}%" if result.consumption_pct_change is not None else "No baseline",
        )

    st.write("")
    _render_charts(result)

    # Meter Reading & Tariff Comparison
    col_m, col_t = st.columns(2)
    with col_m:
        st.subheader("🔍 Meter Reading Comparison")
        meter_rows = [
            {
                "Check": "Calculated Reading Difference",
                "Value": f"{result.reading_diff_calculated:.1f} {result.unit}"
                if result.reading_diff_calculated is not None
                else "Unavailable",
            },
            {
                "Check": "Reading vs Billed Consumption Gap",
                "Value": f"{result.reading_vs_billed_diff:+.1f} {result.unit}"
                if result.reading_vs_billed_diff is not None
                else "Unavailable",
            },
            {
                "Check": "Meter Photo Reading (Supporting Evidence)",
                "Value": f"{result.meter_photo_reading:.1f} {result.unit}"
                if result.meter_photo_reading is not None
                else "Not provided / Unclear",
            },
            {
                "Check": "Billed Reading Minus Photo Reading",
                "Value": f"{result.meter_photo_vs_bill_diff:+.1f} {result.unit}"
                if result.meter_photo_vs_bill_diff is not None
                else "N/A",
            },
        ]
        st.dataframe(pd.DataFrame(meter_rows), use_container_width=True, hide_index=True)

    with col_t:
        st.subheader("⚖️ Tariff Verification")
        st.write(f"**Status:** `{result.tariff_verification_status.upper()}`")
        if result.expected_energy_charge is not None:
            st.write(
                f"**Expected Energy/Usage Charge:** {result.currency} {result.expected_energy_charge:.2f}"
            )
        if result.billed_energy_charge is not None:
            st.write(
                f"**Billed Energy/Usage Charge:** {result.currency} {result.billed_energy_charge:.2f}"
            )
        st.caption(result.tariff_note)

    # Detailed Python Findings
    st.subheader("📋 Investigation Findings (Python Engine)")
    for f in result.findings:
        icon_map = {
            "ok": "🟢",
            "warning": "🟡",
            "discrepancy": "🔴",
            "incomplete": "⚪",
        }
        icon = icon_map.get(f.status, "⚪")
        ev_html = f"<div style='font-size:0.85rem;color:#475569;margin-top:0.3rem;'><strong>Evidence:</strong> {f.evidence}</div>" if f.evidence else ""
        st.markdown(
            f"""
            <div class="bw-finding bw-finding-{f.status}">
                <div style="font-weight:700;font-size:1rem;">{icon} [{f.category}] {f.title}</div>
                <div style="margin-top:0.25rem;font-size:0.94rem;">{f.detail}</div>
                {ev_html}
            </div>
            """,
            unsafe_allow_html=True,
        )

    # Gemini AI Plain-Language Explanation
    st.subheader("🤖 Gemini AI Plain-Language Explanation")
    if result.ai_explanation:
        with st.container(border=True):
            st.markdown(result.ai_explanation)
    elif result.ai_explanation_error:
        st.warning(f"AI Explanation Unavailable: {result.ai_explanation_error}")
    else:
        st.info("AI explanation has not been generated yet.")

    # Missing Evidence & Document Checklist
    col_miss, col_chk = st.columns(2)
    with col_miss:
        st.subheader("🕳️ Missing Evidence")
        if result.missing_evidence:
            for item in result.missing_evidence:
                st.markdown(f"- {item}")
        else:
            st.success("All key evidence items were provided.")

    with col_chk:
        st.subheader("📑 Recommended Next Steps & Checklist")
        for entry in result.document_checklist:
            st.markdown(f"**{entry['item']}** — *{entry['category']}*")
            st.caption(entry["description"])

    # PDF Report Download
    st.divider()
    pdf_bytes = generate_pdf_report(result)
    st.download_button(
        label="⬇️ Download Investigation Report (PDF)",
        data=pdf_bytes,
        file_name=f"billwise_report_{datetime.date.today().isoformat()}.pdf",
        mime="application/pdf",
        type="primary",
    )


def _bill_editor_form(prefix: str, bill: BillData, title: str) -> BillData:
    """Render editable inputs so users can review or correct extracted bill fields."""
    with st.expander(title, expanded=True):
        c1, c2, c3 = st.columns(3)
        with c1:
            provider = st.text_input(
                "Utility Provider", value=bill.utility_provider or "", key=f"{prefix}_provider"
            )
            category = st.text_input(
                "Consumer Category", value=bill.consumer_category or "", key=f"{prefix}_cat"
            )
            currency = st.text_input("Currency", value=bill.currency or "USD", key=f"{prefix}_curr")
            unit = st.text_input("Unit", value=bill.unit or "kWh", key=f"{prefix}_unit")
        with c2:
            prev_read = st.number_input(
                "Previous Meter Reading",
                value=float(bill.previous_meter_reading) if bill.previous_meter_reading is not None else 0.0,
                step=1.0,
                key=f"{prefix}_prev_read",
            )
            prev_read_na = st.checkbox(
                "Previous reading unavailable",
                value=bill.previous_meter_reading is None,
                key=f"{prefix}_prev_read_na",
            )
            curr_read = st.number_input(
                "Current Meter Reading",
                value=float(bill.current_meter_reading) if bill.current_meter_reading is not None else 0.0,
                step=1.0,
                key=f"{prefix}_curr_read",
            )
            curr_read_na = st.checkbox(
                "Current reading unavailable",
                value=bill.current_meter_reading is None,
                key=f"{prefix}_curr_read_na",
            )
        with c3:
            consumption = st.number_input(
                "Billed Consumption",
                value=float(bill.consumption) if bill.consumption is not None else 0.0,
                step=1.0,
                key=f"{prefix}_cons",
            )
            cons_na = st.checkbox(
                "Consumption unavailable",
                value=bill.consumption is None,
                key=f"{prefix}_cons_na",
            )
            billing_days = st.number_input(
                "Billing Days",
                value=int(bill.billing_days) if bill.billing_days is not None else 30,
                min_value=1,
                max_value=365,
                step=1,
                key=f"{prefix}_days",
            )
            rt_options = ["Actual", "Estimated", "Unknown"]
            rt_idx = rt_options.index(bill.reading_type) if bill.reading_type in rt_options else 2
            reading_type = st.selectbox("Reading Type", rt_options, index=rt_idx, key=f"{prefix}_rt")

        st.markdown("**Financial Breakdown**")
        f1, f2, f3, f4 = st.columns(4)
        with f1:
            total_amt = st.number_input(
                "Total Payable",
                value=float(bill.total_amount_payable) if bill.total_amount_payable is not None else 0.0,
                step=1.0,
                key=f"{prefix}_total",
            )
            energy_chg = st.number_input(
                "Energy / Water Charges",
                value=float(bill.energy_or_water_charges) if bill.energy_or_water_charges is not None else 0.0,
                step=1.0,
                key=f"{prefix}_energy",
            )
        with f2:
            fixed_chg = st.number_input(
                "Fixed Charges",
                value=float(bill.fixed_charges) if bill.fixed_charges is not None else 0.0,
                step=1.0,
                key=f"{prefix}_fixed",
            )
            taxes = st.number_input(
                "Taxes",
                value=float(bill.taxes) if bill.taxes is not None else 0.0,
                step=1.0,
                key=f"{prefix}_tax",
            )
        with f3:
            add_chg = st.number_input(
                "Additional Charges",
                value=float(bill.additional_charges) if bill.additional_charges is not None else 0.0,
                step=1.0,
                key=f"{prefix}_add",
            )
            arrears = st.number_input(
                "Arrears",
                value=float(bill.arrears) if bill.arrears is not None else 0.0,
                step=1.0,
                key=f"{prefix}_arr",
            )
        with f4:
            penalties = st.number_input(
                "Penalties / Adjustments",
                value=float(bill.penalties_or_adjustments) if bill.penalties_or_adjustments is not None else 0.0,
                step=1.0,
                key=f"{prefix}_pen",
            )

    return BillData(
        utility_type=bill.utility_type,
        utility_provider=provider.strip() or None,
        consumer_category=category.strip() or None,
        billing_period_start=bill.billing_period_start,
        billing_period_end=bill.billing_period_end,
        billing_days=int(billing_days),
        previous_meter_reading=None if prev_read_na else float(prev_read),
        current_meter_reading=None if curr_read_na else float(curr_read),
        consumption=None if cons_na else float(consumption),
        unit=unit.strip() or "kWh",
        total_amount_payable=float(total_amt) if total_amt > 0 else bill.total_amount_payable,
        energy_or_water_charges=float(energy_chg) if energy_chg > 0 else None,
        fixed_charges=float(fixed_chg) if fixed_chg > 0 else None,
        taxes=float(taxes) if taxes > 0 else None,
        additional_charges=float(add_chg) if add_chg > 0 else None,
        arrears=float(arrears) if arrears > 0 else None,
        penalties_or_adjustments=float(penalties) if penalties > 0 else None,
        tariff_info=bill.tariff_info,
        reading_type=None if reading_type == "Unknown" else reading_type,
        currency=currency.strip() or "USD",
        extraction_notes=bill.extraction_notes,
    )


# -----------------------------------------------------------------------------
# Sidebar Navigation
# -----------------------------------------------------------------------------
with st.sidebar:
    st.markdown("## ⚡ BillWise AI")
    st.caption("Understand your bill. Verify your usage. Know your rights.")
    st.divider()

    nav_options = [
        "Dashboard",
        "New Investigation",
        "Investigation History",
        "How It Works",
        "About",
    ]
    selected_page = st.radio(
        "Navigation",
        nav_options,
        index=nav_options.index(st.session_state["nav_page"]),
        label_visibility="collapsed",
    )
    st.session_state["nav_page"] = selected_page

    st.divider()
    if is_gemini_configured():
        st.success("Gemini API: Connected")
    else:
        st.warning("Gemini API: Key not set")
        st.caption("Add `GEMINI_API_KEY` in `.env` or Streamlit secrets for live AI extraction & explanations.")


# -----------------------------------------------------------------------------
# Page 1: Dashboard
# -----------------------------------------------------------------------------
if selected_page == "Dashboard":
    st.markdown(
        """
        <div class="bw-hero">
            <h1>BillWise AI</h1>
            <p>Understand your bill. Verify your usage. Know your rights.</p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    history: List[Dict[str, Any]] = st.session_state["history"]
    c1, c2, c3 = st.columns(3)
    with c1:
        _render_kpi("Investigations Run", str(len(history)), "Current session")
    with c2:
        errors_found = sum(1 for h in history if h["verdict"] == "POSSIBLE BILLING ERROR")
        _render_kpi("Discrepancies Flagged", str(errors_found), "Actionable billing issues")
    with c3:
        verified_ok = sum(1 for h in history if h["verdict"] == "LIKELY CORRECT")
        _render_kpi("Verified Consistent", str(verified_ok), "Explained by usage / cycle")

    st.write("")
    col_left, col_right = st.columns([1.3, 1])
    with col_left:
        st.markdown(
            """
            <div class="bw-card">
                <h3 style="margin-top:0;color:#1E3A8A;">Did Your Utility Bill Suddenly Double?</h3>
                <p>BillWise AI helps households investigate sudden electricity or water bill spikes
                without guesswork. Upload your current bill, an optional previous bill, and a photo
                of your meter. Gemini AI extracts the numbers, Python verifies every calculation,
                and you receive a clear verdict plus the exact evidence checklist you need.</p>
            </div>
            """,
            unsafe_allow_html=True,
        )
        if st.button("🚀 Start New Investigation", type="primary", use_container_width=True):
            st.session_state["nav_page"] = "New Investigation"
            st.rerun()

    with col_right:
        st.markdown(
            """
            <div class="bw-card">
                <h3 style="margin-top:0;color:#1E3A8A;">Quick Synthetic Demo</h3>
                <p>Try one of our 4 built-in synthetic test scenarios (Genuine Increase, Meter Discrepancy,
                Additional Charges, or Insufficient Evidence) right away.</p>
            </div>
            """,
            unsafe_allow_html=True,
        )
        demo_choice = st.selectbox(
            "Choose a synthetic scenario",
            list(SYNTHETIC_SCENARIOS.keys()),
            label_visibility="collapsed",
        )
        if st.button("🧪 Run Synthetic Demo", use_container_width=True):
            scenario = SYNTHETIC_SCENARIOS[demo_choice]
            res = investigate_bill(
                current_bill=scenario["current_bill"],
                previous_bill=scenario["previous_bill"],
                meter_photo=scenario["meter_photo"],
                context=scenario["context"],
            )
            res = populate_ai_explanation_and_checklist(res)
            st.session_state["latest_result"] = res
            st.session_state["is_synthetic_run"] = True
            _save_to_history(res, demo_choice, is_synthetic=True)
            st.session_state["nav_page"] = "New Investigation"
            st.rerun()

    if st.session_state["latest_result"] is not None:
        st.divider()
        st.subheader("Latest Investigation Summary")
        _render_results_dashboard(
            st.session_state["latest_result"],
            is_synthetic=st.session_state["is_synthetic_run"],
        )


# -----------------------------------------------------------------------------
# Page 2: New Investigation
# -----------------------------------------------------------------------------
elif selected_page == "New Investigation":
    st.title("🔎 New Bill Investigation")
    st.caption("Follow the guided steps below to extract, verify, and investigate your utility bill.")

    mode = st.radio(
        "Investigation Mode",
        ["Upload Documents / Manual Entry", "Load Synthetic Demo Scenario"],
        horizontal=True,
    )

    if mode == "Load Synthetic Demo Scenario":
        st.info(
            "🧪 **Synthetic Data Notice:** These scenarios use fictional bills and sample tariffs "
            "for testing and demonstration only."
        )
        scenario_name = st.selectbox("Select Scenario", list(SYNTHETIC_SCENARIOS.keys()))
        scenario = SYNTHETIC_SCENARIOS[scenario_name]
        st.write(scenario["description"])

        if st.button("Run Investigation on Selected Scenario", type="primary"):
            with st.spinner("Running Python verification engine and Gemini explanation..."):
                res = investigate_bill(
                    current_bill=scenario["current_bill"],
                    previous_bill=scenario["previous_bill"],
                    meter_photo=scenario["meter_photo"],
                    context=scenario["context"],
                )
                res = populate_ai_explanation_and_checklist(res)
                st.session_state["latest_result"] = res
                st.session_state["is_synthetic_run"] = True
                _save_to_history(res, scenario_name, is_synthetic=True)

        if st.session_state["latest_result"] is not None:
            st.divider()
            _render_results_dashboard(
                st.session_state["latest_result"],
                is_synthetic=st.session_state["is_synthetic_run"],
            )

    else:
        # STEP 1 — Utility Type
        st.subheader("Step 1 — Select Utility Type")
        utility_type = st.radio(
            "Utility Type",
            ["Electricity", "Water"],
            horizontal=True,
            help="Electricity is prioritized; Water bills use the same verification architecture.",
        )

        # STEP 2 — Upload Documents
        st.subheader("Step 2 — Upload Documents")
        up_col1, up_col2, up_col3 = st.columns(3)
        with up_col1:
            curr_file = st.file_uploader(
                "A. Current Bill (Required or Manual)",
                type=["pdf", "jpg", "jpeg", "png"],
                key="upload_curr",
            )
        with up_col2:
            prev_file = st.file_uploader(
                "B. Previous Bill (Optional)",
                type=["pdf", "jpg", "jpeg", "png"],
                key="upload_prev",
            )
            if prev_file is None:
                st.caption("⚠️ No previous bill uploaded. Historical comparison will be limited.")
        with up_col3:
            meter_file = st.file_uploader(
                "C. Meter Photograph (Optional)",
                type=["jpg", "jpeg", "png"],
                key="upload_meter",
            )
            if meter_file is None:
                st.caption("⚠️ No meter photo uploaded. Physical meter cross-check will be skipped.")

        # STEP 3 — Additional Information
        st.subheader("Step 3 — Additional Household Information (Optional)")
        known_providers = ["Other / Custom"] + list_known_providers(utility_type)
        info_c1, info_c2 = st.columns(2)
        with info_c1:
            provider_sel = st.selectbox("Utility Provider", known_providers)
            custom_provider = ""
            if provider_sel == "Other / Custom":
                custom_provider = st.text_input("Enter Utility Provider Name (if known)")
            effective_provider = (
                custom_provider.strip() if provider_sel == "Other / Custom" else provider_sel
            )
            consumer_cat = st.text_input("Consumer Category (if known)", placeholder="e.g., Domestic / Residential")
        with info_c2:
            state_region = st.text_input("State or Region", placeholder="e.g., California, Maharashtra, etc.")
            usage_changes = st.text_area(
                "Known Changes in Household Usage",
                placeholder="e.g., New AC unit, guests staying over, water heater leak, or no changes",
                height=80,
            )

        # STEP 4 & 5 — Gemini Extraction
        col_btn1, col_btn2 = st.columns(2)
        with col_btn1:
            extract_clicked = st.button("🤖 Extract Documents with Gemini AI", type="primary", use_container_width=True)
        with col_btn2:
            manual_clicked = st.button("✏️ Enter / Edit Bill Details Manually", use_container_width=True)

        if extract_clicked:
            if curr_file is None:
                st.error("Please upload a Current Bill (PDF, JPG, JPEG, or PNG) before extracting, or click 'Enter / Edit Bill Details Manually'.")
            else:
                with st.spinner("Analyzing uploaded documents with Google Gemini..."):
                    curr_bill, missing_curr, err_curr = extract_bill_with_gemini(
                        curr_file.name, curr_file.getvalue(), utility_type
                    )
                    if err_curr:
                        st.error(f"Current Bill Extraction Error: {err_curr}")
                    else:
                        st.session_state["current_bill"] = curr_bill
                        if missing_curr:
                            st.warning(
                                f"Current bill missing or unreadable fields: {', '.join(missing_curr)}. "
                                "Please verify or enter them below."
                            )

                    if prev_file is not None:
                        prev_bill, missing_prev, err_prev = extract_bill_with_gemini(
                            prev_file.name, prev_file.getvalue(), utility_type
                        )
                        if err_prev:
                            st.warning(f"Previous Bill Extraction Issue: {err_prev}")
                        else:
                            st.session_state["previous_bill"] = prev_bill
                    else:
                        st.session_state["previous_bill"] = None

                    if meter_file is not None:
                        meter_res = analyze_meter_photo_with_gemini(
                            meter_file.name, meter_file.getvalue(), utility_type
                        )
                        st.session_state["meter_photo"] = meter_res
                        if meter_res.error:
                            st.warning(f"Meter Photo Analysis Issue: {meter_res.error}")
                    else:
                        st.session_state["meter_photo"] = None

        if manual_clicked:
            st.session_state["current_bill"] = st.session_state["current_bill"] or BillData(
                utility_type=utility_type,
                utility_provider=effective_provider or None,
                consumer_category=consumer_cat.strip() or None,
                unit="kWh" if utility_type == "Electricity" else "m3",
            )

        # Confirmation & Manual Correction Form
        if st.session_state["current_bill"] is not None:
            st.divider()
            st.subheader("Step 4 & 5 — Verify Extracted Information")
            st.caption("Review the extracted values below and correct any missing or ambiguous fields before running the investigation.")

            edited_curr = _bill_editor_form("curr", st.session_state["current_bill"], "📄 Current Bill Details")

            edited_prev: Optional[BillData] = None
            if st.session_state["previous_bill"] is not None:
                edited_prev = _bill_editor_form("prev", st.session_state["previous_bill"], "📄 Previous Bill Details")
            else:
                if st.checkbox("Add Previous Bill Details Manually"):
                    edited_prev = _bill_editor_form(
                        "prev_manual",
                        BillData(utility_type=utility_type, unit=edited_curr.unit, currency=edited_curr.currency),
                        "📄 Previous Bill Details (Manual)",
                    )

            meter_photo_obj: Optional[MeterPhotoAnalysis] = st.session_state["meter_photo"]
            if meter_photo_obj is not None:
                with st.expander("📸 Meter Photograph Analysis", expanded=True):
                    if meter_photo_obj.error:
                        st.warning(meter_photo_obj.error)
                    else:
                        st.write(f"**Visible Reading:** {meter_photo_obj.visible_reading or 'Unreadable'}")
                        st.write(f"**Meter Type:** {meter_photo_obj.meter_type or 'Unknown'}")
                        st.write(f"**Clearly Visible:** {'Yes' if meter_photo_obj.is_clearly_visible else 'No'}")
                        st.caption(meter_photo_obj.confidence_note)
                        st.info("Note: Meter photographs are treated as supporting evidence, not official proof.")

            if st.button("⚖️ Run Bill Investigation", type="primary", use_container_width=True):
                ctx = InvestigationContext(
                    utility_type=utility_type,
                    utility_provider=effective_provider or edited_curr.utility_provider,
                    consumer_category=consumer_cat.strip() or edited_curr.consumer_category,
                    state_or_region=state_region.strip() or None,
                    usage_changes=usage_changes.strip() or None,
                )
                with st.spinner("Running Python verification calculations and generating explanation..."):
                    res = investigate_bill(
                        current_bill=edited_curr,
                        previous_bill=edited_prev,
                        meter_photo=meter_photo_obj,
                        context=ctx,
                    )
                    res = populate_ai_explanation_and_checklist(res)
                    st.session_state["latest_result"] = res
                    st.session_state["is_synthetic_run"] = False
                    label = f"{utility_type} — {ctx.utility_provider or 'Unknown Provider'}"
                    _save_to_history(res, label, is_synthetic=False)

                st.divider()
                _render_results_dashboard(res, is_synthetic=False)


# -----------------------------------------------------------------------------
# Page 3: Investigation History
# -----------------------------------------------------------------------------
elif selected_page == "Investigation History":
    st.title("🗂️ Investigation History")
    history = st.session_state["history"]
    if not history:
        st.info("No investigations have been run in this session yet. Go to **New Investigation** to start.")
    else:
        rows = [
            {
                "Timestamp": h["timestamp"],
                "Case": h["label"],
                "Utility": h["utility_type"],
                "Verdict": h["verdict"],
                "Previous": f"{h['currency']} {h['prev_amount']:.2f}" if h["prev_amount"] is not None else "N/A",
                "Current": f"{h['currency']} {h['curr_amount']:.2f}" if h["curr_amount"] is not None else "N/A",
                "Change": f"{h['amount_pct_change']:+.1f}%" if h["amount_pct_change"] is not None else "N/A",
                "Mode": "Synthetic Demo" if h["is_synthetic"] else "Uploaded",
            }
            for h in history
        ]
        st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)

        idx = st.selectbox(
            "Select an investigation to inspect",
            range(len(history)),
            format_func=lambda i: f"{history[i]['timestamp']} — {history[i]['label']} ({history[i]['verdict']})",
        )
        st.divider()
        _render_results_dashboard(history[idx]["result"], is_synthetic=history[idx]["is_synthetic"])


# -----------------------------------------------------------------------------
# Page 4: How It Works
# -----------------------------------------------------------------------------
elif selected_page == "How It Works":
    st.title("⚙️ How BillWise AI Works")
    st.markdown(
        """
        BillWise AI separates **AI perception** from **deterministic mathematical verification** so that
        every number in your investigation is trustworthy and auditable.
        """
    )

    steps = [
        (
            "1. Multimodal Document Extraction (Google Gemini)",
            "Upload your current bill, optional previous bill (PDF/JPG/PNG), and a meter photograph. "
            "Gemini extracts structured JSON fields without inventing missing values.",
        ),
        (
            "2. Human-in-the-Loop Verification",
            "You review all extracted readings, charges, and dates before the investigation runs, "
            "allowing manual correction of any blurry or ambiguous fields.",
        ),
        (
            "3. Deterministic Python Investigation Engine",
            "All arithmetic—consumption deltas, percentage increases, meter reading differences, "
            "progressive tariff slabs, billing cycle lengths, and surcharge checks—is computed in Python.",
        ),
        (
            "4. Honest Verdict & Evidence Checklist",
            "BillWise AI classifies the bill as LIKELY CORRECT, POSSIBLE BILLING ERROR, or NEEDS VERIFICATION, "
            "explains the verified findings in plain English via Gemini, and generates a downloadable PDF report.",
        ),
    ]
    for title, desc in steps:
        st.markdown(
            f"""
            <div class="bw-card">
                <h4 style="margin:0 0 0.35rem 0;color:#1E3A8A;">{title}</h4>
                <p style="margin:0;color:#334155;">{desc}</p>
            </div>
            """,
            unsafe_allow_html=True,
        )


# -----------------------------------------------------------------------------
# Page 5: About
# -----------------------------------------------------------------------------
elif selected_page == "About":
    st.title("ℹ️ About BillWise AI")
    st.markdown(
        """
        **BillWise AI** (*"Understand your bill. Verify your usage. Know your rights."*) is an
        AI-powered household utility bill investigation platform built for the **"The Bill That Doubled"**
        problem statement.

        ### Key Commitments
        - **Honest Verdicts:** We never assume every doubled bill is an error. If higher usage or a longer billing cycle explains the bill, we tell you clearly.
        - **No Fabricated Rates:** If your utility's official tariff schedule is unavailable, we mark tariff verification as incomplete instead of guessing.
        - **Privacy First:** API keys are stored only in environment variables or Streamlit secrets, and personal consumer details are not unnecessarily stored or logged.
        - **No Automatic Complaints:** You remain in full control of what you submit to your utility provider.

        ### Technology Stack
        - **Frontend:** Streamlit
        - **AI Integration:** Google Gemini API (`google-genai` SDK)
        - **Data & Charts:** Pandas & Plotly
        - **Document & PDF Processing:** `pypdf`, Pillow, `fpdf2`
        """
    )
