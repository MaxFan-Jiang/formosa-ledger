# ADR 0003 — Property-based fuzzing of accounting invariants

Status: accepted

## Context

Example-based unit tests answer "does this specific book produce this specific
balance sheet?" They are necessary, but they only cover the scenarios the author
thought to write. An accounting engine has a much stronger claim to make than
"the examples I tried work": it claims that **no combination of transactions can
ever break the fundamental identities of double-entry bookkeeping.**

Those identities are non-negotiable:

1. Every journal entry balances (total debits equal total credits).
2. The trial balance balances.
3. Assets equal liabilities plus equity.
4. Owner drawings and reimbursements never touch a profit-and-loss account.
5. Net income equals revenue minus expenses.

If any of these can be broken by *some* sequence of events, the engine is
unsound — and a lender or tax authority looking at its output has no way to know
which output to distrust. The reader of a financial statement should be able to
trust the arithmetic without auditing the source code. That trust has to be
earned by the engine, not assumed.

## Decision

**Assert the invariants as properties over thousands of randomly generated
books, not just over hand-written examples.**

A property test generates a random book — between 1 and 40 events, each a random
kind (income, expense, drawing, salary, equipment, capital, asset transfer) with
random amounts and funding sources, under a randomly chosen view — posts it
through the full engine, and asserts all five identities hold. This runs for
4,000 iterations against a fixed seed (so failures are reproducible), plus a
second pass of 500 iterations that mixes in reversals (negative amounts) to
prove the identities survive corrections too. (See `test_property.py`.)

The invariants are checked at two levels:

- **Per entry**, immediately after posting: `assert_balanced` on every event's
  lines, and a check that drawings never produce a P&L line.
- **Per book**, after aggregation: trial balance balanced, balance sheet
  difference exactly zero, net income reconciles to revenue minus expenses.

## Consequences

- **The soundness claim is empirical and reproducible, not aspirational.** "Four
  thousand random books, every accounting identity held" is a concrete statement
  a reviewer can re-run in under a second.

- Fuzzing found real edge behaviour the examples missed — most importantly, that
  the balance sheet must balance *regardless* of the sign of the shareholder
  current account (it can be a liability or an asset depending on net direction),
  which is exactly the kind of branch a hand-written example set tends to under-
  cover. The presentation split of the shareholder account
  (see `ledger.balance_sheet`) is validated by the fuzz pass hitting both
  directions repeatedly.

- The cost is runtime: 4,500 iterations of full posting-and-aggregation. Because
  the engine is pure Python with no I/O, this still completes in a fraction of a
  second, so it runs on every CI push rather than being gated behind a nightly
  job.

- A fixed seed keeps failures reproducible at the expense of not exploring a
  fresh random space each run. For a domain where the invariants are absolute
  (they must hold for *all* books, not merely *most*), reproducibility was judged
  more valuable than coverage churn; the seed can be lifted to a randomized one
  if broader exploration is ever wanted.
