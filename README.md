# formosa-ledger

[![tests](https://img.shields.io/badge/tests-passing-brightgreen)](.github/workflows/test.yml)
[![python](https://img.shields.io/badge/python-3.10%2B-blue)](pyproject.toml)
[![license: AGPL-3.0](https://img.shields.io/badge/license-AGPL--3.0-blue)](LICENSE)

A **Taiwan tax-law rule engine** for small-company accounting. The statute is
encoded as citable rules, and the same stream of transactions is posted two
ways — under financial-accounting standards and under tax law — producing a
balance sheet and an income statement that always balance, with the difference
between the two views produced by rules rather than by hand. Double-entry
bookkeeping is the mechanism; the tax law encoded as a deterministic, auditable
rule set is the point.

繁體中文說明見 [README.zh-TW.md](README.zh-TW.md)。

---

## What it is

- A **reference engine** for Taiwan small-company accounting: double-entry
  posting, a chart of accounts, straight-line depreciation, opening-balance
  construction, and two report views (financial and tax).
- **Rule-driven dual view.** The same books produce a GAAP-style balance sheet
  for a lender and a tax-law balance sheet for the tax authority. Where the two
  differ — e.g. equipment costing ≤ NT$80,000 is capitalised in the financial
  view but expensed in the tax view — the difference comes from an encoded,
  cited rule, never from a per-transaction override.
- **Correct by construction.** Assets = liabilities + equity holds structurally
  (every entry balances, so the trial balance always balances), and the
  invariant is fuzz-tested across thousands of random books.
- **Zero runtime dependencies.** The engine is pure Python standard library.

## What it is *not*

- **Not tax-filing software.** It does not file returns and does not guarantee
  that any rate or threshold is current. Tax law changes; verify against the
  law in force before relying on any number.
- **Not a full ERP.** No invoicing UI, no inventory, no multi-currency, no cash
  flow statement. It is the accounting *core*, not a product around it.
- **Not audited or certified.** It is a reference implementation whose reasoning
  is documented (see the ADRs), not a certified accounting package.

## Designed to sit under an AI advisor

An LLM that answers tax questions should not be inventing the numbers. This
engine computes them deterministically — every figure traceable to a posting,
every rule to a statute — so a model's job is to explain and cite, never to
guess. The engine is the part that has to be correct; the model is the part that
has to be fluent. Zero runtime dependencies and no network calls mean it drops
into that role without pulling a framework or phoning home.

## Engineering highlights

The interesting decisions are written up as Architecture Decision Records in
[`docs/adr/`](docs/adr/):

- **[No fabrication vector in the dual view](docs/adr/0001-no-fabrication-vector-in-dual-view.md)** —
  why there is no per-transaction "show this only to the bank" flag, and how
  owner drawings are structurally prevented from ever becoming an asset.
- **[As-of snapshot semantics](docs/adr/0002-as-of-snapshot-semantics.md)** —
  how a filed report stays immutable while the books keep evolving, using
  event-dated fields instead of mutating rows.
- **[Property-based fuzzing of invariants](docs/adr/0003-property-based-fuzzing-of-invariants.md)** —
  4,000 random books per run, every accounting identity asserted.
- **[Tax law as a rule engine](docs/adr/0004-tax-law-as-a-rule-engine.md)** —
  which statutes are encoded (with citations) and which are deliberately left to
  the user.
- **[Bugs found by adversarial review](docs/adr/0005-bugs-found-by-adversarial-review.md)** —
  two "balanced but wrong" defects (double depreciation in the tax view; an
  off-by-one on mid-month in-service dates), how they were caught, and the
  regression tests that pin them.

The engine was built spec-first and hardened with adversarial multi-agent
review — a fresh reviewer whose only job was to find output that balances yet
misstates reality.

## Quickstart

```bash
git clone <this-repo> formosa-ledger
cd formosa-ledger
pip install -e .
python examples/demo.py
```

`examples/demo.py` builds a fictional one-person company's books and prints both
the financial and the tax view of the balance sheet and income statement,
showing the same equipment purchase capitalised in one view and expensed in the
other — both books balancing.

Run the tests:

```bash
pip install -e ".[orm]"     # the orm extra pulls in SQLAlchemy for the service example tests
python -m unittest discover -s tests -t .
```

### Using the engine

The core is pure functions over plain dataclasses:

```python
from formosa_ledger.posting import AccountingEvent, posting_lines
from formosa_ledger.ledger import aggregate, balance_sheet

events = [
    AccountingEvent(kind="capital", amount=1_000_000),
    AccountingEvent(kind="income", amount=88_600, category="line_a", collected=True),
    AccountingEvent(kind="equipment", amount=42_350, asset_choice="CAPITALIZE",
                    asset_account="1612", payment_source="BANK"),
]

lines = []
for ev in events:
    lines.extend(posting_lines(ev, view="financial"))

bs = balance_sheet(aggregate(lines))
assert bs["balanced"]           # assets = liabilities + equity, by construction
```

Persisting to a database is optional. `formosa_ledger/service.py` is a worked
example of wiring the pure engine onto a SQLAlchemy ORM; import it only if you
need a DB layer (`pip install "formosa-ledger[orm]"`). Swap in your own models —
the engine duck-types the attributes it reads.

## Zero dependencies

The engine core imports nothing outside the Python standard library
(`dataclasses`, `enum`, `datetime`). No pandas, no numpy, no framework. It runs
anywhere Python 3.10+ runs, installs in seconds, and has nothing to keep
up-to-date but itself. SQLAlchemy is an optional extra used only by the ORM
example.

## Licensing

Licensed under **AGPL-3.0-only** (see [LICENSE](LICENSE)). If you run a modified
version as a network service, the AGPL requires you to offer your users the
corresponding source.

A **commercial license** is available for use that the AGPL's terms do not suit
(for example, embedding in a closed-source product or SaaS). Contact
**max@coreawakening.ai**.

---

*Extracted from an internal production accounting system running since April 2026.*
