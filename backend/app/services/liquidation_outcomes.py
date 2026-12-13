"""Resolve a warning from verified fills without polling all tracked wallets."""

from __future__ import annotations

import asyncio
import json
import re
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

from sqlalchemy import or_

from app.collectors.hyperliquid_client import info as hl_info
from app.config import settings
from app.db import SessionLocal
from app.models.orm import AlertRow, LiquidationCoverageRow, LiquidationPositionExitRow
from app.services.cache import cache_get, cache_set
from app.services.evidence import retrieve
from app.services.store import store
from app.services.verified_liquidations import (
    as_event_fill, aware, group_liquidation_fills, normalize_fill, position_amounts,
)

WINDOW = timedelta(hours=1)
WARNING_TYPES = {"liq_cluster_danger", "liq_proximity"}
_inflight = asyncio.Semaphore(4)


def warning_positions(evidence: dict) -> list[dict]:
    if (evidence.get("outputs") or {}).get("event_type") not in WARNING_TYPES:
        return []
    trigger = (evidence.get("inputs") or {}).get("trigger") or {}
    candidates = trigger.get("positions") or [trigger]
    return [
        row for row in candidates if row.get("side") in {"long", "short"}
        and re.fullmatch(r"0x[0-9a-fA-F]{40}", str(row.get("trader_address", "")))
    ][:10]


def _instant(value: str) -> datetime:
    return aware(datetime.fromisoformat(value))


def _position_anchor(evidence: dict, wallet: str, issued: datetime) -> datetime | None:
    observed = ((evidence.get("context") or {}).get("wallet_observed_at") or {}).get(wallet)
    if not isinstance(observed, str):
        return None
    try:
        at = _instant(observed)
    except ValueError:
        return None
    return at if timedelta(0) <= issued - at <= timedelta(minutes=10) else None


async def _fills(wallet: str, start: datetime, end: datetime) -> list[dict] | None:
    key = f"liq-outcome:{wallet}:{int(start.timestamp() * 1000)}"
    cached = cache_get(key)
    if isinstance(cached, dict):
        return cached.get("fills")
    async with _inflight:
        cached = cache_get(key)
        if isinstance(cached, dict):
            return cached.get("fills")
        try:
            result = await asyncio.wait_for(hl_info({
                "type": "userFillsByTime", "user": wallet, "aggregateByTime": False,
                "startTime": int(start.timestamp() * 1000) + 1, "endTime": int(end.timestamp() * 1000),
            }), timeout=5)
        except Exception:
            result = None
        fills = result if isinstance(result, list) and len(result) < 2000 else None
        ttl = 180
        cache_set(key, {"fills": fills}, ttl)
        return fills


def resolve_position(row: dict, fills: list[dict] | None, start: datetime, end: datetime) -> dict:
    wallet, asset, side = row["trader_address"].lower(), row["asset"], row["side"]
    state = {"wallet": wallet, "asset": asset, "side": side, "events": [], "status": "unconfirmed"}
    if fills is None:
        return state
    signed = 1 if side == "long" else -1
    liquidations = []
    exits = []
    reduced = False
    openings = []
    for fill in fills:
        if not isinstance(fill, dict) or fill.get("coin") != asset or type(fill.get("time")) is not int:
            continue
        if not start.timestamp() * 1000 < fill["time"] <= end.timestamp() * 1000:
            continue
        amounts = position_amounts(fill)
        if amounts is None:
            continue
        before, after = amounts
        at = datetime.fromtimestamp(fill["time"] / 1000, tz=timezone.utc)
        if before * signed <= 0 < after * signed:
            openings.append(at)
        if before * signed > 0 and after * signed < before * signed:
            reduced = True
            if after * signed <= 0:
                exits.append(at)
        normalized = normalize_fill(wallet, fill, received_at=end)
        if normalized and normalized["side"] == side:
            liquidations.append(as_event_fill(SimpleNamespace(**normalized)))
    for event in group_liquidation_fills(liquidations):
        at = _instant(event["event_at"])
        relation = "reentered" if any(change < at for change in exits + openings) else "original"
        if any(exit_at == at for exit_at in exits) and event["partial"] and relation == "original":
            relation = "unconfirmed"
        state["events"].append({**event, "relation": relation})
    if any(event["relation"] == "original" for event in state["events"]):
        state["status"] = "original_liquidation"
    elif any(event["relation"] == "reentered" for event in state["events"]):
        state["status"] = "reentry_liquidation"
    elif state["events"]:
        state["status"] = "unconfirmed"
    elif exits:
        state["status"] = "closed_reentered" if any(opened >= min(exits) for opened in openings) else "closed"
    elif reduced:
        state["status"] = "reduced"
    return state


