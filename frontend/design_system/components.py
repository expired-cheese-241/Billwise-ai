"""Reusable UI components for BillWise AI design system."""

import base64
from pathlib import Path
from typing import Optional

import streamlit as st

from frontend.design_system.tokens import LIGHT_TOKENS, get_theme_tokens

ASSETS_DIR = Path(__file__).resolve().parent.parent.parent / "assets"
LOGO_EXTENSIONS = {".png", ".svg", ".webp", ".jpg", ".jpeg"}


def clean_html(raw: str) -> str:
    """Strip leading per-line indentation so Markdown never treats HTML as a code block."""
    return "\n".join(line.strip() for line in raw.splitlines() if line.strip())


def _find_custom_logo_data_uri() -> Optional[str]:
    """Scan assets/ for the user's logo image and return a base64 data URI if present."""
    if not ASSETS_DIR.exists():
        return None

    # Prefer filenames starting with 'logo' first, then any image in assets/
    candidates = sorted(
        [p for p in ASSETS_DIR.iterdir() if p.is_file() and p.suffix.lower() in LOGO_EXTENSIONS],
        key=lambda p: (0 if "logo" in p.stem.lower() else 1, p.name.lower()),
    )
    if not candidates:
        return None

    logo_path = candidates[0]
    mime_map = {
        ".png": "image/png",
        ".svg": "image/svg+xml",
        ".webp": "image/webp",
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
    }
    mime = mime_map.get(logo_path.suffix.lower(), "image/png")
    encoded = base64.b64encode(logo_path.read_bytes()).decode("ascii")
    return f"data:{mime};base64,{encoded}"


def brand_logo_html(size_px: int = 34, show_tagline: bool = False) -> str:
    """Render the BillWise AI brand mark (custom logo from assets/ or geometric fallback)."""
    uri = _find_custom_logo_data_uri()
    if uri:
        mark_html = (
            f'<img src="{uri}" alt="BillWise AI logo" '
            f'style="height:{size_px}px;width:auto;object-fit:contain;display:block;" />'
        )
    else:
        # Clean minimalist architectural leaf-ledger geometric SVG mark in Primary Olive
        mark_html = f"""
        <svg width="{size_px}" height="{size_px}" viewBox="0 0 36 36" fill="none" xmlns="http://www.w3.org/2000/svg" aria-hidden="true">
            <rect x="1" y="1" width="34" height="34" rx="7" fill="var(--bw-primary)" />
            <path d="M11 24.5V11.5H18.5C21.5 11.5 23.5 13.1 23.5 15.5C23.5 17.2 22.3 18.4 20.8 18.8C22.8 19.2 24.2 20.6 24.2 22.6C24.2 25.2 21.9 26.5 18.6 26.5H11V24.5Z" stroke="var(--bw-on-primary)" stroke-width="1.8" stroke-linejoin="round"/>
            <path d="M11 18.5H19.5" stroke="var(--bw-on-primary)" stroke-width="1.8"/>
        </svg>
        """

    tagline_html = (
        '<div style="font-size:0.78rem;color:var(--bw-text-muted);margin-top:0.1rem;">'
        "Household Utility Clarity</div>"
        if show_tagline
        else ""
    )

    return clean_html(
        f"""
        <div style="display:inline-flex;align-items:center;gap:0.7rem;">
            {mark_html}
            <div>
                <div style="font-size:1.15rem;font-weight:600;letter-spacing:-0.015em;color:var(--bw-text);line-height:1.15;">
                    BillWise <span style="color:var(--bw-primary);">AI</span>
                </div>
                {tagline_html}
            </div>
        </div>
        """
    )


def render_verdict_badge_html(verdict: str) -> str:
    """Return harmonized earthy badge HTML for backend verdict strings."""
    v = (verdict or "").upper()
    if "CORRECT" in v:
        cls, label = "bw-badge-ok", "Likely Correct"
    elif "ERROR" in v or "DISCREPANCY" in v:
        cls, label = "bw-badge-err", "Possible Discrepancy"
    elif "VERIFICATION" in v:
        cls, label = "bw-badge-warn", "Needs Verification"
    else:
        cls, label = "bw-badge-neutral", verdict or "Pending"
    return f'<span class="bw-badge {cls}">{label}</span>'


def render_kpi_card(
    label: str,
    value: str,
    subtext: str = "",
    badge_html: str = "",
) -> None:
    """Render a consistent financial metric card with tabular numerals."""
    st.markdown(
        clean_html(
            f"""
            <div class="bw-card bw-card-interactive" style="min-height:142px;display:flex;flex-direction:column;justify-content:space-between;">
                <div style="display:flex;justify-content:space-between;align-items:center;gap:0.35rem;margin-bottom:0.35rem;">
                    <span style="font-size:0.74rem;font-weight:600;text-transform:uppercase;letter-spacing:0.06em;color:var(--bw-text-muted);">{label}</span>
                    {badge_html}
                </div>
                <div class="bw-num" style="font-size:1.42rem;font-weight:600;color:var(--bw-text);line-height:1.2;white-space:nowrap;">{value}</div>
                <div style="font-size:0.81rem;color:var(--bw-text-muted);margin-top:0.3rem;">{subtext}</div>
            </div>
            """
        ),
        unsafe_allow_html=True,
    )


