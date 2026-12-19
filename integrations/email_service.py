"""Local email draft and RFC-compliant mailto: link builder (no external email API)."""

import urllib.parse


def build_mailto_link(to_email: str, subject: str, body: str) -> str:
    """Create a safe mailto: URI so users can open their own email client with 1 click."""
    params = urllib.parse.urlencode(
        {"subject": (subject or "")[:180], "body": (body or "")[:1800]},
        quote_via=urllib.parse.quote,
    )
    recipient = urllib.parse.quote((to_email or "").strip())
    return f"mailto:{recipient}?{params}"
