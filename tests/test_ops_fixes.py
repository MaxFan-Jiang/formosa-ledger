"""test_ops_fixes.py — regression tests for three engine behaviours.

(1) Tax-view depreciation dedup: an asset <= 80k already expensed in the tax
    view must not also be depreciated (a double-counting bug).
(2) Receivable-collection lifecycle: collected_date matures to cash; reports
    dated before collection are unaffected.
(3) PREPAID amortisation path: debit expense / credit 1251 prepaid expenses,
    without touching cash or the shareholder current account.
"""
import unittest
from datetime import date
from types import SimpleNamespace

from formosa_ledger.classify import classify, transaction_lines, all_lines
from formosa_ledger.depreciation import Asset
from formosa_ledger.ledger import aggregate, balance_sheet
from formosa_ledger.posting import AccountingEvent, posting_lines, assert_balanced
from formosa_ledger.service import _depreciable_assets


def txn(**kw):
    base = dict(type="expense", category="other_expense", amount=0, description="")
    base.update(kw)
    return SimpleNamespace(**base)


class TestTaxViewDepreciationDedup(unittest.TestCase):
    """A <= 80k asset is expensed in the tax view; it must not also be depreciated."""

    def setUp(self):
        self.small = Asset(cost=50_000, in_service=date(2026, 5, 1), life_years=5)    # expensed in tax view
        self.big = Asset(cost=147_600, in_service=date(2026, 5, 1), life_years=5)     # capitalised in both

    def test_tax_view_excludes_expensed_assets(self):
        kept = _depreciable_assets([self.small, self.big], "tax")
        self.assertEqual(kept, [self.big])

    def test_boundary_80k_expensed_in_tax(self):
        # exactly 80k = may be expensed in full in the tax view (posting rule uses <=), depreciation excluded too
        at_threshold = Asset(cost=80_000, in_service=date(2026, 5, 1), life_years=5)
        self.assertEqual(_depreciable_assets([at_threshold], "tax"), [])

    def test_financial_view_keeps_all(self):
        kept = _depreciable_assets([self.small, self.big], "financial")
        self.assertEqual(kept, [self.small, self.big])


class TestCollectedDateLifecycle(unittest.TestCase):
    """Receivable -> cash: judged by the report basis date (as_of); does not retroactively pollute old reports."""

    def _ar_txn(self):
        # invoiced 2026-04-29, collected 2026-05-20
        return txn(type="income", category="line_a", amount=45_000,
                   collected=False, collected_date=date(2026, 5, 20),
                   date=date(2026, 4, 29))

    def _debit_account(self, lines):
        return next(l.account for l in lines if l.debit > 0)

    def test_before_collection_stays_ar(self):
        # 2026-04-30 basis date: still a receivable (1131)
        lines = transaction_lines(self._ar_txn(), as_of=date(2026, 4, 30))
        self.assertEqual(self._debit_account(lines), "1131")

    def test_on_or_after_collection_becomes_cash(self):
        for asof in (date(2026, 5, 20), date(2026, 7, 2)):
            lines = transaction_lines(self._ar_txn(), as_of=asof)
            self.assertEqual(self._debit_account(lines), "1101", f"as_of={asof}")

    def test_no_asof_keeps_stored_flag(self):
        # no as_of (pure engine call) = keep the stored collected flag, same as before the fix
        lines = transaction_lines(self._ar_txn())
        self.assertEqual(self._debit_account(lines), "1131")

    def test_no_collected_date_stays_ar_forever(self):
        t = txn(type="income", category="line_a", amount=1000, collected=False)
        lines = transaction_lines(t, as_of=date(2030, 1, 1))
        self.assertEqual(self._debit_account(lines), "1131")

    def test_bs_still_balances_across_lifecycle(self):
        txns = [self._ar_txn(), txn(category="rent", amount=5000, payment_source="OWNER_POCKET")]
        for asof in (date(2026, 4, 30), date(2026, 7, 2)):
            bs = balance_sheet(aggregate(all_lines(txns, as_of=asof)))
            self.assertTrue(bs["balanced"], f"as_of={asof}")


class TestPrepaidAmortization(unittest.TestCase):
    """PREPAID funding source: an expense matures out of 1251 prepaid expenses (debit expense / credit prepaid)."""

    def test_prepaid_credit_goes_to_1251(self):
        ev = AccountingEvent(kind="expense", amount=12_500, category="rent",
                             payment_source="PREPAID")
        lines = posting_lines(ev)
        assert_balanced(lines)
        accts = {l.account: (l.debit, l.credit) for l in lines}
        self.assertEqual(accts["5102"], (12_500, 0))   # debit: rent expense
        self.assertEqual(accts["1251"], (0, 12_500))   # credit: prepaid expenses
        self.assertNotIn("1101", accts)                # cash untouched
        self.assertNotIn("2200", accts)                # shareholder current account untouched

    def test_prepaid_via_classify_and_both_views(self):
        t = txn(category="rent", amount=12_500, payment_source="PREPAID")
        for view in ("financial", "tax"):
            lines = transaction_lines(t, view)
            accts = {l.account for l in lines}
            self.assertEqual(accts, {"5102", "1251"}, f"view={view}")

    def test_amortization_reduces_prepaid_balance(self):
        # opening prepaid 80,000, amortise two months of 12,500 -> balance 55,000
        from formosa_ledger.posting import JournalLine
        opening = [JournalLine("1251", debit=80_000), JournalLine("2200", credit=80_000)]
        amort = all_lines([
            txn(category="rent", amount=12_500, payment_source="PREPAID"),
            txn(category="rent", amount=12_500, payment_source="PREPAID"),
        ])
        bal = aggregate(opening + amort)
        self.assertEqual(bal.get("1251"), 55_000)


if __name__ == "__main__":
    unittest.main()
