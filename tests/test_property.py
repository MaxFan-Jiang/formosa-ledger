"""test_property.py — property / fuzz tests: throw thousands of random books, the accounting invariants must never break.

This is the "you can trust it without understanding accounting" defence: no
matter how the transactions are combined,
(1) every entry balances (2) the trial balance balances (3) A = L + E
(4) drawings/reimbursement never hit P&L (5) net income = revenue - expenses.
"""
import random
import unittest

from formosa_ledger.posting import AccountingEvent, posting_lines, assert_balanced
from formosa_ledger.classify import all_lines
from formosa_ledger.ledger import aggregate, trial_balance, balance_sheet, income_statement
from formosa_ledger.chart_of_accounts import is_pl_account

ITERATIONS = 4000

KINDS = ["income", "expense", "startup_cost", "owner_draw", "owner_reimburse",
         "salary", "equipment", "capital", "asset_transfer"]
INCOME_CATS = ["line_a", "line_b", "line_c", "line_d", "retainer", "other_income"]
EXPENSE_CATS = ["rent", "tools", "advertising", "travel", "insurance", "education",
                "supplies", "professional", "hosting", "domain", "other_expense"]


def _random_event(rng):
    kind = rng.choice(KINDS)
    amount = rng.randint(1, 2_000_000)
    ev = AccountingEvent(kind=kind, amount=amount)
    if kind == "income":
        ev.category = rng.choice(INCOME_CATS)
        ev.collected = rng.random() < 0.7
    elif kind in ("expense", "startup_cost"):
        ev.category = rng.choice(EXPENSE_CATS)
        ev.payment_source = rng.choice(["BANK", "OWNER_POCKET"])
    elif kind == "salary":
        ev.payment_source = rng.choice(["BANK", "ACCRUE"])
    elif kind == "equipment":
        ev.category = "equipment"
        ev.payment_source = rng.choice(["BANK", "OWNER_POCKET"])
        ev.asset_choice = rng.choice(["CAPITALIZE", "EXPENSE"])
        ev.asset_account = rng.choice(["1611", "1612"])
    return ev


class TestInvariantsUnderFuzz(unittest.TestCase):
    def test_invariants_hold_across_random_books(self):
        rng = random.Random(42)  # fixed seed, reproducible
        for n in range(ITERATIONS):
            view = rng.choice(["financial", "tax"])
            events = [_random_event(rng) for _ in range(rng.randint(1, 40))]

            all_j = []
            for ev in events:
                lines = posting_lines(ev, view)
                # (1) every entry balances
                assert_balanced(lines)
                # (4) drawings/reimbursement must not touch P&L
                if ev.kind in ("owner_draw", "owner_reimburse"):
                    for l in lines:
                        self.assertFalse(is_pl_account(l.account),
                                         f"iter {n}: {ev.kind} touched P&L account {l.account}")
                all_j.extend(lines)

            bal = aggregate(all_j)
            tb = trial_balance(bal)
            bs = balance_sheet(bal)
            is_ = income_statement(bal)

            # (2) trial balance balances
            self.assertTrue(tb["balanced"], f"iter {n}: unbalanced TB {tb['total_debit']} vs {tb['total_credit']}")
            # (3) A = L + E
            self.assertTrue(bs["balanced"], f"iter {n}: BS off by {bs['difference']}")
            self.assertEqual(bs["difference"], 0)
            # (5) net income = revenue - expenses
            self.assertEqual(is_["net_income"],
                             is_["revenue"]["total"] - is_["expenses"]["total"],
                             f"iter {n}: net income mismatch")

    def test_reversals_keep_balance(self):
        """Still balances when reversals (negative amounts) are mixed in."""
        from types import SimpleNamespace
        rng = random.Random(7)
        for n in range(500):
            txns = []
            for _ in range(rng.randint(1, 20)):
                sign = rng.choice([1, 1, 1, -1])  # occasional reversal
                typ = rng.choice(["income", "expense"])
                cat = rng.choice(INCOME_CATS if typ == "income" else EXPENSE_CATS)
                txns.append(SimpleNamespace(type=typ, category=cat,
                                            amount=sign * rng.randint(1, 500000),
                                            payment_source=rng.choice(["BANK", "OWNER_POCKET"])))
            bs = balance_sheet(aggregate(all_lines(txns)))
            self.assertTrue(bs["balanced"], f"iter {n}: unbalanced after reversals, off by {bs['difference']}")


if __name__ == "__main__":
    unittest.main()
