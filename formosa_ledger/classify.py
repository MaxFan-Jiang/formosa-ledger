"""classify.py — turn a source transaction into an accounting event (AccountingEvent)

Bridges "existing data" and the "posting engine". Accepts an ORM Transaction or
any object with the same attributes (uses getattr + defaults, so tests can pass
a SimpleNamespace).

Negative amount = reversal: post the absolute value, then swap debit/credit.
as_of: the report basis date. An invoiced-not-yet-collected income
(collected=False) with a collected_date <= as_of is treated as collected
(debit cash); otherwise it stays a receivable. Reports dated before collection
are unaffected.
"""
from datetime import date as _date

from formosa_ledger.posting import AccountingEvent, posting_lines, JournalLine

# category -> event kind (all other expenses map to "expense")
_CATEGORY_KIND = {
    "owner_draw": "owner_draw",
    "owner_reimburse": "owner_reimburse",
    "startup_cost": "startup_cost",
    "salary": "salary",
    "equipment": "equipment",
}


def classify(txn, as_of: _date | None = None) -> AccountingEvent:
    typ = (getattr(txn, "type", "expense") or "expense").lower()
    cat = (getattr(txn, "category", "") or "").strip()
    amount = abs(int(getattr(txn, "amount", 0) or 0))
    payment_source = getattr(txn, "payment_source", None) or "BANK"
    asset_choice = getattr(txn, "asset_choice", None) or "NA"
    collected = getattr(txn, "collected", None)
    if collected is None:
        collected = True

    # Receivable-collection lifecycle: a collected_date that has matured
    # (<= as_of) flips to cash; before that it stays a receivable.
    if not collected and as_of is not None:
        cd = getattr(txn, "collected_date", None)
        if cd is not None and cd <= as_of:
            collected = True

    if typ == "income":
        kind = "income"
    else:
        kind = _CATEGORY_KIND.get(cat, "expense")

    # Equipment handling:
    # - explicit choice (CAPITALIZE/EXPENSE) -> honour it.
    # - unspecified (NA): capitalise only if it is on the fixed-asset register
    #   (has a fixed_asset_id); otherwise expense. This prevents an unregistered,
    #   never-depreciated "ghost asset" from inflating the balance sheet.
    if kind == "equipment" and asset_choice == "NA":
        asset_choice = "CAPITALIZE" if getattr(txn, "fixed_asset_id", None) else "EXPENSE"

    return AccountingEvent(
        kind=kind,
        amount=amount,
        category=cat,
        payment_source=payment_source,
        asset_choice=asset_choice,
        collected=bool(collected),
        account_code=getattr(txn, "account_code", "") or "",
        asset_account=getattr(txn, "asset_account", None) or "1612",
        date=str(getattr(txn, "date", "") or ""),
        description=getattr(txn, "description", "") or "",
    )


def transaction_lines(txn, view: str = "financial", as_of: _date | None = None) -> list[JournalLine]:
    """One transaction -> journal lines (handling reversals)."""
    raw_amount = int(getattr(txn, "amount", 0) or 0)
    ev = classify(txn, as_of=as_of)
    lines = posting_lines(ev, view)
    if raw_amount < 0:  # reversal: swap debit/credit
        lines = [JournalLine(l.account, debit=l.credit, credit=l.debit) for l in lines]
    return lines


def all_lines(txns, view: str = "financial", as_of: _date | None = None) -> list[JournalLine]:
    out: list[JournalLine] = []
    for t in txns:
        out.extend(transaction_lines(t, view, as_of=as_of))
    return out
