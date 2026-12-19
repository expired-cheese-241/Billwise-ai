"""Screen 3 — Bill Upload & 5-Stage Live Investigation Pipeline.

Provides:
- Guided drag-and-drop upload for Current Bill, optional Previous Bill, and
  optional Meter Photograph (supporting exact backend formats: PDF, JPG, JPEG, PNG).
- Telangana (TGSPDCL / TGNPDCL) & custom utility provider selection + locality input.
- Explicit user consent checkbox before retaining uploaded bill summaries.
- Honest 5-stage processing indicator that advances strictly as each real step completes.
- Human-in-the-loop review / manual entry option and clear completion state.
"""

from typing import List, Optional, Tuple

import streamlit as st

from frontend.design_system.components import (
    clean_html,
    render_callout,
    render_verdict_badge_html,
)
from frontend.services.backend_adapter import (
    finalize_bill_record,
    get_provider_choices,
    normalize_provider_selection,
    run_staged_upload_investigation,
)
from frontend.state import BillRecord, add_bill_record, navigate_to
from modules.models import BillData, InvestigationContext

PIPELINE_STAGES: List[str] = [
    "1. Reading bill & validating file integrity",
    "2. Extracting information with Google Gemini",
    "3. Checking consumption & meter reading math",
    "4. Analysing charges & official tariff slabs",
    "5. Preparing plain-language explanation",
]


def _render_stage_tracker(container, current_step: int, detail_msg: str, failed: bool = False) -> None:
    """Render live 5-stage processing card without premature completion."""
    rows_html: List[str] = []
    for idx, label in enumerate(PIPELINE_STAGES, start=1):
        if failed and idx == current_step:
            dot_bg, dot_txt, txt_col, state_lbl = (
                "var(--bw-err-bg)",
                "var(--bw-err)",
                "var(--bw-err)",
                "Halted",
            )
        elif idx < current_step:
            dot_bg, dot_txt, txt_col, state_lbl = (
                "var(--bw-ok-bg)",
                "var(--bw-ok)",
                "var(--bw-text)",
                "Done",
            )
        elif idx == current_step:
            dot_bg, dot_txt, txt_col, state_lbl = (
                "var(--bw-primary)",
                "var(--bw-on-primary)",
                "var(--bw-text)",
                "Active",
            )
        else:
            dot_bg, dot_txt, txt_col, state_lbl = (
                "var(--bw-surface)",
                "var(--bw-text-subtle)",
                "var(--bw-text-subtle)",
                "Pending",
            )

        rows_html.append(
            f"""
            <div style="display:flex;justify-content:space-between;align-items:center;padding:0.48rem 0;border-bottom:1px solid var(--bw-border);">
                <div style="display:flex;align-items:center;gap:0.7rem;">
                    <span class="bw-num" style="width:24px;height:24px;border-radius:6px;background:{dot_bg};color:{dot_txt};border:1px solid var(--bw-border);display:inline-flex;align-items:center;justify-content:center;font-size:0.76rem;font-weight:600;">{idx}</span>
                    <span style="font-size:0.9rem;font-weight:{'600' if idx == current_step else '400'};color:{txt_col};">{label.split('. ', 1)[1]}</span>
                </div>
                <span style="font-size:0.75rem;font-weight:600;color:{dot_txt if idx <= current_step else 'var(--bw-text-subtle)'};">{state_lbl}</span>
            </div>
            """
        )

    container.markdown(
        clean_html(
            f"""
            <div class="bw-card" style="margin:0.85rem 0;">
                <div class="bw-eyebrow">Live Analysis Progress</div>
                <div style="font-size:0.92rem;color:var(--bw-text-muted);margin-bottom:0.65rem;">{detail_msg}</div>
                {''.join(rows_html)}
            </div>
            """
        ),
        unsafe_allow_html=True,
    )


