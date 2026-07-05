"""chart_of_accounts.py — Chart of Accounts (會計科目表)

Every account carries an ``account_type``; reports place accounts automatically
by type. Codes follow the Taiwan four-digit convention
(asset 1 / liability 2 / equity 3 / revenue 4 / expense 5).

Account names are canonical in Traditional Chinese (this is a Taiwan-focused
engine); an English gloss is provided in the ``EN_NAMES`` table for readers who
do not read Chinese. The two ``*_CATEGORY_TO_ACCOUNT`` maps below are the one
place you customise for your own business lines — see the note there.
"""
from enum import Enum


class AcctType(str, Enum):
    ASSET = "asset"
    LIABILITY = "liability"
    EQUITY = "equity"
    REVENUE = "revenue"
    EXPENSE = "expense"


# code -> (name, type, is_contra)
# is_contra=True marks a contra account (e.g. accumulated depreciation): its
# normal balance is the opposite of its type's normal side.
ACCOUNTS: dict[str, tuple[str, AcctType, bool]] = {
    # ── Assets (資產) ──
    "1101": ("現金及銀行存款", AcctType.ASSET, False),
    "1102": ("零用金", AcctType.ASSET, False),
    "1131": ("應收帳款", AcctType.ASSET, False),
    "1251": ("預付費用", AcctType.ASSET, False),
    "1411": ("進項稅額（留抵）", AcctType.ASSET, False),
    "1611": ("固定資產－辦公設備", AcctType.ASSET, False),
    "1612": ("固定資產－電腦設備", AcctType.ASSET, False),
    "1619": ("累計折舊", AcctType.ASSET, True),  # contra-asset (credit balance)
    # ── Liabilities (負債) ──
    "2101": ("應付帳款", AcctType.LIABILITY, False),
    "2102": ("應付費用", AcctType.LIABILITY, False),
    "2151": ("應付營業稅", AcctType.LIABILITY, False),
    # Shareholder current account: posted internally to a single code 2200;
    # the balance sheet splits it into 2201/2202 by net direction (see ledger.py).
    "2200": ("股東往來", AcctType.LIABILITY, False),
    "2301": ("短期借款", AcctType.LIABILITY, False),
    # ── Equity (權益) ──
    "3101": ("股本", AcctType.EQUITY, False),
    "3201": ("保留盈餘／累積盈虧", AcctType.EQUITY, False),
    "3999": ("本期損益", AcctType.EQUITY, False),
    # ── Revenue (收入) ──
    "4101": ("營業收入－本業A", AcctType.REVENUE, False),
    "4102": ("營業收入－本業B", AcctType.REVENUE, False),
    "4103": ("營業收入－本業C", AcctType.REVENUE, False),
    "4104": ("營業收入－本業D", AcctType.REVENUE, False),
    "4105": ("營業收入－月費/顧問約", AcctType.REVENUE, False),
    "4901": ("營業外收入", AcctType.REVENUE, False),
    # ── Expenses (費用) ──
    "5101": ("薪資支出", AcctType.EXPENSE, False),
    "5102": ("租金支出", AcctType.EXPENSE, False),
    "5103": ("折舊費用", AcctType.EXPENSE, False),
    "5104": ("廣告費", AcctType.EXPENSE, False),
    "5105": ("交通/旅費", AcctType.EXPENSE, False),
    "5106": ("保險費－勞健保", AcctType.EXPENSE, False),
    "5107": ("進修訓練", AcctType.EXPENSE, False),
    "5108": ("文具用品", AcctType.EXPENSE, False),
    "5109": ("專業服務費", AcctType.EXPENSE, False),
    "5110": ("雲端/伺服器", AcctType.EXPENSE, False),
    "5111": ("網域/憑證", AcctType.EXPENSE, False),
    "5112": ("工具訂閱", AcctType.EXPENSE, False),
    "5113": ("開辦費", AcctType.EXPENSE, False),
    "5114": ("雜項購置（費用化）", AcctType.EXPENSE, False),
    "5901": ("其他費用", AcctType.EXPENSE, False),
}


