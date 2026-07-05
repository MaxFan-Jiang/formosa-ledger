# ADR 0001 — No fabrication vector in the dual view

Status: accepted

## Context

The engine produces two views of the same books:

- a **financial view** (GAAP), the kind of balance sheet a bank or a credit
  guarantor wants to see; and
- a **tax view**, the kind a tax authority wants.

These two views legitimately differ. In Taiwan, for example, equipment costing
NT$80,000 or less may be expensed in full in the tax view but capitalised and
depreciated in the financial view (Audit Guidelines for Profit-Seeking
Enterprise Income Tax §77-1). Depreciation lives may differ. Recognition timing
may differ.

The obvious way to model "two views that differ" is to let each transaction
carry a scope flag: `FINANCIAL_ONLY`, `TAX_ONLY`, or `BOTH`. It is one enum
column and a `WHERE` clause. It is also a fabrication vector.

The moment a human can mark an individual transaction as "only appears in the
view the bank sees," the engine has become a tool for dressing up a balance
sheet. A private living expense could be flagged `FINANCIAL_ONLY` and quietly
converted into an asset that only the lender ever sees. The difference between
the two books would no longer be *rule-derived* — it would be *hand-chosen*, one
transaction at a time, with no audit trail explaining why.

This matters beyond ethics. When the financial statements support a
government-backed loan application, materially false statements carry legal
liability, not just reputational risk. An accounting engine that ships a
per-transaction override is shipping the exact primitive that fabrication
requires.

## Decision

**View differences may only be produced by rules. There is no per-transaction
override that lets a human hand-place a transaction into one view but not the
other.**

Concretely:

1. The `report_scope` column exists in the data model but the engine does **not**
   honour it to exclude a whole transaction from a view. Both views always
   process every transaction. The scoping predicate is a hard-coded
   `return True` with a comment explaining that it is intentionally disabled.
   (See `service.py`, `_scope_ok`.)

2. Every legitimate view difference is computed from a rule keyed on the
   transaction's *own* attributes — amount, category, in-service date — never on
   a free-form flag. Equipment expensing is decided by comparing the amount to
   the statutory threshold (`posting._equipment_effective_choice`), not by a
   human ticking a box.

3. Owner drawings are structurally prevented from ever becoming an asset. The
   posting rules for `owner_draw` / `owner_reimburse` can only debit the
   shareholder current account and credit cash — there is no code path that
   routes them to an asset account, in either view. An `account_code` override
   that points at an asset account is silently ignored for expense and revenue
   events, precisely so an expense cannot be redirected into an asset to inflate
   the balance sheet.

## Consequences

- **The engine cannot be used to fabricate a balance sheet by construction.**
  The property is enforced by the shape of the code, not by a policy document a
  future maintainer might forget. A reviewer can confirm it by grepping for the
  absence of an asset account in the owner-draw posting paths.

- We give up a feature some accounting tools offer — the ability to book a
  one-off adjustment that appears in only one statement. That is a deliberate
  trade: any such adjustment must instead be expressed as a rule, which forces
  it to be general and auditable rather than a silent one-transaction exception.

- The `report_scope` column is retained (not dropped) so that a *future*
  rule-bound difference — one derived from statute, not from a human flag — has
  a place to live. Keeping the column while disabling the free-form behaviour
  documents the intent: differences are welcome, arbitrariness is not.

- Property-based tests (see [ADR 0003](0003-property-based-fuzzing-of-invariants.md))
  assert the invariant across thousands of random books: owner drawings never
  touch a profit-and-loss account, in either view.
