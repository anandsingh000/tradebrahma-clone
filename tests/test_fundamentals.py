import unittest

from backend.fundamentals import normalize_financial_value, sanitize_financials, unavailable_fundamentals


class FundamentalsTests(unittest.TestCase):
    def test_explicit_units_are_normalized_to_crore(self):
        self.assertEqual(normalize_financial_value("540", "crore"), 540.0)
        self.assertEqual(normalize_financial_value("540", "INR crore"), 540.0)
        self.assertEqual(normalize_financial_value("5400000000", "rupees"), 540.0)
        self.assertEqual(normalize_financial_value("5.4", "billion"), 540.0)

    def test_ambiguous_or_absurd_values_are_rejected(self):
        self.assertIsNone(normalize_financial_value(540, None))
        self.assertIsNone(normalize_financial_value(54_000_000, "crore"))
        payload = sanitize_financials({"revenue": 54_000_000, "net_income": -5_400_000}, "crore")
        self.assertEqual(payload["status"], "REJECTED")
        self.assertEqual(set(payload["rejected"]), {"revenue", "net_income"})
        self.assertEqual(payload["metrics"], {})

    def test_unavailable_contract_is_explicit(self):
        payload = unavailable_fundamentals()
        self.assertEqual(payload["status"], "UNAVAILABLE")
        self.assertEqual(payload["metrics"], {})
        self.assertIn("withheld", payload["message"])


if __name__ == "__main__":
    unittest.main()
