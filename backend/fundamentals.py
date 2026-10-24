from __future__ import annotations

"""Financial-value contracts for MoneyMind responses.

Quotes and instrument masters do not contain financial statements.  This module
keeps statement values out of the UI unless a future authorised source supplies
an explicit unit.  Ambiguous values are rejected instead of being guessed as
rupees, lakhs or crores.
"""

import math
from typing import Any


MAX_FINANCIAL_CRORE = 1_000_000.0
FINANCIAL_METRICS = (
    "revenue",
    "net_income",
    "ebitda",
    "free_cash_flow",
    "total_assets",
    "total_debt",
)

_UNIT_TO_CRORE = {
    "rupee": 1e-7,
    "rupees": 1e-7,
    "inr": 1e-7,
    "inr_rupees": 1e-7,
    "₹": 1e-7,
    "thousand": 1e-4,
    "thousands": 1e-4,
    "lakh": 1e-2,
    "lakhs": 1e-2,
    "inr lakh": 1e-2,
    "inr lakhs": 1e-2,
    "₹ lakh": 1e-2,
    "₹ lakhs": 1e-2,
    "crore": 1.0,
    "crores": 1.0,
    "cr": 1.0,
    "inr crore": 1.0,
    "inr crores": 1.0,
    "₹ crore": 1.0,
    "₹ crores": 1.0,
    "million": 0.1,
    "millions": 0.1,
    "inr million": 0.1,
    "inr millions": 0.1,
    "billion": 100.0,
    "billions": 100.0,
    "inr billion": 100.0,
    "inr billions": 100.0,
}


def _unit_key(unit: object) -> str:
    return " ".join(str(unit or "").strip().lower().split())


def normalize_financial_value(value: object, unit: object) -> float | None:
    """Convert a finite explicitly-unit-tagged value into INR crore.

    Returning ``None`` means the input is ambiguous, malformed, or outside a
    conservative sanity bound.  Negative values are allowed for loss metrics.
    """

    unit_key = _unit_key(unit)
    factor = _UNIT_TO_CRORE.get(unit_key)
    if factor is None:
        return None
    try:
        number = float(str(value).replace(",", "").strip())
    except (TypeError, ValueError):
        return None
    if not math.isfinite(number):
        return None
    normalized = number * factor
    if not math.isfinite(normalized) or abs(normalized) > MAX_FINANCIAL_CRORE:
        return None
    return normalized


def sanitize_financials(payload: object, unit: object) -> dict[str, Any]:
    """Validate a source payload and return only safe INR-crore metrics."""

    if not isinstance(payload, dict):
        return {
            "status": "UNAVAILABLE",
            "unit": "INR crore",
            "metrics": {},
            "rejected": [],
            "message": "Financial statement payload is unavailable or malformed.",
        }
    unit_key = _unit_key(unit)
    if unit_key not in _UNIT_TO_CRORE:
        return {
            "status": "UNAVAILABLE",
            "unit": "INR crore",
            "metrics": {},
            "rejected": [metric for metric in FINANCIAL_METRICS if metric in payload],
            "message": "Financial values require an explicit supported source unit.",
        }

    metrics: dict[str, float] = {}
    rejected: list[str] = []
    for metric in FINANCIAL_METRICS:
        if metric not in payload or payload[metric] is None:
            continue
        normalized = normalize_financial_value(payload[metric], unit_key)
        if normalized is None:
            rejected.append(metric)
        else:
            metrics[metric] = normalized
    status = "VERIFIED" if metrics and not rejected else "REJECTED" if rejected else "UNAVAILABLE"
    message = (
        "Financial values were normalized to INR crore from an explicit source unit."
        if status == "VERIFIED"
        else "One or more financial values failed validation and were withheld."
        if status == "REJECTED"
        else "No financial statement metrics were supplied."
    )
    return {
        "status": status,
        "unit": "INR crore",
        "metrics": metrics,
        "rejected": rejected,
        "message": message,
    }


def unavailable_fundamentals() -> dict[str, Any]:
    return {
        "status": "UNAVAILABLE",
        "source": None,
        "unit": "INR crore",
        "metrics": {},
        "rejected": [],
        "message": "No authorised fundamentals source is connected; financial statement values are withheld.",
    }
