"""Design tokens for BillWise AI.

Single source of truth for colour palette, typography (Aptos), spacing,
radii, elevation, Plotly chart styling, and approved hero carousel slides.
"""

from typing import Dict, List

FONT_STACK = (
    "'Aptos', 'Aptos Display', 'Segoe UI Variable Text', 'Segoe UI', "
    "-apple-system, BlinkMacSystemFont, sans-serif"
)

LIGHT_TOKENS: Dict[str, str] = {
    "primary": "#667044",          # Primary olive
    "primary_hover": "#555E38",    # Deepened olive hover
    "secondary": "#89936B",        # Secondary sage
    "bg": "#F8F7F0",               # Warm background
    "card": "#EAE9DA",             # Card background
    "surface": "#FDFCF8",          # Subtle input / inner surface
    "text": "#353A2B",             # Deep moss text
    "text_muted": "#5D6350",       # Muted moss secondary text
    "text_subtle": "#7E8471",      # Subtle captions / disabled
    "border": "#D6D4C2",           # Warm hairline border
    "border_strong": "#BFC0AC",    # Emphasised border
    "on_primary": "#F8F7F0",       # Text on primary olive button
    # Harmonised earthy semantic tokens
    "status_ok": "#667044",
    "status_ok_bg": "#E5E9D7",
    "status_ok_border": "#B8C29B",
    "status_warn": "#A67C37",
    "status_warn_bg": "#F3EAD8",
    "status_warn_border": "#D8BF8E",
    "status_err": "#9E4A3B",
    "status_err_bg": "#F2E2DF",
    "status_err_border": "#D5A69D",
    "status_neutral": "#6E7462",
    "status_neutral_bg": "#E6E5D6",
    "status_neutral_border": "#C7C6B4",
}

DARK_TOKENS: Dict[str, str] = {
    "primary": "#89936B",          # Sage becomes primary interactive accent on dark
    "primary_hover": "#9BA57D",
    "secondary": "#667044",        # Primary olive
    "bg": "#1E2219",               # Deep moss night background
    "card": "#292E22",             # Elevated dark moss card
    "surface": "#23281D",          # Input surface
    "text": "#F2F1E6",             # Warm ivory text
    "text_muted": "#C2C6B5",       # Soft sage-grey secondary text
    "text_subtle": "#8F9581",
    "border": "#3B4232",
    "border_strong": "#515A45",
    "on_primary": "#191D14",
    # Harmonised earthy semantic tokens (dark)
    "status_ok": "#9EAD7B",
    "status_ok_bg": "#2B3321",
    "status_ok_border": "#4F5D3B",
    "status_warn": "#CFA45B",
    "status_warn_bg": "#352D1E",
    "status_warn_border": "#66522F",
    "status_err": "#CE7868",
    "status_err_bg": "#382420",
    "status_err_border": "#6B3E36",
    "status_neutral": "#A5AB98",
    "status_neutral_bg": "#2D3127",
    "status_neutral_border": "#464C3D",
}

# Approved motivational quotes (strictly verbatim per specification)
APPROVED_CAROUSEL_SLIDES: List[Dict[str, str]] = [
    {
        "quote": "Your saved money is our earned money.",
        "description": "Spot unexpected rate jumps, extra fees, and meter gaps before you overpay.",
        "image_url": "https://images.unsplash.com/photo-1511895426328-dc8714191300?auto=format&fit=crop&w=1400&q=80",
        "credit": "Photo by Tyler Nix on Unsplash",
    },
    {
        "quote": "Every bill deserves an explanation.",
        "description": "Plain-language answers backed by transparent consumption and tariff checks.",
        "image_url": "https://images.unsplash.com/photo-1609220136736-443140cffec6?auto=format&fit=crop&w=1400&q=80",
        "credit": "Photo via Unsplash",
    },
    {
        "quote": "Know what you pay. Understand why.",
        "description": "Compare this month against your baseline in seconds—no spreadsheets needed.",
        "image_url": "https://images.pexels.com/photos/5082055/pexels-photo-5082055.jpeg?auto=compress&cs=tinysrgb&w=1400",
        "credit": "Photo via Pexels",
    },
    {
        "quote": "Protect your household. Understand your bills.",
        "description": "Distinguish genuine seasonal usage increases from real billing discrepancies.",
        "image_url": "https://images.pexels.com/photos/8055797/pexels-photo-8055797.jpeg?auto=compress&cs=tinysrgb&w=1400",
        "credit": "Photo via Pexels",
    },
    {
        "quote": "A smarter household starts with understanding.",
        "description": "Gather the exact supporting documents required when a bill needs review.",
        "image_url": "https://images.pexels.com/photos/4261783/pexels-photo-4261783.jpeg?auto=compress&cs=tinysrgb&w=1400",
        "credit": "Photo via Pexels",
    },
]


def get_theme_tokens(theme_mode: str = "light") -> Dict[str, str]:
    """Return active colour token dictionary for 'light' or 'dark' mode."""
    return DARK_TOKENS if theme_mode == "dark" else LIGHT_TOKENS
