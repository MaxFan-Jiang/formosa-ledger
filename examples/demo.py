"""demo.py — a runnable end-to-end demonstration (no database required).

Builds a fictional one-person company's books from a handful of events, then
prints the balance sheet and income statement under both the financial and the
tax view, showing that:

- the books balance (assets = liabilities + equity) by construction;
- owner drawings never become an asset or an expense;
- the same equipment purchase is capitalised in the financial view but expensed
  in the tax view, purely by rule.

Run:  python examples/demo.py

All figures are fictional and for demonstration only.
"""
import os
import sys
from datetime import date

# Allow running directly from the repo root without installing (pip install -e .).
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from formosa_ledger.posting import AccountingEvent, posting_lines
from formosa_ledger.classify import all_lines
from formosa_ledger.depreciation import Asset, depreciation_lines
from formosa_ledger.ledger import (
    aggregate, balance_sheet, income_statement, trial_balance,
)
from formosa_ledger.chart_of_accounts import account_name_en

# Presentation-only shareholder sub-accounts (see ledger.py) have no entry in
# the chart of accounts, so give them English labels here for the demo output.
_PRESENTATION_NAMES = {
    "2201": "Shareholder current acct (payable)",
    "2202": "Shareholder receivable",
}


def _en_name(code: str) -> str:
    return _PRESENTATION_NAMES.get(code) or account_name_en(code)


# A fictional demo company. Nothing here maps to a real entity.
DEMO_COMPANY = "Beryl Tidewater Studio Ltd."

# The opening event and the first months of operating events (all figures fictional).
EVENTS = [
    AccountingEvent(kind="capital", amount=1_000_000),                       # paid-in capital
    AccountingEvent(kind="startup_cost", amount=20_000, payment_source="OWNER_POCKET"),
    AccountingEvent(kind="expense", amount=23_800, category="rent", payment_source="BANK"),
    AccountingEvent(kind="expense", amount=15_000, category="tools", payment_source="OWNER_POCKET"),
    AccountingEvent(kind="income", amount=88_600, category="line_a", collected=True),
    AccountingEvent(kind="income", amount=45_000, category="line_b", collected=False),  # receivable
    AccountingEvent(kind="asset_transfer", amount=180_000, asset_account="1612"),        # owner's laptop, etc.
    AccountingEvent(kind="equipment", amount=42_350, asset_choice="CAPITALIZE",
                    asset_account="1612", payment_source="BANK"),
    AccountingEvent(kind="owner_draw", amount=30_000),                        # owner takes some money back
]

# One depreciable fixed asset (> 80k, so it is capitalised and depreciated in both views).
ASSETS = [
    Asset(cost=180_000, in_service=date(2026, 3, 1), life_years=5, tax_life_years=3),
]

AS_OF = date(2026, 6, 30)
PERIOD_FROM = date(2026, 1, 1)


def _lines_for(view: str):
    lines = []
    for ev in EVENTS:
        lines.extend(posting_lines(ev, view))
    lines.extend(depreciation_lines(ASSETS, PERIOD_FROM, AS_OF, view))
    return lines


def _print_statement(title, sections):
    print(f"\n  {title}")
    print("  " + "-" * 46)
    for label, block in sections:
        print(f"  {label}")
        for item in block["items"]:
            name = _en_name(item["account"])
            print(f"    {item['account']}  {name:<36} {item['amount']:>12,}")
        print(f"    {'':>6}{'TOTAL':<36} {block['total']:>12,}")


def show_view(view: str):
    lines = _lines_for(view)
    bal = aggregate(lines)
    bs = balance_sheet(bal)
    is_ = income_statement(bal)
    tb = trial_balance(bal)

    print("\n" + "=" * 52)
    print(f"  {DEMO_COMPANY}")
    print(f"  view = {view.upper()}   as of {AS_OF.isoformat()}")
    print("=" * 52)

    _print_statement("BALANCE SHEET", [
        ("ASSETS", bs["assets"]),
        ("LIABILITIES", bs["liabilities"]),
        ("EQUITY", bs["equity"]),
    ])
    print(f"\n  Assets = Liabilities + Equity : "
          f"{bs['assets']['total']:,} = {bs['total_liab_equity']:,}"
          f"  [{'BALANCED' if bs['balanced'] else 'OFF by ' + format(bs['difference'], ',')}]")

    _print_statement("INCOME STATEMENT", [
        ("REVENUE", is_["revenue"]),
        ("EXPENSES", is_["expenses"]),
    ])
    print(f"\n  Net income          : {is_['net_income']:>12,}")
    print(f"  Est. income tax     : {is_['tax_estimate']:>12,}")
    print(f"  Trial balance       : "
          f"debits {tb['total_debit']:,} = credits {tb['total_credit']:,}"
          f"  [{'BALANCED' if tb['balanced'] else 'UNBALANCED'}]")


def main():
    for view in ("financial", "tax"):
        show_view(view)
    print("\n" + "=" * 52)
    print("  Note the difference: in the FINANCIAL view the NT$42,350")
    print("  equipment sits in fixed assets; in the TAX view it is")
    print("  expensed in full (unit price <= NT$80,000). Same event,")
    print("  different rule, both books balance.")
    print("=" * 52 + "\n")


if __name__ == "__main__":
    main()
