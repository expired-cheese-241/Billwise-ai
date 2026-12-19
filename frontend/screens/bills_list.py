"""Screen 4 — Bills Listing & Directory for BillWise AI.

Displays all household bills in a calm, organized ledger layout with:
- Real-time search across provider, billing period, and notes.
- Filtering by utility type, investigation status, and uploaded vs. demo source.
- Sorting by recency, bill amount, consumption, or percentage change.
- Clean empty states, individual bill deletion, and one-click navigation to
  each bill's Individual Detail Page.
"""

from typing import List

import streamlit as st

from frontend.design_system.components import (
    clean_html,
    render_empty_state,
    render_verdict_badge_html,
)
from frontend.state import (
    BillRecord,
    ensure_demo_bills_loaded,
    navigate_to,
    remove_bill_record,
)


def _format_period_range(rec: BillRecord) -> str:
    b = rec.current_bill
    if b.billing_period_start and b.billing_period_end:
        return f"{b.billing_period_start} to {b.billing_period_end}"
    return rec.billing_month


def _matches_status_filter(verdict: str, status_choice: str) -> bool:
    if status_choice == "All Statuses":
        return True
    v = (verdict or "").upper()
    if status_choice == "Possible Discrepancy":
        return "ERROR" in v or "DISCREPANCY" in v
    if status_choice == "Needs Verification":
        return "VERIFICATION" in v
    if status_choice == "Likely Correct":
        return "CORRECT" in v
    return True


