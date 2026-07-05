"""posting.py — posting engine: accounting event -> debit/credit lines (dual view)

Pure functions, no DB / HTTP dependency, directly unit-testable. The lines
returned for any event always have total debits == total credits (the
double-entry invariant).

Views:
- "financial": GAAP view, for banks / credit guarantors, under financial
  accounting standards.
- "tax": tax view, for the tax authority, under tax law (e.g. equipment
  costing <= NT$80,000 may be expensed in full at purchase).
Differences are "produced by rules": the same event posts differently under
each view by applying different rules, never by hand-tagging individual
transactions.
"""
from dataclasses import dataclass

from formosa_ledger.chart_of_accounts import (
    INCOME_CATEGORY_TO_ACCOUNT,
    EXPENSE_CATEGORY_TO_ACCOUNT,
    account_type, AcctType,
)

# ── Fixed account codes ──
CASH = "1101"            # 現金及銀行存款 Cash and bank deposits
AR = "1131"             # 應收帳款 Accounts receivable
PREPAID_EXPENSE = "1251"  # 預付費用 Prepaid expenses
SHAREHOLDER = "2200"     # 股東往來 Shareholder current account (single internal code)
SALARY_PAYABLE = "2102"  # 應付費用 Accrued expenses (incl. accrued salary)
CAPITAL = "3101"         # 股本 Share capital

# Tax law: equipment with a unit price <= NT$80,000 may be expensed in full at
# purchase (Taiwan Audit Guidelines for Profit-Seeking Enterprise Income Tax,
# 查核準則 §77-1). Statutory threshold, not a preference.
TAX_EXPENSE_THRESHOLD = 80000


@dataclass
class JournalLine:
    account: str
    debit: int = 0
    credit: int = 0


@dataclass
class AccountingEvent:
    """An accounting event (built from a Transaction, opening balance, or transfer)."""
    kind: str                      # income|expense|owner_draw|owner_reimburse|startup_cost|
                                   # salary|equipment|capital|asset_transfer
    amount: int
    category: str = ""             # your category (line_a / rent / tools ...)
    payment_source: str = "BANK"   # BANK (company account) | OWNER_POCKET (owner-paid/received)
                                   # | ACCRUE (accrued) | PREPAID (amortised from prepaid)
    asset_choice: str = "NA"       # CAPITALIZE | EXPENSE | NA (only meaningful for equipment)
    collected: bool = True         # income: True=cash received, False=invoiced/receivable
    account_code: str = ""         # explicitly set revenue/expense account (overrides category)
    asset_account: str = "1612"    # fixed-asset account when capitalising (default: computer equip.)
    date: str = ""
    description: str = ""


# Categories that are really "owner / capital" flows, not true expenses.
_OWNER_KINDS = {"owner_draw", "owner_reimburse"}


def _revenue_account(ev: AccountingEvent) -> str:
    # An account_code override must be a REVENUE account, otherwise it is ignored
    # and the category default is used (prevents revenue being posted to a
    # non-revenue account).
    if ev.account_code and account_type(ev.account_code) == AcctType.REVENUE:
        return ev.account_code
    return INCOME_CATEGORY_TO_ACCOUNT.get(ev.category, "4901")


def _expense_account(ev: AccountingEvent) -> str:
    # An account_code override must be an EXPENSE account, otherwise it is
    # ignored (prevents an expense being redirected into an asset account to
    # inflate the balance sheet).
    if ev.account_code and account_type(ev.account_code) == AcctType.EXPENSE:
        return ev.account_code
    return EXPENSE_CATEGORY_TO_ACCOUNT.get(ev.category, "5901")


def _funding_credit(ev: AccountingEvent) -> str:
    """Where the money came from: company account -> credit cash; owner-paid ->
    credit shareholder current account; accrued -> credit accrued expenses;
    amortised from prepaid -> credit prepaid expenses (an amortisation entry:
    debit expense / credit prepaid, cash untouched)."""
    if ev.payment_source == "OWNER_POCKET":
        return SHAREHOLDER
    if ev.payment_source == "ACCRUE":
        return SALARY_PAYABLE  # 2102 accrued expenses (incl. accrued salary)
    if ev.payment_source == "PREPAID":
        return PREPAID_EXPENSE  # 1251 prepaid expenses
    return CASH


