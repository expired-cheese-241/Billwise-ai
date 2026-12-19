"""Global CSS design system injection for BillWise AI."""

import streamlit as st

from frontend.design_system.tokens import FONT_STACK, get_theme_tokens


def inject_design_system(theme_mode: str = "light") -> None:
    """Inject CSS custom properties and global component rules for Light/Dark mode."""
    t = get_theme_tokens(theme_mode)

    css = f"""
    <style>
        :root {{
            --bw-font: {FONT_STACK};
            --bw-primary: {t['primary']};
            --bw-primary-hover: {t['primary_hover']};
            --bw-secondary: {t['secondary']};
            --bw-bg: {t['bg']};
            --bw-card: {t['card']};
            --bw-surface: {t['surface']};
            --bw-text: {t['text']};
            --bw-text-muted: {t['text_muted']};
            --bw-text-subtle: {t['text_subtle']};
            --bw-border: {t['border']};
            --bw-border-strong: {t['border_strong']};
            --bw-on-primary: {t['on_primary']};
            --bw-ok: {t['status_ok']};
            --bw-ok-bg: {t['status_ok_bg']};
            --bw-ok-border: {t['status_ok_border']};
            --bw-warn: {t['status_warn']};
            --bw-warn-bg: {t['status_warn_bg']};
            --bw-warn-border: {t['status_warn_border']};
            --bw-err: {t['status_err']};
            --bw-err-bg: {t['status_err_bg']};
            --bw-err-border: {t['status_err_border']};
            --bw-neutral: {t['status_neutral']};
            --bw-neutral-bg: {t['status_neutral_bg']};
            --bw-neutral-border: {t['status_neutral_border']};
            --bw-radius-sm: 6px;
            --bw-radius-md: 8px;
            --bw-radius-lg: 10px;
        }}

        /* Hide default Streamlit chrome & sidebar */
        header[data-testid="stHeader"] {{
            display: none !important;
        }}
        section[data-testid="stSidebar"],
        div[data-testid="collapsedControl"] {{
            display: none !important;
        }}
        #MainMenu, footer, [data-testid="stHeaderActionElements"] {{
            display: none !important;
        }}

        /* Global canvas & Aptos typography (exclude Material Symbols icon spans) */
        html, body, .stApp {{
            background-color: var(--bw-bg) !important;
            color: var(--bw-text) !important;
            font-family: var(--bw-font) !important;
            -webkit-font-smoothing: antialiased;
        }}
        .stApp p,
        .stApp label,
        .stApp li,
        .stApp input,
        .stApp textarea,
        .stApp button {{
            font-family: var(--bw-font);
        }}
        span[data-testid="stIconMaterial"] {{
            font-family: 'Material Symbols Rounded' !important;
        }}
        .block-container {{
            max-width: 1180px !important;
            padding-top: 1.5rem !important;
            padding-bottom: 3.5rem !important;
            padding-left: 2rem !important;
            padding-right: 2rem !important;
        }}

        /* Restrained typographic scale */
        h1, .bw-h1 {{
            font-family: var(--bw-font) !important;
            font-size: 1.85rem !important;
            font-weight: 600 !important;
            line-height: 1.24 !important;
            letter-spacing: -0.02em !important;
            color: var(--bw-text) !important;
            margin: 0 0 0.5rem 0 !important;
        }}
        h2, .bw-h2 {{
            font-family: var(--bw-font) !important;
            font-size: 1.32rem !important;
            font-weight: 600 !important;
            line-height: 1.3 !important;
            letter-spacing: -0.012em !important;
            color: var(--bw-text) !important;
            margin: 0 0 0.45rem 0 !important;
        }}
        h3, .bw-h3 {{
            font-family: var(--bw-font) !important;
            font-size: 1.05rem !important;
            font-weight: 600 !important;
            line-height: 1.38 !important;
            color: var(--bw-text) !important;
            margin: 0 0 0.35rem 0 !important;
        }}
        .bw-eyebrow {{
            font-size: 0.73rem;
            font-weight: 600;
            text-transform: uppercase;
            letter-spacing: 0.08em;
            color: var(--bw-primary);
            margin-bottom: 0.4rem;
        }}
        .bw-muted {{
            color: var(--bw-text-muted);
            font-size: 0.94rem;
            line-height: 1.58;
        }}
        .bw-subtle {{
            color: var(--bw-text-subtle);
            font-size: 0.82rem;
            line-height: 1.5;
        }}
        .bw-num {{
            font-variant-numeric: tabular-nums;
            letter-spacing: -0.015em;
        }}

        /* Reusable cards */
        .bw-card {{
            background-color: var(--bw-card);
            border: 1px solid var(--bw-border);
            border-radius: var(--bw-radius-lg);
            padding: 1.35rem 1.5rem;
            box-shadow: 0 1px 2px rgba(53, 58, 43, 0.04);
            transition: transform 0.18s ease, box-shadow 0.18s ease, border-color 0.18s ease;
        }}
        .bw-card-interactive:hover {{
            transform: translateY(-1px);
            border-color: var(--bw-border-strong);
            box-shadow: 0 6px 16px rgba(53, 58, 43, 0.07);
        }}
        .bw-surface-card {{
            background-color: var(--bw-surface);
            border: 1px solid var(--bw-border);
            border-radius: var(--bw-radius-lg);
            padding: 1.5rem 1.65rem;
            box-shadow: 0 1px 3px rgba(53, 58, 43, 0.04);
        }}

        /* Streamlit native bordered containers harmonized */
        div[data-testid="stVerticalBlockBorderWrapper"] {{
            background-color: var(--bw-card) !important;
            border: 1px solid var(--bw-border) !important;
            border-radius: var(--bw-radius-lg) !important;
            padding: 1.25rem 1.35rem !important;
            box-shadow: 0 1px 2px rgba(53, 58, 43, 0.03) !important;
        }}

        /* Inputs, TextAreas, Selectboxes */
        div[data-baseweb="input"],
        div[data-baseweb="textarea"],
        div[data-baseweb="select"] > div {{
            background-color: var(--bw-surface) !important;
            border: 1px solid var(--bw-border) !important;
            border-radius: var(--bw-radius-md) !important;
            color: var(--bw-text) !important;
            box-shadow: none !important;
            transition: border-color 0.15s ease !important;
        }}
        div[data-baseweb="input"]:focus-within,
        div[data-baseweb="textarea"]:focus-within,
        div[data-baseweb="select"] > div:focus-within {{
            border-color: var(--bw-primary) !important;
            box-shadow: 0 0 0 1px var(--bw-primary) !important;
        }}
        div[data-baseweb="input"] input,
        div[data-baseweb="textarea"] textarea {{
            color: var(--bw-text) !important;
            background-color: transparent !important;
            font-family: var(--bw-font) !important;
            font-size: 0.94rem !important;
        }}
        .stTextInput label p,
        .stNumberInput label p,
        .stSelectbox label p,
        .stTextArea label p,
        .stRadio label p {{
            color: var(--bw-text) !important;
            font-size: 0.86rem !important;
            font-weight: 500 !important;
        }}

        /* Buttons & Popovers */
        .stButton > button,
        .stDownloadButton > button,
        div[data-testid="stPopover"] > div > button,
        .stFormSubmitButton > button {{
            font-family: var(--bw-font) !important;
            font-size: 0.9rem !important;
            font-weight: 500 !important;
            border-radius: var(--bw-radius-md) !important;
            padding: 0.5rem 1.05rem !important;
            min-height: 2.45rem !important;
            transition: background-color 0.16s ease, border-color 0.16s ease, transform 0.12s ease !important;
            box-shadow: none !important;
        }}
        /* Primary button */
        .stButton > button[kind="primary"],
        .stDownloadButton > button[kind="primary"],
        .stFormSubmitButton > button[kind="primary"] {{
            background-color: var(--bw-primary) !important;
            color: var(--bw-on-primary) !important;
            border: 1px solid var(--bw-primary) !important;
        }}
        .stButton > button[kind="primary"] *,
        .stDownloadButton > button[kind="primary"] *,
        .stFormSubmitButton > button[kind="primary"] * {{
            color: var(--bw-on-primary) !important;
        }}
        .stButton > button[kind="primary"]:hover,
        .stDownloadButton > button[kind="primary"]:hover,
        .stFormSubmitButton > button[kind="primary"]:hover {{
            background-color: var(--bw-primary-hover) !important;
            border-color: var(--bw-primary-hover) !important;
        }}
        /* Secondary / Default button */
        .stButton > button:not([kind="primary"]),
        .stDownloadButton > button:not([kind="primary"]),
        div[data-testid="stPopover"] button,
        .stFormSubmitButton > button:not([kind="primary"]) {{
            background-color: var(--bw-surface) !important;
            color: var(--bw-text) !important;
            border: 1px solid var(--bw-border) !important;
        }}
        .stButton > button:not([kind="primary"]):hover,
        div[data-testid="stPopover"] button:hover,
        .stFormSubmitButton > button:not([kind="primary"]):hover {{
            background-color: var(--bw-card) !important;
            border-color: var(--bw-secondary) !important;
        }}

        /* Drag & Drop File Uploader */
        [data-testid="stFileUploaderDropzone"] {{
            border: 1.5px dashed var(--bw-secondary) !important;
            border-radius: var(--bw-radius-lg) !important;
            background-color: var(--bw-surface) !important;
            padding: 1.35rem 1.25rem !important;
            min-height: 112px !important;
            transition: border-color 0.18s ease, background-color 0.18s ease !important;
        }}
        [data-testid="stFileUploaderDropzone"]:hover {{
            border-color: var(--bw-primary) !important;
            background-color: var(--bw-card) !important;
        }}
        [data-testid="stFileUploaderDropzoneInstructions"] {{
            display: flex !important;
        }}

        /* Status Badges */
        .bw-badge {{
            display: inline-flex;
            align-items: center;
            gap: 0.38rem;
            font-size: 0.76rem;
            font-weight: 600;
            letter-spacing: 0.03em;
            padding: 0.25rem 0.65rem;
            border-radius: var(--bw-radius-sm);
            border: 1px solid transparent;
            white-space: nowrap;
        }}
        .bw-badge-ok {{
            background-color: var(--bw-ok-bg);
            color: var(--bw-ok);
            border-color: var(--bw-ok-border);
        }}
        .bw-badge-warn {{
            background-color: var(--bw-warn-bg);
            color: var(--bw-warn);
            border-color: var(--bw-warn-border);
        }}
        .bw-badge-err {{
            background-color: var(--bw-err-bg);
            color: var(--bw-err);
            border-color: var(--bw-err-border);
        }}
        .bw-badge-neutral {{
            background-color: var(--bw-neutral-bg);
            color: var(--bw-neutral);
            border-color: var(--bw-neutral-border);
        }}

        /* Alerts / Inline Callouts */
        .bw-callout {{
            border-radius: var(--bw-radius-md);
            padding: 0.85rem 1.05rem;
            font-size: 0.9rem;
            line-height: 1.5;
            border: 1px solid var(--bw-border);
            background-color: var(--bw-surface);
            color: var(--bw-text);
            margin-bottom: 0.85rem;
        }}
        .bw-callout-err {{
            background-color: var(--bw-err-bg);
            border-color: var(--bw-err-border);
            color: var(--bw-err);
        }}
        .bw-callout-ok {{
            background-color: var(--bw-ok-bg);
            border-color: var(--bw-ok-border);
            color: var(--bw-ok);
        }}
        .bw-callout-warn {{
            background-color: var(--bw-warn-bg);
            border-color: var(--bw-warn-border);
            color: var(--bw-warn);
        }}

        /* Divider */
        hr, .bw-divider {{
            border: none;
            border-top: 1px solid var(--bw-border) !important;
            margin: 1.25rem 0 !important;
        }}

        /* Responsive adjustments */
        @media (max-width: 768px) {{
            .block-container {{
                padding-left: 1rem !important;
                padding-right: 1rem !important;
                padding-top: 1rem !important;
            }}
            h1, .bw-h1 {{
                font-size: 1.5rem !important;
            }}
        }}

        /* Reduced motion accessibility */
        @media (prefers-reduced-motion: reduce) {{
            *, *::before, *::after {{
                animation-duration: 0.01ms !important;
                animation-iteration-count: 1 !important;
                transition-duration: 0.01ms !important;
            }}
        }}
    </style>
    """
    st.markdown(css, unsafe_allow_html=True)
