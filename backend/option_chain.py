from __future__ import annotations

"""Authoritative parser for user-provided or licensed option-chain snapshots.

The browser may preflight an import for usability, but this module is the only
parser trusted by the application.  It deliberately keeps absent values as
``None`` and never infers monthly expiry, prices, or market data.
"""

import csv
import hashlib
import io
import json
import re
from datetime import datetime, timezone
from typing import Any


MAX_FILE_BYTES = 5 * 1024 * 1024
MAX_ROWS = 10_000
MAX_LABEL_LENGTH = 100
MAX_SAFE_INTEGER = 9_007_199_254_740_991

ALIASES: dict[str, tuple[str, ...]] = {
    "expiry": ("expiry", "expiry_date", "expiration", "expiration_date"),
    "strike": ("strike", "strike_price", "exercise_price"),
    "ce_ltp": ("ce_ltp", "call_ltp", "calls_ltp", "ltp_ce", "ce_last_price", "ce_last_traded_price", "call_last_price"),
    "ce_oi": ("ce_oi", "call_oi", "calls_oi", "oi_ce", "ce_open_interest", "call_open_interest", "calls_open_interest"),
    "ce_oi_change": ("ce_oi_change", "ce_change_in_oi", "ce_change_in_open_interest", "ce_chng_in_oi", "ce_oi_chg", "ce_oi_chng", "call_oi_change", "call_change_in_oi", "call_change_in_open_interest", "calls_oi_change"),
    "ce_volume": ("ce_volume", "call_volume", "calls_volume", "ce_vol", "ce_total_traded_volume", "call_total_traded_volume"),
    "ce_iv": ("ce_iv", "call_iv", "calls_iv", "ce_implied_volatility", "call_implied_volatility"),
    "pe_ltp": ("pe_ltp", "put_ltp", "puts_ltp", "ltp_pe", "pe_last_price", "pe_last_traded_price", "put_last_price"),
    "pe_oi": ("pe_oi", "put_oi", "puts_oi", "oi_pe", "pe_open_interest", "put_open_interest", "puts_open_interest"),
    "pe_oi_change": ("pe_oi_change", "pe_change_in_oi", "pe_change_in_open_interest", "pe_chng_in_oi", "pe_oi_chg", "pe_oi_chng", "put_oi_change", "put_change_in_oi", "put_change_in_open_interest", "puts_oi_change"),
    "pe_volume": ("pe_volume", "put_volume", "puts_volume", "pe_vol", "pe_total_traded_volume", "put_total_traded_volume"),
    "pe_iv": ("pe_iv", "put_iv", "puts_iv", "pe_implied_volatility", "put_implied_volatility"),
    "symbol": ("symbol", "underlying", "underlying_symbol"),
    "spot": ("spot", "spot_price", "underlying_value", "underlying_price"),
    "as_of": ("as_of", "timestamp", "snapshot_time"),
}

COUNT_FIELDS = {"ce_oi", "pe_oi", "ce_oi_change", "pe_oi_change", "ce_volume", "pe_volume"}
SIGNED_FIELDS = {"ce_oi_change", "pe_oi_change"}
RE_PLAIN = re.compile(r"^[+-]?(?:\d+(?:\.\d+)?|\.\d+)$")
RE_WESTERN = re.compile(r"^[+-]?\d{1,3}(?:,\d{3})+(?:\.\d+)?$")
RE_INDIAN = re.compile(r"^[+-]?\d{1,2}(?:,\d{2})*,\d{3}(?:\.\d+)?$")


def normalize_header(value: str) -> str:
    return re.sub(r"[\s_-]", "", value.strip().lower())


ALIAS_LOOKUP: dict[str, str] = {}
for canonical, aliases in ALIASES.items():
    for name in (canonical, *aliases):
        ALIAS_LOOKUP[normalize_header(name)] = canonical


def _is_missing(value: Any) -> bool:
    return value is None or (isinstance(value, str) and re.fullmatch(r"\s*(?:-|—|–|n/?a|null)?\s*", value, re.I) is not None)


def _fields(record: dict[str, Any], context: str) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in record.items():
        if not isinstance(key, str):
            continue
        field = ALIAS_LOOKUP.get(normalize_header(key))
        if field is None:
            continue
        if field in result:
            raise ValueError(f"{context}: more than one field maps to {field}.")
        result[field] = value
    return result


