"""service.py — worked example: wiring the pure engine onto a SQLAlchemy ORM.

The engine (``posting``, ``ledger``, ``depreciation``, ``classify``,
``opening_balance``, ``chart_of_accounts``) is pure and has no database
dependency. This module is the *only* one that touches an ORM, and it is
optional: import it only if you want to persist transactions in a database.

It defines a minimal SQLAlchemy model set (Transaction / FixedAsset /
OpeningBalance) and the assembly functions that turn "opening balances +
transactions + depreciation" into a full journal-line stream, then hand it to
``ledger`` for the three statements. This is a reference for adopters — swap in
your own ORM/models; the engine only needs duck-typed attributes.

Requires the optional ``sqlalchemy`` extra:  pip install formosa-ledger[orm]
"""
from datetime import date

try:
    from sqlalchemy import Integer, String, Date, Boolean
    from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, Session
except ImportError as exc:  # pragma: no cover
    raise ImportError(
        "formosa_ledger.service requires SQLAlchemy. "
        "Install it with: pip install 'formosa-ledger[orm]'"
    ) from exc

from formosa_ledger.posting import JournalLine, TAX_EXPENSE_THRESHOLD
from formosa_ledger.classify import transaction_lines
from formosa_ledger.depreciation import Asset, depreciation_lines
from formosa_ledger import ledger

# Generic default company name for demos. Set this per your own environment
# (or pass company= explicitly to every function). Nothing in the engine
# depends on this value; it is only a query/scoping key.
DEFAULT_COMPANY = "Demo Company Ltd."


class Base(DeclarativeBase):
    pass


class Transaction(Base):
    """A source transaction. Only the attributes the engine reads are modelled;
    add your own columns freely — classify() duck-types via getattr()."""
    __tablename__ = "transactions"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    date: Mapped[date] = mapped_column(Date)
    type: Mapped[str] = mapped_column(String, default="expense")      # income | expense
    category: Mapped[str] = mapped_column(String, default="")
    amount: Mapped[int] = mapped_column(Integer, default=0)           # negative = reversal
    description: Mapped[str] = mapped_column(String, default="")
    payment_source: Mapped[str] = mapped_column(String, default="BANK")
    asset_choice: Mapped[str] = mapped_column(String, default="NA")
    collected: Mapped[bool] = mapped_column(Boolean, default=True)
    collected_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    account_code: Mapped[str] = mapped_column(String, default="")
    fixed_asset_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    owner_company: Mapped[str] = mapped_column(String, default=DEFAULT_COMPANY)


class FixedAsset(Base):
    __tablename__ = "fixed_assets"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String, default="")
    cost: Mapped[int] = mapped_column(Integer, default=0)
    in_service_date: Mapped[date] = mapped_column(Date)
    life_years: Mapped[int] = mapped_column(Integer, default=5)
    tax_life_years: Mapped[int | None] = mapped_column(Integer, nullable=True)
    salvage: Mapped[int] = mapped_column(Integer, default=0)
    owner_company: Mapped[str] = mapped_column(String, default=DEFAULT_COMPANY)


class OpeningBalance(Base):
    __tablename__ = "opening_balances"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    account_code: Mapped[str] = mapped_column(String)
    debit: Mapped[int] = mapped_column(Integer, default=0)
    credit: Mapped[int] = mapped_column(Integer, default=0)
    as_of_date: Mapped[date] = mapped_column(Date)
    owner_company: Mapped[str] = mapped_column(String, default=DEFAULT_COMPANY)


def _assets_for(db: Session, company: str) -> list[Asset]:
    out = []
    for fa in db.query(FixedAsset).filter(FixedAsset.owner_company == company).all():
        out.append(Asset(cost=fa.cost, in_service=fa.in_service_date,
                         life_years=fa.life_years, salvage=fa.salvage,
                         tax_life_years=fa.tax_life_years))
    return out


def _depreciable_assets(assets: list[Asset], view: str) -> list[Asset]:
    """Assets that should be depreciated under this view.
    Tax view, per Audit Guidelines §77-1: equipment costing <= NT$80,000 was
    expensed in full at purchase (posting rule), so there is no asset on the
    books to depreciate; only > 80,000 (capitalised) assets depreciate.
    Financial view depreciates all. This prevents an asset being both expensed
    and depreciated (double-counting)."""
    if view == "tax":
        return [a for a in assets if a.cost > TAX_EXPENSE_THRESHOLD]
    return assets