def render_bills_list_screen() -> None:
    """Render Screen 4: Bills Directory with search, filters, sorting, and empty states."""
    records: List[BillRecord] = st.session_state.get("bill_records", [])

    # Header bar
    hdr_l, hdr_r1, hdr_r2 = st.columns([3.0, 0.95, 1.15])
    with hdr_l:
        st.markdown(
            clean_html(
                f"""
                <div class="bw-eyebrow">Household Ledger · {len(records)} {'Bill' if len(records) == 1 else 'Bills'}</div>
                <h1 class="bw-h1">All Utility Bills</h1>
                <p class="bw-muted" style="margin:0;">
                    Search, filter, and compare your uploaded bills and demonstration scenarios.
                    Select any bill to inspect its full investigation report.
                </p>
                """
            ),
            unsafe_allow_html=True,
        )
    with hdr_r1:
        st.markdown("<div style='height:0.65rem;'></div>", unsafe_allow_html=True)
        if st.button("← Dashboard", use_container_width=True, key="bills_back_dash"):
            navigate_to("dashboard")
            st.rerun()
    with hdr_r2:
        st.markdown("<div style='height:0.65rem;'></div>", unsafe_allow_html=True)
        if st.button("+ Upload Bill", type="primary", use_container_width=True, key="bills_top_upload"):
            navigate_to("upload")
            st.rerun()

    st.markdown("<div style='height:1rem;'></div>", unsafe_allow_html=True)

    # Empty workspace state (no bills at all)
    if not records:
        render_empty_state(
            "Your bills directory is empty",
            "Upload your current electricity or water bill to verify its charges, or load the demonstration bills to explore.",
        )
        e1, e2, _ = st.columns([1.2, 1.3, 2.0])
        with e1:
            if st.button("Upload First Bill", type="primary", use_container_width=True, key="bills_empty_up"):
                navigate_to("upload")
                st.rerun()
        with e2:
            if st.button("Load Demo Bills", type="secondary", use_container_width=True, key="bills_empty_demo"):
                ensure_demo_bills_loaded()
                st.rerun()
        return

    # Search, Filter & Sort Toolbar
    with st.container(border=True):
        f1, f2, f3, f4, f5 = st.columns([1.55, 0.95, 1.15, 1.0, 1.15])
        with f1:
            query = st.text_input(
                "Search bills",
                placeholder="Provider, month, category...",
                key="bills_search_q",
            )
        with f2:
            util_filter = st.selectbox(
                "Utility type",
                ["All Utilities", "Electricity", "Water"],
                key="bills_filter_util",
            )
        with f3:
            status_filter = st.selectbox(
                "Investigation status",
                ["All Statuses", "Possible Discrepancy", "Needs Verification", "Likely Correct"],
                key="bills_filter_status",
            )
        with f4:
            source_filter = st.selectbox(
                "Source",
                ["All Records", "Uploaded Only", "Demo Only"],
                key="bills_filter_source",
            )
        with f5:
            sort_choice = st.selectbox(
                "Sort by",
                [
                    "Most Recent",
                    "Highest Bill Amount",
                    "Highest Consumption",
                    "Largest % Increase",
                ],
                key="bills_sort_order",
            )

    # Apply filters
    q_low = query.strip().lower()
    filtered: List[BillRecord] = []
    for rec in records:
        b = rec.current_bill
        if util_filter != "All Utilities" and b.utility_type != util_filter:
            continue
        if not _matches_status_filter(rec.result.verdict, status_filter):
            continue
        if source_filter == "Uploaded Only" and rec.is_demo:
            continue
        if source_filter == "Demo Only" and not rec.is_demo:
            continue
        if q_low:
            haystack = " ".join(
                filter(
                    None,
                    [
                        rec.title,
                        rec.billing_month,
                        b.utility_provider,
                        b.consumer_category,
                        b.utility_type,
                        b.billing_period_start,
                        b.billing_period_end,
                    ],
                )
            ).lower()
            if q_low not in haystack:
                continue
        filtered.append(rec)

    # Apply sorting
    if sort_choice == "Highest Bill Amount":
        filtered.sort(
            key=lambda r: float(r.current_bill.total_amount_payable or -1.0),
            reverse=True,
        )
    elif sort_choice == "Highest Consumption":
        filtered.sort(
            key=lambda r: float(r.current_bill.consumption or -1.0),
            reverse=True,
        )
    elif sort_choice == "Largest % Increase":
        filtered.sort(
            key=lambda r: float(
                r.result.amount_pct_change if r.result.amount_pct_change is not None else -9999.0
            ),
            reverse=True,
        )

    st.markdown(
        clean_html(
            f"""
            <div class="bw-subtle" style="margin:0.65rem 0 0.75rem 0;">
                Showing <strong class="bw-num">{len(filtered)}</strong> of <strong class="bw-num">{len(records)}</strong> bills
            </div>
            """
        ),
        unsafe_allow_html=True,
    )

    if not filtered:
        render_empty_state(
            "No matching bills found",
            "Try clearing your search text or broadening the utility, status, or source filters above.",
        )
        return

    # Ledger Rows
    for rec in filtered:
        b = rec.current_bill
        res = rec.result
        period_str = _format_period_range(rec)
        amt_str = (
            f"{res.currency} {res.curr_amount:,.2f}"
            if res.curr_amount is not None
            else "Unavailable"
        )
        cons_str = (
            f"{res.curr_consumption:,.1f} {res.unit}"
            if res.curr_consumption is not None
            else "Unavailable"
        )
        pct_str = (
            f"{res.amount_pct_change:+.1f}% vs prior"
            if res.amount_pct_change is not None
            else "Single cycle"
        )
        demo_badge = (
            '<span class="bw-badge bw-badge-neutral">Demo Data</span>'
            if rec.is_demo
            else '<span class="bw-badge bw-badge-ok">Uploaded</span>'
        )

        with st.container(border=True):
            c_info, c_metrics, c_status, c_actions = st.columns([2.25, 1.55, 1.25, 1.15])

            with c_info:
                st.markdown(
                    clean_html(
                        f"""
                        <div style="display:flex;align-items:center;flex-wrap:wrap;gap:0.45rem;margin-bottom:0.25rem;">
                            <span style="font-weight:600;font-size:1rem;color:var(--bw-text);">
                                {b.utility_provider or rec.title}
                            </span>
                            {demo_badge}
                        </div>
                        <div class="bw-subtle">
                            <strong>{b.utility_type}</strong> · {b.consumer_category or 'Standard Category'}
                        </div>
                        <div class="bw-subtle" style="margin-top:0.15rem;">
                            Billing Period: <span class="bw-num">{period_str}</span> ({b.billing_days or '—'} days)
                        </div>
                        """
                    ),
                    unsafe_allow_html=True,
                )

            with c_metrics:
                st.markdown(
                    clean_html(
                        f"""
                        <div style="font-size:0.74rem;font-weight:600;text-transform:uppercase;letter-spacing:0.06em;color:var(--bw-text-muted);">
                            Total & Consumption
                        </div>
                        <div class="bw-num" style="font-size:1.22rem;font-weight:600;color:var(--bw-text);margin-top:0.15rem;">
                            {amt_str}
                        </div>
                        <div class="bw-subtle bw-num">
                            {cons_str} · {pct_str}
                        </div>
                        """
                    ),
                    unsafe_allow_html=True,
                )

            with c_status:
                st.markdown(
                    clean_html(
                        f"""
                        <div style="font-size:0.74rem;font-weight:600;text-transform:uppercase;letter-spacing:0.06em;color:var(--bw-text-muted);margin-bottom:0.3rem;">
                            Investigation Status
                        </div>
                        <div>{render_verdict_badge_html(res.verdict)}</div>
                        <div class="bw-subtle" style="margin-top:0.3rem;">
                            Uploaded: <span class="bw-num">{rec.upload_date}</span>
                        </div>
                        """
                    ),
                    unsafe_allow_html=True,
                )

            with c_actions:
                if st.button(
                    "View Details",
                    type="primary",
                    use_container_width=True,
                    key=f"list_open_{rec.bill_id}",
                ):
                    navigate_to("detail", bill_id=rec.bill_id)
                    st.rerun()
                if st.button(
                    "Delete",
                    type="secondary",
                    use_container_width=True,
                    key=f"list_del_{rec.bill_id}",
                ):
                    remove_bill_record(rec.bill_id)
                    st.rerun()
