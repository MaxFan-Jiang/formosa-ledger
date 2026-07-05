"""ledger.py — aggregate journal lines -> trial balance / income statement / balance sheet

Consumes the JournalLine stream produced by posting.py (from transactions +
opening balances + depreciation), aggregates it into account balances, then
derives the three statements. The balance sheet balances A = L + E by
construction (every entry balances -> sum of balances = 0 -> trial balance
always balances).

Shareholder current account (2200) presentation split:
- net credit balance (company owes owner) -> liability "2201".
- net debit balance (owner owes company) -> asset "2202" (interest should be imputed).
"""
from formosa_ledger.chart_of_accounts import (
    ACCOUNTS, AcctType, account_type, account_name, is_contra,
)
from formosa_ledger.posting import SHAREHOLDER

# Presentation-only sub-accounts for the shareholder current account (not posting accounts).
SH_PAYABLE = "2201"   # company owes owner (liability)
SH_RECEIVABLE = "2202"  # owner owes company (asset, impute interest)
_SH_NAMES = {SH_PAYABLE: "股東往來－公司應付股東", SH_RECEIVABLE: "股東借款－股東應付公司"}


def aggregate(lines) -> dict[str, int]:
    """Aggregate lines into account balances: balance = sum(debit) - sum(credit)."""
    bal: dict[str, int] = {}
    for l in lines:
        bal[l.account] = bal.get(l.account, 0) + l.debit - l.credit
    return bal


def trial_balance(balances: dict[str, int]) -> dict:
    """A real trial balance: list each account's balance, total debits/credits. Balanced by construction."""
    rows = []
    total_debit = 0
    total_credit = 0
    for acct in sorted(balances):
        b = balances[acct]
        if b == 0:
            continue
        debit = b if b > 0 else 0
        credit = -b if b < 0 else 0
        total_debit += debit
        total_credit += credit
        rows.append({"account": acct, "name": account_name(acct),
                     "debit": debit, "credit": credit})
    return {"rows": rows, "total_debit": total_debit, "total_credit": total_credit,
            "balanced": total_debit == total_credit}


def income_statement(balances: dict[str, int]) -> dict:
    """Income statement: revenue (credit-positive) - expenses (debit-positive) = net income."""
    revenue, expense = [], []
    total_rev = total_exp = 0
    for acct, b in balances.items():
        t = account_type(acct)
        if t == AcctType.REVENUE:
            amt = -b  # revenue is credit-positive
            if amt:
                revenue.append({"account": acct, "name": account_name(acct), "amount": amt})
                total_rev += amt
        elif t == AcctType.EXPENSE:
            amt = b   # expense is debit-positive
            if amt:
                expense.append({"account": acct, "name": account_name(acct), "amount": amt})
                total_exp += amt
    revenue.sort(key=lambda x: -x["amount"])
    expense.sort(key=lambda x: -x["amount"])
    net = total_rev - total_exp
    return {
        "revenue": {"items": revenue, "total": total_rev},
        "expenses": {"items": expense, "total": total_exp},
        "net_income": net,
        "tax_estimate": estimate_income_tax(net),
    }


def estimate_income_tax(net_income: int) -> int:
    """Profit-seeking enterprise income tax estimate (Taiwan Income Tax Act §5):
    <= 120,000 exempt; above that, 20% of net income, but the tax may not exceed
    half of the portion over 120,000. The half-cap is only binding below net
    income of 200,000 (crossover: 0.2x = (x-120000)/2 -> x = 200000), so the
    formula below equals the statutory quick-calculation table across the whole range."""
    if net_income <= 120000:
        return 0
    return min(int(net_income * 0.2), (net_income - 120000) // 2)


def balance_sheet(balances: dict[str, int], net_income: int | None = None,
                  retained_earnings_adjust: int = 0) -> dict:
    """Balance sheet. net_income is computed from income_statement if not given.
    retained_earnings_adjust: prior-year realised profit/loss (period-close
    effect), folded into retained earnings 3201 so net_income reflects only the
    current period and prior years land in 3201 (avoids double-counting across
    years, see service.balance_sheet)."""
    if net_income is None:
        net_income = income_statement(balances)["net_income"]

    assets, liabilities, equity = [], [], []
    total_assets = total_liab = total_equity = 0

    for acct, b in balances.items():
        if acct == SHAREHOLDER:
            continue  # shareholder current account has special presentation, below
        t = account_type(acct)
        if t == AcctType.ASSET:
            amt = b  # assets are debit-positive; a contra (accum. dep.) is negative -> a deduction
            if amt:
                assets.append({"account": acct, "name": account_name(acct), "amount": amt})
                total_assets += amt
        elif t == AcctType.LIABILITY:
            amt = -b
            if amt:
                liabilities.append({"account": acct, "name": account_name(acct), "amount": amt})
                total_liab += amt
        elif t == AcctType.EQUITY:
            amt = -b
            if amt:
                equity.append({"account": acct, "name": account_name(acct), "amount": amt})
                total_equity += amt

    # Shareholder current account: split presentation by net direction.
    sh = balances.get(SHAREHOLDER, 0)
    if sh < 0:        # net credit: company owes owner -> liability
        amt = -sh
        liabilities.append({"account": SH_PAYABLE, "name": _SH_NAMES[SH_PAYABLE], "amount": amt})
        total_liab += amt
    elif sh > 0:      # net debit: owner owes company -> asset (shareholder receivable)
        assets.append({"account": SH_RECEIVABLE, "name": _SH_NAMES[SH_RECEIVABLE], "amount": sh})
        total_assets += sh

    # Prior-year profit/loss carried to retained earnings (3201)
    if retained_earnings_adjust:
        existing = next((e for e in equity if e["account"] == "3201"), None)
        if existing:
            existing["amount"] += retained_earnings_adjust
        else:
            equity.append({"account": "3201", "name": account_name("3201"),
                           "amount": retained_earnings_adjust})
        total_equity += retained_earnings_adjust

    # Current-period profit/loss into equity
    if net_income:
        equity.append({"account": "3999", "name": account_name("3999"), "amount": net_income})
        total_equity += net_income

    assets.sort(key=lambda x: x["account"])
    liabilities.sort(key=lambda x: x["account"])
    equity.sort(key=lambda x: x["account"])

    diff = total_assets - (total_liab + total_equity)
    return {
        "assets": {"items": assets, "total": total_assets},
        "liabilities": {"items": liabilities, "total": total_liab},
        "equity": {"items": equity, "total": total_equity},
        "net_income": net_income,
        "total_liab_equity": total_liab + total_equity,
        "balanced": diff == 0,
        "difference": diff,
    }