def render_callout(message: str, kind: str = "neutral") -> None:
    """Render a subtle design-system alert/callout ('neutral', 'ok', 'warn', 'err')."""
    cls_map = {
        "ok": "bw-callout bw-callout-ok",
        "warn": "bw-callout bw-callout-warn",
        "err": "bw-callout bw-callout-err",
    }
    cls = cls_map.get(kind, "bw-callout")
    st.markdown(f'<div class="{cls}">{message}</div>', unsafe_allow_html=True)


def render_empty_state(title: str, description: str) -> None:
    """Render a calm, understated empty state card."""
    st.markdown(
        clean_html(
            f"""
            <div class="bw-card" style="text-align:center;padding:2.4rem 1.8rem;">
                <div style="font-size:1.05rem;font-weight:600;color:var(--bw-text);margin-bottom:0.35rem;">{title}</div>
                <div class="bw-muted" style="max-width:460px;margin:0 auto;">{description}</div>
            </div>
            """
        ),
        unsafe_allow_html=True,
    )


def render_top_navbar() -> None:
    """Render the shared horizontal top navigation bar with Bills & Profile/Settings dropdowns."""
    from frontend.state import BillRecord, logout_user, navigate_to

    active = st.session_state.get("active_screen", "dashboard")
    records = st.session_state.get("bill_records", [])
    profile = st.session_state.get("user_profile", {})
    theme_mode = st.session_state.get("theme_mode", "light")
    user_name = profile.get("name") or "Household"
    short_name = user_name if len(user_name) <= 16 else user_name[:14] + "…"

    col_brand, col_dash, col_upload, col_bills, col_profile = st.columns(
        [2.35, 0.95, 1.05, 1.05, 1.35]
    )

    with col_brand:
        st.markdown(
            f'<div style="padding-top:0.2rem;">{brand_logo_html(size_px=34, show_tagline=False)}</div>',
            unsafe_allow_html=True,
        )

    with col_dash:
        if st.button(
            "Dashboard",
            type="primary" if active == "dashboard" else "secondary",
            use_container_width=True,
            key="nav_btn_dashboard",
        ):
            navigate_to("dashboard")
            st.rerun()

    with col_upload:
        if st.button(
            "Upload Bill",
            type="primary" if active == "upload" else "secondary",
            use_container_width=True,
            key="nav_btn_upload",
        ):
            navigate_to("upload")
            st.rerun()

    with col_bills:
        bills_label = f"Bills ({len(records)})" if records else "Bills"
        with st.popover(bills_label, use_container_width=True):
            st.markdown(
                clean_html(
                    """
                    <div class="bw-eyebrow" style="margin-bottom:0.45rem;">Household Bills</div>
                    """
                ),
                unsafe_allow_html=True,
            )
            if not records:
                st.caption("No bills uploaded yet.")
            else:
                for rec in records[:6]:
                    assert isinstance(rec, BillRecord)
                    amt_val = rec.current_bill.total_amount_payable
                    amt_str = (
                        f"{rec.current_bill.currency} {amt_val:,.2f}"
                        if amt_val is not None
                        else "Amount N/A"
                    )
                    verdict_short = (
                        "Likely Correct"
                        if "CORRECT" in rec.result.verdict
                        else "Possible Discrepancy"
                        if "ERROR" in rec.result.verdict
                        else "Needs Verification"
                    )
                    demo_tag = " · Demo" if rec.is_demo else ""
                    st.markdown(
                        clean_html(
                            f"""
                            <div style="font-size:0.78rem;color:var(--bw-text-muted);margin-top:0.35rem;">
                                {rec.current_bill.utility_type} · {rec.billing_month}{demo_tag} · <strong>{verdict_short}</strong>
                            </div>
                            """
                        ),
                        unsafe_allow_html=True,
                    )
                    if st.button(
                        f"{rec.current_bill.utility_provider or rec.title} — {amt_str}",
                        key=f"nav_bill_item_{rec.bill_id}",
                        use_container_width=True,
                    ):
                        navigate_to("detail", bill_id=rec.bill_id)
                        st.rerun()

            st.markdown("<hr style='margin:0.65rem 0 !important;'>", unsafe_allow_html=True)
            if st.button(
                "View All Bills Directory",
                type="primary" if active == "bills" else "secondary",
                use_container_width=True,
                key="nav_btn_all_bills",
            ):
                navigate_to("bills")
                st.rerun()

    with col_profile:
        with st.popover(short_name, use_container_width=True):
            st.markdown(
                clean_html(
                    f"""
                    <div style="padding-bottom:0.55rem;border-bottom:1px solid var(--bw-border);margin-bottom:0.65rem;">
                        <div style="font-weight:600;font-size:0.92rem;color:var(--bw-text);">{user_name}</div>
                        <div class="bw-subtle">{profile.get('email', '')}</div>
                    </div>
                    """
                ),
                unsafe_allow_html=True,
            )

            if st.button("My Profile", use_container_width=True, key="nav_prof_overview"):
                navigate_to("settings", settings_tab="profile")
                st.rerun()
            if st.button("Change Email", use_container_width=True, key="nav_prof_email"):
                navigate_to("settings", settings_tab="email")
                st.rerun()
            if st.button("Change Password", use_container_width=True, key="nav_prof_pw"):
                navigate_to("settings", settings_tab="password")
                st.rerun()

            st.markdown(
                '<div class="bw-eyebrow" style="margin:0.7rem 0 0.35rem 0;">Theme Settings</div>',
                unsafe_allow_html=True,
            )
            t_c1, t_c2 = st.columns(2)
            with t_c1:
                if st.button(
                    "Light",
                    type="primary" if theme_mode == "light" else "secondary",
                    use_container_width=True,
                    key="nav_theme_light",
                ):
                    st.session_state["theme_mode"] = "light"
                    st.rerun()
            with t_c2:
                if st.button(
                    "Dark",
                    type="primary" if theme_mode == "dark" else "secondary",
                    use_container_width=True,
                    key="nav_theme_dark",
                ):
                    st.session_state["theme_mode"] = "dark"
                    st.rerun()

            st.markdown("<hr style='margin:0.65rem 0 !important;'>", unsafe_allow_html=True)
            if st.button("Logout", use_container_width=True, key="nav_prof_logout"):
                logout_user()
                st.rerun()

    st.markdown(
        '<div style="border-bottom:1px solid var(--bw-border);margin:0.65rem 0 1.35rem 0;"></div>',
        unsafe_allow_html=True,
    )


