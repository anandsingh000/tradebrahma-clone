from __future__ import annotations

"""Versioned, MCP-ready application tool catalog.

This is intentionally a transport-neutral contract.  A future MCP adapter can
call these application services without giving an AI direct database access or
the ability to submit live broker orders.
"""

TOOL_CATALOG = [
    {"name": "list_market_snapshots", "version": "v1", "access": "read", "description": "List imported NSE/BSE option snapshots with provenance."},
    {"name": "get_market_snapshot", "version": "v1", "access": "read", "description": "Read one immutable imported option snapshot."},
    {"name": "list_research_notes", "version": "v1", "access": "read", "description": "List local research notes and their source links."},
    {"name": "get_paper_account", "version": "v1", "access": "read", "description": "Read the local paper account, cash, positions, and order count."},
    {"name": "list_paper_orders", "version": "v1", "access": "read", "description": "List filled/rejected paper orders with source snapshot provenance."},
    {"name": "submit_paper_order", "version": "v1", "access": "write", "requires_confirmation": True, "description": "Submit a deterministic paper-only order against an imported snapshot. Never routes to a broker."},
]


def catalog() -> list[dict]:
    return [dict(tool) for tool in TOOL_CATALOG]
