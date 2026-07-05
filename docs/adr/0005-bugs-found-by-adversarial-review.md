# ADR 0005 — Bugs found by adversarial review

Status: accepted

## Context

The invariant tests in [ADR 0003](0003-property-based-fuzzing-of-invariants.md)
prove that the books always *balance*. But an engine can be perfectly balanced
and still wrong: it can debit and credit equal amounts to the wrong accounts, or
the right accounts in the wrong period. Balance is necessary, not sufficient.

The development process for this engine used an adversarial review discipline:
after each feature, a fresh reviewer (with no attachment to the implementation)
was tasked specifically with finding ways the output could be *balanced but
incorrect* — double-counting, off-by-one timing, values that happen to reconcile
but misstate reality. Two such bugs are worth recording, because they are the
kind that example tests and balance checks both miss, and because the fix for
each is a good illustration of how the engine defends correctness.

## Bug 1 — Double depreciation in the tax view

**The defect.** In the tax view, equipment costing NT$80,000 or less is expensed
in full at purchase (ADR 0004). But the depreciation pass ran over *all*
capitalised fixed assets regardless of view. So a small asset was counted twice
in the tax view: once as a full expense at purchase, and again as monthly
depreciation. Every entry still balanced. The trial balance still balanced. The
tax view simply reported more expense than reality — understating taxable income.

This is exactly the failure mode balance checks cannot catch: the extra
depreciation debits an expense and credits accumulated depreciation, perfectly
balanced, and quietly wrong.

**The fix.** Depreciation selection became view-aware. In the tax view, assets
at or below the expensing threshold are excluded from the depreciation pass,
because they carry no book value there to depreciate — they were already
expensed. Only assets above the threshold (genuinely capitalised in both views)
depreciate in the tax view; the financial view still depreciates everything.
(See `service._depreciable_assets`.)

**The regression test.** `test_ops_fixes.py`, `TestTaxViewDepreciationDedup`,
pins the behaviour: a small asset is dropped from the tax depreciation set, the
80k boundary is expensed (so also dropped), and the financial view keeps
everything. The rule that creates the difference and the rule that removes the
depreciation are now the same threshold, applied consistently.

## Bug 2 — Off-by-one on mid-month in-service dates

**The defect.** Straight-line depreciation counted the month an asset entered
service as a full depreciable month, regardless of the day. An asset placed in
service on the 15th accrued the same first-month depreciation as one placed in
service on the 1st. For a single asset this is a rounding-scale error; across a
register of assets acquired throughout a month it systematically overstates
accumulated depreciation and understates book value.

Again: balanced, and wrong. The depreciation entry debits expense and credits
accumulated depreciation in equal amounts. Nothing in a balance check flags a
first month that should not have been charged.

**How it was confirmed.** Rather than assume, a regression test was written
*first* to capture the exact current behaviour — did a 15th-of-month asset
really get charged a full first month? It did. `_months_in_service` for an
in-service date of 15 January, as of 31 January, returned `1`.

**The fix.** A mid-month convention: an asset placed in service on the 1st
depreciates for the whole of that month; one placed in service later in the
month begins the following month, and its partial first month is not charged.
The 1st-of-month case — the common one, and the one every prior example used —
is unchanged, so no existing behaviour regressed. (See
`depreciation._months_in_service`, and `test_depreciation_midmonth.py`.)

## Consequences

- **Two classes of "balanced but wrong" are now pinned by regression tests.**
  Both bugs shared a signature — an equal debit and credit that should not have
  existed — which balance checks are structurally blind to. Only a reviewer
  asking "what would misstate reality *while* balancing?" finds them.

- **The discipline is the deliverable, not just the fixes.** The value on show
  here is not that the code is now correct on these two points; it is the method:
  a fresh adversarial reviewer, a regression test written to confirm the defect
  *before* touching the fix, and a fix scoped so tightly that existing behaviour
  cannot regress.

- Writing the failing/characterisation test first — for Bug 2 especially — meant
  the fix could be validated as *changing exactly the wrong behaviour and nothing
  else*: the full suite stayed green afterward because every prior test used
  1st-of-month dates, proving the change was surgical.
