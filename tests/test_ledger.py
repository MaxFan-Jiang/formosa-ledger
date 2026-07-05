"""test_ledger.py — end to end: a realistic set of transactions must produce three balancing statements.

Scenario: a one-person company. Paid-in capital NT$1,000,000, owner-paid
start-up costs and tools, an equipment transfer from the owner, and a small
drawing.
"""
import unittest

from formosa_ledger.posting import AccountingEvent, posting_lines
from formosa_ledger.ledger import aggregate, trial_balance, income_statement, balance_sheet


def post_all(events, view="financial"):
    lines = []
    for ev in events:
        lines.extend(posting_lines(ev, view))
    return lines


# Demonstration scenario (all figures fictional).
DEMO_SCENARIO = [
    AccountingEvent(kind="capital", amount=1_000_000),
    AccountingEvent(kind="startup_cost", amount=20_000, payment_source="OWNER_POCKET"),
    AccountingEvent(kind="expense", amount=23_800, category="rent", payment_source="BANK"),
    AccountingEvent(kind="expense", amount=15_000, category="tools", payment_source="OWNER_POCKET"),
    AccountingEvent(kind="income", amount=88_600, category="line_a", collected=True),
    AccountingEvent(kind="asset_transfer", amount=180_000, asset_account="1612"),
    AccountingEvent(kind="equipment", amount=42_350, asset_choice="CAPITALIZE",
                    asset_account="1612", payment_source="BANK"),
    AccountingEvent(kind="owner_draw", amount=30_000),
]


class TestLedgerEndToEnd(unittest.TestCase):
    def setUp(self):
        self.bal = aggregate(post_all(DEMO_SCENARIO))
        self.is_ = income_statement(self.bal)
        self.bs = balance_sheet(self.bal)

    def test_trial_balance_balanced(self):
        tb = trial_balance(self.bal)
        self.assertTrue(tb["balanced"])
        self.assertEqual(tb["total_debit"], tb["total_credit"])

    def test_income_statement_excludes_owner_draw(self):
        # expenses = startup 20000 + rent 23800 + tools 15000 = 58800 (excludes the 30000 drawing)
        self.assertEqual(self.is_["expenses"]["total"], 58_800)
        self.assertEqual(self.is_["revenue"]["total"], 88_600)
        self.assertEqual(self.is_["net_income"], 88_600 - 58_800)  # 29,800
        # the 30000 drawing must not appear in any expense line
        for item in self.is_["expenses"]["items"]:
            self.assertNotEqual(item["amount"], 30_000)

    def test_balance_sheet_balances(self):
        self.assertTrue(self.bs["balanced"], f"difference {self.bs['difference']}")
        self.assertEqual(self.bs["assets"]["total"], 1_214_800)
        self.assertEqual(self.bs["total_liab_equity"], 1_214_800)

    def test_capital_in_equity(self):
        eq = {e["account"]: e["amount"] for e in self.bs["equity"]["items"]}
        self.assertEqual(eq.get("3101"), 1_000_000)        # share capital
        self.assertEqual(eq.get("3999"), 29_800)           # profit for the period

    def test_fixed_assets_capitalized(self):
        assets = {a["account"]: a["amount"] for a in self.bs["assets"]["items"]}
        self.assertEqual(assets.get("1612"), 222_350)      # transfer 180000 + new purchase 42,350

    def test_shareholder_shows_as_payable(self):
        """Owner-paid 215k - drawing 30k = company owes owner 185k -> liability 2201."""
        liab = {l["account"]: l["amount"] for l in self.bs["liabilities"]["items"]}
        self.assertEqual(liab.get("2201"), 185_000)


class TestShareholderReceivableBranch(unittest.TestCase):
    """Drawing exceeds advances: shareholder current account becomes 'owner owes company' -> asset 2202."""
    def test_overdraw_becomes_receivable(self):
        events = [
            AccountingEvent(kind="capital", amount=1_000_000),
            AccountingEvent(kind="owner_draw", amount=50_000),
        ]
        bs = balance_sheet(aggregate(post_all(events)))
        assets = {a["account"]: a["amount"] for a in bs["assets"]["items"]}
        self.assertEqual(assets.get("2202"), 50_000)
        self.assertTrue(bs["balanced"])


class TestDualViewArticulation(unittest.TestCase):
    """The same transactions balance under both views, and the tax view shows higher expense (equipment expensed)."""
    def test_both_views_balance_and_differ(self):
        events = [
            AccountingEvent(kind="capital", amount=1_000_000),
            AccountingEvent(kind="equipment", amount=50_000, asset_choice="CAPITALIZE",
                            asset_account="1612", payment_source="BANK"),
        ]
        fin = balance_sheet(aggregate(post_all(events, "financial")))
        tax_bal = aggregate(post_all(events, "tax"))
        tax_is = income_statement(tax_bal)
        tax_bs = balance_sheet(tax_bal)
        self.assertTrue(fin["balanced"])
        self.assertTrue(tax_bs["balanced"])
        # financial: equipment is an asset, expense 0; tax: equipment expensed 50k
        fin_assets = {a["account"]: a["amount"] for a in fin["assets"]["items"]}
        self.assertEqual(fin_assets.get("1612"), 50_000)
        self.assertEqual(tax_is["expenses"]["total"], 50_000)


if __name__ == "__main__":
    unittest.main()
