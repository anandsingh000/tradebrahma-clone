from __future__ import annotations

"""On-demand stock analyzer for the MoneyMind research view.

The broad screener deliberately stays cheap and scanner-backed.  This module is
used only after a person selects a symbol, where a little more public data can
be fetched and calculated without making the whole universe request expensive.

Sources are kept explicit in the response:
* Yahoo Finance's public chart endpoint for daily OHLCV and Nifty beta.
* Screener.in's public company page for statement tables and shareholding.
* Google News RSS for recent headlines.

The provider calls are best-effort.  A provider failure produces an explicit
unavailable section instead of an inferred or fabricated number.
"""

import asyncio
import html
import math
import re
import time
import urllib.parse
import xml.etree.ElementTree as ET
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from html.parser import HTMLParser
from threading import Lock
from typing import Any, Callable, Iterable, Sequence

import httpx


USER_AGENT = "BharatTerminal/1.0 public-research"
REQUEST_TIMEOUT = 14.0
DETAIL_TTL_SECONDS = 15 * 60

_detail_cache: dict[str, tuple[float, dict[str, Any]]] = {}
_cache_lock = Lock()


def _now_iso() -> str:
    return datetime.now(UTC).isoformat()


def _finite(value: object) -> float | None:
    try:
        number = float(value)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return None
    return round(number, 6) if math.isfinite(number) else None


def _round(value: float | None, digits: int = 2) -> float | None:
    return round(value, digits) if value is not None and math.isfinite(value) else None


def _display_number(value: float | None, digits: int = 2, prefix: str = "") -> str:
    if value is None:
        return "N/A"
    return f"{prefix}{value:,.{digits}f}"


def _safe_get(url: str, *, params: dict[str, str] | None = None) -> httpx.Response:
    response = httpx.get(
        url,
        params=params,
        headers={"User-Agent": USER_AGENT, "Accept": "application/json,text/html,application/xml"},
        timeout=REQUEST_TIMEOUT,
        follow_redirects=True,
    )
    response.raise_for_status()
    return response


def _yahoo_history(ticker: str, *, range_name: str = "2y") -> list[dict[str, float | str]]:
    encoded = urllib.parse.quote(ticker, safe="")
    response = _safe_get(
        f"https://query1.finance.yahoo.com/v8/finance/chart/{encoded}",
        params={"range": range_name, "interval": "1d", "events": "div,splits"},
    )
    payload = response.json()
    result = ((payload.get("chart") or {}).get("result") or [None])[0]
    if not result:
        raise RuntimeError(f"Yahoo chart returned no data for {ticker}.")
    timestamps = result.get("timestamp") or []
    quote = ((result.get("indicators") or {}).get("quote") or [{}])[0]
    rows: list[dict[str, float | str]] = []
    for index, timestamp in enumerate(timestamps):
        close = _finite((quote.get("close") or [None])[index] if index < len(quote.get("close") or []) else None)
        high = _finite((quote.get("high") or [None])[index] if index < len(quote.get("high") or []) else None)
        low = _finite((quote.get("low") or [None])[index] if index < len(quote.get("low") or []) else None)
        open_value = _finite((quote.get("open") or [None])[index] if index < len(quote.get("open") or []) else None)
        volume = _finite((quote.get("volume") or [None])[index] if index < len(quote.get("volume") or []) else None)
        if close is None or high is None or low is None:
            continue
        date_value = datetime.fromtimestamp(int(timestamp), UTC).date().isoformat()
        rows.append({"date": date_value, "open": open_value or close, "high": high, "low": low, "close": close, "volume": volume or 0.0})
    if len(rows) < 30:
        raise RuntimeError(f"Yahoo chart returned only {len(rows)} usable bars for {ticker}.")
    return rows


def _with_nse_or_bse(symbol: str) -> tuple[str, list[dict[str, float | str]]]:
    wanted = symbol.strip().upper()
    candidates = [wanted] if wanted.startswith("^") else [f"{wanted}.NS", f"{wanted}.BO"]
    last_error: Exception | None = None
    for ticker in candidates:
        try:
            return ticker, _yahoo_history(ticker)
        except Exception as exc:  # pragma: no cover - provider-specific fallback
            last_error = exc
    raise RuntimeError(str(last_error or f"No Yahoo chart found for {wanted}."))


def _series(rows: list[dict[str, float | str]], key: str) -> list[float]:
    return [float(row[key]) for row in rows if _finite(row.get(key)) is not None]


def _sma_series(values: list[float], period: int) -> list[float | None]:
    output: list[float | None] = [None] * len(values)
    if period <= 0:
        return output
    rolling = 0.0
    for index, value in enumerate(values):
        rolling += value
        if index >= period:
            rolling -= values[index - period]
        if index >= period - 1:
            output[index] = rolling / period
    return output


def _ema_series(values: list[float], period: int) -> list[float | None]:
    output: list[float | None] = [None] * len(values)
    if period <= 0 or len(values) < period:
        return output
    alpha = 2 / (period + 1)
    current = sum(values[:period]) / period
    output[period - 1] = current
    for index in range(period, len(values)):
        current = (values[index] - current) * alpha + current
        output[index] = current
    return output


def _wilder_series(values: list[float], period: int) -> list[float | None]:
    output: list[float | None] = [None] * len(values)
    if period <= 0 or len(values) < period:
        return output
    current = sum(values[:period]) / period
    output[period - 1] = current
    for index in range(period, len(values)):
        current = ((current * (period - 1)) + values[index]) / period
        output[index] = current
    return output


def _sparse_ema(values: list[float | None], period: int) -> list[float | None]:
    output: list[float | None] = [None] * len(values)
    non_null: list[float] = []
    alpha = 2 / (period + 1)
    current: float | None = None
    for index, value in enumerate(values):
        if value is None:
            continue
        non_null.append(value)
        if len(non_null) < period:
            continue
        if current is None:
            current = sum(non_null[-period:]) / period
        else:
            current = (value - current) * alpha + current
        output[index] = current
    return output


def _rsi_series(values: list[float], period: int = 14) -> list[float | None]:
    gains: list[float] = []
    losses: list[float] = []
    for previous, current in zip(values, values[1:]):
        delta = current - previous
        gains.append(max(delta, 0.0))
        losses.append(max(-delta, 0.0))
    average_gain = _wilder_series(gains, period)
    average_loss = _wilder_series(losses, period)
    output: list[float | None] = [None]
    for gain, loss in zip(average_gain, average_loss):
        if gain is None or loss is None:
            output.append(None)
        elif loss == 0:
            output.append(100.0)
        else:
            output.append(100 - (100 / (1 + gain / loss)))
    return output[: len(values)]


def _true_ranges(rows: list[dict[str, float | str]]) -> list[float]:
    output: list[float] = []
    previous_close: float | None = None
    for row in rows:
        high = float(row["high"])
        low = float(row["low"])
        close = float(row["close"])
        output.append(max(high - low, abs(high - previous_close), abs(low - previous_close)) if previous_close is not None else high - low)
        previous_close = close
    return output


