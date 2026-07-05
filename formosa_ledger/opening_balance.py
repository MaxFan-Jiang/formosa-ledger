"""opening_balance.py — opening-balance entry

Open the books from the founding reality: paid-in capital, owner advances,
start-up costs already spent, etc.
**The residual may not be blindly plugged** — ``opening_residual`` computes the
gap that is not yet classified; the UI forces the user to classify it.
``build_opening_entry`` accepts only fully-classified components and verifies
the entry balances.
"""
from formosa_ledger.posting import JournalLine, assert_balanced, CASH, CAPITAL, SHAREHOLDER

STARTUP = "5113"          # 開辦費 Start-up / organization costs
RETAINED = "3201"         # 保留盈餘/累積盈虧 Retained earnings / accumulated deficit


def opening_residual(registered_capital: int, actual_bank: int,
                     known_debits: int = 0, known_credits: int = 0) -> int:
    """How much still needs classifying to balance:
    debit side = actual bank + known debits; credit side = share capital + known credits.
    Returns credit side - debit side (>0 means a debit account is still missing,
    e.g. start-up costs; <0 the reverse).
    """
    return (registered_capital + known_credits) - (actual_bank + known_debits)


def build_opening_entry(*, registered_capital: int, actual_bank: int,
                        startup_expensed: int = 0,
                        owner_advances: int = 0,     # company owes owner (credit shareholder)
                        owner_borrowings: int = 0,   # owner owes company (debit shareholder)
                        accumulated_loss: int = 0,   # known accumulated loss (debit retained earnings)
                        extra: list[JournalLine] | None = None) -> list[JournalLine]:
    """Assemble the opening entry; it must balance or it raises (forces full classification)."""
    lines: list[JournalLine] = []
    if actual_bank:
        lines.append(JournalLine(CASH, debit=actual_bank))
    if startup_expensed:
        lines.append(JournalLine(STARTUP, debit=startup_expensed))
    if owner_borrowings:
        lines.append(JournalLine(SHAREHOLDER, debit=owner_borrowings))
    if accumulated_loss:
        lines.append(JournalLine(RETAINED, debit=accumulated_loss))
    if registered_capital:
        lines.append(JournalLine(CAPITAL, credit=registered_capital))
    if owner_advances:
        lines.append(JournalLine(SHAREHOLDER, credit=owner_advances))
    if extra:
        lines.extend(extra)
    assert_balanced(lines)  # refuse to open the books if unbalanced
    return lines
