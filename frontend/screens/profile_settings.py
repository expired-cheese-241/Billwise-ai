"""Profile and Settings screen for BillWise AI.

Provides working session controls for My Profile, Change Email, Change Password,
Light / Dark Mode theme switching, and Logout, with honest local-session disclosure.
"""

import streamlit as st

from config.settings import get_integration_status_registry
from frontend.design_system.components import clean_html, render_callout
from frontend.state import (
    clear_all_account_data,
    logout_user,
    navigate_to,
    update_local_email,
    update_local_password,
)


def render_profile_settings_screen() -> None:
    """Render functional Profile & Settings view."""
    profile = st.session_state.get("user_profile", {})
    theme_mode = st.session_state.get("theme_mode", "light")
    active_tab = st.session_state.get("settings_tab", "profile")

    head_l, head_r = st.columns([4, 1.1])
    with head_l:
        st.markdown(
            clean_html(
                """
                <div class="bw-eyebrow">Account & Preferences</div>
                <h1 class="bw-h1">Profile & Settings</h1>
                """
            ),
            unsafe_allow_html=True,
        )
    with head_r:
        if st.button("← Back to Dashboard", use_container_width=True, key="settings_back_dash"):
            navigate_to("dashboard")
            st.rerun()

    st.markdown("<div style='height:0.6rem;'></div>", unsafe_allow_html=True)

    col_nav, col_panel = st.columns([1, 2.3])

    with col_nav:
        sections = [
            ("profile", "My Profile"),
            ("email", "Change Email"),
            ("password", "Change Password"),
            ("theme", "Theme Settings"),
            ("privacy", "Data & Integrations"),
        ]
        for key, label in sections:
            if st.button(
                label,
                type="primary" if active_tab == key else "secondary",
                use_container_width=True,
                key=f"settings_nav_{key}",
            ):
                st.session_state["settings_tab"] = key
                st.rerun()

        st.markdown("<hr>", unsafe_allow_html=True)
        if st.button("Logout", use_container_width=True, key="settings_logout_btn"):
            logout_user()
            st.rerun()

    with col_panel:
        with st.container(border=True):
            if active_tab == "profile":
                st.markdown('<h2 class="bw-h2">My Profile</h2>', unsafe_allow_html=True)
                new_name = st.text_input(
                    "Household display name",
                    value=profile.get("name", ""),
                    key="prof_edit_name",
                )
                st.text_input(
                    "Registered email",
                    value=profile.get("email", ""),
                    disabled=True,
                    key="prof_readonly_email",
                )
                if st.button("Save Display Name", type="primary", key="btn_save_prof_name"):
                    cleaned = new_name.strip()
                    if not cleaned:
                        render_callout("Display name cannot be empty.", kind="err")
                    else:
                        st.session_state["user_profile"]["name"] = cleaned
                        email_key = profile.get("email", "").lower()
                        if email_key in st.session_state["local_accounts"]:
                            st.session_state["local_accounts"][email_key]["name"] = cleaned
                        render_callout("Household display name updated for this session.", kind="ok")

            elif active_tab == "email":
                st.markdown('<h2 class="bw-h2">Change Email</h2>', unsafe_allow_html=True)
                st.markdown(
                    f'<p class="bw-subtle">Current email: <span class="bw-num">{profile.get("email", "")}</span></p>',
                    unsafe_allow_html=True,
                )
                updated_email = st.text_input(
                    "New email address",
                    placeholder="newhousehold@example.com",
                    key="settings_new_email",
                )
                if st.button("Update Email", type="primary", key="btn_update_email"):
                    ok, err = update_local_email(updated_email)
                    if not ok and err:
                        render_callout(err, kind="err")
                    else:
                        render_callout("Email updated in your active session.", kind="ok")

            elif active_tab == "password":
                st.markdown('<h2 class="bw-h2">Change Password</h2>', unsafe_allow_html=True)
                curr_pw = st.text_input(
                    "Current password",
                    type="password",
                    key="settings_curr_pw",
                )
                new_pw = st.text_input(
                    "New password (6+ characters)",
                    type="password",
                    key="settings_new_pw",
                )
                conf_pw = st.text_input(
                    "Confirm new password",
                    type="password",
                    key="settings_conf_pw",
                )
                if st.button("Update Password", type="primary", key="btn_update_pw"):
                    ok, err = update_local_password(curr_pw, new_pw, conf_pw)
                    if not ok and err:
                        render_callout(err, kind="err")
                    else:
                        render_callout("Password updated for your active browser session.", kind="ok")

            elif active_tab == "theme":
                st.markdown('<h2 class="bw-h2">Theme Settings</h2>', unsafe_allow_html=True)
                st.markdown(
                    '<p class="bw-muted">Choose between the warm editorial light palette and deep moss dark mode.</p>',
                    unsafe_allow_html=True,
                )
                tc1, tc2 = st.columns(2)
                with tc1:
                    if st.button(
                        "Light Mode (Warm Cream & Olive)",
                        type="primary" if theme_mode == "light" else "secondary",
                        use_container_width=True,
                        key="settings_set_light",
                    ):
                        st.session_state["theme_mode"] = "light"
                        st.rerun()
                with tc2:
                    if st.button(
                        "Dark Mode (Deep Moss & Sage)",
                        type="primary" if theme_mode == "dark" else "secondary",
                        use_container_width=True,
                        key="settings_set_dark",
                    ):
                        st.session_state["theme_mode"] = "dark"
                        st.rerun()

            elif active_tab == "privacy":
                st.markdown('<h2 class="bw-h2">Data Privacy & Service Integrations</h2>', unsafe_allow_html=True)
                st.markdown(
                    '<p class="bw-muted">Manage stored bill records and view active external service status.</p>',
                    unsafe_allow_html=True,
                )
                if st.button(
                    "Delete All Stored Bills & Account History",
                    type="secondary",
                    key="btn_clear_all_data",
                ):
                    msg = clear_all_account_data()
                    render_callout(msg, kind="ok")

                st.markdown("<hr>", unsafe_allow_html=True)
                st.markdown('<div class="bw-eyebrow">Connected Services & Fallback Status</div>', unsafe_allow_html=True)
                registry = get_integration_status_registry()
                for info in registry.values():
                    st.markdown(
                        clean_html(
                            f"""
                            <div style="display:flex;justify-content:space-between;align-items:center;padding:0.45rem 0;border-bottom:1px solid var(--bw-border);font-size:0.86rem;">
                                <span style="font-weight:500;color:var(--bw-text);">{info['service']}</span>
                                <span class="bw-subtle">{info['status']}</span>
                            </div>
                            """
                        ),
                        unsafe_allow_html=True,
                    )

            st.markdown(
                """
                <div class="bw-subtle" style="margin-top:1rem;padding-top:0.75rem;border-top:1px solid var(--bw-border);">
                    Session scope note: Profile settings and bill records are stored locally in your active browser session for privacy.
                </div>
                """,
                unsafe_allow_html=True,
            )