def _label(fields: dict[str, Any], field: str, context: str) -> str | None:
    value = fields.get(field)
    if _is_missing(value):
        return None
    if not isinstance(value, str) or len(value.strip()) > MAX_LABEL_LENGTH or any(ord(char) < 32 or ord(char) == 127 for char in value):
        raise ValueError(f"{context}: {field} must be text of at most {MAX_LABEL_LENGTH} characters.")
    value = value.strip()
    return value.upper() if field == "symbol" else value


def _number(fields: dict[str, Any], field: str, context: str, required: bool = False) -> int | float | None:
    value = fields.get(field)
    if _is_missing(value):
        if required:
            raise ValueError(f"{context}: missing {field}. Supply a number; zero OI is allowed.")
        return None
    if isinstance(value, bool):
        raise ValueError(f"{context}: {field} must be numeric, not boolean.")
    if isinstance(value, (int, float)):
        numeric = float(value)
    elif isinstance(value, str) and (RE_PLAIN.fullmatch(value.strip()) or RE_WESTERN.fullmatch(value.strip()) or RE_INDIAN.fullmatch(value.strip())):
        numeric = float(value.strip().replace(",", ""))
    else:
        raise ValueError(f"{context}: invalid {field}. Use a number without units or percent signs.")
    if numeric != numeric or numeric in (float("inf"), float("-inf")) or abs(numeric) > MAX_SAFE_INTEGER:
        raise ValueError(f"{context}: {field} is outside the supported numeric range.")
    if field in COUNT_FIELDS:
        if not numeric.is_integer():
            raise ValueError(f"{context}: {field} must be an integer count.")
        numeric = int(numeric)
    if field in {"strike", "spot"} and numeric <= 0:
        raise ValueError(f"{context}: {field} must be greater than zero.")
    if field not in SIGNED_FIELDS and field not in {"strike", "spot"} and numeric < 0:
        raise ValueError(f"{context}: {field} must be non-negative.")
    return numeric


def _read_json(content: str) -> tuple[list[Any], dict[str, Any]]:
    try:
        parsed = json.loads(content)
    except json.JSONDecodeError as exc:
        raise ValueError("Invalid JSON. Check commas, quotes, and closing brackets.") from exc
    metadata: dict[str, Any] = {}
    if isinstance(parsed, list):
        return parsed, metadata
    if not isinstance(parsed, dict):
        raise ValueError("JSON must contain an array of option rows.")
    if "rows" in parsed and "data" in parsed:
        raise ValueError("JSON contains both rows and data. Keep one row array.")
    candidate = parsed.get("rows", parsed.get("data"))
    if isinstance(candidate, list):
        metadata = parsed
        return candidate, metadata
    fields = _fields(parsed, "JSON row")
    if not {"strike", "ce_oi", "pe_oi"}.intersection(fields):
        raise ValueError("JSON must contain a rows/data array or one option row with strike, ce_oi, and pe_oi.")
    return [parsed], metadata


def _read_csv(content: str) -> list[dict[str, Any]]:
    reader = csv.DictReader(io.StringIO(content, newline=""))
    if not reader.fieldnames:
        raise ValueError("CSV is empty. Include a header and at least one option row.")
    normalized = [normalize_header(header or "") for header in reader.fieldnames]
    if any(not header for header in normalized):
        raise ValueError("CSV contains a blank header. Name every column.")
    if len(set(normalized)) != len(normalized):
        raise ValueError("CSV repeats a header. Use unique, side-qualified headers.")
    header_fields = _fields({header: None for header in reader.fieldnames}, "CSV header")
    for required in ("strike", "ce_oi", "pe_oi"):
        if required not in header_fields:
            raise ValueError(f"CSV is missing the {required} column. Use explicit strike, ce_oi and pe_oi headers.")
    rows: list[dict[str, Any]] = []
    for row in reader:
        if None in row:
            raise ValueError("CSV row has more columns than its header. Quote values containing commas.")
        rows.append(dict(row))
        if len(rows) > MAX_ROWS:
            raise ValueError(f"Too many rows. Import at most {MAX_ROWS:,} option rows.")
    return rows


