# ADR 0002 — As-of snapshot semantics

Status: accepted

## Context

Two facts about small-company accounting are in tension:

1. **A report that has been filed is frozen.** Once a balance sheet has been
   handed to a bank as of 30 April, that document must never silently change. If
   asked to reproduce it later, the engine has to return exactly what was filed.

2. **The books keep evolving, and later facts are about earlier dates.** An
   invoice raised on 29 April is collected on 20 May. A piece of equipment
   bought in March is returned in June. These are not corrections of past
   mistakes — they are new events whose economic effect lands on a date that has
   already been reported on.

The naive model — mutate the transaction when the later fact arrives (flip the
receivable to cash, delete the returned asset) — satisfies the second fact and
violates the first. Re-running the 30 April report after the 20 May collection
would now show cash where the filed document showed a receivable. The filed
report has been retroactively falsified by a true later event.

## Decision

**Every report is computed as of a basis date, and later events are applied by
date, not by mutation. A fact dated after the report's basis date cannot change
that report.**

The mechanism is an explicit `as_of` parameter threaded through the report
assembly, plus event-dated fields on the transactions themselves rather than
mutable status flags:

- An income transaction stores `collected=False` **and** a `collected_date`. It
  is *not* mutated to `collected=True` when payment arrives. Instead, at report
  time, `classify()` treats it as collected only if
  `collected_date <= as_of`. Ask for the 30 April view and it is a receivable;
  ask for the 20 May (or later) view and it is cash. The stored row never
  changes. (See `classify.py`.)

- If no `as_of` is supplied (a pure-engine call with no reporting context), the
  stored `collected` flag is honoured verbatim, so the behaviour is
  deterministic and matches the pre-lifecycle semantics.

- Prior-year profit and loss is carried into retained earnings automatically
  based on the report's basis year, so the current-period figure reflects only
  the current period and years are never double-counted — again a function of
  `as_of`, not of a manual year-end mutation. (See `service.balance_sheet`.)

This is the event-sourcing insight applied narrowly: the transaction log is the
source of truth, each entry carries the dates its effects attach to, and any
report is a pure projection of the log as of a chosen instant.

## Consequences

- **Filed reports are reproducible and immutable for free.** Re-running any past
  report is just passing the old `as_of`. There is no separate "snapshot store"
  to keep in sync; the snapshot is a deterministic function of the log.

- **The internal books stay live.** The same log, queried with today's date,
  reflects current reality — what has actually been collected, what tax is
  actually due now — without disturbing any report already handed out.

- Tests assert both halves of the property: the 30 April view of a
  later-collected invoice stays a receivable, the post-collection view flips to
  cash, and the balance sheet balances at every basis date across the lifecycle.
  (See `test_ops_fixes.py`, `TestCollectedDateLifecycle`.)

- The cost is discipline: every fact that lands on the books must carry the date
  its effect attaches to, and report code must never mutate a transaction to
  record a later event. In exchange, "which report did we file, and can we
  reproduce it exactly?" stops being a question the system can get wrong.