def _render_manual_or_review_editor(
    utility_type: str,
    provider_name: Optional[str],
    category_name: Optional[str],
    locality_name: Optional[str],
    usage_notes: Optional[str],
    retain_consent: bool,
) -> None:
    """Allow household users to enter or correct bill details manually before saving."""
    draft: BillData = st.session_state.get("upload_manual_seed") or BillData(
        utility_type=utility_type,
        utility_provider=provider_name,
        consumer_category=category_name or ("LT-I Domestic" if provider_name in {"TGSPDCL", "TGNPDCL"} else "Domestic"),
        unit="kWh" if utility_type == "Electricity" else "m3",
        currency="INR" if provider_name in {"TGSPDCL", "TGNPDCL"} else "USD",
        billing_days=30,
        reading_type="Actual",
    )

    with st.container(border=True):
        st.markdown('<h3 class="bw-h3">Review or Enter Bill Figures Manually</h3>', unsafe_allow_html=True)
        st.caption("Leave optional charges at 0 if they do not appear on your bill.")

        c1, c2, c3 = st.columns(3)
        with c1:
            m_prov = st.text_input("Utility provider", value=draft.utility_provider or "", key="man_prov")
            m_curr = st.selectbox(
                "Currency",
                ["INR", "USD", "EUR", "GBP"],
                index=0 if (draft.currency or "INR") == "INR" else 1,
                key="man_curr",
            )
            m_days = st.number_input("Billing days", min_value=1, max_value=365, value=int(draft.billing_days or 30), key="man_days")
        with c2:
            m_prev_r = st.number_input("Previous meter reading", min_value=0.0, value=float(draft.previous_meter_reading or 0.0), step=1.0, key="man_prev_r")
            m_curr_r = st.number_input("Current meter reading", min_value=0.0, value=float(draft.current_meter_reading or 0.0), step=1.0, key="man_curr_r")
            m_cons = st.number_input(
                f"Units consumed ({draft.unit})",
                min_value=0.0,
                value=float(draft.consumption or 0.0),
                step=1.0,
                key="man_cons",
            )
        with c3:
            m_total = st.number_input("Total amount payable", min_value=0.0, value=float(draft.total_amount_payable or 0.0), step=1.0, key="man_total")
            m_energy = st.number_input("Energy / usage charges", min_value=0.0, value=float(draft.energy_or_water_charges or 0.0), step=1.0, key="man_energy")
            m_arrears = st.number_input("Arrears / adjustments", min_value=0.0, value=float((draft.arrears or 0.0) + (draft.penalties_or_adjustments or 0.0)), step=1.0, key="man_arr")

        include_prev = st.checkbox("Include previous month figures for comparison", key="man_inc_prev")
        prev_cons_val = 0.0
        prev_amt_val = 0.0
        if include_prev:
            pc1, pc2 = st.columns(2)
            with pc1:
                prev_cons_val = st.number_input("Previous month consumption", min_value=0.0, value=180.0, step=1.0, key="man_p_cons")
            with pc2:
                prev_amt_val = st.number_input("Previous month bill amount", min_value=0.0, value=800.0, step=1.0, key="man_p_amt")

        if st.button("Run Investigation on Entered Figures", type="primary", key="btn_run_manual"):
            if m_total <= 0 and m_cons <= 0:
                render_callout("Please enter at least the consumption units or total bill amount.", kind="err")
                return

            built_curr = BillData(
                utility_type=utility_type,
                utility_provider=m_prov.strip() or provider_name,
                consumer_category=category_name or "Domestic",
                billing_days=int(m_days),
                previous_meter_reading=m_prev_r if m_curr_r > 0 else None,
                current_meter_reading=m_curr_r if m_curr_r > 0 else None,
                consumption=m_cons if m_cons > 0 else None,
                unit="kWh" if utility_type == "Electricity" else "m3",
                total_amount_payable=m_total if m_total > 0 else None,
                energy_or_water_charges=m_energy if m_energy > 0 else None,
                arrears=m_arrears if m_arrears > 0 else None,
                reading_type="Actual",
                currency=m_curr,
            )
            built_prev = (
                BillData(
                    utility_type=utility_type,
                    utility_provider=built_curr.utility_provider,
                    billing_days=30,
                    consumption=prev_cons_val,
                    unit=built_curr.unit,
                    total_amount_payable=prev_amt_val,
                    currency=m_curr,
                    reading_type="Actual",
                )
                if include_prev and (prev_cons_val > 0 or prev_amt_val > 0)
                else None
            )
            ctx = InvestigationContext(
                utility_type=utility_type,
                utility_provider=built_curr.utility_provider,
                consumer_category=built_curr.consumer_category,
                state_or_region=locality_name or None,
                usage_changes=usage_notes or None,
            )
            with st.spinner("Running Python verification and Gemini explanation..."):
                rec = finalize_bill_record(
                    curr_bill=built_curr,
                    prev_bill=built_prev,
                    meter_photo=None,
                    context=ctx,
                    is_demo=False,
                )
                storage_note = add_bill_record(rec, retain_consent=retain_consent)
                st.session_state["upload_completed_record"] = rec
                st.session_state["upload_storage_note"] = storage_note
                st.rerun()


def render_upload_screen() -> None:
    """Render Screen 3: Bill Upload & Guided Extraction."""
    hdr_l, hdr_r = st.columns([3.5, 1.1])
    with hdr_l:
        st.markdown(
            clean_html(
                """
                <div class="bw-eyebrow">New Investigation</div>
                <h1 class="bw-h1">Upload & Verify Your Utility Bill</h1>
                <p class="bw-muted" style="margin:0;">
                    Supported formats: <strong>PDF, JPG, JPEG, PNG</strong> (up to 15 MB per file).
                    Add a previous bill or meter photo whenever available for a stronger comparison.
                </p>
                """
            ),
            unsafe_allow_html=True,
        )
    with hdr_r:
        st.markdown("<div style='height:0.6rem;'></div>", unsafe_allow_html=True)
        if st.button("← Dashboard", use_container_width=True, key="upload_back_dash"):
            navigate_to("dashboard")
            st.rerun()

    st.markdown("<div style='height:1rem;'></div>", unsafe_allow_html=True)

    # Show completion card if a bill was just processed in this step
    completed_rec: Optional[BillRecord] = st.session_state.get("upload_completed_record")
    if completed_rec is not None:
        res = completed_rec.result
        curr_b = completed_rec.current_bill
        amt_disp = (
            f"{res.currency} {res.curr_amount:,.2f}"
            if res.curr_amount is not None
            else "Amount N/A"
        )
        cons_disp = (
            f"{res.curr_consumption:,.1f} {res.unit}"
            if res.curr_consumption is not None
            else "Usage N/A"
        )
        st.markdown(
            clean_html(
                f"""
                <div class="bw-card" style="border-color:var(--bw-primary);margin-bottom:1.25rem;">
                    <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:0.6rem;margin-bottom:0.55rem;">
                        <div class="bw-eyebrow" style="margin:0;">Analysis Complete</div>
                        {render_verdict_badge_html(res.verdict)}
                    </div>
                    <div class="bw-h2" style="margin-bottom:0.3rem !important;">
                        {curr_b.utility_provider or curr_b.utility_type} · {completed_rec.billing_month}
                    </div>
                    <div class="bw-muted" style="margin-bottom:0.65rem;">
                        Billed Amount: <strong class="bw-num">{amt_disp}</strong> ·
                        Consumption: <strong class="bw-num">{cons_disp}</strong> ·
                        {res.verdict_summary}
                    </div>
                    <div class="bw-subtle">{st.session_state.get('upload_storage_note', '')}</div>
                </div>
                """
            ),
            unsafe_allow_html=True,
        )
        for w in st.session_state.get("upload_last_warnings", []):
            render_callout(w, kind="warn")

        act1, act2, _ = st.columns([1.45, 1.25, 1.8])
        with act1:
            if st.button(
                "Open Full Investigation Report →",
                type="primary",
                use_container_width=True,
                key="btn_goto_completed_detail",
            ):
                target_id = completed_rec.bill_id
                st.session_state["upload_completed_record"] = None
                navigate_to("detail", bill_id=target_id)
                st.rerun()
        with act2:
            if st.button(
                "Upload Another Bill",
                type="secondary",
                use_container_width=True,
                key="btn_reset_upload_flow",
            ):
                st.session_state["upload_completed_record"] = None
                st.session_state["upload_last_warnings"] = []
                st.rerun()
        st.markdown("<hr>", unsafe_allow_html=True)

    # Step 1: Utility & Household Context
    with st.container(border=True):
        st.markdown('<div class="bw-eyebrow">Step 1 · Utility & Location Context</div>', unsafe_allow_html=True)
        ctx_c1, ctx_c2, ctx_c3 = st.columns([1.0, 1.45, 1.35])
        with ctx_c1:
            utility_type = st.radio(
                "Utility type",
                ["Electricity", "Water"],
                horizontal=True,
                key="up_utility_type",
            )
        with ctx_c2:
            prov_choices = get_provider_choices(utility_type)
            prov_sel = st.selectbox("Utility provider", prov_choices, key="up_prov_sel")
            custom_prov = ""
            if prov_sel == "Other / Custom Provider":
                custom_prov = st.text_input(
                    "Provider name",
                    placeholder="e.g. BESCOM, Tata Power, Municipal Water",
                    key="up_custom_prov",
                )
            effective_provider = normalize_provider_selection(prov_sel, custom_prov)
        with ctx_c3:
            default_city = (
                "Hyderabad"
                if effective_provider == "TGSPDCL"
                else "Warangal"
                if effective_provider == "TGNPDCL"
                else ""
            )
            locality = st.text_input(
                "City or locality (optional — for office lookup)",
                value=default_city,
                placeholder="e.g. Erragadda, Hyderabad",
                key="up_locality",
            )

        sub_c1, sub_c2 = st.columns([1.1, 2.2])
        with sub_c1:
            category = st.text_input(
                "Consumer category (if known)",
                value="LT-I Domestic" if effective_provider in {"TGSPDCL", "TGNPDCL"} else "",
                placeholder="e.g. LT-I Domestic / Residential",
                key="up_cat",
            )
        with sub_c2:
            usage_notes = st.text_input(
                "Any recent household changes? (optional)",
                placeholder="e.g. Summer AC usage, guests visiting, or no change in appliances",
                key="up_usage_notes",
            )

    st.markdown("<div style='height:0.85rem;'></div>", unsafe_allow_html=True)

    # Step 2: Drag-and-Drop Document Uploaders
    st.markdown('<div class="bw-eyebrow">Step 2 · Upload Bill & Supporting Evidence</div>', unsafe_allow_html=True)
    u_col1, u_col2 = st.columns(2)
    with u_col1:
        with st.container(border=True):
            st.markdown(
                clean_html(
                    """
                    <div style="font-weight:600;font-size:0.96rem;color:var(--bw-text);">Current Utility Bill</div>
                    <div class="bw-subtle" style="margin-bottom:0.45rem;">PDF, JPG, JPEG, or PNG · Max 15 MB</div>
                    """
                ),
                unsafe_allow_html=True,
            )
            curr_file = st.file_uploader(
                "Drag and drop current bill here",
                type=["pdf", "jpg", "jpeg", "png"],
                key="up_file_curr",
                label_visibility="collapsed",
            )
            if curr_file is not None:
                st.caption(f"Ready: {curr_file.name} ({len(curr_file.getvalue()) / 1024:.0f} KB)")

    with u_col2:
        with st.container(border=True):
            st.markdown(
                clean_html(
                    """
                    <div style="font-weight:600;font-size:0.96rem;color:var(--bw-text);">Previous Utility Bill <span style="font-weight:400;color:var(--bw-text-subtle);">(Optional)</span></div>
                    <div class="bw-subtle" style="margin-bottom:0.45rem;">Enables exact month-over-month rate & usage comparison</div>
                    """
                ),
                unsafe_allow_html=True,
            )
            prev_file = st.file_uploader(
                "Drag and drop previous bill here",
                type=["pdf", "jpg", "jpeg", "png"],
                key="up_file_prev",
                label_visibility="collapsed",
            )
            if prev_file is not None:
                st.caption(f"Ready: {prev_file.name} ({len(prev_file.getvalue()) / 1024:.0f} KB)")

    with st.container(border=True):
        st.markdown(
            clean_html(
                """
                <div style="font-weight:600;font-size:0.96rem;color:var(--bw-text);">Physical Meter Photograph <span style="font-weight:400;color:var(--bw-text-subtle);">(Optional Supporting Evidence)</span></div>
                <div class="bw-subtle" style="margin-bottom:0.45rem;">JPG, JPEG, or PNG · Gemini Vision reads visible digits to cross-check printed bill readings</div>
                """
            ),
            unsafe_allow_html=True,
        )
        meter_file = st.file_uploader(
            "Drag and drop meter photograph here",
            type=["jpg", "jpeg", "png"],
            key="up_file_meter",
            label_visibility="collapsed",
        )
        if meter_file is not None:
            st.caption(f"Ready: {meter_file.name} ({len(meter_file.getvalue()) / 1024:.0f} KB)")

    # Consent & Action Bar
    retain_consent = st.checkbox(
        "I consent to retaining the extracted bill summary in my BillWise history (you can delete any bill at any time).",
        value=True,
        key="up_retain_consent",
    )

    btn_c1, btn_c2, _ = st.columns([1.45, 1.35, 1.4])
    with btn_c1:
        start_extract = st.button(
            "Extract & Investigate Bill",
            type="primary",
            use_container_width=True,
            key="btn_start_staged_upload",
        )
    with btn_c2:
        toggle_manual = st.button(
            "Enter Figures Manually Instead",
            type="secondary",
            use_container_width=True,
            key="btn_toggle_manual_mode",
        )

    if toggle_manual:
        st.session_state["show_manual_entry"] = not st.session_state.get("show_manual_entry", False)

    stage_box = st.empty()

    if start_extract:
        if curr_file is None:
            render_callout(
                "Please drag and drop your <strong>Current Utility Bill</strong> (PDF, JPG, JPEG, or PNG) above, "
                "or click <em>Enter Figures Manually Instead</em>.",
                kind="err",
            )
        else:
            curr_tuple: Tuple[str, bytes] = (curr_file.name, curr_file.getvalue())
            prev_tuple: Optional[Tuple[str, bytes]] = (
                (prev_file.name, prev_file.getvalue()) if prev_file is not None else None
            )
            meter_tuple: Optional[Tuple[str, bytes]] = (
                (meter_file.name, meter_file.getvalue()) if meter_file is not None else None
            )
            last_stage = [1]

            def _update_ui(step: int, msg: str) -> None:
                last_stage[0] = step
                _render_stage_tracker(stage_box, step, msg, failed=False)

            rec, warnings, err = run_staged_upload_investigation(
                utility_type=utility_type,
                curr_file_tuple=curr_tuple,
                prev_file_tuple=prev_tuple,
                meter_file_tuple=meter_tuple,
                provider_override=effective_provider,
                consumer_category=category.strip() or None,
                locality_or_city=locality.strip() or None,
                usage_notes=usage_notes.strip() or None,
                on_stage_update=_update_ui,
            )

            if err or rec is None:
                _render_stage_tracker(
                    stage_box,
                    last_stage[0],
                    err or "Processing could not complete.",
                    failed=True,
                )
                render_callout(
                    f"<strong>Could not finish automatic extraction:</strong> {err} "
                    "You can enter the figures manually below.",
                    kind="err",
                )
                st.session_state["show_manual_entry"] = True
            else:
                _render_stage_tracker(
                    stage_box,
                    6,
                    "All 5 verification stages completed.",
                    failed=False,
                )
                storage_note = add_bill_record(rec, retain_consent=retain_consent)
                st.session_state["upload_completed_record"] = rec
                st.session_state["upload_last_warnings"] = warnings
                st.session_state["upload_storage_note"] = storage_note
                st.rerun()

    if st.session_state.get("show_manual_entry", False):
        st.markdown("<div style='height:0.65rem;'></div>", unsafe_allow_html=True)
        _render_manual_or_review_editor(
            utility_type=utility_type,
            provider_name=effective_provider,
            category_name=category.strip() or None,
            locality_name=locality.strip() or None,
            usage_notes=usage_notes.strip() or None,
            retain_consent=retain_consent,
        )
