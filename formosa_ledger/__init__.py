"""formosa_ledger — a dual-view double-entry accounting engine for Taiwan tax rules.

Turns transaction events into debit/credit journal lines under two views
(financial / GAAP and tax), aggregates them into account balances, and
produces a balance sheet and an income statement that always balance.

Design principles (see docs/adr/ and SPEC.zh-TW.md):
- View differences are produced by rules (depreciation life, expensing
  thresholds, recognition timing), never by per-transaction free-form flags.
- Owner drawings can only hit the shareholder current account or salary; they
  can never become an asset. There is no fabrication path.
- The core is pure functions with no DB / HTTP dependency, unit-testable
  standalone.

The public engine surface is stdlib-only. The optional ``service`` module is
an example of how to wire the engine onto a SQLAlchemy ORM; import it only if
you have a DB layer.
"""

from formosa_ledger import (
    chart_of_accounts,
    posting,
    depreciation,
    classify,
    ledger,
    opening_balance,
)

__all__ = [
    "chart_of_accounts",
    "posting",
    "depreciation",
    "classify",
    "ledger",
    "opening_balance",
]

__version__ = "0.1.0"
