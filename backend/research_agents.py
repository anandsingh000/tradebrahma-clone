from __future__ import annotations

"""Coordinated public-market research agents.

These agents are deliberately data-first workers rather than chat personas:
each one has a bounded job, reports its own coverage, and never invents a
missing field.  The orchestrator refreshes the broad scanner once and then
lets the specialist workers validate the same snapshot in parallel.
"""

import asyncio
import time
from datetime import UTC, datetime
from typing import Any
from uuid import uuid4

from .research_engine import load_research_universe


SCAN_TTL_SECONDS = 10 * 60
_state_lock = asyncio.Lock()
_task: asyncio.Task[None] | None = None
_state: dict[str, Any] = {
    "runId": None,
    "status": "IDLE",
    "startedAt": None,
    "completedAt": None,
    "lastUpdated": None,
    "force": False,
    "universeCount": 0,
    "updatedRows": 0,
    "message": "No coordinated scan has run in this process.",
    "agents": [],
}


def _iso() -> str:
    return datetime.now(UTC).isoformat()


def public_status() -> dict[str, Any]:
    result = dict(_state)
    result["agents"] = [dict(agent) for agent in _state.get("agents", [])]
    return result


def _agent(agent_id: str, name: str, description: str) -> dict[str, Any]:
    return {"id": agent_id, "name": name, "description": description, "status": "QUEUED", "updatedRows": 0, "coverage": 0, "message": "Queued."}


def _technical_agent(rows: list[dict[str, Any]]) -> dict[str, Any]:
    usable = [row for row in rows if row.get("technicalScore") is not None]
    indicator_rows = [row for row in rows if any(row.get(key) is not None for key in ("rsi", "macd", "adx", "sma20", "sma50", "sma200"))]
    return {"updatedRows": len(usable), "coverage": round(len(usable) / len(rows) * 100, 1) if rows else 0, "message": f"Validated technical fields for {len(usable):,} stocks; {len(indicator_rows):,} have at least one current indicator."}


def _fundamental_agent(rows: list[dict[str, Any]]) -> dict[str, Any]:
    usable = [row for row in rows if row.get("fundamentalScore") is not None]
    statements = [row for row in rows if any(row.get(key) is not None for key in ("revenueCr", "netIncomeCr", "roe", "revenueGrowth", "earningsGrowth"))]
    return {"updatedRows": len(usable), "coverage": round(len(usable) / len(rows) * 100, 1) if rows else 0, "message": f"Validated fundamental fields for {len(usable):,} stocks; {len(statements):,} publish at least one business metric."}


def _strategy_agent(rows: list[dict[str, Any]]) -> dict[str, Any]:
    usable = [row for row in rows if row.get("strategies")]
    strategy_counts: dict[str, int] = {}
    for row in usable:
        for strategy in row.get("strategies", []):
            strategy_counts[str(strategy)] = strategy_counts.get(str(strategy), 0) + 1
    leaders = sorted(strategy_counts.items(), key=lambda item: (-item[1], item[0]))[:3]
    summary = ", ".join(f"{name}={count:,}" for name, count in leaders) or "No strategy tags published."
    return {"updatedRows": len(usable), "coverage": round(len(usable) / len(rows) * 100, 1) if rows else 0, "message": f"Rechecked strategy tags across {len(usable):,} stocks ({summary})."}


def _freshness_agent(rows: list[dict[str, Any]]) -> dict[str, Any]:
    sources = sorted({str(row.get("dataSource")) for row in rows if row.get("dataSource")})
    return {"updatedRows": len(rows), "coverage": 100.0 if rows else 0, "message": f"Stamped one coordinated snapshot from {', '.join(sources) if sources else 'the public research provider'}."}


async def _run(force: bool) -> None:
    global _state
    _state.update({
        "runId": uuid4().hex,
        "status": "RUNNING",
        "startedAt": _iso(),
        "completedAt": None,
        "lastUpdated": None,
        "force": force,
        "universeCount": 0,
        "updatedRows": 0,
        "message": "Research agents are refreshing the public stock universe.",
        "agents": [
            _agent("universe", "Universe Agent", "Fetches the broad NSE/BSE public scanner snapshot."),
            _agent("technical", "Technical Agent", "Validates current RSI, MACD, ADX, averages, volume and ratings."),
            _agent("fundamental", "Fundamental Agent", "Validates valuation, profitability, growth and leverage fields."),
            _agent("strategy", "Strategy Agent", "Rechecks explainable strategy tags and score coverage."),
            _agent("freshness", "Freshness Agent", "Publishes one timestamp and source contract for the snapshot."),
        ],
    })
    try:
        rows = await load_research_universe(force=force)
        _state["universeCount"] = len(rows)
        _state["updatedRows"] = len(rows)
        _state["agents"][0].update({"status": "COMPLETED", "updatedRows": len(rows), "coverage": 100.0 if rows else 0, "message": f"Loaded {len(rows):,} deduplicated NSE/BSE research rows."})
        validators = [
            (1, _technical_agent),
            (2, _fundamental_agent),
            (3, _strategy_agent),
            (4, _freshness_agent),
        ]
        results = await asyncio.gather(*(asyncio.to_thread(worker, rows) for _, worker in validators))
        for (index, _), result in zip(validators, results):
            _state["agents"][index].update({"status": "COMPLETED", **result})
        _state.update({"status": "COMPLETED", "completedAt": _iso(), "lastUpdated": _iso(), "message": f"All research agents completed a coordinated scan of {len(rows):,} stocks." if rows else "The providers returned no rows; no values were fabricated."})
    except Exception as exc:  # provider failures remain visible in the run receipt
        for agent in _state.get("agents", []):
            if agent["status"] == "QUEUED":
                agent["status"] = "SKIPPED"
        _state.update({"status": "FAILED", "completedAt": _iso(), "message": f"Research scan failed: {exc}"})


async def start_scan(*, force: bool = False) -> dict[str, Any]:
    """Start a deduplicated background scan and return its receipt."""

    global _task
    async with _state_lock:
        active = _task is not None and not _task.done()
        if active:
            return public_status()
        completed_at = _state.get("completedAt")
        if not force and completed_at:
            try:
                completed_seconds = datetime.fromisoformat(completed_at).timestamp()
            except ValueError:
                completed_seconds = 0
            if time.time() - completed_seconds < SCAN_TTL_SECONDS:
                return public_status()
        _state.update({"runId": uuid4().hex, "status": "RUNNING", "startedAt": _iso(), "completedAt": None, "lastUpdated": None, "force": force, "message": "Research agents are starting a coordinated stock scan."})
        _task = asyncio.create_task(_run(force))
        return public_status()


async def run_scan_now(*, force: bool = False) -> dict[str, Any]:
    """Run a scan inline for an explicit current-data request."""

    global _task
    task: asyncio.Task[None]
    async with _state_lock:
        active = _task is not None and not _task.done()
        if active:
            assert _task is not None
            task = _task
        else:
            task = asyncio.create_task(_run(force))
            _task = task
    await task
    return public_status()


def reset_state() -> None:
    global _task
    _task = None
    _state.update({"runId": None, "status": "IDLE", "startedAt": None, "completedAt": None, "lastUpdated": None, "force": False, "universeCount": 0, "updatedRows": 0, "message": "No coordinated scan has run in this process.", "agents": []})
