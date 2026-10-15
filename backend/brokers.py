from __future__ import annotations

from abc import ABC, abstractmethod

CAPABILITIES = [
    {"broker": "Upstox", "websocket": "SUPPORTED (V3)", "depth": "5 LEVELS; full_d30 30 PLUS LEVELS", "trades": "NO COMPLETE TAPE/AGGRESSOR GUARANTEE", "candles": "SUPPORTED VIA API", "options": "SUPPORTED VIA API"},
    {"broker": "Angel One SmartAPI", "websocket": "UNVERIFIED (DOCS ACCESS DENIED)", "depth": "UNVERIFIED", "trades": "UNVERIFIED", "candles": "UNVERIFIED", "options": "UNVERIFIED"},
    {"broker": "Shoonya", "websocket": "SUPPORTED VIA OFFICIAL SDK DOCS", "depth": "UNVERIFIED", "trades": "NO COMPLETE TAPE GUARANTEE", "candles": "SUPPORTED VIA HISTORY API", "options": "SUPPORTED VIA OPTION CHAIN API"},
    {"broker": "DhanHQ", "websocket": "NOT ENABLED", "depth": "LTP QUOTE TEST ONLY", "trades": "NOT SUPPORTED", "candles": "NOT ENABLED", "options": "NOT ENABLED", "orders": "PAPER ONLY"},
]


class BrokerAdapter(ABC):
    name: str

    @abstractmethod
    def capabilities(self) -> dict:
        raise NotImplementedError

    def connect(self):
        raise NotImplementedError("Live broker connections are not implemented in phase 1")

    def subscribe(self, instruments):
        raise NotImplementedError("Live subscriptions are not implemented in phase 1")

    def fetch_history(self, *args, **kwargs):
        raise NotImplementedError("Historical broker access is not implemented in phase 1")


class UpstoxAdapter(BrokerAdapter):
    name = "Upstox"
    def capabilities(self): return CAPABILITIES[0]


class AngelOneAdapter(BrokerAdapter):
    name = "Angel One SmartAPI"
    def capabilities(self): return CAPABILITIES[1]


class ShoonyaAdapter(BrokerAdapter):
    name = "Shoonya"
    def capabilities(self): return CAPABILITIES[2]


class DhanAdapter(BrokerAdapter):
    name = "DhanHQ"
    def capabilities(self): return CAPABILITIES[3]