def _adx_series(rows: list[dict[str, float | str]], period: int = 14) -> tuple[list[float | None], list[float | None], list[float | None]]:
    true_range = _true_ranges(rows)
    plus_dm: list[float] = [0.0]
    minus_dm: list[float] = [0.0]
    for previous, current in zip(rows, rows[1:]):
        up = float(current["high"]) - float(previous["high"])
        down = float(previous["low"]) - float(current["low"])
        plus_dm.append(up if up > down and up > 0 else 0.0)
        minus_dm.append(down if down > up and down > 0 else 0.0)
    atr = _wilder_series(true_range, period)
    plus_smoothed = _wilder_series(plus_dm, period)
    minus_smoothed = _wilder_series(minus_dm, period)
    plus_di: list[float | None] = [None] * len(rows)
    minus_di: list[float | None] = [None] * len(rows)
    dx: list[float | None] = [None] * len(rows)
    for index, (atr_value, plus_value, minus_value) in enumerate(zip(atr, plus_smoothed, minus_smoothed)):
        if atr_value is None or atr_value == 0 or plus_value is None or minus_value is None:
            continue
        plus = 100 * plus_value / atr_value
        minus = 100 * minus_value / atr_value
        plus_di[index] = plus
        minus_di[index] = minus
        dx[index] = 100 * abs(plus - minus) / (plus + minus) if plus + minus else 0.0
    adx = _sparse_wilder(dx, period)
    return adx, plus_di, minus_di


def _sparse_wilder(values: list[float | None], period: int) -> list[float | None]:
    output: list[float | None] = [None] * len(values)
    non_null: list[float] = []
    current: float | None = None
    for index, value in enumerate(values):
        if value is None:
            continue
        non_null.append(value)
        if len(non_null) < period:
            continue
        if current is None:
            current = sum(non_null[-period:]) / period
        else:
            current = ((current * (period - 1)) + value) / period
        output[index] = current
    return output


def _macd(values: list[float]) -> tuple[list[float | None], list[float | None], list[float | None]]:
    fast = _ema_series(values, 12)
    slow = _ema_series(values, 26)
    line: list[float | None] = []
    for index in range(len(values)):
        fast_value = fast[index]
        slow_value = slow[index]
        line.append(None if fast_value is None or slow_value is None else fast_value - slow_value)
    signal = _sparse_ema(line, 9)
    histogram: list[float | None] = []
    for index in range(len(values)):
        line_value = line[index]
        signal_value = signal[index]
        histogram.append(None if line_value is None or signal_value is None else line_value - signal_value)
    return line, signal, histogram


def _bollinger(values: list[float], period: int = 20, deviations: float = 2.0) -> tuple[list[float | None], list[float | None], list[float | None], list[float | None]]:
    middle = _sma_series(values, period)
    upper: list[float | None] = [None] * len(values)
    lower: list[float | None] = [None] * len(values)
    position: list[float | None] = [None] * len(values)
    for index, center in enumerate(middle):
        if center is None:
            continue
        window = values[index - period + 1 : index + 1]
        variance = sum((value - center) ** 2 for value in window) / period
        standard_deviation = math.sqrt(variance)
        high = center + deviations * standard_deviation
        low = center - deviations * standard_deviation
        upper[index] = high
        lower[index] = low
        position[index] = ((values[index] - low) / (high - low) * 100) if high != low else 50.0
    return middle, upper, lower, position


def _stochastic(rows: list[dict[str, float | str]], period: int = 14, smooth: int = 3) -> tuple[list[float | None], list[float | None]]:
    k_values: list[float | None] = [None] * len(rows)
    for index in range(period - 1, len(rows)):
        window = rows[index - period + 1 : index + 1]
        highest = max(float(row["high"]) for row in window)
        lowest = min(float(row["low"]) for row in window)
        close = float(rows[index]["close"])
        k_values[index] = ((close - lowest) / (highest - lowest) * 100) if highest != lowest else 50.0
    d_values = _sparse_sma(k_values, smooth)
    return k_values, d_values


def _sparse_sma(values: list[float | None], period: int) -> list[float | None]:
    output: list[float | None] = [None] * len(values)
    for index in range(len(values)):
        window = [value for value in values[max(0, index - period + 1) : index + 1] if value is not None]
        if len(window) == period:
            output[index] = sum(window) / period
    return output


def _obv_series(rows: list[dict[str, float | str]]) -> list[float]:
    output: list[float] = [0.0]
    for previous, current in zip(rows, rows[1:]):
        previous_close = float(previous["close"])
        current_close = float(current["close"])
        volume = float(current["volume"])
        output.append(output[-1] + volume if current_close > previous_close else output[-1] - volume if current_close < previous_close else output[-1])
    return output


def _latest(values: Sequence[float | None]) -> float | None:
    for value in reversed(values):
        if value is not None and math.isfinite(value):
            return value
    return None


def _previous(values: Sequence[float | None], lookback: int = 1) -> float | None:
    non_null = [value for value in values if value is not None]
    return non_null[-1 - lookback] if len(non_null) > lookback else None


def _trend_signal(value: float | None, *, bullish: Callable[[float], bool], bearish: Callable[[float], bool], unavailable: str = "N/A") -> tuple[str, int]:
    if value is None:
        return unavailable, 0
    if bullish(value):
        return "BULLISH", 2
    if bearish(value):
        return "BEARISH", -2
    return "NEUTRAL", 0


def _criterion(label: str, passed: bool | None, actual: str, required: str, explanation: str) -> dict[str, Any]:
    return {"label": label, "passed": passed, "actual": actual, "required": required, "explanation": explanation}


def _strategy_status(criteria: list[dict[str, Any]], *, bearish_if_failed: Iterable[int] = ()) -> str:
    known = [item for item in criteria if item["passed"] is not None]
    if not known:
        return "UNAVAILABLE"
    passed = sum(1 for item in known if item["passed"])
    if all(item["passed"] for item in known):
        return "PASS"
    if any(index < len(criteria) and criteria[index]["passed"] is False for index in bearish_if_failed):
        return "BEARISH"
    return "WAIT" if passed >= math.ceil(len(known) / 2) else "BEARISH"


def _strategy(name: str, framework: str, criteria: list[dict[str, Any]], summary: str, *, bearish_if_failed: Iterable[int] = ()) -> dict[str, Any]:
    known = [item for item in criteria if item["passed"] is not None]
    passed = sum(1 for item in known if item["passed"])
    return {
        "id": framework.lower().replace(" ", "_"),
        "name": name,
        "framework": framework,
        "status": _strategy_status(criteria, bearish_if_failed=bearish_if_failed),
        "score": round(passed / len(known) * 100) if known else None,
        "summary": summary,
        "criteria": criteria,
    }


def _technical_analysis(symbol: str, rows: list[dict[str, float | str]], nifty_rows: list[dict[str, float | str]] | None, base_row: dict[str, Any]) -> dict[str, Any]:
    closes = _series(rows, "close")
    highs = _series(rows, "high")
    lows = _series(rows, "low")
    volumes = _series(rows, "volume")
    price = closes[-1] if closes else None
    previous_price = closes[-2] if len(closes) > 1 else None
    change = ((price / previous_price) - 1) * 100 if price is not None and previous_price else None

    sma20_series = _sma_series(closes, 20)
    sma50_series = _sma_series(closes, 50)
    sma200_series = _sma_series(closes, 200)
    ema9_series = _ema_series(closes, 9)
    ema20_series = _ema_series(closes, 20)
    ema50_series = _ema_series(closes, 50)
    ema200_series = _ema_series(closes, 200)
    rsi_series = _rsi_series(closes)
    macd_line, macd_signal, macd_histogram = _macd(closes)
    adx_series, plus_di, minus_di = _adx_series(rows)
    _, bollinger_upper, bollinger_lower, bollinger_position = _bollinger(closes)
    stochastic_k, stochastic_d = _stochastic(rows)
    obv_series = _obv_series(rows)
    true_range = _true_ranges(rows)
    atr_series = _wilder_series(true_range, 14)

    latest_rsi = _latest(rsi_series)
    latest_macd = _latest(macd_line)
    latest_macd_signal = _latest(macd_signal)
    latest_histogram = _latest(macd_histogram)
    latest_adx = _latest(adx_series)
    latest_plus_di = _latest(plus_di)
    latest_minus_di = _latest(minus_di)
    latest_bollinger_position = _latest(bollinger_position)
    latest_k = _latest(stochastic_k)
    latest_d = _latest(stochastic_d)
    latest_obv = _latest(obv_series)
    previous_obv = _previous(obv_series, 20)
    relative_volume = (volumes[-1] / (sum(volumes[-21:-1]) / min(20, len(volumes) - 1))) if len(volumes) > 1 and sum(volumes[-21:-1]) else None
    beta = _beta(rows, nifty_rows or [])
    sma25_series = _sma_series(closes, 25)
    dma25 = sma25_series[-26] if len(sma25_series) >= 26 else None

    moving_average_values = [
        ("sma20", "SMA 20", _latest(sma20_series)),
        ("sma50", "SMA 50", _latest(sma50_series)),
        ("sma200", "SMA 200", _latest(sma200_series)),
        ("ema9", "EMA 9", _latest(ema9_series)),
        ("ema20", "EMA 20", _latest(ema20_series)),
        ("ema50", "EMA 50", _latest(ema50_series)),
        ("ema200", "EMA 200", _latest(ema200_series)),
        ("dma25", "DMA 25 (Displaced)", dma25),
    ]
    moving_averages: list[dict[str, Any]] = []
    for key, label, moving_average in moving_average_values:
        delta = ((price / moving_average) - 1) * 100 if price is not None and moving_average else None
        signal = "N/A" if moving_average is None or price is None else "BULLISH" if price >= moving_average else "BEARISH"
        moving_averages.append({
            "key": key,
            "label": label,
            "value": _round(moving_average),
            "display": _display_number(moving_average, 2, "₹"),
            "deltaPercent": _round(delta, 1),
            "signal": signal,
            "relation": "Above" if delta is not None and delta >= 0 else "Below" if delta is not None else "Unavailable",
        })

    def ma_row(key: str, label: str, series: list[float | None], *, neutral_band: float = 0.03) -> dict[str, Any]:
        value = _latest(series)
        delta = ((price / value) - 1) * 100 if price is not None and value else None
        if delta is None:
            signal, points = "N/A", 0
            explanation = "Insufficient price history."
        elif delta > neutral_band * 100:
            signal, points = "BULLISH", 2
            explanation = f"Price is {delta:+.1f}% above {label}."
        elif delta < -neutral_band * 100:
            signal, points = "BEARISH", -2
            explanation = f"Price is {delta:+.1f}% below {label}."
        else:
            signal, points = "NEUTRAL", 0
            explanation = f"Price is close to {label} ({delta:+.1f}%)."
        return {"key": key, "label": label, "value": _round(value), "display": _display_number(value, 2, "₹"), "signal": signal, "points": points, "analysis": explanation}

    indicators: list[dict[str, Any]] = []
    if latest_rsi is None:
        rsi_signal, rsi_points, rsi_text = "N/A", 0, "Insufficient price history."
    elif 50 <= latest_rsi <= 70:
        rsi_signal, rsi_points, rsi_text = "BULLISH", 2, f"Bullish momentum zone ({latest_rsi:.1f}) — momentum intact."
    elif latest_rsi < 30:
        rsi_signal, rsi_points, rsi_text = "BULLISH", 1, f"Oversold zone ({latest_rsi:.1f}) — rebound risk/reward is improving."
    elif latest_rsi > 70:
        rsi_signal, rsi_points, rsi_text = "BEARISH", -2, f"Overbought zone ({latest_rsi:.1f}) — pullback risk is elevated."
    else:
        rsi_signal, rsi_points, rsi_text = "NEUTRAL", 0, f"RSI {latest_rsi:.1f} is between momentum and oversold zones."
    indicators.append({"key": "rsi", "label": "RSI (14)", "value": _round(latest_rsi, 1), "display": _display_number(latest_rsi, 1), "signal": rsi_signal, "points": rsi_points, "analysis": rsi_text})

    if latest_histogram is None:
        macd_signal_label, macd_points, macd_text = "N/A", 0, "Insufficient price history."
    elif latest_histogram > 0:
        macd_signal_label, macd_points, macd_text = "BULLISH", 2, f"MACD is above its signal line; histogram {latest_histogram:+.3f}."
    else:
        macd_signal_label, macd_points, macd_text = "BEARISH", -2, f"MACD is below its signal line; histogram {latest_histogram:+.3f}."
    macd_display = "N/A" if latest_macd is None else f"{latest_macd:.3f} / sig {latest_macd_signal:.3f}"
    indicators.append({"key": "macd", "label": "MACD (12,26,9)", "value": _round(latest_macd), "signalValue": _round(latest_macd_signal), "histogram": _round(latest_histogram, 3), "display": macd_display, "signal": macd_signal_label, "points": macd_points, "analysis": macd_text})

    volume_signal, volume_points = _trend_signal(relative_volume, bullish=lambda value: value >= 1.3, bearish=lambda value: value < 0.7)
    volume_text = "Volume is unavailable." if relative_volume is None else f"Volume is {relative_volume:.2f}x the prior 20-session average."
    indicators.append({"key": "volume", "label": "Volume", "value": _round(relative_volume, 2), "display": _display_number(relative_volume, 2) + "x avg" if relative_volume is not None else "N/A", "signal": volume_signal, "points": volume_points + (1 if relative_volume is not None and relative_volume >= 2 else 0), "analysis": volume_text})

    beta_signal, beta_points = _trend_signal(beta, bullish=lambda value: value <= 1.2, bearish=lambda value: value >= 1.8)
    beta_text = "Beta versus Nifty could not be calculated." if beta is None else f"Beta {beta:.2f} — market sensitivity relative to Nifty 50."
    indicators.append({"key": "beta", "label": "Beta (vs Nifty)", "value": _round(beta, 2), "display": _display_number(beta, 2), "signal": beta_signal, "points": beta_points // 2, "analysis": beta_text})

    indicators.extend([
        ma_row("sma20", "SMA 20", sma20_series),
        ma_row("sma50", "SMA 50", sma50_series),
        ma_row("sma200", "SMA 200", sma200_series),
        ma_row("ema20", "EMA 20", ema20_series),
        ma_row("ema50", "EMA 50", ema50_series),
        ma_row("ema200", "EMA 200", ema200_series),
    ])
    dma_delta = ((price / dma25) - 1) * 100 if price is not None and dma25 else None
    dma_signal = "N/A" if dma25 is None or price is None else "BULLISH" if price >= dma25 else "BEARISH"
    dma_points = 0 if dma_signal == "N/A" else 1 if dma_signal == "BULLISH" else -1
    dma_analysis = "DMA is insufficient for this history window." if dma_delta is None else f"Price is {dma_delta:+.1f}% versus the 25-session displaced average."
    indicators.append({"key": "dma25", "label": "DMA 25 (Displaced)", "value": _round(dma25), "display": _display_number(dma25, 2, "₹"), "signal": dma_signal, "points": dma_points, "analysis": dma_analysis})

    if latest_adx is None:
        adx_signal, adx_points, adx_text = "N/A", 0, "Insufficient price history."
    elif latest_adx >= 25:
        adx_signal, adx_points, adx_text = "BULLISH", 2, f"ADX {latest_adx:.1f} indicates a meaningful trend (+DI {latest_plus_di:.1f} / -DI {latest_minus_di:.1f})." if latest_plus_di is not None and latest_minus_di is not None else f"ADX {latest_adx:.1f} indicates a meaningful trend."
    else:
        adx_signal, adx_points, adx_text = "NEUTRAL", 0, f"ADX {latest_adx:.1f} indicates a weaker or developing trend."
    indicators.append({"key": "adx", "label": "ADX (14)", "value": _round(latest_adx, 1), "display": _display_number(latest_adx, 1), "signal": adx_signal, "points": adx_points, "analysis": adx_text})

    if latest_bollinger_position is None:
        bb_signal, bb_points, bb_text = "N/A", 0, "Insufficient price history."
    elif latest_bollinger_position >= 85:
        bb_signal, bb_points, bb_text = "BEARISH", -2, f"Near the upper Bollinger Band ({latest_bollinger_position:.1f}%) — profit-taking zone."
    elif latest_bollinger_position <= 15:
        bb_signal, bb_points, bb_text = "BULLISH", 1, f"Near the lower Bollinger Band ({latest_bollinger_position:.1f}%) — oversold zone."
    else:
        bb_signal, bb_points, bb_text = "NEUTRAL", 0, f"Bollinger position is {latest_bollinger_position:.1f}%."
    indicators.append({"key": "bollinger", "label": "Bollinger Bands", "value": _round(latest_bollinger_position, 1), "display": f"B% {latest_bollinger_position:.1f}%" if latest_bollinger_position is not None else "N/A", "signal": bb_signal, "points": bb_points, "analysis": bb_text})

    if latest_k is None:
        stoch_signal, stoch_points, stoch_text = "N/A", 0, "Insufficient price history."
    elif latest_k >= 80:
        stoch_signal, stoch_points, stoch_text = "BEARISH", -2, f"Stochastic %K {latest_k:.1f} is in overbought territory."
    elif latest_k <= 20:
        stoch_signal, stoch_points, stoch_text = "BULLISH", 1, f"Stochastic %K {latest_k:.1f} is in oversold territory."
    else:
        stoch_signal, stoch_points, stoch_text = "NEUTRAL", 0, f"Stochastic %K {latest_k:.1f} is in the middle range."
    indicators.append({"key": "stochastic", "label": "Stochastic (14,3)", "value": _round(latest_k, 1), "signalValue": _round(latest_d, 1), "display": f"%K {latest_k:.0f} / %D {latest_d:.0f}" if latest_k is not None and latest_d is not None else "N/A", "signal": stoch_signal, "points": stoch_points, "analysis": stoch_text})

    obv_rising = latest_obv is not None and previous_obv is not None and latest_obv >= previous_obv
    obv_signal = "BULLISH" if obv_rising else "BEARISH" if latest_obv is not None and previous_obv is not None else "N/A"
    obv_points = 1 if obv_rising else -1 if obv_signal == "BEARISH" else 0
    indicators.append({"key": "obv", "label": "OBV", "value": _round(latest_obv, 0), "display": "Rising" if obv_rising else "Falling" if obv_signal == "BEARISH" else "N/A", "signal": obv_signal, "points": obv_points, "analysis": "OBV has risen over the recent 20-session window." if obv_rising else "OBV has fallen over the recent 20-session window." if obv_signal == "BEARISH" else "OBV is unavailable."})
    indicators.append({"key": "delivery", "label": "Delivery %", "value": None, "display": "N/A", "signal": "N/A", "points": 0, "analysis": "Actual NSE delivery percentage requires an authorised bhavcopy/delivery feed; volume is shown separately and is not substituted."})

    latest_ema50 = _latest(ema50_series)
    latest_ema200 = _latest(ema200_series)
    trend = "Uptrend" if price is not None and latest_ema50 is not None and latest_ema200 is not None and price > latest_ema50 > latest_ema200 else "Downtrend" if price is not None and latest_ema200 is not None and price < latest_ema200 else "Sideways"
    technical_points = sum(int(item.get("points") or 0) for item in indicators)
    technical_score = max(0, min(100, round(50 + technical_points * 3)))
    technical_signal = "STRONG BULLISH" if technical_score >= 72 else "BULLISH" if technical_score >= 58 else "NEUTRAL" if technical_score >= 42 else "BEARISH" if technical_score >= 28 else "STRONG BEARISH"
    high_52 = max(closes[-252:]) if closes else None
    low_52 = min(closes[-252:]) if closes else None
    position_52 = ((price - low_52) / (high_52 - low_52) * 100) if price is not None and high_52 is not None and low_52 is not None and high_52 != low_52 else None
    return_20 = ((price / closes[-21]) - 1) * 100 if price is not None and len(closes) >= 21 else None
    atr = _latest(atr_series)
    support = min(lows[-20:]) if len(lows) >= 20 else None
    resistance = max(highs[-20:]) if len(highs) >= 20 else None
    strategy_inputs = {
        "price": price,
        "rsi": latest_rsi,
        "macdHistogram": latest_histogram,
        "relativeVolume": relative_volume,
        "beta": beta,
        "adx": latest_adx,
        "sma20": _latest(sma20_series),
        "sma50": _latest(sma50_series),
        "sma200": _latest(sma200_series),
        "ema20": _latest(ema20_series),
        "ema50": latest_ema50,
        "ema200": latest_ema200,
        "bollingerPosition": latest_bollinger_position,
        "stochasticK": latest_k,
        "position52w": position_52,
        "resistance20": resistance,
        "return20d": return_20,
        "qualityScore": base_row.get("fundamentalScore"),
        "score": base_row.get("score"),
        "roe": base_row.get("roe"),
        "revenueGrowth": base_row.get("revenueGrowth"),
        "pe": base_row.get("pe"),
        "bookValue": None,
    }
    strategies = _build_strategies(strategy_inputs)
    return {
        "status": "VERIFIED",
        "source": "YAHOO_FINANCE_PUBLIC_CHART",
        "ticker": symbol,
        "fetchedAt": _now_iso(),
        "price": _round(price),
        "changePercent": _round(change, 2),
        "historyPoints": len(rows),
        "overallScore": technical_score,
        "overallSignal": technical_signal,
        "trend": trend,
        "indicators": indicators,
        "movingAverages": moving_averages,
        "strategies": strategies,
        "levels": {"atr14": _round(atr), "support20": _round(support), "resistance20": _round(resistance), "high52": _round(high_52), "low52": _round(low_52), "position52w": _round(position_52, 1)},
        "history": [{"date": row["date"], "close": _round(float(row["close"])), "volume": int(float(row["volume"]))} for row in rows[-120:]],
    }


def _technical_from_scanner(row: dict[str, Any], message: str) -> dict[str, Any]:
    """Build a clearly partial analyzer from the current public scanner row.

    This is the Render-safe fallback when a chart provider rate-limits the
    server.  It only surfaces values the scanner actually published; candle-
    derived indicators remain N/A rather than being reverse engineered.
    """

    price = _finite(row.get("price"))
    rsi = _finite(row.get("rsi"))
    macd = _finite(row.get("macd"))
    macd_signal = _finite(row.get("macdSignal"))
    macd_histogram = macd - macd_signal if macd is not None and macd_signal is not None else None
    relative_volume = _finite(row.get("relativeVolume"))
    adx = _finite(row.get("adx"))
    position52 = _finite(row.get("position52w"))
    score = _finite(row.get("technicalScore"))
    if score is None:
        score = _finite(row.get("score"))

    if rsi is None:
        rsi_signal, rsi_points, rsi_analysis = "N/A", 0, "Current RSI was not published for this symbol."
    elif 50 <= rsi <= 70:
        rsi_signal, rsi_points, rsi_analysis = "BULLISH", 2, f"Bullish momentum zone ({rsi:.1f}) — scanner reading."
    elif rsi > 70:
        rsi_signal, rsi_points, rsi_analysis = "BEARISH", -2, f"Overbought zone ({rsi:.1f}) — pullback risk is elevated."
    elif rsi < 30:
        rsi_signal, rsi_points, rsi_analysis = "BULLISH", 1, f"Oversold zone ({rsi:.1f}) — rebound context only."
    else:
        rsi_signal, rsi_points, rsi_analysis = "NEUTRAL", 0, f"RSI {rsi:.1f} is between momentum and oversold zones."
    indicators: list[dict[str, Any]] = [{"key": "rsi", "label": "RSI (14)", "value": _round(rsi, 1), "display": _display_number(rsi, 1), "signal": rsi_signal, "points": rsi_points, "analysis": rsi_analysis}]

    if macd_histogram is None:
        macd_signal_label, macd_points, macd_analysis = "N/A", 0, "MACD values were not published for this symbol."
    elif macd_histogram > 0:
        macd_signal_label, macd_points, macd_analysis = "BULLISH", 2, f"MACD is above its signal line; histogram {macd_histogram:+.3f}."
    else:
        macd_signal_label, macd_points, macd_analysis = "BEARISH", -2, f"MACD is below its signal line; histogram {macd_histogram:+.3f}."
    indicators.append({"key": "macd", "label": "MACD (12,26,9)", "value": _round(macd), "signalValue": _round(macd_signal), "histogram": _round(macd_histogram, 3), "display": f"{macd:.3f} / sig {macd_signal:.3f}" if macd is not None and macd_signal is not None else "N/A", "signal": macd_signal_label, "points": macd_points, "analysis": macd_analysis})

    volume_signal, volume_points = _trend_signal(relative_volume, bullish=lambda value: value >= 1.3, bearish=lambda value: value < 0.7)
    indicators.append({"key": "volume", "label": "Volume", "value": _round(relative_volume, 2), "display": f"{relative_volume:.2f}x avg" if relative_volume is not None else "N/A", "signal": volume_signal, "points": volume_points + (1 if relative_volume is not None and relative_volume >= 2 else 0), "analysis": f"Current scanner relative volume is {relative_volume:.2f}x." if relative_volume is not None else "Relative volume was not published."})
    indicators.append({"key": "beta", "label": "Beta (vs Nifty)", "value": None, "display": "N/A", "signal": "N/A", "points": 0, "analysis": "Beta requires aligned historical returns; the chart provider is currently rate-limited."})

    moving_averages: list[dict[str, Any]] = []
    ma_fields = [("sma20", "SMA 20"), ("sma50", "SMA 50"), ("sma200", "SMA 200"), ("ema9", "EMA 9"), ("ema20", "EMA 20"), ("ema50", "EMA 50"), ("ema200", "EMA 200"), ("dma25", "DMA 25 (Displaced)")]
    for key, label in ma_fields:
        value = _finite(row.get(key))
        delta = ((price / value) - 1) * 100 if price is not None and value else None
        signal = "N/A" if value is None or price is None else "BULLISH" if price >= value else "BEARISH"
        moving_averages.append({"key": key, "label": label, "value": _round(value), "display": _display_number(value, 2, "₹"), "deltaPercent": _round(delta, 1), "signal": signal, "relation": "Above" if delta is not None and delta >= 0 else "Below" if delta is not None else "Unavailable"})
        if key != "ema9" and key != "dma25":
            if value is None:
                ma_signal, ma_points, ma_analysis = "N/A", 0, f"{label} was not published for this symbol."
            elif price is None:
                ma_signal, ma_points, ma_analysis = "N/A", 0, "Current price was not published."
            elif price > value * 1.03:
                ma_signal, ma_points, ma_analysis = "BULLISH", 2, f"Price is {((price / value) - 1) * 100:+.1f}% above {label}."
            elif price < value * 0.97:
                ma_signal, ma_points, ma_analysis = "BEARISH", -2, f"Price is {((price / value) - 1) * 100:+.1f}% below {label}."
            else:
                ma_signal, ma_points, ma_analysis = "NEUTRAL", 0, f"Price is close to {label}."
            indicators.append({"key": key, "label": label, "value": _round(value), "display": _display_number(value, 2, "₹"), "signal": ma_signal, "points": ma_points, "analysis": ma_analysis})

    indicators.append({"key": "dma25", "label": "DMA 25 (Displaced)", "value": None, "display": "N/A", "signal": "N/A", "points": 0, "analysis": "Displaced DMA requires historical candles; unavailable in the scanner fallback."})

    adx_signal, adx_points = _trend_signal(adx, bullish=lambda value: value >= 25, bearish=lambda value: value < 15)
    indicators.append({"key": "adx", "label": "ADX (14)", "value": _round(adx, 1), "display": _display_number(adx, 1), "signal": adx_signal, "points": adx_points, "analysis": f"ADX {adx:.1f} from the current scanner row." if adx is not None else "ADX was not published."})
    for key, label, text in [
        ("bollinger", "Bollinger Bands", "Requires a historical close series; unavailable in the rate-limited fallback."),
        ("stochastic", "Stochastic (14,3)", "Requires a historical high/low series; unavailable in the rate-limited fallback."),
        ("obv", "OBV", "Requires a historical close and volume series; unavailable in the rate-limited fallback."),
        ("delivery", "Delivery %", "Actual NSE delivery percentage requires an authorised bhavcopy/delivery feed."),
    ]:
        indicators.append({"key": key, "label": label, "value": None, "display": "N/A", "signal": "N/A", "points": 0, "analysis": text})

    strategy_inputs = {"price": price, "rsi": rsi, "macdHistogram": macd_histogram, "relativeVolume": relative_volume, "adx": adx, "sma20": _finite(row.get("sma20")), "sma50": _finite(row.get("sma50")), "sma200": _finite(row.get("sma200")), "ema20": _finite(row.get("ema20")), "ema50": _finite(row.get("ema50")), "ema200": _finite(row.get("ema200")), "bollingerPosition": None, "stochasticK": None, "position52w": position52, "resistance20": None, "return20d": None, "qualityScore": row.get("fundamentalScore"), "score": row.get("score"), "roe": row.get("roe"), "revenueGrowth": row.get("revenueGrowth"), "pe": row.get("pe"), "bookValue": row.get("pb")}
    return {"status": "PARTIAL" if indicators else "UNAVAILABLE", "source": "TRADINGVIEW_PUBLIC_SCANNER", "ticker": row.get("symbol"), "fetchedAt": _now_iso(), "price": _round(price), "changePercent": _round(_finite(row.get("change")), 2), "historyPoints": 0, "overallScore": round(score) if score is not None else None, "overallSignal": row.get("technicalRatingLabel") or row.get("signal") or "UNAVAILABLE", "trend": row.get("trend") or "Unavailable", "indicators": indicators, "movingAverages": moving_averages, "strategies": _build_strategies(strategy_inputs), "levels": {"atr14": None, "support20": None, "resistance20": None, "high52": _finite(row.get("high52")), "low52": _finite(row.get("low52")), "position52w": position52}, "history": [], "message": message}


def _beta(asset_rows: list[dict[str, float | str]], market_rows: list[dict[str, float | str]]) -> float | None:
    asset = {str(row["date"]): float(row["close"]) for row in asset_rows}
    market = {str(row["date"]): float(row["close"]) for row in market_rows}
    dates = sorted(set(asset) & set(market))
    if len(dates) < 30:
        return None
    asset_returns = [(asset[dates[index]] / asset[dates[index - 1]]) - 1 for index in range(1, len(dates)) if asset[dates[index - 1]]]
    market_returns = [(market[dates[index]] / market[dates[index - 1]]) - 1 for index in range(1, len(dates)) if market[dates[index - 1]]]
    size = min(len(asset_returns), len(market_returns))
    if size < 30:
        return None
    asset_returns = asset_returns[-252:]
    market_returns = market_returns[-252:]
    mean_asset = sum(asset_returns) / len(asset_returns)
    mean_market = sum(market_returns) / len(market_returns)
    covariance = sum((a - mean_asset) * (m - mean_market) for a, m in zip(asset_returns, market_returns))
    variance = sum((m - mean_market) ** 2 for m in market_returns)
    return _round(covariance / variance, 2) if variance else None


def _build_strategies(inputs: dict[str, Any]) -> list[dict[str, Any]]:
    price = _finite(inputs.get("price"))
    rsi = _finite(inputs.get("rsi"))
    volume = _finite(inputs.get("relativeVolume"))
    ema20 = _finite(inputs.get("ema20"))
    ema50 = _finite(inputs.get("ema50"))
    ema200 = _finite(inputs.get("ema200"))
    sma200 = _finite(inputs.get("sma200"))
    adx = _finite(inputs.get("adx"))
    macd_histogram = _finite(inputs.get("macdHistogram"))
    bb_position = _finite(inputs.get("bollingerPosition"))
    position52 = _finite(inputs.get("position52w"))
    return20 = _finite(inputs.get("return20d"))
    quality = _finite(inputs.get("qualityScore"))
    score = _finite(inputs.get("score"))
    roe = _finite(inputs.get("roe"))
    growth = _finite(inputs.get("revenueGrowth"))
    pe = _finite(inputs.get("pe"))
    price_above = lambda moving: None if price is None or moving is None else price > moving

    can_slim = [
        _criterion("Price above EMA20", price_above(ema20), _display_number(price), f"> {_display_number(ema20, 2, '₹')}", "Short-term price structure should be above EMA20."),
        _criterion("Price above EMA50", price_above(ema50), _display_number(price), f"> {_display_number(ema50, 2, '₹')}", "Base formation should be above the medium-term average."),
        _criterion("RSI >= 50", None if rsi is None else rsi >= 50, _display_number(rsi, 1), ">= 50", "Momentum should be positive, not deeply oversold."),
        _criterion("Volume surge >= 1.3x", None if volume is None else volume >= 1.3, _display_number(volume, 2) + "x", ">= 1.30x", "A breakout needs participation."),
        _criterion("Within 65% of 52W high", None if position52 is None else position52 >= 65, _display_number(position52, 1) + "%", ">= 65%", "Leaders tend to stay near their highs."),
        _criterion("Research score >= 55", None if score is None else score >= 55, _display_number(score, 0), ">= 55", "The broad research score is a secondary quality gate."),
    ]
    sepa = [
        _criterion("Price above EMA200", price_above(ema200), _display_number(price), f"> {_display_number(ema200, 2, '₹')}", "The long-term trend template should be positive."),
        _criterion("EMA50 above EMA200", None if ema50 is None or ema200 is None else ema50 > ema200, f"{_display_number(ema50, 2, '₹')} / {_display_number(ema200, 2, '₹')}", "EMA50 > EMA200", "The medium-term trend should lead the long-term trend."),
        _criterion("Price above EMA50", price_above(ema50), _display_number(price), f"> {_display_number(ema50, 2, '₹')}", "Price should hold above the trend stack."),
        _criterion("ADX >= 22", None if adx is None else adx >= 22, _display_number(adx, 1), ">= 22", "A trend needs enough directional strength."),
        _criterion("RSI >= 50", None if rsi is None else rsi >= 50, _display_number(rsi, 1), ">= 50", "Momentum should support the trend."),
        _criterion("At least 30% above 52W low", None if position52 is None else position52 >= 30, _display_number(position52, 1) + "% range position", ">= 30%", "Avoid names that remain close to their yearly lows."),
    ]
    rsi_mean = [
        _criterion("RSI < 40 oversold zone", None if rsi is None else rsi < 40, _display_number(rsi, 1), "< 40", "The pullback entry zone is deliberately selective."),
        _criterion("RSI <= 72", None if rsi is None else rsi <= 72, _display_number(rsi, 1), "<= 72", "Avoid chasing an overextended reading."),
        _criterion("Above EMA200", price_above(ema200), _display_number(price), f"> {_display_number(ema200, 2, '₹')}", "Mean reversion works better with a long-term trend filter."),
        _criterion("MACD histogram positive", None if macd_histogram is None else macd_histogram > 0, _display_number(macd_histogram, 3), "> 0", "Momentum should turn back upward before adding risk."),
    ]
    buffett = [
        _criterion("Above SMA200", price_above(sma200), _display_number(price), f"> {_display_number(sma200, 2, '₹')}", "Quality candidates should not be in a long-term downtrend."),
        _criterion("RSI <= 65", None if rsi is None else rsi <= 65, _display_number(rsi, 1), "<= 65", "Avoid buying an already extended move."),
        _criterion("Quality score >= 55", None if quality is None else quality >= 55, _display_number(quality, 0), ">= 55", "Profitability and balance-sheet evidence should be present."),
        _criterion("Bollinger position > 75%", None if bb_position is None else bb_position > 75, _display_number(bb_position, 1) + "%", "> 75%", "Strong quality names should hold the upper half of their range."),
    ]
    garp = [
        _criterion("20-day momentum >= 4%", None if return20 is None else return20 >= 4, _display_number(return20, 2) + "%", ">= 4%", "Price momentum must support the growth story."),
        _criterion("Above EMA50", price_above(ema50), _display_number(price), f"> {_display_number(ema50, 2, '₹')}", "The trend must be investable, not only cheap."),
        _criterion("RSI 50-68", None if rsi is None else 50 <= rsi <= 68, _display_number(rsi, 1), "50 to 68", "Positive momentum without an overbought chase."),
        _criterion("Revenue growth > 0", None if growth is None else growth > 0, _display_number(growth, 1) + "%", "> 0%", "GARP requires a growing business."),
        _criterion("P/E <= 35", None if pe is None else 0 < pe <= 35, _display_number(pe, 1) + "x", "<= 35x", "Growth should have a valuation discipline."),
    ]
    graham = [
        _criterion("RSI <= 50", None if rsi is None else rsi <= 50, _display_number(rsi, 1), "<= 50", "Value entries prefer a non-euphoric tape."),
        _criterion("Bollinger position < 50%", None if bb_position is None else bb_position < 50, _display_number(bb_position, 1) + "%", "< 50%", "Price should sit in the lower half of its band."),
        _criterion("Above EMA200", price_above(ema200), _display_number(price), f"> {_display_number(ema200, 2, '₹')}", "Avoid a value trap in a persistent downtrend."),
        _criterion("RSI not extreme oversold", None if rsi is None else 25 <= rsi <= 50, _display_number(rsi, 1), "25 to 50", "Do not confuse a collapsing chart with a margin of safety."),
    ]
    resistance20 = _finite(inputs.get("resistance20"))
    darvas = [
        _criterion("Price near 20-day high", None if price is None or resistance20 is None else price >= resistance20 * 0.98, _display_number(price), ">= 98% of 20D high", "A box breakout needs price to press the recent ceiling."),
        _criterion("Volume >= 1.5x", None if volume is None else volume >= 1.5, _display_number(volume, 2) + "x", ">= 1.50x", "Breakouts need expanding participation."),
        _criterion("ADX >= 20", None if adx is None else adx >= 20, _display_number(adx, 1), ">= 20", "The move should have directional strength."),
        _criterion("Above EMA50", price_above(ema50), _display_number(price), f"> {_display_number(ema50, 2, '₹')}", "The box should be aligned with the medium-term trend."),
    ]
    return [
        _strategy("William O'Neil", "CAN SLIM", can_slim, "Leadership, momentum, volume and proximity to highs.", bearish_if_failed=(0, 1)),
        _strategy("Mark Minervini", "SEPA Strategy", sepa, "Trend template, relative strength and institutional-style momentum.", bearish_if_failed=(0, 1, 2)),
        _strategy("Wilder / Connors", "RSI Mean Reversion", rsi_mean, "Wait for a controlled pullback instead of chasing elevated RSI.", bearish_if_failed=(1, 2)),
        _strategy("Warren Buffett", "Quality Value", buffett, "Quality and profitability first, with price structure as a risk filter.", bearish_if_failed=(0, 2)),
        _strategy("Peter Lynch", "GARP (Growth at a Reasonable Price)", garp, "Growth, positive momentum and valuation discipline together.", bearish_if_failed=(2, 3)),
        _strategy("Benjamin Graham", "Defensive Value", graham, "Lower-range valuation context with a long-term trend safety check.", bearish_if_failed=(2,)),
        _strategy("Nicolas Darvas", "Darvas Box Method", darvas, "Recent-range breakout, volume expansion and trend strength.", bearish_if_failed=(0, 3)),
    ]


def _strip_html(value: str) -> str:
    text = re.sub(r"<script[\s\S]*?</script>|<style[\s\S]*?</style>", " ", value, flags=re.I)
    text = re.sub(r"<[^>]+>", " ", text)
    return re.sub(r"\s+", " ", html.unescape(text)).strip()


class _TableParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.in_table = False
        self.in_row = False
        self.in_cell = False
        self.rows: list[list[str]] = []
        self.current_row: list[str] = []
        self.current_cell: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag == "table" and not self.in_table:
            self.in_table = True
        elif self.in_table and tag == "tr":
            self.in_row = True
            self.current_row = []
        elif self.in_row and tag in {"td", "th"}:
            self.in_cell = True
            self.current_cell = []

    def handle_data(self, data: str) -> None:
        if self.in_cell:
            self.current_cell.append(data)

    def handle_endtag(self, tag: str) -> None:
        if self.in_row and tag in {"td", "th"} and self.in_cell:
            self.current_row.append(re.sub(r"\s+", " ", "".join(self.current_cell)).strip())
            self.in_cell = False
        elif self.in_table and tag == "tr" and self.in_row:
            if self.current_row:
                self.rows.append(self.current_row)
            self.in_row = False
        elif tag == "table" and self.in_table:
            self.in_table = False


def _section_table(page: str, section_id: str) -> list[list[str]]:
    match = re.search(rf'<section[^>]+id=["\']{re.escape(section_id)}["\'][\s\S]*?</section>', page, flags=re.I)
    if not match:
        return []
    parser = _TableParser()
    parser.feed(match.group(0))
    return parser.rows


def _parse_number(value: str | None) -> float | None:
    if value is None:
        return None
    text = value.strip().replace(",", "").replace("₹", "").replace("Cr.", "").replace("Cr", "").replace("%", "")
    if not text or text in {"-", "—", "N/A", "NA"}:
        return None
    match = re.search(r"[-+]?\d+(?:\.\d+)?", text)
    if not match:
        return None
    number = _finite(match.group(0))
    return number


def _normalise_label(value: str) -> str:
    return re.sub(r"\s*\+\s*$", "", value).strip().lower().replace(" in rs", "").replace(" %", "%")


def _table_to_records(table: list[list[str]], *, last_count: int | None = None) -> list[dict[str, Any]]:
    if not table or len(table) < 2:
        return []
    header = [cell.strip() for cell in table[0]]
    periods = header[1:]
    if last_count is not None:
        start = max(0, len(periods) - last_count)
        period_indexes = list(range(start, len(periods)))
    else:
        period_indexes = list(range(len(periods)))
    records: list[dict[str, Any]] = []
    for row in table[1:]:
        if not row:
            continue
        label = _normalise_label(row[0])
        if not label:
            continue
        for index in period_indexes:
            if index + 1 >= len(row):
                continue
            records.append({"period": periods[index], "metric": label, "value": _parse_number(row[index + 1])})
    return records


def _statement_rows(table: list[list[str]], *, count: int) -> list[dict[str, Any]]:
    if not table or len(table) < 2:
        return []
    header = table[0]
    periods = header[1:]
    indexes = list(range(max(0, len(periods) - count), len(periods)))
    metric_map = {
        "sales": "revenue",
        "revenue": "revenue",
        "gross profit": "grossProfit",
        "operating profit": "operatingProfit",
        "depreciation": "depreciation",
        "net profit": "netProfit",
        "eps": "eps",
        "eps in rs": "eps",
    }
    values: dict[str, dict[str, float | None]] = {key: {} for key in set(metric_map.values())}
    for row in table[1:]:
        if not row:
            continue
        key = metric_map.get(_normalise_label(row[0]))
        if key is None:
            continue
        for index in indexes:
            if index + 1 < len(row):
                values[key][periods[index]] = _parse_number(row[index + 1])
    output: list[dict[str, Any]] = []
    for period in [periods[index] for index in indexes]:
        operating_profit = values["operatingProfit"].get(period)
        depreciation = values["depreciation"].get(period)
        # Screener's public operating-profit row is the available EBITDA-like
        # operating measure. EBIT is shown as an explicitly derived field.
        ebitda = operating_profit
        ebit = operating_profit - depreciation if operating_profit is not None and depreciation is not None else None
        output.append({
            "period": period,
            "revenue": values["revenue"].get(period),
            "grossProfit": values["grossProfit"].get(period),
            "ebitda": ebitda,
            "ebit": ebit,
            "netProfit": values["netProfit"].get(period),
            "eps": values["eps"].get(period),
            "derived": {"ebitda": "Screener operating profit row", "ebit": "operating profit minus depreciation"},
        })
    return output


def _list_items(page: str, element_id: str) -> dict[str, float | None]:
    match = re.search(rf'id=["\']{re.escape(element_id)}["\'][\s\S]*?</ul>', page, flags=re.I)
    if not match:
        return {}
    result: dict[str, float | None] = {}
    for item in re.findall(r"<li[\s\S]*?</li>", match.group(0), flags=re.I):
        name_match = re.search(r'class=["\']name["\'][^>]*>([\s\S]*?)</span>', item, flags=re.I)
        value_match = re.search(r'class=["\']nowrap value["\'][^>]*>([\s\S]*?)</span>\s*</li>|class=["\']nowrap value["\'][^>]*>([\s\S]*?)</span>', item, flags=re.I)
        if not name_match:
            continue
        name = _normalise_label(_strip_html(name_match.group(1)))
        value_html = value_match.group(1) or value_match.group(2) if value_match else ""
        result[name] = _parse_number(_strip_html(value_html))
    return result


def _shareholding(table: list[list[str]]) -> dict[str, Any]:
    if len(table) < 3:
        return {"period": None, "promoters": None, "fiis": None, "diis": None}
    header = table[0]
    period = header[-1] if len(header) > 1 else None
    values: dict[str, Any] = {"promoters": None, "fiis": None, "diis": None}
    labels = {"promoters": "promoters", "fiis": "fiis", "diis": "diis"}
    for row in table[1:]:
        if len(row) < 2:
            continue
        key = labels.get(_normalise_label(row[0]).replace(" ", ""))
        if key:
            values[key] = _parse_number(row[-1])
    values["period"] = period
    return values


def _financials(symbol: str, base_row: dict[str, Any]) -> dict[str, Any]:
    page = _safe_get(f"https://www.screener.in/company/{urllib.parse.quote(symbol.upper(), safe='')}/consolidated/").text
    ratios = _list_items(page, "top-ratios")
    annual_table = _section_table(page, "profit-loss")
    quarterly_table = _section_table(page, "quarters")
    shareholding_table = _section_table(page, "shareholding")
    annual = _statement_rows(annual_table, count=4)
    if annual and annual[-1].get("period", "").upper() == "TTM":
        annual = annual[:-1]
    annual = annual[-3:]
    quarterly = _statement_rows(quarterly_table, count=4)
    latest_shareholding = _shareholding(shareholding_table)
    return {
        "status": "VERIFIED",
        "source": "SCREENER_PUBLIC_COMPANY_PAGE",
        "fetchedAt": _now_iso(),
        "unit": "INR crore except per-share and percentage fields",
        "annual": annual,
        "quarterly": quarterly,
        "metrics": {
            "pe": base_row.get("pe") if base_row.get("pe") is not None else ratios.get("stock p/e"),
            "pb": base_row.get("pb"),
            "eps": base_row.get("eps"),
            "bookValue": ratios.get("book value"),
            "roe": base_row.get("roe") if base_row.get("roe") is not None else ratios.get("roe"),
            "roa": base_row.get("roa"),
            "debtToEquity": base_row.get("debtToEquity"),
            "currentRatio": base_row.get("currentRatio"),
            "revenueGrowth": base_row.get("revenueGrowth"),
            "earningsGrowth": base_row.get("earningsGrowth"),
            "grossMargin": base_row.get("grossMargin"),
            "netMargin": base_row.get("netMargin"),
            "promoterHolding": latest_shareholding.get("promoters"),
            "fiiHolding": latest_shareholding.get("fiis"),
            "dividendYield": ratios.get("dividend yield"),
            "sector": base_row.get("sector"),
        },
        "shareholding": latest_shareholding,
        "message": "Statement rows are parsed from the public consolidated company page; fields not published by the source remain N/A.",
    }


def _news(symbol: str, name: str) -> dict[str, Any]:
    query = urllib.parse.quote(f'"{name}" {symbol} stock India')
    response = _safe_get(
        f"https://news.google.com/rss/search?q={query}&hl=en-IN&gl=IN&ceid=IN:en"
    )
    root = ET.fromstring(response.text)
    items: list[dict[str, Any]] = []
    for item in root.findall("./channel/item")[:8]:
        title = (item.findtext("title") or "").strip()
        link = (item.findtext("link") or "").strip()
        pub_date = (item.findtext("pubDate") or "").strip()
        source_node = item.find("source")
        source = (source_node.text or "").strip() if source_node is not None else None
        published_at = None
        if pub_date:
            try:
                published_at = parsedate_to_datetime(pub_date).astimezone(UTC).isoformat()
            except (TypeError, ValueError, OverflowError):
                published_at = pub_date
        if title and link:
            items.append({"title": title, "url": link, "source": source or "Google News RSS", "publishedAt": published_at})
    return {"status": "VERIFIED", "source": "GOOGLE_NEWS_RSS", "fetchedAt": _now_iso(), "items": items}


def _unavailable(section: str, message: str) -> dict[str, Any]:
    if section == "technical":
        return {"status": "UNAVAILABLE", "source": None, "fetchedAt": _now_iso(), "message": message, "indicators": [], "movingAverages": [], "strategies": [], "history": []}
    if section == "financials":
        return {"status": "UNAVAILABLE", "source": None, "fetchedAt": _now_iso(), "unit": "INR crore except per-share and percentage fields", "annual": [], "quarterly": [], "metrics": {}, "message": message}
    return {"status": "UNAVAILABLE", "source": None, "fetchedAt": _now_iso(), "items": [], "message": message}


async def load_stock_analysis(row: dict[str, Any]) -> dict[str, Any]:
    """Fetch and calculate the selected stock's detailed analysis."""

    symbol = str(row.get("symbol") or "").strip().upper()
    if not symbol:
        return {"technical": _unavailable("technical", "A valid stock symbol is required."), "financials": _unavailable("financials", "A valid stock symbol is required."), "news": _unavailable("news", "A valid stock symbol is required."), "errors": ["missing_symbol"]}
    with _cache_lock:
        cached = _detail_cache.get(symbol)
        if cached and cached[0] > time.monotonic():
            return cached[1]

    async def run(call: Callable[[], Any]) -> Any:
        try:
            return await asyncio.to_thread(call)
        except Exception as exc:  # provider failures become section-level states
            return exc

    history_result, nifty_result, financial_result, news_result = await asyncio.gather(
        run(lambda: _with_nse_or_bse(symbol)),
        run(lambda: _yahoo_history("^NSEI", range_name="2y")),
        run(lambda: _financials(symbol, row)),
        run(lambda: _news(symbol, str(row.get("name") or symbol))),
    )
    errors: list[str] = []
    if isinstance(history_result, Exception):
        technical = _technical_from_scanner(row, f"Historical price history unavailable: {history_result}. Current TradingView scanner fields are shown; candle-derived indicators remain N/A.")
        errors.append("technical_history")
    else:
        ticker, history = history_result
        nifty_history = None if isinstance(nifty_result, Exception) else nifty_result
        technical = _technical_analysis(ticker, history, nifty_history, row)
        if isinstance(nifty_result, Exception):
            technical["betaUnavailableReason"] = str(nifty_result)
    financials = financial_result if isinstance(financial_result, dict) else _unavailable("financials", f"Public financial page unavailable: {financial_result}")
    news = news_result if isinstance(news_result, dict) else _unavailable("news", f"Public news feed unavailable: {news_result}")
    if not isinstance(financial_result, dict):
        errors.append("financials")
    if not isinstance(news_result, dict):
        errors.append("news")
    result = {
        "symbol": symbol,
        "fetchedAt": _now_iso(),
        "technical": technical,
        "financials": financials,
        "news": news,
        "sources": [
            {"name": "Yahoo Finance public chart", "status": technical.get("status"), "role": "daily OHLCV, moving averages and indicators"},
            {"name": "Screener public company page", "status": financials.get("status"), "role": "annual/quarterly statements and ownership"},
            {"name": "Google News RSS", "status": news.get("status"), "role": "recent headlines"},
        ],
        "errors": errors,
    }
    with _cache_lock:
        _detail_cache[symbol] = (time.monotonic() + DETAIL_TTL_SECONDS, result)
    return result


def clear_cache() -> None:
    with _cache_lock:
        _detail_cache.clear()
