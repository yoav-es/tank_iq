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
from io import StringIO
from typing import Any

from .models import OverallStats, TimePeriodStats

logger = logging.getLogger(__name__)


def calculate_entry_stats(
    amount: float,
    price_per_unit: float,
    distance: float,
) -> dict[str, float]:
    """
    Calculate total cost and efficiency (km per unit: km/L or km/kWh) for a single entry.

    Args:
        amount (float): Litres of fuel or kWh of electricity.
        price_per_unit (float): Price per unit (litre or kWh).
        distance (float): Distance traveled.

    Returns:
        Dict[str, float]: Dictionary containing total cost and km per unit.
    """
    total_cost = amount * price_per_unit
    km_per_unit = distance / amount if amount else 0.0

    return {
        "total_cost": round(total_cost, 2),
        "km_per_unit": round(km_per_unit, 2),
    }


def get_overall_stats(
    entries_raw: list[dict[str, Any]],
    monthly_stats: Sequence[TimePeriodStats] | None = None,
    yearly_stats: Sequence[TimePeriodStats] | None = None,
) -> OverallStats:
    """
    Calculate overall statistics (totals and averages) from raw entries.
    Optionally include monthly/yearly stats to compute best efficiencies.

    Args:
        entries_raw (List[Dict[str, Any]]): Raw fuel entry data.
        monthly_stats (Optional[Sequence[TimePeriodStats]]): Monthly aggregated stats.
        yearly_stats (Optional[Sequence[TimePeriodStats]]): Yearly aggregated stats.

    Returns:
        OverallStats: Aggregated overall statistics.
    """
    entry_count = len(entries_raw)

    if not entries_raw:
        logger.warning("Attempted to calculate overall statistics with an empty dataset.")
        return OverallStats(
            total_distance=0.0,
            total_amount=0.0,
            total_cost=0.0,
            entry_count=0,
            average_km_per_unit=0.0,
            average_cost_per_unit=0.0,
            best_month_efficiency=0.0,
            best_year_efficiency=0.0,
        )

    total_amount = sum(entry["amount"] for entry in entries_raw)
    total_distance = sum(entry["distance"] for entry in entries_raw)
    total_cost = sum(entry["amount"] * entry["price_per_unit"] for entry in entries_raw)

    average_km_per_unit = total_distance / total_amount if total_amount else 0.0
    average_cost_per_unit = total_cost / total_amount if total_amount else 0.0

    stats = {
        "total_distance": round(total_distance, 2),
        "total_amount": round(total_amount, 2),
        "total_cost": round(total_cost, 2),
        "entry_count": entry_count,
        "average_km_per_unit": round(average_km_per_unit, 2),
        "average_cost_per_unit": round(average_cost_per_unit, 2),
        "best_month_efficiency": get_best_efficiency(monthly_stats or []),
        "best_year_efficiency": get_best_efficiency(yearly_stats or []),
    }

    # Sanity check for unrealistic data
    if stats["average_cost_per_unit"] > 20:
        logger.warning(
            "Average cost per unit looks unrealistic: %.2f", stats["average_cost_per_unit"]
        )

    logger.info("Overall statistics calculated successfully: %s", stats)
    return OverallStats(**stats)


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
    fieldnames = ["date", "amount", "price_per_unit", "distance", "odometer", "notes"]
    if "id" in entries[0]:
        fieldnames.insert(0, "id")

    writer = csv.DictWriter(output, fieldnames=fieldnames, extrasaction="ignore")
    writer.writeheader()

    for entry in entries:
        writer.writerow({key: safe_cell(value) for key, value in entry.items()})

    csv_string = output.getvalue()
    logger.info("Successfully converted %d entries to CSV format.", len(entries))
    return csv_string