def _equipment_effective_choice(ev: AccountingEvent, view: str) -> str:
    """Whether equipment is capitalised or expensed under this view
    (difference produced by rule).

    - financial: respect the user's choice.
    - tax: unit price <= NT$80,000 may be expensed; > 80,000 must be capitalised.
    """
    if view == "tax":
        return "EXPENSE" if ev.amount <= TAX_EXPENSE_THRESHOLD else "CAPITALIZE"
    # financial: high-value assets (>80k) are always capitalised (GAAP, and to
    # avoid producing an out-of-rule reverse book difference).
    if ev.amount > TAX_EXPENSE_THRESHOLD:
        return "CAPITALIZE"
    return ev.asset_choice if ev.asset_choice in ("CAPITALIZE", "EXPENSE") else "CAPITALIZE"


def posting_lines(ev: AccountingEvent, view: str = "financial") -> list[JournalLine]:
    """Convert one accounting event into balanced debit/credit lines (under view)."""
    amt = ev.amount
    k = ev.kind

    if k == "income":
        dr = CASH if ev.collected else AR
        return [JournalLine(dr, debit=amt), JournalLine(_revenue_account(ev), credit=amt)]

    if k == "expense":
        return [JournalLine(_expense_account(ev), debit=amt),
                JournalLine(_funding_credit(ev), credit=amt)]

    if k == "startup_cost":
        # Start-up costs are expensed (current GAAP); funding may be owner-paid.
        return [JournalLine("5113", debit=amt),
                JournalLine(_funding_credit(ev), credit=amt)]

    if k in _OWNER_KINDS:
        # Drawings / reimbursement: money leaves the company to the owner ->
        # debit shareholder current account, credit cash. NEVER hits P&L.
        return [JournalLine(SHAREHOLDER, debit=amt), JournalLine(CASH, credit=amt)]

    if k == "salary":
        credit = SALARY_PAYABLE if ev.payment_source == "ACCRUE" else CASH
        return [JournalLine("5101", debit=amt), JournalLine(credit, credit=amt)]

    if k == "equipment":
        choice = _equipment_effective_choice(ev, view)
        if choice == "CAPITALIZE":
            # Capitalise into fixed assets: honour the requested asset sub-account
            # (e.g. 1611 office / 1612 computer).
            asset_acct = (ev.account_code if account_type(ev.account_code) == AcctType.ASSET
                          else (ev.asset_account or "1612"))
            return [JournalLine(asset_acct, debit=amt),
                    JournalLine(_funding_credit(ev), credit=amt)]
        else:  # EXPENSE (expensing always goes to an expense account, never an asset code)
            return [JournalLine(EXPENSE_CATEGORY_TO_ACCOUNT.get("equipment", "5114"), debit=amt),
                    JournalLine(_funding_credit(ev), credit=amt)]

    if k == "capital":
        # Opening capital paid in: debit cash, credit share capital.
        return [JournalLine(CASH, debit=amt), JournalLine(CAPITAL, credit=amt)]

    if k == "asset_transfer":
        # Owner transfers personal equipment to the company: debit fixed assets
        # (at valuation), credit shareholder current account (company owes owner).
        return [JournalLine(ev.asset_account or "1612", debit=amt),
                JournalLine(SHAREHOLDER, credit=amt)]

    raise ValueError(f"unknown accounting event kind: {k!r}")


def assert_balanced(lines: list[JournalLine]) -> None:
    """Guard: journal lines must balance (debits == credits) or raise."""
    d = sum(l.debit for l in lines)
    c = sum(l.credit for l in lines)
    if d != c:
        raise ValueError(f"unbalanced entry: debit {d} != credit {c} — {lines}")
