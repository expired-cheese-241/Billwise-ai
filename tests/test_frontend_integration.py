"""Automated integration tests for BillWise AI frontend services (Gemini-only architecture)."""

import unittest

from frontend.services.backend_adapter import parse_explanation_sections
from frontend.services.charts import (
    build_amount_comparison_chart,
    build_charge_breakdown_chart,
    build_consumption_comparison_chart,
)
from frontend.state import _build_telangana_demo_record
from integrations.email_service import build_mailto_link
from integrations.maps_locator import locate_complaint_offices
from integrations.telangana_directory import (
    calculate_tgerc_lt1_charge,
    match_telangana_provider,
)


class TestTelanganaIntegration(unittest.TestCase):
    def test_provider_matching_aliases(self) -> None:
        self.assertEqual(match_telangana_provider("TGSPDCL"), "TGSPDCL")
        self.assertEqual(match_telangana_provider("tsspdcl hyderabad"), "TGSPDCL")
        self.assertEqual(match_telangana_provider("TGNPDCL Warangal"), "TGNPDCL")
        self.assertIsNone(match_telangana_provider("Demo Metro Power"))

    def test_tgerc_three_bracket_lt1_math(self) -> None:
        chg_80, cat_80, _ = calculate_tgerc_lt1_charge(80)
        self.assertAlmostEqual(chg_80, 190.50, places=2)
        self.assertIn("LT-I(A)", cat_80)

        chg_180, cat_180, _ = calculate_tgerc_lt1_charge(180)
        self.assertAlmostEqual(chg_180, 724.00, places=2)
        self.assertIn("LT-I(B)(i)", cat_180)

        chg_235, cat_235, _ = calculate_tgerc_lt1_charge(235)
        self.assertAlmostEqual(chg_235, 1289.50, places=2)
        self.assertIn("LT-I(B)(ii)", cat_235)

    def test_telangana_demo_record_verdict_and_charts(self) -> None:
        rec = _build_telangana_demo_record()
        self.assertEqual(rec.result.verdict, "LIKELY CORRECT")
        self.assertEqual(rec.result.tariff_verification_status, "verified")
        self.assertIsNotNone(build_amount_comparison_chart(rec))
        self.assertIsNotNone(build_consumption_comparison_chart(rec))
        self.assertIsNotNone(build_charge_breakdown_chart(rec))


class TestSafeguardsAndParsers(unittest.TestCase):
    def test_mailto_fallback_encoding(self) -> None:
        uri = build_mailto_link("support@example.com", "Bill Review", "Hello Utility")
        self.assertTrue(
            uri.startswith("mailto:support%40example.com?")
            or uri.startswith("mailto:support@example.com?")
        )
        self.assertIn("subject=Bill%20Review", uri)

    def test_maps_locator_returns_verified_tgspdcl_cgrf(self) -> None:
        loc = locate_complaint_offices("TGSPDCL", "Hyderabad")
        self.assertEqual(loc["provider_matched"], "TGSPDCL")
        self.assertGreaterEqual(len(loc["verified_authorities"]), 3)
        cgrf_names = " ".join(a["authority_name"] for a in loc["verified_authorities"])
        self.assertIn("CGRF", cgrf_names)
        self.assertIsNotNone(loc["local_csc_maps_url"])

    def test_explanation_section_parser(self) -> None:
        md = (
            "- **What changed?**\nUsage rose from 180 to 235 kWh.\n\n"
            "- **What should the household do next?**\nMonitor AC thermostat settings."
        )
        parsed = parse_explanation_sections(md)
        self.assertEqual(len(parsed), 2)
        self.assertEqual(parsed[0][0], "What changed?")
        self.assertIn("235 kWh", parsed[0][1])


if __name__ == "__main__":
    unittest.main()
