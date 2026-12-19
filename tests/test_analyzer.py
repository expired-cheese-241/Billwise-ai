"""Automated unit tests for BillWise AI calculation, tariff, validation, and PDF modules."""

import io
import unittest

from PIL import Image

from modules.bill_analyzer import investigate_bill
from modules.bill_extractor import (
    ALLOWED_BILL_EXTENSIONS,
    parse_bill_json,
    validate_uploaded_file,
)
from modules.explainer import build_document_checklist
from modules.meter_reader import parse_meter_json
from modules.report_generator import generate_pdf_report
from modules.sample_data import SYNTHETIC_SCENARIOS
from modules.tariff_engine import calculate_slab_charge, verify_tariff


class TestTariffEngine(unittest.TestCase):
    def test_slab_calculation_progressive(self) -> None:
        slabs = [
            {"min_units": 0, "max_units": 100, "rate_per_unit": 0.12},
            {"min_units": 101, "max_units": 300, "rate_per_unit": 0.18},
            {"min_units": 301, "max_units": 500, "rate_per_unit": 0.25},
            {"min_units": 501, "max_units": None, "rate_per_unit": 0.32},
        ]
        # 520 kWh: 100*0.12 (12) + 200*0.18 (36) + 200*0.25 (50) + 20*0.32 (6.4) = 104.40
        self.assertAlmostEqual(calculate_slab_charge(520, slabs), 104.40, places=2)
        # 270 kWh: 100*0.12 (12) + 170*0.18 (30.6) = 42.60
        self.assertAlmostEqual(calculate_slab_charge(270, slabs), 42.60, places=2)

    def test_unknown_provider_returns_incomplete(self) -> None:
        status, expected, note = verify_tariff(
            utility_type="Electricity",
            provider="Nonexistent Utility Corp",
            consumption=300.0,
            billed_energy_charge=85.0,
        )
        self.assertEqual(status, "incomplete")
        self.assertIsNone(expected)
        self.assertIn("incomplete", note.lower())


class TestBillAnalyzerScenarios(unittest.TestCase):
    def test_scenario_1_genuine_increase(self) -> None:
        sc = SYNTHETIC_SCENARIOS["1. Genuine Consumption Increase (Summer AC + Longer Cycle)"]
        res = investigate_bill(
            current_bill=sc["current_bill"],
            previous_bill=sc["previous_bill"],
            meter_photo=sc["meter_photo"],
            context=sc["context"],
        )
        self.assertEqual(res.verdict, "LIKELY CORRECT")
        self.assertAlmostEqual(res.consumption_diff, 250.0, places=1)
        self.assertAlmostEqual(res.consumption_pct_change, 92.59, places=1)
        self.assertEqual(res.tariff_verification_status, "verified")

    def test_scenario_2_meter_discrepancy(self) -> None:
        sc = SYNTHETIC_SCENARIOS["2. Meter Reading Discrepancy (Overstated Reading)"]
        res = investigate_bill(
            current_bill=sc["current_bill"],
            previous_bill=sc["previous_bill"],
            meter_photo=sc["meter_photo"],
            context=sc["context"],
        )
        self.assertEqual(res.verdict, "POSSIBLE BILLING ERROR")
        self.assertEqual(res.reading_vs_billed_diff, 60.0)
        self.assertEqual(res.meter_photo_vs_bill_diff, 385.0)

    def test_scenario_3_additional_charges_arrears(self) -> None:
        sc = SYNTHETIC_SCENARIOS["3. Additional Charges & Arrears (Consumption Unchanged)"]
        res = investigate_bill(
            current_bill=sc["current_bill"],
            previous_bill=sc["previous_bill"],
            meter_photo=sc["meter_photo"],
            context=sc["context"],
        )
        self.assertEqual(res.verdict, "POSSIBLE BILLING ERROR")
        self.assertLess(res.consumption_pct_change, 5.0)
        self.assertGreater(res.amount_pct_change, 100.0)

    def test_scenario_4_insufficient_evidence(self) -> None:
        sc = SYNTHETIC_SCENARIOS["4. Insufficient Evidence (Estimated Bill, Missing History)"]
        res = investigate_bill(
            current_bill=sc["current_bill"],
            previous_bill=sc["previous_bill"],
            meter_photo=sc["meter_photo"],
            context=sc["context"],
        )
        self.assertEqual(res.verdict, "NEEDS VERIFICATION")
        self.assertTrue(len(res.missing_evidence) >= 3)


class TestValidationAndParsing(unittest.TestCase):
    def test_reject_unsupported_extension(self) -> None:
        ok, err, _ = validate_uploaded_file("bill.exe", b"dummy", ALLOWED_BILL_EXTENSIONS)
        self.assertFalse(ok)
        self.assertIn("Unsupported", err)

    def test_reject_corrupted_pdf(self) -> None:
        ok, err, _ = validate_uploaded_file("bill.pdf", b"not a real pdf", ALLOWED_BILL_EXTENSIONS)
        self.assertFalse(ok)
        self.assertIn("corrupted", err.lower())

    def test_accept_valid_png(self) -> None:
        buf = io.BytesIO()
        Image.new("RGB", (32, 32), color="white").save(buf, format="PNG")
        ok, err, ext = validate_uploaded_file("meter.png", buf.getvalue(), ALLOWED_BILL_EXTENSIONS)
        self.assertTrue(ok)
        self.assertIsNone(err)
        self.assertEqual(ext, "png")

    def test_parse_bill_json_handles_missing_fields(self) -> None:
        bill, missing = parse_bill_json({"utility_provider": "TestCo"}, "Electricity")
        self.assertEqual(bill.utility_provider, "TestCo")
        self.assertIsNone(bill.consumption)
        self.assertIn("Consumption", missing)

    def test_parse_meter_json_blurry(self) -> None:
        meter = parse_meter_json(
            {"visible_reading": None, "is_clearly_visible": False, "is_blurry_or_ambiguous": True}
        )
        self.assertFalse(meter.is_clearly_visible)
        self.assertTrue(meter.is_blurry_or_ambiguous)

    def test_pdf_report_generation_and_checklist(self) -> None:
        sc = SYNTHETIC_SCENARIOS["2. Meter Reading Discrepancy (Overstated Reading)"]
        res = investigate_bill(
            current_bill=sc["current_bill"],
            previous_bill=sc["previous_bill"],
            meter_photo=sc["meter_photo"],
            context=sc["context"],
        )
        res.document_checklist = build_document_checklist(res)
        pdf_bytes = generate_pdf_report(res)
        self.assertTrue(pdf_bytes.startswith(b"%PDF-"))
        self.assertGreater(len(pdf_bytes), 1000)


if __name__ == "__main__":
    unittest.main()
