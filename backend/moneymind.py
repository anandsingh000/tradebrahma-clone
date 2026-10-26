from __future__ import annotations

"""Dynamic data service for the clean-room MoneyMind dashboard.

The source is intentionally explicit: this is a server-owned local research
snapshot, not an imitation of private upstream APIs and not a fabricated live
quote feed.  The UI can therefore refresh, search and screen through one real
data boundary while showing the actual source status to the user.
"""

from datetime import datetime, time, timezone
from typing import Any
from zoneinfo import ZoneInfo


STOCKS: tuple[dict[str, Any], ...] = (
    {
        "symbol": "SMCGLOBAL", "name": "SMC Global Securities", "sector": "Financial Services", "industry": "Financial Services",
        "marketCap": "Small", "score": 79, "signal": "NEUTRAL", "price": 110.11, "change": 1.55, "pe": 22.9, "forwardPe": None,
        "eps": 4.8, "roe": 7.7, "revenueGrowth": 24.8, "earningsGrowth": 23.2, "rsi": 61.9, "adx": 68.4, "volume": 0.5,
        "trend": "Strong Uptrend", "strategies": ["swing", "long_term", "growth"], "stopLoss": 93.59, "target": 129.25, "high52": 138, "low52": 64,
    },
    {
        "symbol": "ASHOKAMET", "name": "Ashoka Metcast", "sector": "Basic Materials", "industry": "Steel", "marketCap": "Small", "score": 100,
        "signal": "STRONG BULLISH", "price": 15.43, "change": -1.41, "pe": 2.2, "forwardPe": None, "eps": 6.99, "roe": 10.23,
        "revenueGrowth": -25.4, "earningsGrowth": 186.7, "rsi": 57.4, "adx": 39.5, "volume": 3.7, "trend": "Strong Uptrend",
        "strategies": ["swing", "long_term", "growth", "bullish_trend"], "stopLoss": 13.7, "target": 17.42, "high52": 19.4, "low52": 12.13,
    },
    {
        "symbol": "ANGELONE", "name": "Angel One", "sector": "Financial Services", "industry": "Capital Markets", "marketCap": "Small", "score": 94,
        "signal": "BULLISH", "price": 300, "change": -4.15, "pe": 24.27, "forwardPe": 17.26, "eps": 12.36, "roe": 18.42,
        "revenueGrowth": 15.8, "earningsGrowth": 57.2, "rsi": 52.3, "adx": 30.1, "volume": 3.32, "trend": "Strong Uptrend",
        "strategies": ["swing", "long_term", "value", "bullish_trend"], "stopLoss": 266.26, "target": 323.74, "high52": 360.45, "low52": 208.63,
    },
    {
        "symbol": "AURUM", "name": "Aurum PropTech", "sector": "Real Estate", "industry": "Real Estate Services", "marketCap": "Mid", "score": 94,
        "signal": "BULLISH", "price": 232.37, "change": -2.81, "pe": 62.8, "forwardPe": 110.65, "eps": 3.7, "roe": 5.6,
        "revenueGrowth": 63.5, "earningsGrowth": None, "rsi": 53.4, "adx": 58.3, "volume": 10.66, "trend": "Strong Uptrend",
        "strategies": ["swing", "long_term", "growth", "value"], "stopLoss": 200.16, "target": 264.58, "high52": 268.38, "low52": 151.9,
    },
    {
        "symbol": "E2E", "name": "E2E Networks", "sector": "Technology", "industry": "Software - Infrastructure", "marketCap": "Mid", "score": 94,
        "signal": "BULLISH", "price": 694.85, "change": -2.26, "pe": 121.05, "forwardPe": None, "eps": 5.74, "roe": 6.83,
        "revenueGrowth": 334.1, "earningsGrowth": None, "rsi": 56.5, "adx": 31.9, "volume": 2.93, "trend": "Strong Uptrend",
        "strategies": ["swing", "long_term", "growth", "value"], "stopLoss": 607.69, "target": 782.01, "high52": 765, "low52": 183.36,
    },
    {
        "symbol": "TCS", "name": "Tata Consultancy Services", "sector": "Technology", "industry": "Information Technology", "marketCap": "Large", "score": 87,
        "signal": "BULLISH", "price": 3982.2, "change": 0.84, "pe": 28.6, "forwardPe": 25.8, "eps": 139.1, "roe": 52.4,
        "revenueGrowth": 6.2, "earningsGrowth": 8.9, "rsi": 58.1, "adx": 24.8, "volume": 1.15, "trend": "Uptrend",
        "strategies": ["long_term", "quality", "growth"], "stopLoss": 3640, "target": 4380, "high52": 4592, "low52": 3056,
    },
    {
        "symbol": "RELIANCE", "name": "Reliance Industries", "sector": "Energy", "industry": "Oil & Gas Integrated", "marketCap": "Large", "score": 83,
        "signal": "BULLISH", "price": 2870.6, "change": 1.21, "pe": 25.4, "forwardPe": 23.4, "eps": 113.0, "roe": 9.3,
        "revenueGrowth": 11.3, "earningsGrowth": 15.1, "rsi": 62.4, "adx": 26.1, "volume": 1.62, "trend": "Uptrend",
        "strategies": ["long_term", "growth", "value"], "stopLoss": 2602, "target": 3152, "high52": 3217, "low52": 2180,
    },
    {
        "symbol": "HDFCBANK", "name": "HDFC Bank", "sector": "Banking", "industry": "Private Banking", "marketCap": "Large", "score": 81,
        "signal": "NEUTRAL", "price": 1782.45, "change": -0.27, "pe": 19.8, "forwardPe": 17.2, "eps": 90.1, "roe": 16.4,
        "revenueGrowth": 14.2, "earningsGrowth": 8.4, "rsi": 49.7, "adx": 19.5, "volume": 0.92, "trend": "Sideways",
        "strategies": ["long_term", "quality", "value"], "stopLoss": 1650, "target": 1980, "high52": 1880, "low52": 1363,
    },
)