def render_design_system_showcase(theme_mode: str = "light") -> None:
    """Collapsible live specimen sheet for Phase 3 design system verification."""
    tokens = get_theme_tokens(theme_mode)
    with st.expander("Design System Foundation & Component Specimen (Phase 3 Review)", expanded=False):
        st.markdown('<div class="bw-eyebrow">Colour Tokens</div>', unsafe_allow_html=True)
        swatches = [
            ("Primary Olive", LIGHT_TOKENS["primary"]),
            ("Secondary Sage", LIGHT_TOKENS["secondary"]),
            ("Warm Background", LIGHT_TOKENS["bg"]),
            ("Card Background", LIGHT_TOKENS["card"]),
            ("Deep Moss Text", LIGHT_TOKENS["text"]),
        ]
        cols = st.columns(5)
        for col, (name, hex_val) in zip(cols, swatches):
            text_col = "#F8F7F0" if hex_val in {"#667044", "#353A2B", "#89936B"} else "#353A2B"
            with col:
                st.markdown(
                    f"""
                    <div style="background:{hex_val};color:{text_col};border:1px solid {tokens['border']};
                                border-radius:8px;padding:0.85rem;font-size:0.8rem;">
                        <div style="font-weight:600;">{name}</div>
                        <div class="bw-num" style="opacity:0.9;margin-top:0.2rem;">{hex_val}</div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )

        st.markdown("<br>", unsafe_allow_html=True)
        c_left, c_right = st.columns(2)
        with c_left:
            st.markdown('<div class="bw-eyebrow">Typography (Aptos Hierarchy)</div>', unsafe_allow_html=True)
            st.markdown(
                """
                <div class="bw-card">
                    <div class="bw-h1">Heading 1 — 1.85rem Semibold</div>
                    <div class="bw-h2">Heading 2 — 1.32rem Semibold</div>
                    <div class="bw-h3">Heading 3 — 1.05rem Semibold</div>
                    <p class="bw-muted" style="margin:0.4rem 0;">Body text in Aptos at 0.94rem with 1.58 line-height for effortless household reading.</p>
                    <div class="bw-num" style="font-weight:600;">Tabular numerals: $132.19 vs $58.97 (+124.2%)</div>
                </div>
                """,
                unsafe_allow_html=True,
            )
        with c_right:
            st.markdown('<div class="bw-eyebrow">Semantic Verdict Badges</div>', unsafe_allow_html=True)
            st.markdown(
                f"""
                <div class="bw-card">
                    <div style="display:flex;flex-wrap:wrap;gap:0.5rem;margin-bottom:0.85rem;">
                        {render_verdict_badge_html("LIKELY CORRECT")}
                        {render_verdict_badge_html("NEEDS VERIFICATION")}
                        {render_verdict_badge_html("POSSIBLE BILLING ERROR")}
                    </div>
                    <div class="bw-subtle">
                        Harmonised earthy olive, warm ochre, and muted terracotta tones keep alerts clear without harsh neon colours.
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )
