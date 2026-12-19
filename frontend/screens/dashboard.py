"""Screen 2 — Main Dashboard for BillWise AI.

Features:
- Family photography hero carousel (auto-advancing right-to-left slide with
  manual controls, approved verbatim quotes, and gentle hover zoom).
- Personalized welcome strip with prominent Upload Bill CTA.
- Real backend KPI overview cards (Latest Bill, Previous Bill, Monthly Change,
  Consumption Summary) with clear Demonstration Data labelling.
- Recent Bills list & Important Alerts / Recent Investigation Activity panel.
"""

import json
from typing import List

import streamlit as st
import streamlit.components.v1 as components

from frontend.design_system.components import (
    clean_html,
    render_callout,
    render_empty_state,
    render_kpi_card,
    render_verdict_badge_html,
)
from frontend.design_system.tokens import (
    APPROVED_CAROUSEL_SLIDES,
    FONT_STACK,
    get_theme_tokens,
)
from frontend.state import BillRecord, ensure_demo_bills_loaded, navigate_to


def _render_family_hero_carousel(theme_mode: str = "light") -> None:
    """Render smooth right-to-left sliding family photography carousel."""
    t = get_theme_tokens(theme_mode)
    slides_json = json.dumps(APPROVED_CAROUSEL_SLIDES)

    slides_markup = []
    for idx, slide in enumerate(APPROVED_CAROUSEL_SLIDES):
        slides_markup.append(
            f"""
            <div class="bw-slide" aria-label="Slide {idx + 1} of {len(APPROVED_CAROUSEL_SLIDES)}">
                <div class="bw-slide-copy">
                    <div class="bw-pill">Household Stories · 0{idx + 1} / 0{len(APPROVED_CAROUSEL_SLIDES)}</div>
                    <blockquote class="bw-quote">“{slide['quote']}”</blockquote>
                    <p class="bw-desc">{slide['description']}</p>
                    <div class="bw-credit">{slide['credit']}</div>
                </div>
                <div class="bw-slide-media">
                    <img src="{slide['image_url']}" alt="Candid family moment at home" loading="eager" />
                </div>
            </div>
            """
        )

    dots_markup = "".join(
        f'<button class="bw-dot {"active" if i == 0 else ""}" onclick="goToSlide({i})" aria-label="Go to slide {i + 1}"></button>'
        for i in range(len(APPROVED_CAROUSEL_SLIDES))
    )

    carousel_html = f"""
    <!DOCTYPE html>
    <html>
    <head>
        <meta charset="utf-8" />
        <style>
            * {{ box-sizing: border-box; margin: 0; padding: 0; }}
            body {{
                background: transparent;
                font-family: {FONT_STACK};
                color: {t['text']};
                overflow: hidden;
            }}
            .bw-carousel {{
                position: relative;
                width: 100%;
                height: 348px;
                background: {t['card']};
                border: 1px solid {t['border']};
                border-radius: 10px;
                overflow: hidden;
            }}
            .bw-track {{
                display: flex;
                width: 100%;
                height: 100%;
                transition: transform 0.68s cubic-bezier(0.22, 1, 0.36, 1);
                will-change: transform;
            }}
            .bw-slide {{
                min-width: 100%;
                height: 100%;
                display: grid;
                grid-template-columns: 1.05fr 1.15fr;
            }}
            .bw-slide-copy {{
                padding: 2.15rem 2.35rem 3.1rem 2.35rem;
                display: flex;
                flex-direction: column;
                justify-content: center;
                gap: 0.75rem;
            }}
            .bw-pill {{
                display: inline-block;
                align-self: flex-start;
                font-size: 0.72rem;
                font-weight: 600;
                text-transform: uppercase;
                letter-spacing: 0.08em;
                color: {t['primary']};
                background: {t['surface']};
                border: 1px solid {t['border']};
                border-radius: 6px;
                padding: 0.25rem 0.6rem;
            }}
            .bw-quote {{
                font-size: 1.62rem;
                font-weight: 600;
                line-height: 1.25;
                letter-spacing: -0.018em;
                color: {t['text']};
            }}
            .bw-desc {{
                font-size: 0.94rem;
                line-height: 1.55;
                color: {t['text_muted']};
                max-width: 430px;
            }}
            .bw-credit {{
                font-size: 0.74rem;
                color: {t['text_subtle']};
                margin-top: 0.15rem;
            }}
            .bw-slide-media {{
                position: relative;
                width: 100%;
                height: 100%;
                overflow: hidden;
                border-left: 1px solid {t['border']};
            }}
            .bw-slide-media img {{
                width: 100%;
                height: 100%;
                object-fit: cover;
                object-position: center 32%;
                transition: transform 0.55s ease;
                display: block;
            }}
            .bw-carousel:hover .bw-slide-media img {{
                transform: scale(1.028);
            }}
            .bw-controls {{
                position: absolute;
                left: 2.35rem;
                bottom: 1.15rem;
                display: flex;
                align-items: center;
                gap: 0.85rem;
                z-index: 5;
            }}
            .bw-dots {{
                display: flex;
                align-items: center;
                gap: 0.42rem;
            }}
            .bw-dot {{
                width: 8px;
                height: 8px;
                border-radius: 999px;
                border: none;
                background: {t['border_strong']};
                cursor: pointer;
                transition: width 0.25s ease, background-color 0.25s ease;
            }}
            .bw-dot.active {{
                width: 22px;
                background: {t['primary']};
            }}
            .bw-arrows {{
                display: flex;
                gap: 0.35rem;
            }}
            .bw-arrow {{
                width: 28px;
                height: 28px;
                border-radius: 6px;
                border: 1px solid {t['border']};
                background: {t['surface']};
                color: {t['text']};
                font-size: 0.95rem;
                line-height: 1;
                cursor: pointer;
                display: inline-flex;
                align-items: center;
                justify-content: center;
                transition: border-color 0.16s ease, background-color 0.16s ease;
            }}
            .bw-arrow:hover {{
                border-color: {t['primary']};
                background: {t['bg']};
            }}
            @media (max-width: 740px) {{
                .bw-carousel {{ height: 365px; }}
                .bw-slide {{
                    grid-template-columns: 1fr;
                    grid-template-rows: 155px 1fr;
                }}
                .bw-slide-media {{
                    order: -1;
                    border-left: none;
                    border-bottom: 1px solid {t['border']};
                }}
                .bw-slide-copy {{
                    padding: 1rem 1.25rem 2.75rem 1.25rem;
                    gap: 0.4rem;
                }}
                .bw-quote {{ font-size: 1.18rem; }}
                .bw-desc {{ font-size: 0.85rem; }}
                .bw-credit {{ display: none; }}
                .bw-controls {{ left: 1.25rem; bottom: 0.75rem; }}
            }}
            @media (prefers-reduced-motion: reduce) {{
                .bw-track, .bw-slide-media img, .bw-dot {{
                    transition: none !important;
                }}
            }}
        </style>
    </head>
    <body>
        <div class="bw-carousel" id="bwCarousel">
            <div class="bw-track" id="bwTrack">
                {"".join(slides_markup)}
            </div>
            <div class="bw-controls">
                <div class="bw-arrows">
                    <button class="bw-arrow" onclick="prevSlide()" aria-label="Previous slide">‹</button>
                    <button class="bw-arrow" onclick="nextSlide()" aria-label="Next slide">›</button>
                </div>
                <div class="bw-dots" id="bwDots">
                    {dots_markup}
                </div>
            </div>
        </div>
        <script>
            const totalSlides = {len(APPROVED_CAROUSEL_SLIDES)};
            const slidesData = {slides_json};
            let currentIdx = 0;
            let timerId = null;
            const track = document.getElementById('bwTrack');
            const dots = document.querySelectorAll('.bw-dot');
            const container = document.getElementById('bwCarousel');
            const reduceMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;

            function renderSlide() {{
                track.style.transform = `translateX(-${{currentIdx * 100}}%)`;
                dots.forEach((d, idx) => {{
                    d.classList.toggle('active', idx === currentIdx);
                }});
            }}
            function nextSlide() {{
                currentIdx = (currentIdx + 1) % totalSlides;
                renderSlide();
            }}
            function prevSlide() {{
                currentIdx = (currentIdx - 1 + totalSlides) % totalSlides;
                renderSlide();
            }}
            function goToSlide(idx) {{
                currentIdx = idx;
                renderSlide();
                restartTimer();
            }}
            function startTimer() {{
                if (reduceMotion) return;
                stopTimer();
                timerId = setInterval(nextSlide, 5500);
            }}
            function stopTimer() {{
                if (timerId) {{
                    clearInterval(timerId);
                    timerId = null;
                }}
            }}
            function restartTimer() {{
                stopTimer();
                startTimer();
            }}
            container.addEventListener('mouseenter', stopTimer);
            container.addEventListener('mouseleave', startTimer);
            startTimer();
        </script>
    </body>
    </html>
    """
    components.html(carousel_html, height=356, scrolling=False)


