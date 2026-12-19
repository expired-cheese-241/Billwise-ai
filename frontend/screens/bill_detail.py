"""Screen 5 — Individual Bill Detail & Investigation Report Page.

Implements Sections A through G:
- Section A: Bill Overview + Open-Meteo Historical Weather Context
- Section B: Current vs Previous Month Comparison & Primary Driver Analysis
- Section C: Interactive Plotly Graphs (Amount, Consumption, History, Charge Breakdown)
- Section D: Bill Investigation Result (Exact Backend Verdict, Findings, Uncertainties)
- Section E: Gemini Plain-Language Explanation + 'Ask Your Bill' Conversational Assistant
- Section F: Evidence Checklist, Official Telangana Grievance Directory, Google Maps
             Complaint Office Locator, Formal Complaint Letter & Resend Email Delivery
- Section G: 'LET GEMINI ROAST YOUR BILL' (Playful, separated humour feature)
"""

import html
import re
from typing import List, Optional

import streamlit as st

from frontend.design_system.components import (
    clean_html,
    render_callout,
    render_empty_state,
    render_kpi_card,
    render_verdict_badge_html,
)
from frontend.services.backend_adapter import parse_explanation_sections
from frontend.services.charts import (
    build_amount_comparison_chart,
    build_charge_breakdown_chart,
    build_consumption_comparison_chart,
    build_workspace_history_chart,
)
from frontend.state import BillRecord, get_selected_bill, navigate_to
from integrations.email_service import build_mailto_link
from integrations.gemini_assistants import (
    ask_your_bill,
    generate_bill_roast,
    generate_complaint_letter,
)
from integrations.maps_locator import locate_complaint_offices
from integrations.telangana_directory import (
    get_telangana_provider_info,
    match_telangana_provider,
)
from modules.explainer import populate_ai_explanation_and_checklist
from modules.report_generator import generate_pdf_report


def _infer_primary_driver_text(rec: BillRecord) -> str:
    """Summarize the main driver strictly from verified backend findings."""
    res = rec.result
    categories_with_err = {f.category for f in res.findings if f.status == "discrepancy"}
    if "Meter Reading" in categories_with_err or "Meter Photo" in categories_with_err:
        return (
            "Primary driver flagged: a gap between the printed meter reading / billed units "
            "and the physical meter reading math."
        )
    if "Additional Charges" in categories_with_err:
        return (
            "Primary driver flagged: non-consumption charges (arrears, penalties, or adjustments) "
            "added onto stable baseline usage."
        )
    if "Tariff" in categories_with_err:
        return "Primary driver flagged: billed energy charges diverge from the expected tariff slab calculation."

    if res.consumption_pct_change is not None and res.consumption_pct_change >= 20.0:
        cycle_extra = ""
        if res.curr_days and res.prev_days and (res.curr_days - res.prev_days) >= 4:
            cycle_extra = f" combined with a longer {res.curr_days}-day billing cycle"
        slab_extra = (
            " and progression into higher tariff slabs"
            if res.tariff_verification_status == "verified"
            else ""
        )
        return (
            f"Data indicates the increase is primarily driven by higher metered usage "
            f"({res.consumption_pct_change:+.1f}%){cycle_extra}{slab_extra}."
        )

    if rec.current_bill.reading_type == "Estimated":
        return "This invoice relies on an Estimated reading; physical meter verification is needed to confirm actual usage."

    return "Review the itemized findings below; historical or tariff baseline data is still incomplete."


