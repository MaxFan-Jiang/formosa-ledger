# ADR 0004 — Tax law as a rule engine

Status: accepted

## Context

The whole reason this engine has a "tax view" distinct from a "financial view"
is that tax law measures the same economic events differently from financial
accounting standards. To produce a correct tax view, the engine has to encode
pieces of actual statute. Two questions follow immediately:

1. **Which statutes belong in the engine, and which belong to the user?** Tax
   codes are large, change annually, and are full of thresholds, brackets, and
   limits. Encoding all of it would make the engine a tax-filing product — and
   an out-of-date one the moment a rate changes, with real liability if someone
   files against a stale rule.

2. **How should an encoded rule be written so it stays honest?** A magic number
   buried in a formula is indistinguishable from an arbitrary business
   preference. `if amount <= 80000` could be a real statutory threshold or a
   number someone picked; the reader cannot tell.

## Decision

**Encode only the small set of structural rules that create the dual-view
difference, cite the statute inline for each, and keep everything volatile or
comprehensive out of the engine.**

The rules that are encoded, and their citations, are:

- **Equipment expensing threshold.** Equipment with a unit price at or below
  NT$80,000 may be expensed in full in the tax view rather than capitalised.
  This is Taiwan's Audit Guidelines for Profit-Seeking Enterprise Income Tax
  §77-1. It is a named constant, `TAX_EXPENSE_THRESHOLD`, with the citation in a
  comment beside it — a value, but a *cited* value, so a reader knows it is law,
  not preference. (See `posting.py`.)

- **Depreciation lives.** The financial and tax views may use different useful
  lives for the same asset; this is a genuine book/tax difference. The lives are
  *parameters* on the asset, not constants in the engine — the engine computes
  straight-line depreciation over whatever life it is given. (See
  `depreciation.py`.)

- **Corporate income tax brackets.** A small-business estimate under Income Tax
  Act §5: net income at or below NT$120,000 is exempt; above that, 20% of net
  income, capped at half of the portion over NT$120,000. The formula is a
  collapsed form of the statutory quick-calculation table, valid because of the
  specific bracket structure — with a comment showing the crossover point where
  the half-cap stops binding, so the collapse is auditable rather than magical.
  (See `ledger.estimate_income_tax`.)

Everything volatile is deliberately **out**: exemption amounts that change
yearly, entertainment-expense limits, the full progressive schedule for larger
entities, anything that would make the engine a tax-filing authority. The
project is positioned as a **reference engine**, not a filing tool: it shows how
these rules can be modelled, and expects the user to confirm current rates. That
positioning is what lets a single-maintainer project encode tax logic without
taking on the liability of guaranteeing its currency.

## Consequences

- **Each encoded rule is traceable to a statute.** A reviewer — or an accountant
  — can check the engine against the law because the law is cited at the point
  of encoding. There are no anonymous magic numbers driving the dual view.

- **The blast radius of a law change is small and located.** When §77-1's
  threshold or §5's brackets change, exactly one constant or one function
  changes. The engine's structure does not.

- **Portability to other jurisdictions is honest.** An adopter modelling a
  different country replaces `estimate_income_tax` and the threshold wholesale —
  and the citations make it obvious *what* must be replaced. The double-entry
  core underneath is jurisdiction-neutral.

- The cost is scope discipline: the temptation to "just add one more rule" until
  the engine drifts into being a filing product has to be resisted on purpose.
  The reference-engine framing (see the README) is the guardrail that keeps that
  scope honest.