# English glosses for non-Chinese readers. Chinese names in ACCOUNTS are canonical.
EN_NAMES: dict[str, str] = {
    "1101": "Cash and bank deposits",
    "1102": "Petty cash",
    "1131": "Accounts receivable",
    "1251": "Prepaid expenses",
    "1411": "Input VAT (creditable)",
    "1611": "Fixed assets - office equipment",
    "1612": "Fixed assets - computer equipment",
    "1619": "Accumulated depreciation",
    "2101": "Accounts payable",
    "2102": "Accrued expenses",
    "2151": "VAT payable",
    "2200": "Shareholder current account",
    "2301": "Short-term borrowings",
    "3101": "Share capital",
    "3201": "Retained earnings / accumulated deficit",
    "3999": "Profit or loss for the period",
    "4101": "Operating revenue - line A",
    "4102": "Operating revenue - line B",
    "4103": "Operating revenue - line C",
    "4104": "Operating revenue - line D",
    "4105": "Operating revenue - retainer",
    "4901": "Non-operating income",
    "5101": "Salaries and wages",
    "5102": "Rent",
    "5103": "Depreciation expense",
    "5104": "Advertising",
    "5105": "Travel",
    "5106": "Insurance (labor / health)",
    "5107": "Training and education",
    "5108": "Office supplies",
    "5109": "Professional service fees",
    "5110": "Cloud / server",
    "5111": "Domain / certificate",
    "5112": "Software subscriptions",
    "5113": "Start-up / organization costs",
    "5114": "Sundry purchases (expensed)",
    "5901": "Other expenses",
}


# ── Business-specific category maps — CUSTOMISE THESE ──────────────────────────
# These map *your own* transaction categories to accounts in the chart above.
# The keys ("line_a", "rent", ...) are placeholders: rename them to your actual
# business lines and cost categories. Only these two dicts are business-specific;
# everything else in this module is standard Taiwan accounting structure.

# income category -> revenue account code
INCOME_CATEGORY_TO_ACCOUNT = {
    "line_a": "4101",
    "line_b": "4102",
    "line_c": "4103",
    "line_d": "4104",
    "retainer": "4105",
    "other_income": "4901",
}

# expense category -> expense account code
EXPENSE_CATEGORY_TO_ACCOUNT = {
    "salary": "5101",
    "rent": "5102",
    "advertising": "5104",
    "travel": "5105",
    "insurance": "5106",
    "education": "5107",
    "supplies": "5108",
    "professional": "5109",
    "hosting": "5110",
    "domain": "5111",
    "tools": "5112",
    "startup_cost": "5113",
    "equipment": "5114",   # used when equipment is expensed rather than capitalised
    "other_expense": "5901",
}


def account_name(code: str) -> str:
    rec = ACCOUNTS.get(code)
    return rec[0] if rec else code


def account_name_en(code: str) -> str:
    """English gloss for an account code (falls back to the code itself)."""
    return EN_NAMES.get(code, code)


def account_type(code: str) -> AcctType | None:
    rec = ACCOUNTS.get(code)
    return rec[1] if rec else None


def is_contra(code: str) -> bool:
    rec = ACCOUNTS.get(code)
    return rec[2] if rec else False


def is_pl_account(code: str) -> bool:
    """Is this a profit-and-loss (income statement) account? (revenue / expense)"""
    return account_type(code) in (AcctType.REVENUE, AcctType.EXPENSE)


def is_bs_account(code: str) -> bool:
    """Is this a balance-sheet account? (asset / liability / equity)"""
    return account_type(code) in (AcctType.ASSET, AcctType.LIABILITY, AcctType.EQUITY)


def normal_side(code: str) -> str:
    """Normal balance side of an account: 'debit' or 'credit'. Contra accounts flip."""
    t = account_type(code)
    debit_normal = t in (AcctType.ASSET, AcctType.EXPENSE)
    if is_contra(code):
        debit_normal = not debit_normal
    return "debit" if debit_normal else "credit"