MARKET_INDEX_LABELS: tuple[str, ...] = ("NIFTY 50", "SENSEX", "NIFTY BANK")


VIEW_NAMES = {
    "sector_screener", "strategy", "swing", "long_term", "bullish_trend", "growth_factor", "value_factor", "momentum_factor",
    "quality_factor", "period_10", "period_20", "period_30", "lt_1y", "lt_3y", "lt_5y", "investor_screener", "analyzer",
    "portfolio", "my_watchlist", "screener_performance", "mos_screener", "common_picks", "budget_allocation", "guidance_positive",
    "guidance_negative", "famous_strategies", "multibagger", "undervalued_ema", "growth_quality", "short_term_trading",
    "sme_screener", "stocks_breakout", "chart_patterns_combo", "market_analysis", "most_traded", "profile", "universe",
}


def timestamp() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def _matches_view(stock: dict[str, Any], view: str) -> bool:
    strategies = stock["strategies"]
    if view in {"sector_screener", "strategy"}:
        return True
    if view == "swing":
        return "swing" in strategies
    if view == "long_term":
        return "long_term" in strategies and stock["score"] >= 85
    if view == "bullish_trend":
        return "bullish_trend" in strategies
    if view == "growth_factor":
        return "growth" in strategies or (stock["revenueGrowth"] or 0) >= 20
    if view == "value_factor":
        return "value" in strategies or (stock["pe"] is not None and stock["pe"] <= 20)
    if view == "momentum_factor":
        return "momentum" in strategies or stock["rsi"] >= 55 or stock["volume"] >= 2
    if view == "quality_factor":
        return "quality" in strategies or (stock["roe"] or 0) >= 15
    if view == "period_10":
        return "swing" in strategies
    if view == "period_20":
        return "swing" in strategies and stock["score"] >= 90
    if view == "period_30":
        return "long_term" in strategies and stock["score"] >= 80
    if view == "lt_1y":
        return (stock["roe"] or 0) >= 10
    if view == "lt_3y":
        return stock["score"] >= 85 and ((stock["revenueGrowth"] or 0) > 0 or "quality" in strategies)
    if view == "lt_5y":
        return "quality" in strategies or (stock["roe"] or 0) >= 15
    if view == "investor_screener":
        return stock["score"] >= 80 and ((stock["roe"] or 0) >= 10 or (stock["revenueGrowth"] or 0) > 10)
    if view == "screener_performance":
        return stock["score"] >= 80 and len(strategies) >= 2
    if view == "mos_screener":
        return stock["score"] >= 80 and stock["pe"] is not None and stock["pe"] <= 25
    if view == "common_picks":
        return len(strategies) >= 4
    if view == "guidance_positive":
        return (stock["revenueGrowth"] or 0) > 0 and (stock["earningsGrowth"] or 0) > 0
    if view == "guidance_negative":
        return (stock["revenueGrowth"] or 0) < 0 or (stock["earningsGrowth"] or 0) < 0
    if view == "multibagger":
        return stock["score"] >= 90 and ((stock["revenueGrowth"] or 0) >= 20 or (stock["earningsGrowth"] or 0) >= 50)
    if view == "undervalued_ema":
        return "Uptrend" in stock["trend"] and stock["score"] >= 80
    if view == "growth_quality":
        return stock["score"] >= 85 and (stock["roe"] or 0) >= 15 and (stock["revenueGrowth"] or 0) > 10
    if view == "short_term_trading":
        return stock["volume"] >= 1.5 or stock["rsi"] >= 55
    if view == "sme_screener":
        return stock["marketCap"] in {"Small", "Micro"}
    if view == "stocks_breakout":
        return "Uptrend" in stock["trend"] and stock["volume"] >= 2
    if view == "chart_patterns_combo":
        return stock["adx"] >= 25 and stock["rsi"] >= 50 and stock["volume"] >= 1
    return True


