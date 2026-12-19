"""Official Grievance Authority & Google Maps Link Builder (No external Maps API required).

Matches verified official utility authorities (TGSPDCL & TGNPDCL) and constructs
standard browser Google Maps search/directions links without requiring paid API keys.
"""

import urllib.parse
from typing import Any, Dict, List, Optional

from integrations.telangana_directory import (
    get_telangana_provider_info,
    match_telangana_provider,
)


def locate_complaint_offices(
    provider_name: Optional[str],
    consumer_locality: Optional[str] = None,
) -> Dict[str, Any]:
    """Return verified official grievance authorities and direct Google Maps links."""
    tg_code = match_telangana_provider(provider_name)
    verified_offices: List[Dict[str, Any]] = []

    if tg_code:
        info = get_telangana_provider_info(tg_code) or {}
        for c in info.get("contacts", []):
            query_str = f"{c['authority_name']} {c['contact_information'].split('|')[0]}"
            q = urllib.parse.quote(query_str)
            verified_offices.append(
                {
                    "authority_name": c["authority_name"],
                    "category": c["complaint_category"],
                    "contact": c["contact_information"],
                    "source_url": c["official_source_url"],
                    "verified_on": c["verification_date"],
                    "maps_directions_url": f"https://www.google.com/maps/search/?api=1&query={q}",
                }
            )

    local_search_url: Optional[str] = None
    if consumer_locality and consumer_locality.strip():
        brand = tg_code or (provider_name or "Electricity Utility")
        q_local = urllib.parse.quote(f"{brand} Customer Service Centre near {consumer_locality.strip()}")
        local_search_url = f"https://www.google.com/maps/search/?api=1&query={q_local}"

    return {
        "provider_matched": tg_code or provider_name or "Unspecified Provider",
        "verified_authorities": verified_offices,
        "local_csc_maps_url": local_search_url,
    }