def render_bill_detail_screen() -> None:
    """Render Screen 5: Individual Bill Investigation Report."""
    rec: Optional[BillRecord] = get_selected_bill()
    all_records: List[BillRecord] = st.session_state.get("bill_records", [])
    theme_mode = st.session_state.get("theme_mode", "light")

    if rec is None:
        render_empty_state(
            "No bill selected",
            "Upload a utility bill or choose a bill from your directory to inspect its full report.",
        )
        if st.button("Go to Bills Directory", type="primary"):
            navigate_to("bills")
            st.rerun()
        return

    b = rec.current_bill
    res = rec.result
    pdf_bytes = generate_pdf_report(res)

    # ------------------------------------------------------------------
    # Top Report Header & Actions
    # ------------------------------------------------------------------
    top_l, top_m, top_r = st.columns([2.9, 0.95, 1.35])
    with top_l:
        source_lbl = "Demonstration Scenario" if rec.is_demo else f"Uploaded {rec.upload_date}"
        st.markdown(
            clean_html(
                f"""
                <div class="bw-eyebrow">Bill Investigation Report · {source_lbl}</div>
                <div style="display:flex;align-items:center;flex-wrap:wrap;gap:0.65rem;">
                    <h1 class="bw-h1" style="margin:0 !important;">
                        {b.utility_provider or b.utility_type} — {rec.billing_month}
                    </h1>
                    {render_verdict_badge_html(res.verdict)}
                </div>
                """
            ),
            unsafe_allow_html=True,
        )
    with top_m:
        st.markdown("<div style='height:0.45rem;'></div>", unsafe_allow_html=True)
        if st.button("← All Bills", use_container_width=True, key="detail_back_bills"):
            navigate_to("bills")
            st.rerun()
    with top_r:
        st.markdown("<div style='height:0.45rem;'></div>", unsafe_allow_html=True)
        st.download_button(
            label="Download PDF Report",
            data=pdf_bytes,
            file_name=f"BillWise_Report_{rec.bill_id}.pdf",
            mime="application/pdf",
            type="primary",
            use_container_width=True,
            key=f"dl_pdf_{rec.bill_id}",
        )

    if rec.is_demo:
        st.markdown("<div style='height:0.55rem;'></div>", unsafe_allow_html=True)
        render_callout(
            "<strong>Demonstration Data:</strong> You are inspecting a synthetic sample scenario. "
            "All tariff math, weather context, and Gemini assistants run live against these figures.",
            kind="neutral",
        )

    st.markdown("<div style='height:0.85rem;'></div>", unsafe_allow_html=True)

    # ------------------------------------------------------------------
    # SECTION A — BILL OVERVIEW (+ Open-Meteo Weather Context)
    # ------------------------------------------------------------------
    st.markdown('<div class="bw-eyebrow">Section A</div>', unsafe_allow_html=True)
    st.markdown('<h2 class="bw-h2">Bill Overview</h2>', unsafe_allow_html=True)

    period_txt = (
        f"{b.billing_period_start} to {b.billing_period_end}"
        if (b.billing_period_start and b.billing_period_end)
        else rec.billing_month
    )
    prev_read_txt = f"{b.previous_meter_reading:,.1f}" if b.previous_meter_reading is not None else "Not listed"
    curr_read_txt = f"{b.current_meter_reading:,.1f}" if b.current_meter_reading is not None else "Not listed"
    cons_txt = f"{b.consumption:,.1f} {res.unit}" if b.consumption is not None else "Not listed"
    amt_txt = f"{res.currency} {b.total_amount_payable:,.2f}" if b.total_amount_payable is not None else "Not listed"

    ov_left, ov_right = st.columns([1.35, 1.0])
    with ov_left:
        st.markdown(
            clean_html(
                f"""
                <div class="bw-card" style="min-height:242px;display:flex;flex-direction:column;justify-content:center;">
                    <div style="display:grid;grid-template-columns:repeat(2,1fr);gap:1rem 1.5rem;">
                        <div>
                            <div class="bw-subtle">Utility Provider</div>
                            <div style="font-weight:600;">{b.utility_provider or 'Unspecified'} ({b.utility_type})</div>
                        </div>
                        <div>
                            <div class="bw-subtle">Consumer Category</div>
                            <div style="font-weight:600;">{b.consumer_category or 'Not specified'}</div>
                        </div>
                        <div>
                            <div class="bw-subtle">Billing Period</div>
                            <div class="bw-num" style="font-weight:600;">{period_txt} ({b.billing_days or '—'} days)</div>
                        </div>
                        <div>
                            <div class="bw-subtle">Due Date</div>
                            <div style="font-weight:500;color:var(--bw-text-muted);">Refer to original invoice</div>
                        </div>
                        <div>
                            <div class="bw-subtle">Meter Readings (Prev → Curr)</div>
                            <div class="bw-num" style="font-weight:600;">{prev_read_txt} → {curr_read_txt} ({b.reading_type or 'Type N/A'})</div>
                        </div>
                        <div>
                            <div class="bw-subtle">Units Consumed & Total Payable</div>
                            <div class="bw-num" style="font-weight:600;color:var(--bw-primary);">{cons_txt} · {amt_txt}</div>
                        </div>
                    </div>
                </div>
                """
            ),
            unsafe_allow_html=True,
        )

    with ov_right:
        if res.charge_breakdown_curr:
            line_rows = "".join(
                f"""
                <div style="display:flex;justify-content:space-between;padding:0.36rem 0;border-bottom:1px solid var(--bw-border);font-size:0.88rem;">
                    <span style="color:var(--bw-text-muted);">{k}</span>
                    <span class="bw-num" style="font-weight:600;color:var(--bw-text);">{res.currency} {v:,.2f}</span>
                </div>
                """
                for k, v in res.charge_breakdown_curr.items()
            )
            st.markdown(
                clean_html(
                    f"""
                    <div class="bw-card" style="min-height:242px;">
                        <div class="bw-eyebrow">Itemized Charge Summary</div>
                        {line_rows}
                        <div style="display:flex;justify-content:space-between;padding-top:0.55rem;font-size:0.95rem;font-weight:600;">
                            <span>Total Amount Payable</span>
                            <span class="bw-num">{amt_txt}</span>
                        </div>
                    </div>
                    """
                ),
                unsafe_allow_html=True,
            )
        else:
            st.markdown(
                clean_html(
                    f"""
                    <div class="bw-card" style="min-height:242px;">
                        <div class="bw-eyebrow">Itemized Charge Summary</div>
                        <p class="bw-muted" style="margin:0.4rem 0;">
                            Individual energy, fixed, and tax line items were not itemized on this bill.
                        </p>
                        <div style="font-weight:600;margin-top:0.75rem;">Total Payable: <span class="bw-num">{amt_txt}</span></div>
                    </div>
                    """
                ),
                unsafe_allow_html=True,
            )

    st.markdown("<hr>", unsafe_allow_html=True)

    # ------------------------------------------------------------------
    # SECTION B — CURRENT VS PREVIOUS MONTH
    # ------------------------------------------------------------------
    st.markdown('<div class="bw-eyebrow">Section B</div>', unsafe_allow_html=True)
    st.markdown('<h2 class="bw-h2">Current vs Previous Month</h2>', unsafe_allow_html=True)

    b1, b2, b3, b4 = st.columns(4)
    with b1:
        render_kpi_card(
            "Current vs Previous Amount",
            amt_txt,
            subtext=f"Previous: {res.currency} {res.prev_amount:,.2f}"
            if res.prev_amount is not None
            else "Previous bill not provided",
        )
    with b2:
        render_kpi_card(
            "Amount Difference",
            f"{res.currency} {res.amount_diff:+,.2f}" if res.amount_diff is not None else "N/A",
            subtext=f"{res.amount_pct_change:+.1f}% month-over-month"
            if res.amount_pct_change is not None
            else "Requires prior bill",
        )
    with b3:
        render_kpi_card(
            "Current vs Previous Usage",
            cons_txt,
            subtext=f"Previous: {res.prev_consumption:,.1f} {res.unit}"
            if res.prev_consumption is not None
            else "Previous usage unavailable",
        )
    with b4:
        render_kpi_card(
            "Consumption Difference",
            f"{res.consumption_diff:+,.1f} {res.unit}" if res.consumption_diff is not None else "N/A",
            subtext=f"{res.consumption_pct_change:+.1f}% ({res.daily_avg_curr or '—'} {res.unit}/day)"
            if res.consumption_pct_change is not None
            else "Single cycle baseline",
        )

    st.markdown("<div style='height:0.75rem;'></div>", unsafe_allow_html=True)
    render_callout(f"<strong>What Drove the Change:</strong> {_infer_primary_driver_text(rec)}", kind="neutral")

    st.markdown("<hr>", unsafe_allow_html=True)

    # ------------------------------------------------------------------
    # SECTION C — INTERACTIVE GRAPHS (Plotly)
    # ------------------------------------------------------------------
    st.markdown('<div class="bw-eyebrow">Section C</div>', unsafe_allow_html=True)
    st.markdown('<h2 class="bw-h2">Interactive Visual Analysis</h2>', unsafe_allow_html=True)

    fig_amt = build_amount_comparison_chart(rec, theme_mode=theme_mode)
    fig_cons = build_consumption_comparison_chart(rec, theme_mode=theme_mode)
    fig_break = build_charge_breakdown_chart(rec, theme_mode=theme_mode)
    fig_hist = build_workspace_history_chart(rec, all_records, theme_mode=theme_mode)

    g_col1, g_col2 = st.columns(2)
    with g_col1:
        with st.container(border=True):
            if fig_amt:
                st.plotly_chart(fig_amt, use_container_width=True)
            else:
                st.caption("Bill amount data is unavailable for charting.")
    with g_col2:
        with st.container(border=True):
            if fig_cons:
                st.plotly_chart(fig_cons, use_container_width=True)
            else:
                st.caption("Consumption data is unavailable for charting.")

    g_col3, g_col4 = st.columns(2)
    with g_col3:
        with st.container(border=True):
            if fig_break:
                st.plotly_chart(fig_break, use_container_width=True)
            else:
                st.markdown(
                    clean_html(
                        """
                        <div style="padding:1.6rem 0.8rem;text-align:center;">
                            <div style="font-weight:600;margin-bottom:0.25rem;">Charge Breakdown Unavailable</div>
                            <div class="bw-subtle">This invoice only lists a lump-sum total without separate energy, fixed, or tax lines.</div>
                        </div>
                        """
                    ),
                    unsafe_allow_html=True,
                )
    with g_col4:
        with st.container(border=True):
            if fig_hist:
                st.plotly_chart(fig_hist, use_container_width=True)
            else:
                st.markdown(
                    clean_html(
                        f"""
                        <div style="padding:1.6rem 0.8rem;text-align:center;">
                            <div style="font-weight:600;margin-bottom:0.25rem;">Multi-Bill Trend Needs More {res.currency} Bills</div>
                            <div class="bw-subtle">Upload additional {res.currency} {b.utility_type.lower()} bills to compare multi-month trends across your household ledger.</div>
                        </div>
                        """
                    ),
                    unsafe_allow_html=True,
                )

    st.markdown("<hr>", unsafe_allow_html=True)

    # ------------------------------------------------------------------
    # SECTION D — BILL INVESTIGATION RESULT
    # ------------------------------------------------------------------
    st.markdown('<div class="bw-eyebrow">Section D</div>', unsafe_allow_html=True)
    st.markdown('<h2 class="bw-h2">Bill Investigation Result</h2>', unsafe_allow_html=True)

    verdict_kind = (
        "ok"
        if "CORRECT" in res.verdict
        else "err"
        if "ERROR" in res.verdict
        else "warn"
    )
    render_callout(
        f"<strong>Backend Verdict — {res.verdict}:</strong> {res.verdict_summary}",
        kind=verdict_kind,
    )

    for f in res.findings:
        border_var = (
            "var(--bw-ok)"
            if f.status == "ok"
            else "var(--bw-err)"
            if f.status == "discrepancy"
            else "var(--bw-warn)"
            if f.status == "warning"
            else "var(--bw-border-strong)"
        )
        status_pill = (
            "Verified"
            if f.status == "ok"
            else "Discrepancy"
            if f.status == "discrepancy"
            else "Attention"
            if f.status == "warning"
            else "Incomplete"
        )
        ev_line = (
            f'<div class="bw-subtle" style="margin-top:0.3rem;"><strong>Supporting figure:</strong> {f.evidence}</div>'
            if f.evidence
            else ""
        )
        st.markdown(
            clean_html(
                f"""
                <div class="bw-surface-card" style="padding:0.95rem 1.2rem;margin-bottom:0.65rem;border-left:4px solid {border_var};">
                    <div style="display:flex;justify-content:space-between;align-items:center;gap:0.5rem;">
                        <span style="font-weight:600;font-size:0.95rem;color:var(--bw-text);">{f.category} · {f.title}</span>
                        <span class="bw-subtle" style="font-weight:600;">{status_pill}</span>
                    </div>
                    <div class="bw-muted" style="margin-top:0.25rem;font-size:0.9rem;">{f.detail}</div>
                    {ev_line}
                </div>
                """
            ),
            unsafe_allow_html=True,
        )

    ev_c1, ev_c2 = st.columns(2)
    with ev_c1:
        with st.container(border=True):
            st.markdown('<div class="bw-eyebrow">Supporting Evidence</div>', unsafe_allow_html=True)
            if res.supporting_evidence:
                for item in res.supporting_evidence:
                    st.markdown(f"- {item}")
            else:
                st.caption("Limited verified figures available on this bill.")
    with ev_c2:
        with st.container(border=True):
            st.markdown('<div class="bw-eyebrow">Remaining Uncertainties</div>', unsafe_allow_html=True)
            if res.missing_evidence:
                for m in res.missing_evidence:
                    st.markdown(f"- {m}")
            else:
                st.caption("All primary readings, previous history, and tariff schedules were verified.")

    st.markdown("<hr>", unsafe_allow_html=True)

    # ------------------------------------------------------------------
    # SECTION E — GEMINI EXPLANATION + ASK YOUR BILL ASSISTANT
    # ------------------------------------------------------------------
    st.markdown('<div class="bw-eyebrow">Section E</div>', unsafe_allow_html=True)
    st.markdown('<h2 class="bw-h2">Plain-Language Gemini Explanation</h2>', unsafe_allow_html=True)

    if not res.ai_explanation:
        if res.ai_explanation_error:
            render_callout(f"Gemini notice: {res.ai_explanation_error}", kind="warn")
        if st.button(
            "Generate Plain-Language Explanation with Gemini",
            type="primary",
            key=f"btn_gen_exp_{rec.bill_id}",
        ):
            with st.spinner("Generating plain-language household explanation..."):
                populate_ai_explanation_and_checklist(res)
            st.rerun()
    else:
        parsed_sections = parse_explanation_sections(res.ai_explanation)
        # Render structured 2-column grid of readable explanation cards
        for idx in range(0, len(parsed_sections), 2):
            pair = parsed_sections[idx : idx + 2]
            cols = st.columns(len(pair))
            for col, (heading, body) in zip(cols, pair):
                safe_body = re.sub(
                    r"\*\*(.+?)\*\*",
                    r"<strong>\1</strong>",
                    html.escape(body),
                ).replace("\n", "<br>")
                with col:
                    st.markdown(
                        clean_html(
                            f"""
                            <div class="bw-card" style="min-height:135px;margin-bottom:0.75rem;">
                                <div style="font-weight:600;font-size:0.96rem;color:var(--bw-primary);margin-bottom:0.35rem;">
                                    {html.escape(heading)}
                                </div>
                                <div class="bw-muted" style="font-size:0.91rem;">{safe_body}</div>
                            </div>
                            """
                        ),
                        unsafe_allow_html=True,
                    )

    # Ask Your Bill Conversational Assistant
    st.markdown("<div style='height:0.65rem;'></div>", unsafe_allow_html=True)
    with st.container(border=True):
        st.markdown(
            clean_html(
                """
                <div class="bw-eyebrow">Ask Your Bill · Conversational Assistant</div>
                <div class="bw-subtle" style="margin-bottom:0.6rem;">
                    Ask any follow-up question in plain English (for example: “Why did crossing 200 units raise my rate?” or “Should I request a meter check?”).
                </div>
                """
            ),
            unsafe_allow_html=True,
        )
        for msg in rec.chat_history:
            role_lbl = "You" if msg["role"] == "user" else "BillWise AI"
            bg_var = "var(--bw-surface)" if msg["role"] == "user" else "var(--bw-ok-bg)"
            st.markdown(
                clean_html(
                    f"""
                    <div style="background:{bg_var};border:1px solid var(--bw-border);border-radius:8px;padding:0.65rem 0.9rem;margin-bottom:0.45rem;font-size:0.9rem;">
                        <strong>{role_lbl}:</strong> {msg['content']}
                    </div>
                    """
                ),
                unsafe_allow_html=True,
            )

        q_col, btn_q_col = st.columns([3.6, 0.95])
        with q_col:
            user_q = st.text_input(
                "Ask a question about this bill",
                placeholder="Type your question here...",
                key=f"ask_input_{rec.bill_id}",
                label_visibility="collapsed",
            )
        with btn_q_col:
            if st.button("Ask Gemini", type="primary", use_container_width=True, key=f"btn_ask_{rec.bill_id}"):
                if user_q.strip():
                    with st.spinner("Checking your verified bill figures..."):
                        ans, q_err = ask_your_bill(user_q, rec.chat_history, b, res)
                    if q_err:
                        render_callout(q_err, kind="err")
                    elif ans:
                        rec.chat_history.append({"role": "user", "content": user_q.strip()})
                        rec.chat_history.append({"role": "assistant", "content": ans})
                        st.rerun()

    st.markdown("<hr>", unsafe_allow_html=True)

    # ------------------------------------------------------------------
    # SECTION F — EVIDENCE, OFFICIAL DIRECTORY, MAPS LOCATOR & COMPLAINT LETTER
    # ------------------------------------------------------------------
    st.markdown('<div class="bw-eyebrow">Section F</div>', unsafe_allow_html=True)
    st.markdown('<h2 class="bw-h2">Evidence, Official Grievance Channels & Action Tools</h2>', unsafe_allow_html=True)

    chk_col, dir_col = st.columns([1.05, 1.25])

    with chk_col:
        with st.container(border=True):
            st.markdown('<div class="bw-eyebrow">Recommended Checklist</div>', unsafe_allow_html=True)
            for item in res.document_checklist:
                st.markdown(
                    clean_html(
                        f"""
                        <div style="padding:0.5rem 0;border-bottom:1px solid var(--bw-border);">
                            <div style="font-weight:600;font-size:0.9rem;color:var(--bw-text);">{item['item']}</div>
                            <div style="font-size:0.75rem;color:var(--bw-primary);font-weight:600;">{item['category']}</div>
                            <div class="bw-subtle" style="margin-top:0.15rem;">{item['description']}</div>
                        </div>
                        """
                    ),
                    unsafe_allow_html=True,
                )

    with dir_col:
        with st.container(border=True):
            st.markdown(
                '<div class="bw-eyebrow">Official Consumer Authorities & Office Locator</div>',
                unsafe_allow_html=True,
            )
            default_loc = (
                rec.context.state_or_region
                if (rec.context and rec.context.state_or_region)
                else ""
            )
            loc_query = st.text_input(
                "Your locality or PIN code (for office & route lookup)",
                value=default_loc,
                placeholder="e.g. Erragadda, Hyderabad or 506001",
                key=f"loc_search_{rec.bill_id}",
            )
            office_data = locate_complaint_offices(b.utility_provider, loc_query)

            if office_data["verified_authorities"]:
                for auth in office_data["verified_authorities"]:
                    st.markdown(
                        clean_html(
                            f"""
                            <div class="bw-surface-card" style="padding:0.8rem 1rem;margin-bottom:0.55rem;">
                                <div style="font-size:0.74rem;font-weight:600;color:var(--bw-primary);">{auth['category']} · Verified {auth['verified_on']}</div>
                                <div style="font-weight:600;font-size:0.92rem;margin-top:0.1rem;">{auth['authority_name']}</div>
                                <div class="bw-subtle" style="margin-top:0.15rem;">{auth['contact']}</div>
                                <div style="margin-top:0.4rem;font-size:0.82rem;display:flex;gap:1rem;">
                                    <a href="{auth['source_url']}" target="_blank" style="color:var(--bw-primary);font-weight:600;text-decoration:none;">Official Portal ↗</a>
                                    <a href="{auth['maps_directions_url']}" target="_blank" style="color:var(--bw-primary);font-weight:600;text-decoration:none;">Open on Google Maps ↗</a>
                                </div>
                            </div>
                            """
                        ),
                        unsafe_allow_html=True,
                    )
            else:
                st.caption(
                    f"No pre-verified public grievance directory stored for '{b.utility_provider or 'this provider'}'. "
                    "Check the customer care phone number and portal printed on your original invoice."
                )

            if office_data.get("local_csc_maps_url"):
                st.markdown(
                    clean_html(
                        f"""
                        <div style="margin:0.45rem 0;">
                            <a href="{office_data['local_csc_maps_url']}" target="_blank" style="color:var(--bw-primary);font-weight:600;font-size:0.85rem;text-decoration:none;">
                                Search nearby Customer Service Centres on Google Maps ↗
                            </a>
                        </div>
                        """
                    ),
                    unsafe_allow_html=True,
                )

            tg_code = match_telangana_provider(b.utility_provider)
            if tg_code:
                tg_info = get_telangana_provider_info(tg_code) or {}
                with st.expander(f"Official {tg_code} Step-by-Step Dispute Procedure"):
                    for step_txt in tg_info.get("complaint_procedure", []):
                        st.markdown(step_txt)

    # Formal Complaint Letter Generator & Email Draft Launcher
    st.markdown("<div style='height:0.65rem;'></div>", unsafe_allow_html=True)
    with st.expander("Draft Formal Billing Review Letter & Open in Email", expanded=False):
        st.caption(
            "BillWise AI never submits complaints automatically. Draft your letter with Gemini, "
            "fill in your account placeholders, and open it in your email client when ready."
        )
        if st.button(
            "Draft Formal Review Letter with Gemini",
            type="primary",
            key=f"btn_draft_letter_{rec.bill_id}",
        ):
            with st.spinner("Drafting respectful, evidence-based review request..."):
                letter, l_err = generate_complaint_letter(b, res)
            if l_err:
                render_callout(l_err, kind="err")
            else:
                rec.complaint_letter = letter
                st.rerun()

        draft_body = st.text_area(
            "Review & edit letter text (fill in [Consumer Name] and [Service / USC Number])",
            value=rec.complaint_letter or "",
            height=210,
            placeholder="Click 'Draft Formal Review Letter with Gemini' above or write your message here...",
            key=f"letter_area_{rec.bill_id}",
        )
        rec.complaint_letter = draft_body

        em_c1, em_c2 = st.columns(2)
        default_recipient = (
            "customerservice@tgsouthernpower.org"
            if match_telangana_provider(b.utility_provider) == "TGSPDCL"
            else ""
        )
        with em_c1:
            to_addr = st.text_input(
                "Recipient email",
                value=default_recipient,
                placeholder="utility-support@example.com or your own email",
                key=f"email_to_{rec.bill_id}",
            )
        with em_c2:
            subj = st.text_input(
                "Email subject",
                value=f"Billing Review Request — {b.utility_provider or b.utility_type} ({rec.billing_month})",
                key=f"email_subj_{rec.bill_id}",
            )

        mailto_href = build_mailto_link(to_addr, subj, draft_body)
        st.markdown(
            clean_html(
                f"""
                <div style="margin-top:0.35rem;">
                    <a href="{mailto_href}" style="display:inline-flex;align-items:center;justify-content:center;padding:0.5rem 1.2rem;min-height:2.45rem;border-radius:8px;border:1px solid var(--bw-border);background:var(--bw-surface);color:var(--bw-text);text-decoration:none;font-size:0.9rem;font-weight:500;">
                        Open Draft in My Email App ↗
                    </a>
                </div>
                """
            ),
            unsafe_allow_html=True,
        )

    st.markdown("<hr>", unsafe_allow_html=True)

    # ------------------------------------------------------------------
    # SECTION G — LET GEMINI ROAST YOUR BILL (Playful, Separated Feature)
    # ------------------------------------------------------------------
    st.markdown('<div class="bw-eyebrow">Section G · Just for Fun (Separate from Formal Analysis)</div>', unsafe_allow_html=True)
    with st.container(border=True):
        r_left, r_right = st.columns([2.8, 1.15])
        with r_left:
            st.markdown(
                clean_html(
                    """
                    <h2 class="bw-h2" style="margin-bottom:0.25rem !important;">LET GEMINI ROAST YOUR BILL</h2>
                    <p class="bw-muted" style="margin:0;">
                        Need a laugh after looking at utility numbers? Let Gemini deliver a good-natured,
                        respectful roast of this month's figures—strictly separate from your formal report.
                    </p>
                    """
                ),
                unsafe_allow_html=True,
            )
        with r_right:
            st.markdown("<div style='height:0.35rem;'></div>", unsafe_allow_html=True)
            roast_btn_lbl = "Roast It Again" if rec.roast_text else "Let Gemini Roast My Bill"
            if st.button(
                roast_btn_lbl,
                type="primary",
                use_container_width=True,
                key=f"btn_roast_{rec.bill_id}",
            ):
                with st.spinner("Warming up the comedy meter..."):
                    roast_out, roast_err = generate_bill_roast(b, res, rec.previous_bill)
                if roast_err:
                    render_callout(roast_err, kind="err")
                else:
                    rec.roast_text = roast_out
                    st.rerun()

        if rec.roast_text:
            st.markdown("<div style='height:0.75rem;'></div>", unsafe_allow_html=True)
            st.markdown(
                clean_html(
                    """
                    <div class="bw-eyebrow" style="color:var(--bw-warn);">The Verdict from the Comedy Desk</div>
                    """
                ),
                unsafe_allow_html=True,
            )
            st.markdown(rec.roast_text)