async def resolve_warning(evidence: dict) -> dict | None:
    positions = warning_positions(evidence)
    if not positions or settings.use_mock_data:
        return None
    start = _instant(evidence["created_at"])
    now = datetime.now(timezone.utc)
    end = min(start + WINDOW, now)
    if end <= start:
        return None

    begins = {
        row["trader_address"].lower(): _position_anchor(evidence, row["trader_address"].lower(), start) or start
        for row in positions
    }

    async def resolve(row):
        wallet = row["trader_address"].lower()
        anchor = begins[wallet]
        key = f"liq-outcome-final:{wallet}:{row['asset']}:{row['side']}:{start.isoformat()}"
        final = cache_get(key)
        if isinstance(final, dict):
            return final
        fills = None if now - start > timedelta(days=7) else await _fills(wallet, anchor, end)
        result = resolve_position(row, fills, anchor, end)
        if end == start + WINDOW and fills is not None:
            cache_set(key, result, 86400)
        if result["status"] == "unconfirmed" and now <= start + WINDOW:
            tick = store.market_ticks.get(row["asset"], {})
            observed_at = tick.get("updated_at")
            mark = tick.get("mark_price")
            if isinstance(observed_at, datetime) and start <= aware(observed_at) <= now and now - aware(observed_at) < timedelta(minutes=3) and mark:
                level = row.get("liquidation_px")
                if level and ((row["side"] == "short" and mark >= level) or (row["side"] == "long" and mark <= level)):
                    result["status"] = "level_crossed"
                else:
                    observed = store.whale_observed_at.get(wallet)
                    current = next((position for position in store.whale_positions
                                    if position.trader_address.lower() == wallet and position.asset == row["asset"]
                                    and position.side.value == row["side"]), None)
                    if (isinstance(observed, datetime) and start <= aware(observed) <= now
                            and now - aware(observed) < timedelta(minutes=10) and current and current.liquidation_px):
                        from app.services.liq_proximity import liq_distance_pct
                        distance = liq_distance_pct(side=row["side"], mark=mark, liquidation_px=current.liquidation_px)
                        if distance is not None and distance > 5:
                            result["status"] = "risk_eased"
        return result

    results = await asyncio.gather(*(resolve(row) for row in positions))
    return {"from": min(begins.values()), "until": end, "positions": results}


def followup_wallets(fixed: list[str], slots: int, *, now: datetime) -> list[str]:
    candidates = {}
    with SessionLocal() as db:
        warnings = db.query(AlertRow).filter(
            AlertRow.event_type.in_(WARNING_TYPES), AlertRow.status == "sent",
            AlertRow.created_at.between(now - WINDOW, now),
        ).order_by(AlertRow.created_at.desc()).limit(40).all()
        for warning in warnings:
            trigger = json.loads(warning.payload or "{}")
            for row in warning_positions({"outputs": {"event_type": warning.event_type},
                                          "inputs": {"trigger": trigger}}):
                wallet = row["trader_address"].lower()
                if wallet in fixed:
                    continue
                rank = (float(row.get("distance_pct", 100)), -float(row.get("size_usd", 0)), wallet)
                candidates[wallet] = min(candidates.get(wallet, rank), rank)
    return sorted(sorted(candidates, key=candidates.__getitem__)[:slots])


def match_prior_warning(event: dict) -> tuple[str, str] | None:
    """Link a stream-confirmed liquidation only with continuous wallet coverage."""
    if not event.get("wallet"):
        return None
    at = _instant(event["event_at"])
    wallet, asset, side = event["wallet"], event["asset"], event["side"]
    with SessionLocal() as db:
        warnings = db.query(AlertRow).filter(
            AlertRow.event_type.in_(WARNING_TYPES), AlertRow.status == "sent",
            AlertRow.created_at.between(at - WINDOW, at),
            AlertRow.evidence_id.is_not(None),
        ).order_by(AlertRow.created_at.desc()).limit(20).all()
        for warning in warnings:
            payload = json.loads(warning.payload or "{}")
            candidates = payload.get("positions") or [payload]
            if not any((row.get("trader_address") or "").lower() == wallet and
                       row.get("asset") == asset and row.get("side") == side for row in candidates):
                continue
            # Evidence is captured before network delivery and is also the web window anchor.
            saved = retrieve(warning.evidence_id)
            if not saved:
                continue
            issued = _instant(saved["created_at"])
            start = _position_anchor(saved, wallet, issued)
            if start is None:
                return None
            coverage = db.query(LiquidationCoverageRow).filter(
                LiquidationCoverageRow.started_at <= start,
                LiquidationCoverageRow.last_seen_at >= at,
                or_(LiquidationCoverageRow.ended_at.is_(None), LiquidationCoverageRow.ended_at >= at),
            ).all()
            if not any(wallet in json.loads(row.roster_json) for row in coverage):
                return warning.evidence_id, "unconfirmed"
            prior_exit = db.query(LiquidationPositionExitRow.id).filter_by(wallet=wallet, asset=asset, side=side).filter(
                LiquidationPositionExitRow.event_at > start,
                LiquidationPositionExitRow.event_at < at,
            ).first()
            # A close in the same block can precede a new position. Avoid attaching
            # a partial event to the old position when the intra-block order is unknown.
            same_block = db.query(LiquidationPositionExitRow.id).filter_by(wallet=wallet, asset=asset, side=side, event_at=at).first()
            if same_block and event.get("partial") and not prior_exit:
                return None
            return warning.evidence_id, "reentered" if prior_exit else "original"
    return None
