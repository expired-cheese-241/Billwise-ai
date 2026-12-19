"""Screen 1 — Login and Authentication experience for BillWise AI.

Implements an art-directed, calm two-column editorial layout with honest
browser-session authentication, explicit password visibility toggle,
inline validation, loading states, and a one-click Demo Household preview.
"""

import time

import streamlit as st

from frontend.design_system.components import (
    brand_logo_html,
    clean_html,
    render_callout,
    render_design_system_showcase,
)
from frontend.state import (
    authenticate_local_user,
    enter_demo_household,
    register_local_user,
)


def render_login_screen() -> None:
    """Render Screen 1: Login & Registration."""
    st.markdown("<div style='height:1.2rem;'></div>", unsafe_allow_html=True)

    col_story, col_spacer, col_auth = st.columns([1.12, 0.08, 0.95])

    with col_story:
        st.markdown(
            clean_html(
                f"""
                <div class="bw-card" style="padding:2.2rem 2.25rem;">
                    <div style="margin-bottom:1.85rem;">
                        {brand_logo_html(size_px=38, show_tagline=True)}
                    </div>
                    <div class="bw-eyebrow">Calm Utility Bill Investigation</div>
                    <h1 class="bw-h1" style="margin-bottom:0.85rem !important;">
                        When a household bill doubles, start with the facts.
                    </h1>
                    <p class="bw-muted" style="margin:0 0 1.65rem 0;">
                        BillWise AI reads your electricity or water bill, checks the meter math
                        and tariff slabs, and explains what changed in plain language—helping
                        your family tell a genuine usage jump apart from a billing error.
                    </p>
                    <div style="border-top:1px solid var(--bw-border);padding-top:1.35rem;display:grid;gap:1.05rem;">
                        <div style="display:flex;gap:0.85rem;align-items:flex-start;">
                            <div style="width:28px;height:28px;border-radius:6px;background:var(--bw-surface);border:1px solid var(--bw-border);display:flex;align-items:center;justify-content:center;flex-shrink:0;color:var(--bw-primary);font-weight:600;font-size:0.82rem;">01</div>
                            <div>
                                <div style="font-weight:600;font-size:0.92rem;color:var(--bw-text);">Plain-language answers</div>
                                <div class="bw-subtle">Complex kWh tiers, arrears, and fixed charges translated for ordinary households.</div>
                            </div>
                        </div>
                        <div style="display:flex;gap:0.85rem;align-items:flex-start;">
                            <div style="width:28px;height:28px;border-radius:6px;background:var(--bw-surface);border:1px solid var(--bw-border);display:flex;align-items:center;justify-content:center;flex-shrink:0;color:var(--bw-primary);font-weight:600;font-size:0.82rem;">02</div>
                            <div>
                                <div style="font-weight:600;font-size:0.92rem;color:var(--bw-text);">Independent Python verification</div>
                                <div class="bw-subtle">Gemini extracts the document; deterministic Python verifies every number.</div>
                            </div>
                        </div>
                        <div style="display:flex;gap:0.85rem;align-items:flex-start;">
                            <div style="width:28px;height:28px;border-radius:6px;background:var(--bw-surface);border:1px solid var(--bw-border);display:flex;align-items:center;justify-content:center;flex-shrink:0;color:var(--bw-primary);font-weight:600;font-size:0.82rem;">03</div>
                            <div>
                                <div style="font-weight:600;font-size:0.92rem;color:var(--bw-text);">Evidence-first guidance</div>
                                <div class="bw-subtle">Honest verdicts that never accuse a provider without concrete evidence.</div>
                            </div>
                        </div>
                    </div>
                </div>
                """
            ),
            unsafe_allow_html=True,
        )

    with col_spacer:
        st.write("")

    with col_auth:
        mode = st.session_state.get("auth_mode", "login")

        with st.container(border=True):
            # Mode switcher row
            tab_c1, tab_c2 = st.columns(2)
            with tab_c1:
                if st.button(
                    "Sign In",
                    type="primary" if mode == "login" else "secondary",
                    use_container_width=True,
                    key="auth_switch_login",
                ):
                    st.session_state["auth_mode"] = "login"
                    st.rerun()
            with tab_c2:
                if st.button(
                    "Create Account",
                    type="primary" if mode == "register" else "secondary",
                    use_container_width=True,
                    key="auth_switch_register",
                ):
                    st.session_state["auth_mode"] = "register"
                    st.rerun()

            st.markdown("<div style='height:0.55rem;'></div>", unsafe_allow_html=True)

            if mode == "login":
                st.markdown(
                    """
                    <h2 class="bw-h2">Welcome back</h2>
                    <p class="bw-subtle" style="margin:0 0 1rem 0;">
                        Sign in to view your household bills and ongoing investigations.
                    </p>
                    """,
                    unsafe_allow_html=True,
                )

                email = st.text_input(
                    "Email address",
                    placeholder="household@billwise.demo",
                    key="login_email_input",
                )
                password = st.text_input(
                    "Password",
                    type="password",
                    placeholder="Enter your password",
                    key="login_pw_input",
                )
                st.markdown("<div style='height:0.35rem;'></div>", unsafe_allow_html=True)

                if st.button("Sign In", type="primary", use_container_width=True, key="btn_submit_login"):
                    with st.spinner("Verifying household session..."):
                        time.sleep(0.25)
                        ok, err = authenticate_local_user(email, password)
                    if not ok and err:
                        render_callout(err, kind="err")
                    else:
                        st.rerun()

            else:
                st.markdown(
                    """
                    <h2 class="bw-h2">Create a household profile</h2>
                    <p class="bw-subtle" style="margin:0 0 1rem 0;">
                        Set up a local session profile to organize and compare your utility bills.
                    </p>
                    """,
                    unsafe_allow_html=True,
                )

                name = st.text_input(
                    "Household or full name",
                    placeholder="e.g. Sharma Household",
                    key="reg_name_input",
                )
                reg_email = st.text_input(
                    "Email address",
                    placeholder="you@example.com",
                    key="reg_email_input",
                )
                reg_pw = st.text_input(
                    "Password (6+ characters)",
                    type="password",
                    placeholder="Create a password",
                    key="reg_pw_input",
                )
                reg_pw_confirm = st.text_input(
                    "Confirm password",
                    type="password",
                    placeholder="Re-enter your password",
                    key="reg_pw_confirm_input",
                )
                st.markdown("<div style='height:0.35rem;'></div>", unsafe_allow_html=True)

                if st.button(
                    "Create Household Profile",
                    type="primary",
                    use_container_width=True,
                    key="btn_submit_register",
                ):
                    with st.spinner("Preparing your household workspace..."):
                        time.sleep(0.25)
                        ok, err = register_local_user(name, reg_email, reg_pw, reg_pw_confirm)
                    if not ok and err:
                        render_callout(err, kind="err")
                    else:
                        st.rerun()

            st.markdown("<hr>", unsafe_allow_html=True)
            if st.button(
                "Continue with Demo Household",
                type="secondary",
                use_container_width=True,
                key="btn_demo_household",
            ):
                with st.spinner("Loading demonstration household..."):
                    time.sleep(0.2)
                    enter_demo_household()
                st.rerun()

            st.markdown(
                """
                <div class="bw-subtle" style="margin-top:0.85rem;font-size:0.77rem;line-height:1.45;">
                    <strong>Honest Demo Notice:</strong> This repository uses local browser-session
                    authentication for hackathon demonstration (no cloud account database is connected).
                    Demo account: <span class="bw-num">household@billwise.demo</span> /
                    <span class="bw-num">password123</span>.
                </div>
                """,
                unsafe_allow_html=True,
            )

    st.markdown("<div style='height:1.25rem;'></div>", unsafe_allow_html=True)