def _sector_matches(stock: dict[str, Any], sector: str) -> bool:
    if sector in {"", "all"}:
        return True
    if sector == "banking_all":
        return stock["symbol"] in {"SMCGLOBAL", "HDFCBANK"}
    mapping = {
        "it": "Technology", "realestate": "Real Estate", "oil_gas": "Energy", "banking_psu": "Banking",
        "banking_private": "Banking", "nbfc": "Financial Services", "finance": "Financial Services",
    }
    return stock["sector"] == mapping.get(sector, sector)


def _valuation_status(stock: dict[str, Any]) -> str:
    pe = stock.get("pe")
    pb = stock.get("pb")
    multiple = pe if isinstance(pe, (int, float)) and pe > 0 else pb if isinstance(pb, (int, float)) and pb > 0 else None
    if multiple is None:
        return "UNAVAILABLE"
    if isinstance(pe, (int, float)) and pe > 0:
        return "UNDERVALUED" if multiple <= 15 else "NEUTRAL" if multiple <= 30 else "OVERVALUED"
    return "UNDERVALUED" if multiple <= 1.5 else "NEUTRAL" if multiple <= 3 else "OVERVALUED"


def stocks(view: str = "universe", query: str = "", cap: str = "all", sector: str = "all", strategy: str = "all") -> list[dict[str, Any]]:
    if view not in VIEW_NAMES:
        raise ValueError(f"Unknown MoneyMind view: {view}")
    needle = query.strip().lower()
    result = []
    for source in STOCKS:
        stock = dict(source)
        stock["valuationStatus"] = stock.get("valuationStatus") or _valuation_status(stock)
        if view not in {"universe", "analyzer", "portfolio", "my_watchlist", "most_traded"} and not _matches_view(stock, view):
            continue
        if needle and needle not in f"{stock['symbol']} {stock['name']} {stock['industry']}".lower():
            continue
        if cap != "all" and stock["marketCap"].lower() != cap.lower():
            continue
        if not _sector_matches(stock, sector):
            continue
        if strategy != "all" and strategy not in stock["strategies"]:
            continue
        result.append(stock)
    if view == "most_traded":
        result.sort(key=lambda item: item["volume"], reverse=True)
    else:
        result.sort(key=lambda item: (item["score"], item["symbol"]), reverse=True)
    return result


