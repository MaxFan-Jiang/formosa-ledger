# Architecture Decision Records

These records capture the non-obvious engineering decisions behind the engine —
the problems that had a wrong-but-easy answer and a right-but-harder one, and
why the harder answer won.

They are the most useful place to start reading: the code is
short, but the decisions behind it are where the judgment lives.

| # | Decision | The tension |
|---|----------|-------------|
| [0001](0001-no-fabrication-vector-in-dual-view.md) | No fabrication vector in the dual view | Convenience of per-transaction flags vs. structural integrity |
| [0002](0002-as-of-snapshot-semantics.md) | As-of snapshot semantics | Filed reports must be immutable, yet the books keep evolving |
| [0003](0003-property-based-fuzzing-of-invariants.md) | Property-based fuzzing of accounting invariants | Trust the engine without reading the code |
| [0004](0004-tax-law-as-a-rule-engine.md) | Tax law as a rule engine | Which statutes to encode, and which to leave to the user |
| [0005](0005-bugs-found-by-adversarial-review.md) | Bugs found by adversarial review | Two real bugs, how they were caught, and how they were fixed |

Each record follows the same shape: **Context** (the forces at play),
**Decision** (what was chosen), **Consequences** (what it costs and buys).