def parse_snapshot(content: str, source_name: str = "user-import") -> dict[str, Any]:
    raw = content.lstrip("\ufeff")
    encoded = raw.encode("utf-8")
    if len(encoded) > MAX_FILE_BYTES:
        raise ValueError("File is too large. Choose a CSV or JSON file up to 5 MB.")
    if not raw.strip():
        raise ValueError("The file is empty. Choose a CSV or JSON option snapshot.")
    if "\x00" in raw:
        raise ValueError("The file is not readable text. Save it as UTF-8 CSV or JSON.")
    content = raw.strip()
    is_json = content.startswith("[") or content.startswith("{")
    records, metadata = _read_json(content) if is_json else (_read_csv(content), {})
    if not records:
        raise ValueError("No option rows found. Include at least one strike with CE OI and PE OI.")
    if len(records) > MAX_ROWS:
        raise ValueError(f"Too many rows. Import at most {MAX_ROWS:,} option rows.")

    meta_fields = _fields(metadata, "JSON metadata") if metadata else {}
    symbol = _label(meta_fields, "symbol", "JSON metadata")
    spot = _number(meta_fields, "spot", "JSON metadata")
    as_of = _label(meta_fields, "as_of", "JSON metadata")
    default_expiry = _label(meta_fields, "expiry", "JSON metadata")
    rows: list[dict[str, Any]] = []
    seen: set[tuple[str | None, float]] = set()
    for index, record in enumerate(records, 1):
        context = f"{'JSON' if is_json else 'CSV'} row {index + (0 if is_json else 1)}"
        if not isinstance(record, dict):
            raise ValueError(f"{context}: expected an object with strike, ce_oi, and pe_oi fields.")
        fields = _fields(record, context)
        row_symbol = _label(fields, "symbol", context)
        row_spot = _number(fields, "spot", context)
        row_as_of = _label(fields, "as_of", context)
        if row_symbol and symbol and row_symbol != symbol:
            raise ValueError(f"{context}: mixed symbols. Import one underlying per file.")
        if row_spot is not None and spot is not None and row_spot != spot:
            raise ValueError(f"{context}: conflicting spot prices.")
        if row_as_of and as_of and row_as_of != as_of:
            raise ValueError(f"{context}: conflicting source times.")
        symbol = symbol or row_symbol
        spot = spot if spot is not None else row_spot
        as_of = as_of or row_as_of
        expiry = _label(fields, "expiry", context) or default_expiry
        strike = _number(fields, "strike", context, True)
        ce_oi = _number(fields, "ce_oi", context, True)
        pe_oi = _number(fields, "pe_oi", context, True)
        key = (expiry, float(strike))
        if key in seen:
            raise ValueError(f"{context}: duplicate strike {strike} for expiry {expiry or '(not supplied)'}.")
        seen.add(key)
        ce_change = _number(fields, "ce_oi_change", context)
        pe_change = _number(fields, "pe_oi_change", context)
        row = {
            "expiry": expiry,
            "strike": strike,
            "ceLtp": _number(fields, "ce_ltp", context),
            "ceOi": ce_oi,
            "ceOiChange": ce_change,
            "ceVolume": _number(fields, "ce_volume", context),
            "ceIv": _number(fields, "ce_iv", context),
            "peLtp": _number(fields, "pe_ltp", context),
            "peOi": pe_oi,
            "peOiChange": pe_change,
            "peVolume": _number(fields, "pe_volume", context),
            "peIv": _number(fields, "pe_iv", context),
            "peCeOiDiff": pe_oi - ce_oi,
            "peCeOiChange": None if ce_change is None or pe_change is None else pe_change - ce_change,
        }
        rows.append(row)
    rows.sort(key=lambda row: (row["expiry"] is None, row["expiry"] or "", row["strike"]))
    return {
        "format": "json" if is_json else "csv",
        "symbol": symbol,
        "spot": spot,
        "asOf": as_of,
        "sourceName": source_name[:MAX_LABEL_LENGTH] or "user-import",
        "contentHash": hashlib.sha256(encoded).hexdigest(),
        "rows": rows,
    }


def imported_at() -> str:
    return datetime.now(timezone.utc).isoformat()