def market_snapshot() -> dict[str, Any]:
    india_now = datetime.now(ZoneInfo("Asia/Kolkata"))
    market_is_open = india_now.weekday() < 5 and time(9, 15) <= india_now.time() <= time(15, 30)
    return {
        "lastUpdated": timestamp(),
        "dataSource": "LOCAL_CLEAN_ROOM_DATASET",
        "isLive": False,
        "marketStatus": "OPEN" if market_is_open else "CLOSED",
        "tickers": [
            {"symbol": "NIFTY 50", "value": 22851.25, "changePercent": -1.29},
            {"symbol": "SENSEX", "value": 73733.75, "changePercent": -1.49},
            {"symbol": "NIFTY BANK", "value": 51845.40, "changePercent": 0.18},
        ],
    }


def dashboard_snapshot() -> dict[str, Any]:
    return {"market": market_snapshot(), "stocks": stocks(), "universeCount": len(STOCKS)}


def universe_symbols() -> list[str]:
    return [item["symbol"] for item in STOCKS]


def apply_live_quotes(rows: list[dict[str, Any]], live_quotes: dict[str, dict]) -> list[dict[str, Any]]:
    """Overlay only fields actually supplied by the live quote provider.

    Fundamental and strategy fields intentionally remain from the local
    research snapshot; Upstox is used here for live price/change/volume context.
    """

    result: list[dict[str, Any]] = []
    for source in rows:
        row = dict(source)
        quote = live_quotes.get(row["symbol"])
        if quote:
            row["isLive"] = True
            row["livePrice"] = quote.get("ltp")
            row["liveChange"] = quote.get("changePercent")
            row["liveVolume"] = quote.get("volume")
            row["quoteReceivedAt"] = quote.get("receivedAt")
            row["instrumentKey"] = quote.get("instrumentKey")
            if quote.get("ltp") is not None:
                row["price"] = quote["ltp"]
            if quote.get("changePercent") is not None:
                row["change"] = quote["changePercent"]
            if quote.get("yearHigh") is not None:
                row["high52"] = quote["yearHigh"]
            if quote.get("yearLow") is not None:
                row["low52"] = quote["yearLow"]
        else:
            row["isLive"] = False
        result.append(row)
    return result


def apply_live_market_quotes(snapshot: dict[str, Any], live_quotes: dict[str, dict]) -> dict[str, Any]:
    result = dict(snapshot)
    tickers = []
    for ticker in snapshot.get("tickers", []):
        item = dict(ticker)
        quote = live_quotes.get(item["symbol"])
        if quote:
            item["isLive"] = True
            if quote.get("ltp") is not None:
                item["value"] = quote["ltp"]
            if quote.get("changePercent") is not None:
                item["changePercent"] = quote["changePercent"]
            item["quoteReceivedAt"] = quote.get("receivedAt")
        else:
            item["isLive"] = False
        tickers.append(item)
    result["tickers"] = tickers
    return result


def search(query: str) -> list[dict[str, Any]]:
    return stocks("universe", query=query)[:25]


def stock(symbol: str) -> dict[str, Any] | None:
    symbol = symbol.strip().upper()
    item = next((dict(item) for item in STOCKS if item["symbol"] == symbol), None)
    if item is not None:
        item["valuationStatus"] = item.get("valuationStatus") or _valuation_status(item)
    return item
