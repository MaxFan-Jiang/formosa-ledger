"""test_depreciation_midmonth.py — regression test for the mid-month in-service off-by-one.

Straight-line depreciation must not charge a full month for the month an asset
entered service mid-month. An asset placed in service on the 15th should not
accrue the same depreciation as one placed in service on the 1st of the same
month. Depreciation for a mid-month acquisition begins the following month
(a conservative, common convention; the 1st-of-month case is unaffected).
"""
import unittest
from datetime import date

from formosa_ledger.depreciation import Asset, accumulated_depreciation, _months_in_service


class TestMidMonthInService(unittest.TestCase):
    def test_first_of_month_counts_that_month(self):
        # in service on the 1st: the month itself is a full depreciable month
        self.assertEqual(_months_in_service(date(2026, 1, 1), date(2026, 1, 31)), 1)

    def test_mid_month_does_not_count_partial_first_month(self):
        # in service on the 15th: the partial first month is NOT charged
        self.assertEqual(_months_in_service(date(2026, 1, 15), date(2026, 1, 31)), 0)

    def test_mid_month_starts_next_month(self):
        # in service 2026-01-15: first full depreciable month is February
        self.assertEqual(_months_in_service(date(2026, 1, 15), date(2026, 2, 28)), 1)

    def test_first_vs_mid_month_differ(self):
        first = Asset(cost=60_000, in_service=date(2026, 1, 1), life_years=5)
        mid = Asset(cost=60_000, in_service=date(2026, 1, 15), life_years=5)
        # by end of January the 1st-of-month asset has one month; the mid-month asset has none
        self.assertEqual(accumulated_depreciation(first, date(2026, 1, 31)), 1_000)
        self.assertEqual(accumulated_depreciation(mid, date(2026, 1, 31)), 0)

    def test_not_yet_in_service_still_zero(self):
        a = Asset(cost=60_000, in_service=date(2026, 6, 15), life_years=5)
        self.assertEqual(accumulated_depreciation(a, date(2026, 5, 1)), 0)


if __name__ == "__main__":
    unittest.main()