def render_dashboard_screen() -> None:
    """Render Screen 2: Main Dashboard."""
    profile = st.session_state.get("user_profile", {})
    theme_mode = st.session_state.get("theme_mode", "light")
    records: List[BillRecord] = st.session_state.get("bill_records", [])
    user_name = profile.get("name") or "Household"

    # 1. Hero Welcome & Upload CTA Header Strip
    hero_l, hero_r = st.columns([3.1, 1.15])
    with hero_l:
        st.markdown(
            clean_html(
                f"""
                <div class="bw-eyebrow">Household Utility Overview</div>
                <h1 class="bw-h1">Welcome home, {user_name}.</h1>
                <p class="bw-muted" style="margin:0;">
                    Upload an electricity or water bill to check consumption changes, verify meter readings,
                    and receive a plain-language explanation of every charge.
                </p>
                """
            ),
            unsafe_allow_html=True,
        )
    with hero_r:
        st.markdown("<div style='height:0.95rem;'></div>", unsafe_allow_html=True)
        if st.button(
            "+ Upload a Utility Bill",
            type="primary",
            use_container_width=True,
            key="dash_hero_upload_cta",
        ):
            navigate_to("upload")
            st.rerun()

    st.markdown("<div style='height:0.9rem;'></div>", unsafe_allow_html=True)

    # 2. Family Photography Carousel
    _render_family_hero_carousel(theme_mode=theme_mode)

    st.markdown("<div style='height:1.1rem;'></div>", unsafe_allow_html=True)

    # 3. Demonstration Data Transparency Banner (if viewing sample records)
    if records and all(r.is_demo for r in records):
        render_callout(
            "<strong>Demonstration Data Active:</strong> The bills below are synthetic sample scenarios "
            "from the backend verification suite so you can explore comparisons immediately. "
            "Upload your own bill at any time to analyse real figures.",
            kind="neutral",
        )

    if not records:
        render_empty_state(
            "No utility bills in your workspace yet",
            "Upload your current electricity or water bill to begin your first investigation, or load the synthetic demo dataset.",
        )
        c_act1, c_act2, _ = st.columns([1.2, 1.3, 2])
        with c_act1:
            if st.button("Upload First Bill", type="primary", use_container_width=True):
                navigate_to("upload")
                st.rerun()
        with c_act2:
            if st.button("Load Demo Dataset", type="secondary", use_container_width=True):
                ensure_demo_bills_loaded()
                st.rerun()
        return

    # 4. Top Financial & Consumption KPI Overview (derived strictly from latest BillRecord)
    primary_rec = records[0]
    res = primary_rec.result
    curr_b = primary_rec.current_bill

    latest_amt_str = (
        f"{res.currency} {res.curr_amount:,.2f}"
        if res.curr_amount is not None
        else "Unavailable"
    )
    prev_amt_str = (
        f"{res.currency} {res.prev_amount:,.2f}"
        if res.prev_amount is not None
        else "No prior bill"
    )
    if res.amount_pct_change is not None and res.amount_diff is not None:
        change_str = f"{res.amount_pct_change:+.1f}%"
        change_sub = f"{res.currency} {res.amount_diff:+,.2f} vs previous cycle"
    else:
        change_str = "Baseline only"
        change_sub = "Upload a previous bill to compare"

    if res.curr_consumption is not None:
        cons_str = f"{res.curr_consumption:,.1f} {res.unit}"
        if res.prev_consumption is not None and res.consumption_pct_change is not None:
            cons_sub = f"Prev: {res.prev_consumption:,.1f} {res.unit} ({res.consumption_pct_change:+.1f}%)"
        else:
            cons_sub = f"Cycle: {curr_b.billing_days or '—'} days"
    else:
        cons_str = "Unavailable"
        cons_sub = "Consumption not listed"

    demo_suffix = " (Demo)" if primary_rec.is_demo else ""
    k1, k2, k3, k4 = st.columns(4)
    with k1:
        render_kpi_card(
            f"Latest Bill{demo_suffix}",
            latest_amt_str,
            subtext=f"{curr_b.utility_provider or curr_b.utility_type} · {primary_rec.billing_month}",
        )
    with k2:
        render_kpi_card(
            "Previous Bill",
            prev_amt_str,
            subtext=f"{res.prev_days} billing days" if res.prev_days else "Historical baseline",
        )
    with k3:
        render_kpi_card(
            "Monthly Change",
            change_str,
            subtext=change_sub,
            badge_html=render_verdict_badge_html(res.verdict),
        )
    with k4:
        render_kpi_card(
            "Consumption Summary",
            cons_str,
            subtext=cons_sub,
        )

    st.markdown("<div style='height:1.45rem;'></div>", unsafe_allow_html=True)

    # 5. Lower Split: Recent Bills (Left) & Important Alerts / Investigation Activity (Right)
    col_recent, col_alerts = st.columns([1.38, 1.0])

    with col_recent:
        hdr_l, hdr_r = st.columns([2.4, 1.1])
        with hdr_l:
            st.markdown('<h2 class="bw-h2">Recent Bills</h2>', unsafe_allow_html=True)
        with hdr_r:
            if st.button("View All Bills →", use_container_width=True, key="dash_view_all_bills"):
                navigate_to("bills")
                st.rerun()

        for rec in records[:4]:
            b = rec.current_bill
            r = rec.result
            amt_txt = (
                f"{r.currency} {r.curr_amount:,.2f}"
                if r.curr_amount is not None
                else "Amount N/A"
            )
            cons_txt = (
                f"{r.curr_consumption:,.0f} {r.unit}"
                if r.curr_consumption is not None
                else "Usage N/A"
            )
            demo_pill = (
                '<span class="bw-badge bw-badge-neutral" style="margin-left:0.35rem;">Demo</span>'
                if rec.is_demo
                else ""
            )

            with st.container(border=True):
                row_l, row_r = st.columns([2.6, 1.05])
                with row_l:
                    st.markdown(
                        clean_html(
                            f"""
                            <div style="display:flex;align-items:center;flex-wrap:wrap;gap:0.35rem;margin-bottom:0.25rem;">
                                <span style="font-weight:600;font-size:0.98rem;color:var(--bw-text);">
                                    {b.utility_provider or rec.title}
                                </span>
                                {demo_pill}
                            </div>
                            <div class="bw-subtle">
                                {b.utility_type} · {rec.billing_month} · <span class="bw-num">{cons_txt}</span>
                            </div>
                            <div style="margin-top:0.45rem;">
                                {render_verdict_badge_html(r.verdict)}
                            </div>
                            """
                        ),
                        unsafe_allow_html=True,
                    )
                with row_r:
                    st.markdown(
                        clean_html(
                            f"""
                            <div style="text-align:right;margin-bottom:0.5rem;">
                                <div class="bw-num" style="font-size:1.18rem;font-weight:600;color:var(--bw-text);">
                                    {amt_txt}
                                </div>
                                <div class="bw-subtle">
                                    {f"{r.amount_pct_change:+.1f}%" if r.amount_pct_change is not None else "Single cycle"}
                                </div>
                            </div>
                            """
                        ),
                        unsafe_allow_html=True,
                    )
                    if st.button(
                        "Open Report",
                        key=f"dash_open_bill_{rec.bill_id}",
                        use_container_width=True,
                    ):
                        navigate_to("detail", bill_id=rec.bill_id)
                        st.rerun()

    with col_alerts:
        st.markdown('<h2 class="bw-h2">Important Alerts & Activity</h2>', unsafe_allow_html=True)

        # Gather actionable discrepancy & warning items from actual backend findings
        alert_items = []
        for rec in records:
            for f in rec.result.findings:
                if f.status in {"discrepancy", "warning"}:
                    alert_items.append((rec, f))

        if not alert_items:
            render_callout(
                "No billing discrepancies or warnings detected across your current bills.",
                kind="ok",
            )
        else:
            for rec, finding in alert_items[:4]:
                is_err = finding.status == "discrepancy"
                badge_cls = "bw-badge-err" if is_err else "bw-badge-warn"
                badge_lbl = "Discrepancy" if is_err else "Notice"
                demo_note = " (Demo)" if rec.is_demo else ""
                st.markdown(
                    clean_html(
                        f"""
                        <div class="bw-card" style="padding:1rem 1.15rem;margin-bottom:0.75rem;">
                            <div style="display:flex;justify-content:space-between;align-items:center;gap:0.5rem;margin-bottom:0.3rem;">
                                <span style="font-size:0.78rem;font-weight:600;color:var(--bw-text-muted);">
                                    {rec.current_bill.utility_provider or rec.title}{demo_note} · {rec.billing_month}
                                </span>
                                <span class="bw-badge {badge_cls}">{badge_lbl}</span>
                            </div>
                            <div style="font-weight:600;font-size:0.92rem;color:var(--bw-text);margin-bottom:0.2rem;">
                                {finding.title}
                            </div>
                            <div class="bw-subtle">
                                {finding.detail}
                            </div>
                        </div>
                        """
                    ),
                    unsafe_allow_html=True,
                )

        # Recent Investigation Activity Summary Card
        discrepancy_count = sum(1 for r in records if "ERROR" in r.result.verdict)
        verify_count = sum(1 for r in records if "VERIFICATION" in r.result.verdict)
        ok_count = sum(1 for r in records if "CORRECT" in r.result.verdict)

        st.markdown(
            clean_html(
                f"""
                <div class="bw-surface-card" style="padding:1.1rem 1.25rem;margin-top:0.35rem;">
                    <div class="bw-eyebrow">Investigation Ledger</div>
                    <div style="display:grid;grid-template-columns:repeat(3,1fr);gap:0.65rem;margin-top:0.45rem;">
                        <div>
                            <div class="bw-num" style="font-size:1.25rem;font-weight:600;color:var(--bw-ok);">{ok_count}</div>
                            <div class="bw-subtle">Likely Correct</div>
                        </div>
                        <div>
                            <div class="bw-num" style="font-size:1.25rem;font-weight:600;color:var(--bw-err);">{discrepancy_count}</div>
                            <div class="bw-subtle">Discrepancies</div>
                        </div>
                        <div>
                            <div class="bw-num" style="font-size:1.25rem;font-weight:600;color:var(--bw-warn);">{verify_count}</div>
                            <div class="bw-subtle">Needs Check</div>
                        </div>
                    </div>
                </div>
                """
            ),
            unsafe_allow_html=True,
        )
