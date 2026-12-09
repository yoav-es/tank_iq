# app/utils.py
"""
TankIQ Utilities Module

This module provides helper functions for calculations, statistics,
and data export. It includes methods to compute entry metrics,
aggregate overall statistics, determine best efficiencies, and
convert entries into CSV format for reporting.
"""

import csv
import logging
from collections.abc import Sequence
from decimal import ROUND_HALF_UP, Decimal
from io import StringIO
from typing import Any

from .models import OverallStats, TimePeriodStats

logger = logging.getLogger(__name__)


CENT = Decimal("0.01")


def exact(value: Decimal | float | int) -> Decimal:
    """A number as an exact Decimal (a float via its shortest text, so 7.7 is 7.7)."""
    return value if isinstance(value, Decimal) else Decimal(str(value))


def to_cents(value: Decimal) -> Decimal:
    """Money rounded to the cent (agora) the way a till does: half up, so 302.075 is 302.08."""
    return value.quantize(CENT, rounding=ROUND_HALF_UP)


def calculate_entry_stats(
    amount: Decimal | float,
    price_per_unit: Decimal | float,
    distance: float,
) -> dict[str, float]:
    """
    Total cost and efficiency (km per unit: km/L or km/kWh) for one entry.

    The cost is worked out exactly and rounded to the cent like a pump does;
    efficiency is a measurement, so a float. Both are returned as floats for
    the API.
    """
    amount = exact(amount)
    total_cost = to_cents(amount * exact(price_per_unit))
    km_per_unit = distance / float(amount) if amount else 0.0
    return {"total_cost": float(total_cost), "km_per_unit": round(km_per_unit, 2)}


def get_overall_stats(
    entries_raw: list[dict[str, Any]],
    monthly_stats: Sequence[TimePeriodStats] | None = None,
    yearly_stats: Sequence[TimePeriodStats] | None = None,
) -> OverallStats:
    """
    Overall statistics (totals and averages) from raw entries. The API works
    them out from the database's sums instead (overall_stats_from_totals);
    this adds the entries up first, for callers that hold a list.
    """
    return overall_stats_from_totals(
        total_amount=sum((exact(entry["amount"]) for entry in entries_raw), Decimal(0)),
        total_distance=sum(entry["distance"] for entry in entries_raw),
        total_cost=sum(
            (exact(entry["amount"]) * exact(entry["price_per_unit"]) for entry in entries_raw),
            Decimal(0),
        ),
        entry_count=len(entries_raw),
        monthly_stats=monthly_stats,
        yearly_stats=yearly_stats,
    )


def overall_stats_from_totals(
    total_amount: Decimal | float,
    total_distance: float,
    total_cost: Decimal | float,
    entry_count: int,
    monthly_stats: Sequence[TimePeriodStats] | None = None,
    yearly_stats: Sequence[TimePeriodStats] | None = None,
) -> OverallStats:
    """
    Overall statistics from totals, with the best month and year from the
    period stats. No currency is assumed: a price per unit is whatever the
    car's currency makes it (a few shekels, or hundreds of yen).
    """
    amount, cost = exact(total_amount), exact(total_cost)
    stats = OverallStats(
        total_distance=round(total_distance, 2),
        total_amount=float(to_cents(amount)),
        total_cost=float(to_cents(cost)),
        entry_count=entry_count,
        average_km_per_unit=round(total_distance / float(amount), 2) if amount else 0.0,
        average_cost_per_unit=float(to_cents(cost / amount)) if amount else 0.0,
        best_month_efficiency=get_best_efficiency(monthly_stats or []),
        best_year_efficiency=get_best_efficiency(yearly_stats or []),
    )
    logger.debug("Overall statistics: %s", stats)
    return stats


def get_best_efficiency(period_stats: Sequence[TimePeriodStats]) -> float:
    """
    Return the highest km per unit (km/L or km/kWh) across a given period.

    Args:
        period_stats (Sequence[TimePeriodStats]): List of time period statistics.

    Returns:
        float: Maximum km per unit, or 0.0 if no data.
    """
    if not period_stats:
        return 0.0
    return max(p.average_km_per_unit for p in period_stats)


# A cell starting with one of these is run as a formula by spreadsheet programs
FORMULA_START = ("=", "+", "-", "@", "\t", "\r")


def safe_cell(value: Any) -> Any:
    """Text that a spreadsheet would run as a formula gets a leading ' so it
    shows as text ("=HYPERLINK(...)" in a note must not become a live link)."""
    if isinstance(value, str) and value.startswith(FORMULA_START):
        return "'" + value
    if isinstance(value, Decimal):
        # As written: 39.23, not 39.2300000000 (SQLite pads to 10 places) or 3.923E+1
        if value == value.to_integral_value():
            return format(value.quantize(Decimal(1)), "f")
        return format(value.normalize(), "f")
    return value


def convert_entries_to_csv(entries: list[dict[str, Any]]) -> str:
    """
    Convert a list of raw fuel entry dictionaries into a CSV string.

    Args:
        entries (List[Dict[str, Any]]): List of raw fuel entries.

    Returns:
        str: CSV formatted string of entries.
    """
    if not entries:
        logger.warning("Attempted to convert an empty list to CSV.")
        return "No data to export"

    output = StringIO()
    # The same columns, in the same order, as the Log page's export, so a file
    # from either can be imported on the Log page (it checks the header).
    fieldnames = ["date", "distance", "amount", "price_per_unit", "odometer", "notes"]

    writer = csv.DictWriter(output, fieldnames=fieldnames, extrasaction="ignore")
    writer.writeheader()

    for entry in entries:
        writer.writerow({key: safe_cell(value) for key, value in entry.items()})

    csv_string = output.getvalue()
    logger.info("Successfully converted %d entries to CSV format.", len(entries))
    return csv_string
