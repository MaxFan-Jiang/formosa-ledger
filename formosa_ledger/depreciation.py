"""depreciation.py — straight-line depreciation (pure functions)

Fixed asset: cost, in-service date, useful life, salvage value.
Straight line: monthly depreciation = (cost - salvage) / (life_years * 12).
Accumulated depreciation is computed from the number of in-service months,
capped at the depreciable cost. The financial and tax views may use different
useful lives (difference produced by rule).
"""
from dataclasses import dataclass
from datetime import date

from formosa_ledger.posting import JournalLine

DEPRECIATION_EXPENSE = "5103"   # 折舊費用 Depreciation expense
ACCUM_DEPRECIATION = "1619"     # 累計折舊 Accumulated depreciation (contra-asset)


@dataclass
class Asset:
    cost: int
    in_service: date
    life_years: int          # useful life for the financial view
    salvage: int = 0
    tax_life_years: int | None = None  # tax useful life (defaults to financial)


def _months_in_service(in_service: date, as_of: date) -> int:
    """Number of full depreciable months as of ``as_of``, 0 if not yet in service.

    Mid-month convention: an asset placed in service on the 1st depreciates for
    the whole of that month; one placed in service later in the month begins the
    following month (the partial first month is not charged). This avoids
    charging a full month's depreciation for a fractional first month.
    """
    if as_of < in_service:
        return 0
    months = (as_of.year - in_service.year) * 12 + (as_of.month - in_service.month) + 1
    if in_service.day > 1:
        months -= 1  # in service mid-month: first (partial) month not charged
    return months


def accumulated_depreciation(asset: Asset, as_of: date, view: str = "financial") -> int:
    """Accumulated depreciation as of ``as_of`` (rounded to whole units, capped at depreciable cost)."""
    life = asset.life_years if view == "financial" else (asset.tax_life_years or asset.life_years)
    if life <= 0:
        return 0
    depreciable = max(0, asset.cost - asset.salvage)
    total_months = life * 12
    months = min(_months_in_service(asset.in_service, as_of), total_months)
    return min(depreciable, round(depreciable * months / total_months))


def book_value(asset: Asset, as_of: date, view: str = "financial") -> int:
    return asset.cost - accumulated_depreciation(asset, as_of, view)


def period_depreciation(asset: Asset, frm: date, to: date, view: str = "financial") -> int:
    """Depreciation expense for the period [frm, to] = ending accum - accum before frm."""
    end = accumulated_depreciation(asset, to, view)
    # Accumulated as of the day before the period start (use the month before frm's month).
    if frm.month == 1:
        prev = date(frm.year - 1, 12, 1)
    else:
        prev = date(frm.year, frm.month - 1, 1)
    start = accumulated_depreciation(asset, prev, view)
    return max(0, end - start)


def depreciation_lines(assets: list[Asset], frm: date, to: date,
                       view: str = "financial") -> list[JournalLine]:
    """Depreciation entry for a batch of assets over a period: debit depreciation expense, credit accumulated depreciation."""
    total = sum(period_depreciation(a, frm, to, view) for a in assets)
    if total <= 0:
        return []
    return [JournalLine(DEPRECIATION_EXPENSE, debit=total),
            JournalLine(ACCUM_DEPRECIATION, credit=total)]
