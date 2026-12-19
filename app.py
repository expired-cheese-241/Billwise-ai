"""BillWise AI — Modular Frontend Entry Point & Screen Router.

Connects the olive/warm-cream design system and screens in frontend/
to the existing verification modules in modules/ without duplicating
backend calculations.
"""

import streamlit as st

from frontend.design_system.components import render_callout, render_top_navbar
from frontend.design_system.styles import inject_design_system
from frontend.screens.bill_detail import render_bill_detail_screen
from frontend.screens.bills_list import render_bills_list_screen
from frontend.screens.dashboard import render_dashboard_screen
from frontend.screens.login import render_login_screen
from frontend.screens.profile_settings import render_profile_settings_screen
from frontend.screens.upload import render_upload_screen
from frontend.state import get_selected_bill, init_app_state, navigate_to

st.set_page_config(
    page_title="BillWise AI — Household Utility Clarity",
    page_icon="🌿",
    layout="wide",
    initial_sidebar_state="collapsed",
)

init_app_state()
inject_design_system(st.session_state.get("theme_mode", "light"))

if not st.session_state.get("authenticated", False):
    render_login_screen()
else:
    render_top_navbar()
    active_screen = st.session_state.get("active_screen", "dashboard")

    if active_screen == "dashboard":
        render_dashboard_screen()
    elif active_screen == "settings":
        render_profile_settings_screen()
    elif active_screen == "upload":
        render_upload_screen()
    elif active_screen == "bills":
        render_bills_list_screen()
    elif active_screen == "detail":
        render_bill_detail_screen()
    else:
        render_dashboard_screen()
