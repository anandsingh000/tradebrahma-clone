from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from enum import Enum
from typing import Optional
import math


class TradeSide(str, Enum):
    BUY = "BUY"
    SELL = "SELL"
    UNKNOWN = "UNKNOWN"


@dataclass(frozen=True)
class Tick:
    timestamp: datetime
    exchange: str
    symbol: str
    token: str
    ltp: float
    bid_price: Optional[float] = None
    ask_price: Optional[float] = None
    bid_quantity: Optional[int] = None
    ask_quantity: Optional[int] = None
    trade_quantity: Optional[int] = None
    volume: Optional[int] = None
    open_interest: Optional[int] = None
    source: str = "unknown"

    def __post_init__(self):
        normalize_timestamp(self.timestamp)
        for value in (self.ltp, self.bid_price, self.ask_price):
            if value is not None and (not math.isfinite(value) or value < 0):
                raise ValueError("prices must be finite and non-negative")
        for value in (self.bid_quantity, self.ask_quantity, self.trade_quantity, self.volume, self.open_interest):
            if value is not None and (not isinstance(value, int) or value < 0):
                raise ValueError("quantities must be non-negative integers")


@dataclass(frozen=True)
class ClassifiedTrade:
    timestamp: datetime
    price: float
    quantity: int
    side: TradeSide
    method: str
    source: str

    def __post_init__(self):
        normalize_timestamp(self.timestamp)
        if not math.isfinite(self.price) or self.price < 0 or self.quantity < 0:
            raise ValueError("trade values must be finite and non-negative")


def normalize_timestamp(value: datetime | str) -> datetime:
    if isinstance(value, str):
        value = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if value.tzinfo is None:
        raise ValueError("naive timestamps are not accepted; include a timezone")
    return value.astimezone(timezone.utc)


def classify_trade(tick: Tick, previous_price: Optional[float] = None) -> Optional[ClassifiedTrade]:
    """Classify aggression without claiming exchange-provided side data.

    Quote comparisons are preferred. The tick rule is only a fallback. If no
    information is sufficient, UNKNOWN is returned rather than guessed.
    """
    if tick.trade_quantity is None:
        return None
    bid, ask = tick.bid_price, tick.ask_price
    method = "DERIVED_BID_ASK"
    side = TradeSide.UNKNOWN
    if ask is not None and bid is not None and bid > ask:
        method = "UNKNOWN_LOCKED_OR_CROSSED_QUOTE"
    elif ask is not None and tick.ltp >= ask:
        side = TradeSide.BUY
    elif bid is not None and tick.ltp <= bid:
        side = TradeSide.SELL
    elif previous_price is not None:
        method = "DERIVED_TICK_RULE"
        if tick.ltp > previous_price:
            side = TradeSide.BUY
        elif tick.ltp < previous_price:
            side = TradeSide.SELL
    quantity = tick.trade_quantity
    return ClassifiedTrade(normalize_timestamp(tick.timestamp), tick.ltp, quantity, side, method, tick.source)


def aggregate_trades(trades: list[ClassifiedTrade]) -> dict:
    buyer = sum(t.quantity for t in trades if t.side == TradeSide.BUY)
    seller = sum(t.quantity for t in trades if t.side == TradeSide.SELL)
    unknown = sum(t.quantity for t in trades if t.side == TradeSide.UNKNOWN)
    return {"buyer_quantity": buyer, "seller_quantity": seller, "classified_quantity": buyer + seller,
            "total_quantity": buyer + seller + unknown, "delta": buyer - seller, "unknown_quantity": unknown}


def depth_imbalance(bid_quantity: int, ask_quantity: int) -> Optional[float]:
    total = bid_quantity + ask_quantity
    return None if total <= 0 else (bid_quantity - ask_quantity) / total


def candle_from_trades(trades: list[ClassifiedTrade]) -> Optional[dict]:
    if not trades:
        return None
    ordered = sorted(trades, key=lambda t: normalize_timestamp(t.timestamp))
    prices = [t.price for t in ordered]
    agg = aggregate_trades(ordered)
    volume = agg["total_quantity"]
    classified = agg["classified_quantity"]
    vwap = sum(t.price * t.quantity for t in ordered if t.side != TradeSide.UNKNOWN) / classified if classified else None
    return {"open": prices[0], "high": max(prices), "low": min(prices), "close": prices[-1],
            "volume": volume, "vwap": vwap, **agg}