def collect_lines(db: Session, company: str = DEFAULT_COMPANY, as_of: date | None = None,
                  frm: date | None = None, view: str = "financial",
                  cumulative: bool = True) -> list[JournalLine]:
    """Assemble the full journal-line stream for one company / period / view.

    cumulative=True (balance sheet): accumulate from inception to as_of
    (opening + all transactions <= as_of + accumulated depreciation).
    cumulative=False (income statement): only the [frm, as_of] period.
    """
    lines: list[JournalLine] = []

    # (1) Opening balances. In period mode, opening P&L only counts within its period.
    for ob in db.query(OpeningBalance).filter(OpeningBalance.owner_company == company).all():
        if as_of and ob.as_of_date > as_of:
            continue
        if not cumulative and frm and ob.as_of_date < frm:
            continue
        lines.append(JournalLine(ob.account_code, debit=ob.debit, credit=ob.credit))

    # (2) Transactions (collection lifecycle judged by report basis date).
    asof_eff = as_of or date.today()
    q = db.query(Transaction).filter(Transaction.owner_company == company)
    if as_of:
        q = q.filter(Transaction.date <= as_of)
    if frm:
        q = q.filter(Transaction.date >= frm)
    for t in q.order_by(Transaction.date).all():
        lines.extend(transaction_lines(t, view, as_of=asof_eff))

    # (3) Depreciation: BS uses accumulated (from in-service); IS uses the period (from frm).
    assets = _depreciable_assets(_assets_for(db, company), view)
    if assets:
        earliest = min(a.in_service for a in assets)
        end = as_of or date.today()
        dep_frm = earliest if cumulative else (frm or earliest)
        lines.extend(depreciation_lines(assets, dep_frm, end, view))

    return lines


def balance_sheet(db: Session, company: str = DEFAULT_COMPANY, as_of: date | None = None,
                  view: str = "financial") -> dict:
    """Balance sheet: all events accumulated to as_of.
    Profit/loss for the period (3999) reflects only as_of's fiscal year; prior
    years' profit/loss auto-carries to retained earnings (3201), so no manual
    year-end close is needed and years are not double-counted."""
    asof = as_of or date.today()
    bal = ledger.aggregate(collect_lines(db, company, as_of=asof, view=view, cumulative=True))
    total_net = ledger.income_statement(bal)["net_income"]

    # Prior-year (before this fiscal year's 1/1) realised P&L -> retained earnings
    prior_asof = date(asof.year - 1, 12, 31)
    prior_bal = ledger.aggregate(collect_lines(db, company, as_of=prior_asof, view=view, cumulative=True))
    prior_net = ledger.income_statement(prior_bal)["net_income"]
    current_net = total_net - prior_net

    bs = ledger.balance_sheet(bal, net_income=current_net, retained_earnings_adjust=prior_net)
    bs["as_of"] = asof.isoformat()
    bs["view"] = view
    bs["company"] = company
    return bs


def income_statement(db: Session, company: str = DEFAULT_COMPANY, frm: date | None = None,
                     to: date | None = None, view: str = "financial") -> dict:
    """Income statement for the period [frm, to]. If frm is omitted it defaults to
    to's fiscal-year 1/1, so net income articulates with the balance sheet's 3999."""
    if to is None:
        to = date.today()
    if frm is None:
        frm = date(to.year, 1, 1)
    bal = ledger.aggregate(collect_lines(db, company, as_of=to, frm=frm, view=view, cumulative=False))
    is_ = ledger.income_statement(bal)
    is_["from"] = frm.isoformat() if frm else None
    is_["to"] = to.isoformat() if to else None
    is_["view"] = view
    is_["company"] = company
    return is_


def trial_balance(db: Session, company: str = DEFAULT_COMPANY, as_of: date | None = None,
                  view: str = "financial") -> dict:
    bal = ledger.aggregate(collect_lines(db, company, as_of=as_of, view=view))
    return ledger.trial_balance(bal)


def reconcile(db: Session, company: str, as_of: date, bank_balance: int,
              view: str = "financial") -> dict:
    """Reconciliation red light: (1) A=L+E (2) book cash vs real bank balance."""
    from formosa_ledger.posting import CASH
    bal = ledger.aggregate(collect_lines(db, company, as_of=as_of, view=view))
    bs = ledger.balance_sheet(bal)
    book_cash = bal.get(CASH, 0)
    cash_diff = book_cash - bank_balance
    return {
        "as_of": as_of.isoformat(),
        "balanced": bs["balanced"],
        "bs_difference": bs["difference"],
        "book_cash": book_cash,
        "bank_balance": bank_balance,
        "cash_difference": cash_diff,
        "green": bs["balanced"] and cash_diff == 0,
    }
