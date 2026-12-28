import unittest
from decimal import Decimal

from scripts.update_indices import IndexUpdateError, merge_monthly, month_range, previous_complete_month


class UpdateIndicesTests(unittest.TestCase):
    def test_month_range_includes_both_ends(self):
        self.assertEqual(month_range("2024-11", "2025-02"), ["2024-11", "2024-12", "2025-01", "2025-02"])

    def test_previous_complete_month(self):
        self.assertEqual(previous_complete_month(__import__("datetime").date(2026, 12, 28)).isoformat(), "2026-11-30")

    def test_merge_requires_official_legal_rate_after_august_2024(self):
        ipca = {"2024-06": Decimal("0.46"), "2024-07": Decimal("0.38"), "2024-08": Decimal("0.20")}
        selic = {"2024-06": Decimal("0.79"), "2024-07": Decimal("0.91"), "2024-08": Decimal("0.87")}
        with self.assertRaisesRegex(IndexUpdateError, "Taxa Legal SGS 29543"):
            merge_monthly(ipca, selic, {})

    def test_merge_keeps_taxa_legal_as_separate_official_series(self):
        ipca = {"2024-06": Decimal("0.46"), "2024-07": Decimal("0.38"), "2024-08": Decimal("0.20")}
        selic = {"2024-06": Decimal("0.79"), "2024-07": Decimal("0.91"), "2024-08": Decimal("0.87")}
        legal = {"2024-08": Decimal("0.65")}
        rows = merge_monthly(ipca, selic, legal)
        self.assertIsNone(rows[0]["legal"])
        self.assertEqual(rows[-1]["legal"], 0.65)
        self.assertNotEqual(rows[-1]["legal"], rows[-1]["selic"] - rows[-1]["ipca"])

    def test_merge_rejects_missing_month(self):
        ipca = {"2024-06": Decimal("0.46"), "2024-08": Decimal("0.20")}
        selic = {"2024-06": Decimal("0.79"), "2024-07": Decimal("0.91"), "2024-08": Decimal("0.87")}
        legal = {"2024-08": Decimal("0.65")}
        with self.assertRaisesRegex(IndexUpdateError, "Falta IPCA"):
            merge_monthly(ipca, selic, legal)


if __name__ == "__main__":
    unittest.main()
