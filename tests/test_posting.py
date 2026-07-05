"""test_posting.py — the double-entry invariants of the posting engine (no DB / HTTP).

Run (from the repo root):
    python -m unittest discover -s tests -t .
"""
import unittest

from formosa_ledger.posting import (
    AccountingEvent, posting_lines, assert_balanced, SHAREHOLDER, CASH, AR, CAPITAL,
)
from formosa_ledger.chart_of_accounts import is_pl_account, is_bs_account, account_type, AcctType


def _sum(lines):
    return sum(l.debit for l in lines), sum(l.credit for l in lines)


def _accounts(lines):
    return {l.account for l in lines}


ALL_KINDS = [
    AccountingEvent(kind="income", amount=50000, category="line_a"),
    AccountingEvent(kind="income", amount=50000, category="line_a", collected=False),
    AccountingEvent(kind="expense", amount=3000, category="rent"),
    AccountingEvent(kind="expense", amount=3000, category="tools", payment_source="OWNER_POCKET"),
    AccountingEvent(kind="startup_cost", amount=20000, category="startup_cost", payment_source="OWNER_POCKET"),
    AccountingEvent(kind="owner_draw", amount=10000, category="owner_draw"),
    AccountingEvent(kind="owner_reimburse", amount=10000, category="owner_reimburse"),
    AccountingEvent(kind="salary", amount=40000, category="salary"),
    AccountingEvent(kind="equipment", amount=42350, category="equipment", asset_choice="CAPITALIZE"),
    AccountingEvent(kind="equipment", amount=150000, category="equipment", asset_choice="CAPITALIZE"),
    AccountingEvent(kind="capital", amount=1000000),
    AccountingEvent(kind="asset_transfer", amount=180000),
]


class TestPostingBalances(unittest.TestCase):
    def test_every_kind_balances_both_views(self):
        """Double-entry invariant: every event, every view, total debits == total credits."""
        for ev in ALL_KINDS:
            for view in ("financial", "tax"):
                lines = posting_lines(ev, view)
                d, c = _sum(lines)
                self.assertEqual(d, c, f"{ev.kind}/{view} debit {d} != credit {c}")
                assert_balanced(lines)  # must not raise


class TestClassification(unittest.TestCase):
    def test_income_collected_vs_receivable(self):
        cash_ev = AccountingEvent(kind="income", amount=50000, category="line_a", collected=True)
        ar_ev = AccountingEvent(kind="income", amount=50000, category="line_a", collected=False)
        self.assertIn(CASH, _accounts(posting_lines(cash_ev)))
        self.assertIn(AR, _accounts(posting_lines(ar_ev)))
        # income category line_a -> 4101
        self.assertIn("4101", _accounts(posting_lines(cash_ev)))

    def test_expense_funding_source(self):
        bank = AccountingEvent(kind="expense", amount=3000, category="rent", payment_source="BANK")
        pocket = AccountingEvent(kind="expense", amount=3000, category="rent", payment_source="OWNER_POCKET")
        self.assertIn(CASH, _accounts(posting_lines(bank)))
        self.assertIn(SHAREHOLDER, _accounts(posting_lines(pocket)))
        self.assertNotIn(CASH, _accounts(posting_lines(pocket)))

    def test_owner_draw_never_hits_pl(self):
        """Red line: drawings / reimbursement can never hit P&L (never become an expense or revenue)."""
        for kind in ("owner_draw", "owner_reimburse"):
            ev = AccountingEvent(kind=kind, amount=10000, category=kind)
            lines = posting_lines(ev)
            for l in lines:
                self.assertFalse(is_pl_account(l.account),
                                 f"{kind} must not touch a P&L account, but touched {l.account}")
            self.assertEqual(_accounts(lines), {SHAREHOLDER, CASH})

    def test_owner_draw_is_debit_shareholder(self):
        ev = AccountingEvent(kind="owner_draw", amount=10000)
        lines = posting_lines(ev)
        sh = [l for l in lines if l.account == SHAREHOLDER][0]
        self.assertEqual(sh.debit, 10000)  # debit shareholder current account

    def test_startup_cost_owner_pocket(self):
        ev = AccountingEvent(kind="startup_cost", amount=20000, payment_source="OWNER_POCKET")
        lines = posting_lines(ev)
        self.assertIn("5113", _accounts(lines))        # start-up costs (expense)
        self.assertIn(SHAREHOLDER, _accounts(lines))   # company owes owner

    def test_capital_goes_to_equity(self):
        ev = AccountingEvent(kind="capital", amount=1000000)
        lines = posting_lines(ev)
        self.assertIn(CAPITAL, _accounts(lines))
        self.assertEqual(account_type(CAPITAL), AcctType.EQUITY)
        cap = [l for l in lines if l.account == CAPITAL][0]
        self.assertEqual(cap.credit, 1000000)

    def test_asset_transfer_builds_asset_and_shareholder(self):
        """Personal equipment transfer: company asset up (debit fixed assets) + company owes owner up (credit shareholder)."""
        ev = AccountingEvent(kind="asset_transfer", amount=180000, asset_account="1612")
        lines = posting_lines(ev)
        asset = [l for l in lines if l.account == "1612"][0]
        sh = [l for l in lines if l.account == SHAREHOLDER][0]
        self.assertEqual(asset.debit, 180000)
        self.assertEqual(sh.credit, 180000)
        self.assertTrue(is_bs_account("1612"))


class TestDualViewEquipment(unittest.TestCase):
    def test_small_equipment_capitalized_in_financial_expensed_in_tax(self):
        """<= 80k equipment: financial view capitalises (asset), tax view expenses in full — difference by rule."""
        ev = AccountingEvent(kind="equipment", amount=42350, asset_choice="CAPITALIZE",
                             asset_account="1612")
        fin = posting_lines(ev, "financial")
        tax = posting_lines(ev, "tax")
        # financial: into fixed assets
        self.assertIn("1612", _accounts(fin))
        self.assertEqual(account_type("1612"), AcctType.ASSET)
        # tax: expensed (5114)
        self.assertIn("5114", _accounts(tax))
        self.assertEqual(account_type("5114"), AcctType.EXPENSE)
        self.assertNotIn("1612", _accounts(tax))

    def test_large_equipment_capitalized_in_both(self):
        """> 80k equipment: capitalised in both views."""
        ev = AccountingEvent(kind="equipment", amount=150000, asset_choice="CAPITALIZE",
                             asset_account="1612")
        for view in ("financial", "tax"):
            self.assertIn("1612", _accounts(posting_lines(ev, view)))


if __name__ == "__main__":
    unittest.main()
