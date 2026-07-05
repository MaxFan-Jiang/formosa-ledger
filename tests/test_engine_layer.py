"""test_engine_layer.py — adapter (classify) / opening balance / depreciation"""
import unittest
from datetime import date
from types import SimpleNamespace

from formosa_ledger.classify import classify, transaction_lines, all_lines
from formosa_ledger.ledger import aggregate, balance_sheet, income_statement
from formosa_ledger.opening_balance import opening_residual, build_opening_entry
from formosa_ledger.depreciation import Asset, accumulated_depreciation, book_value, period_depreciation


def txn(**kw):
    base = dict(type="expense", category="other_expense", amount=0, description="")
    base.update(kw)
    return SimpleNamespace(**base)


class TestClassifyAdapter(unittest.TestCase):
    def test_category_to_kind(self):
        self.assertEqual(classify(txn(type="income", category="line_a", amount=100)).kind, "income")
        self.assertEqual(classify(txn(category="owner_draw", amount=100)).kind, "owner_draw")
        self.assertEqual(classify(txn(category="startup_cost", amount=100)).kind, "startup_cost")
        self.assertEqual(classify(txn(category="equipment", amount=100)).kind, "equipment")
        self.assertEqual(classify(txn(category="rent", amount=100)).kind, "expense")

    def test_equipment_capitalize_only_when_registered(self):
        # unregistered fixed asset (no fixed_asset_id) -> expensed (prevents ghost assets)
        self.assertEqual(classify(txn(category="equipment", amount=100)).asset_choice, "EXPENSE")
        # registered fixed asset -> capitalised
        self.assertEqual(classify(txn(category="equipment", amount=100, fixed_asset_id=5)).asset_choice, "CAPITALIZE")
        # an explicit choice is always honoured
        self.assertEqual(classify(txn(category="equipment", amount=100, asset_choice="CAPITALIZE")).asset_choice, "CAPITALIZE")

    def test_reversal_swaps_debit_credit(self):
        normal = transaction_lines(txn(type="income", category="line_a", amount=1000))
        reversal = transaction_lines(txn(type="income", category="line_a", amount=-1000))
        # after reversal, debit/credit swap on the same account
        n = {l.account: (l.debit, l.credit) for l in normal}
        r = {l.account: (l.debit, l.credit) for l in reversal}
        for acct in n:
            self.assertEqual((n[acct][1], n[acct][0]), r[acct])

    def test_real_data_flows_to_balanced_bs(self):
        txns = [
            txn(type="income", category="line_a", amount=88_600),
            txn(type="expense", category="rent", amount=23_800),
            txn(type="expense", category="owner_draw", amount=30_000),
        ]
        bs = balance_sheet(aggregate(all_lines(txns)))
        self.assertTrue(bs["balanced"])


class TestOpeningBalance(unittest.TestCase):
    def test_residual_detects_gap(self):
        # capital 1,000,000, actual bank 850,000 -> 150,000 still needs classifying (start-up costs spent)
        self.assertEqual(opening_residual(1_000_000, 850_000), 150_000)

    def test_build_balances_when_classified(self):
        lines = build_opening_entry(registered_capital=1_000_000, actual_bank=850_000,
                                    startup_expensed=150_000)
        # no exception == balanced; the aggregated BS also balances
        bs = balance_sheet(aggregate(lines))
        self.assertTrue(bs["balanced"])

    def test_unbalanced_opening_rejected(self):
        with self.assertRaises(ValueError):
            build_opening_entry(registered_capital=1_000_000, actual_bank=850_000)  # 150,000 unclassified


class TestDepreciation(unittest.TestCase):
    def test_straight_line_accumulated(self):
        a = Asset(cost=120_000, in_service=date(2026, 1, 1), life_years=3)  # 36 months
        # by 2026-12 = 12 months -> 120000*12/36 = 40000
        self.assertEqual(accumulated_depreciation(a, date(2026, 12, 1)), 40_000)
        self.assertEqual(book_value(a, date(2026, 12, 1)), 80_000)

    def test_capped_at_cost(self):
        a = Asset(cost=120_000, in_service=date(2020, 1, 1), life_years=3)
        self.assertEqual(accumulated_depreciation(a, date(2030, 1, 1)), 120_000)  # never exceeds cost

    def test_not_yet_in_service(self):
        a = Asset(cost=120_000, in_service=date(2026, 6, 1), life_years=3)
        self.assertEqual(accumulated_depreciation(a, date(2026, 1, 1)), 0)

    def test_tax_vs_financial_life_differ(self):
        a = Asset(cost=120_000, in_service=date(2026, 1, 1), life_years=5, tax_life_years=3)
        fin = accumulated_depreciation(a, date(2026, 12, 1), "financial")  # 5y slower
        tax = accumulated_depreciation(a, date(2026, 12, 1), "tax")        # 3y faster
        self.assertLess(fin, tax)


if __name__ == "__main__":
    unittest.main()
