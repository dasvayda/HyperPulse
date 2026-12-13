"""Wallet-scoped evidence only. Never feeds market-wide liquidation rules."""
from __future__ import annotations

import hashlib
import json
import math
import re
from datetime import datetime, timedelta, timezone

from app.config import settings
from app.db import SessionLocal
from app.models.orm import (
    LiquidationCoverageRow, LiquidationPositionExitRow, LiquidationQuarantineRow, VerifiedLiquidationRow,
)

LARGE_FILL_MIN_USD = 1_000_000


def utcnow():
    return datetime.now(timezone.utc)


def aware(value):
    return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value


def watch_addresses() -> list[str]:
    addresses = list(dict.fromkeys(x.strip().lower() for x in settings.liquidation_watch_addresses.split(",") if x.strip()))
    if not addresses or any(not re.fullmatch(r"0x[0-9a-f]{40}", x) for x in addresses):
        raise ValueError("Configure valid liquidation watch addresses")
    if settings.liquidation_other_ws_users < 0 or len(addresses) + settings.liquidation_other_ws_users > 10:
        raise ValueError("User-specific WebSocket budget exceeds 10 addresses")
    available = 10 - settings.liquidation_other_ws_users
    slots = settings.liquidation_followup_slots
    if slots < 0 or slots >= available:
        raise ValueError("Reserve follow-up slots within the WebSocket budget")
    return addresses[:available - slots]


def normalize_fill(wallet: str, fill: dict, *, received_at: datetime | None = None) -> dict | None:
    """Reject ambiguous participant/position direction instead of guessing."""
    received_at = received_at or utcnow()
    marker = fill.get("liquidation")
    if not isinstance(marker, dict) or str(marker.get("liquidatedUser", "")).lower() != wallet.lower():
        return None
    if marker.get("method") not in {"market", "backstop"}:
        return None
    try:
        if any(isinstance(v, bool) for v in (fill["px"], fill["sz"], fill["startPosition"], marker["markPx"])):
            return None
        price, size, start, mark = (float(fill["px"]), float(fill["sz"]), float(fill["startPosition"]), float(marker["markPx"]))
        if not all(math.isfinite(v) for v in (price, size, start, mark)) or min(price, size, mark) <= 0 or start == 0:
            return None
        side = "long" if start > 0 else "short"
        if fill.get("side") != ("A" if start > 0 else "B") or size > abs(start) * (1 + 1e-9):
            return None
        ts = fill["time"]
        tid = fill["tid"]
        if isinstance(ts, bool) or not isinstance(ts, int) or not isinstance(tid, int) or isinstance(tid, bool) or tid < 0:
            return None
        event_at = datetime.fromtimestamp(ts / 1000, tz=timezone.utc)
        if ts <= 0 or event_at > received_at + timedelta(seconds=30):
            return None
        if not isinstance(fill.get("coin"), str) or not fill["coin"] or not re.fullmatch(r"0x[0-9a-fA-F]{64}", str(fill.get("hash", ""))):
            return None
        notional = price * size
        if not math.isfinite(notional):
            return None
    except (ValueError, TypeError, KeyError, OverflowError, OSError):
        return None
    key = f"{settings.hyperliquid_ws_url}|{wallet.lower()}|{fill['coin']}|{ts}|{tid}"
    return dict(id=hashlib.sha256(key.encode()).hexdigest(), wallet=wallet.lower(), asset=fill["coin"],
                side=side, price=price, size_usd=notional, event_at=event_at, received_at=received_at,
                raw_json=json.dumps({"schema_version": 1, "source": "hyperliquid.userFills", "fill": fill}, allow_nan=False))


def position_amounts(fill: dict) -> tuple[float, float] | None:
    try:
        before, quantity = float(fill["startPosition"]), float(fill["sz"])
        if fill["side"] not in {"A", "B"} or quantity <= 0 or not all(map(math.isfinite, (before, quantity))):
            return None
        after = before + quantity * (1 if fill["side"] == "B" else -1)
        return before, 0.0 if abs(after) <= 1e-8 else after
    except (KeyError, TypeError, ValueError):
        return None


def _remember_position_exit(db, wallet: str, fill: dict) -> None:
    amounts = position_amounts(fill)
    asset, timestamp, tid = fill.get("coin"), fill.get("time"), fill.get("tid")
    if (amounts is None or asset not in {"BTC", "ETH", "HYPE"}
            or type(timestamp) is not int or timestamp <= 0 or type(tid) is not int):
        return
    before, after = amounts
    if not before or before * after > 0:
        return
    try:
        at = datetime.fromtimestamp(timestamp / 1000, tz=timezone.utc)
    except (OverflowError, ValueError, OSError):
        return
    if not utcnow() - timedelta(days=7) <= at <= utcnow() + timedelta(seconds=30):
        return
    key = hashlib.sha256(f"{wallet}:{asset}:{timestamp}:{tid}".encode()).hexdigest()
    if db.get(LiquidationPositionExitRow, key) is None:
        db.add(LiquidationPositionExitRow(id=key, wallet=wallet.lower(), asset=asset,
               side="long" if before > 0 else "short", event_at=at))
        db.flush()


def ingest(wallet: str, fills: list[dict]) -> tuple[int, int]:
    accepted = rejected = 0
    with SessionLocal() as db:
        for fill in fills:
            if not isinstance(fill, dict):
                rejected += 1
                continue
            _remember_position_exit(db, wallet, fill)
            if "liquidation" not in fill:
                continue
            marker = fill["liquidation"]
            liquidated = str(marker.get("liquidatedUser", "")).lower() if isinstance(marker, dict) else ""
            if re.fullmatch(r"0x[0-9a-f]{40}", liquidated) and liquidated != wallet.lower():
                # The wallet received this fill as the counterparty, not the liquidated trader.
                continue
            row = normalize_fill(wallet, fill)
            if row is None:
                rejected += 1
                # Only the userFills payload is persisted; no connection headers.
                raw = json.dumps(fill, sort_keys=True, default=str)
                key = hashlib.sha256((wallet + raw).encode()).hexdigest()
                if not db.get(LiquidationQuarantineRow, key):
                    db.add(LiquidationQuarantineRow(id=key, wallet=wallet, raw_json=raw))
                    db.flush()
            elif not db.get(VerifiedLiquidationRow, row["id"]):
                db.add(VerifiedLiquidationRow(**row))
                db.flush()
                accepted += 1
        db.commit()
    return accepted, rejected


def coverage_start(roster: list[str], *, temporary: bool = False) -> str:
    from uuid import uuid4
    now = utcnow()
    with SessionLocal() as db:
        # Crash/restart intervals are never silently joined to a new stream.
        scope = "connected_followup" if temporary else "connected"
        for old in db.query(LiquidationCoverageRow).filter(
            LiquidationCoverageRow.ended_at.is_(None), LiquidationCoverageRow.reason == scope,
        ):
            old.ended_at = old.last_seen_at
            old.reason = "followup_stream_gap" if temporary else "restart_gap"
        key = uuid4().hex
        db.add(LiquidationCoverageRow(id=key, roster_json=json.dumps(roster), started_at=now, last_seen_at=now, reason=scope))
        db.commit()
    return key


def coverage_touch(key: str, *, end: str | None = None):
    with SessionLocal() as db:
        row = db.get(LiquidationCoverageRow, key)
        if row:
            # On disconnect, completeness stops at the last confirmed heartbeat.
            if end:
                row.ended_at = row.last_seen_at
                row.reason = f"followup_{end}" if row.reason == "connected_followup" else end
            else:
                row.last_seen_at = utcnow()
            db.commit()


def _public_fill(row: VerifiedLiquidationRow) -> dict:
    return {"id": row.id, "wallet": row.wallet, "asset": row.asset, "side": row.side,
            "price": row.price, "size_usd": row.size_usd, "event_at": aware(row.event_at).isoformat(),
            "received_at": aware(row.received_at).isoformat(), "source": "hyperliquid.userFills",
            "tx_hash": json.loads(row.raw_json)["fill"]["hash"]}


def group_liquidation_fills(fills: list[dict]) -> list[dict]:
    """Sum distinct verified fills from one transaction for one wallet/asset/side."""
    groups: dict[tuple[str, ...], list[dict]] = {}
    seen = set()
    for fill in fills:
        if fill["id"] in seen:
            continue
        seen.add(fill["id"])
        key = (fill["wallet"], fill["asset"], fill["side"], fill["tx_hash"], fill["event_at"])
        groups.setdefault(key, []).append(fill)
    results = []
    for key, rows in groups.items():
        size = sum(row["size_usd"] for row in rows)
        quantity = sum(row["quantity"] for row in rows)
        remaining = min(row["remaining_quantity"] for row in rows)
        results.append({
            **rows[0], "id": hashlib.sha256(":".join(key).encode()).hexdigest(),
            "size_usd": round(size, 2), "quantity": round(quantity, 8),
            "price": size / quantity, "fill_count": len(rows),
            "remaining_quantity": round(remaining, 8), "partial": remaining > 1e-8,
        })
    return sorted(results, key=lambda item: (-item["size_usd"], item["event_at"], item["id"]))


def as_event_fill(row) -> dict:
    item = _public_fill(row)
    raw = json.loads(row.raw_json)["fill"]
    _, after = position_amounts(raw)
    return {**item, "quantity": float(raw["sz"]), "remaining_quantity": abs(after)}


def recent_large_fills(
    start: datetime, end: datetime, *, assets: tuple[str, ...],
) -> list[dict]:
    if not settings.verified_liquidations_enabled:
        return []
    try:
        roster = watch_addresses()
    except ValueError:
        return []
    with SessionLocal() as db:
        intervals = []
        if settings.liquidation_followup_slots:
            intervals = db.query(LiquidationCoverageRow).filter(
                LiquidationCoverageRow.reason.in_(("connected_followup", "followup_stream_gap", "followup_roster_changed")),
                LiquidationCoverageRow.last_seen_at >= start,
            ).all()
        temporary = [(set(json.loads(row.roster_json)), aware(row.started_at), aware(row.last_seen_at))
                     for row in intervals]
        addresses = set(roster).union(*(wallets for wallets, _, _ in temporary))
        rows = db.query(VerifiedLiquidationRow).filter(
            VerifiedLiquidationRow.wallet.in_(addresses),
            VerifiedLiquidationRow.asset.in_(assets),
            VerifiedLiquidationRow.event_at.between(start, end),
        ).all()
        trades = group_liquidation_fills([
            as_event_fill(row) for row in rows
            if row.wallet in roster or any(
                row.wallet in wallets and began <= aware(row.event_at) <= through
                for wallets, began, through in temporary
            )
        ])
        buckets = {}
        for event in trades:
            key = (event["asset"], event["side"], event["tx_hash"])
            buckets.setdefault(key, []).append(event)
        grouped = []
        for (asset, side, tx), members in buckets.items():
            size = sum(row["size_usd"] for row in members)
            if size < LARGE_FILL_MIN_USD:
                continue
            group_id = hashlib.sha256(f"{asset}:{side}:{tx}".encode()).hexdigest()
            if len(members) == 1:
                grouped.append({**members[0], "id": group_id, "wallet_events": members})
                continue
            quantity = sum(row["quantity"] for row in members)
            grouped.append({
                "id": group_id,
                "asset": asset, "side": side, "tx_hash": tx, "size_usd": round(size, 2),
                "quantity": quantity, "price": size / quantity,
                "event_at": max(row["event_at"] for row in members),
                "fill_count": sum(row["fill_count"] for row in members), "wallet_events": members,
            })
        return sorted(grouped, key=lambda row: (-row["size_usd"], row["id"]))[:5]


def summary(hours: int = 1, *, include_large: bool = False) -> dict:
    now = utcnow()
    cutoff = now - timedelta(hours=hours)
    try:
        roster = watch_addresses() if settings.verified_liquidations_enabled else []
    except ValueError:
        roster = []
    with SessionLocal() as db:
        intervals = db.query(LiquidationCoverageRow).filter(LiquidationCoverageRow.last_seen_at >= cutoff).order_by(LiquidationCoverageRow.started_at).all()
        cursor = cutoff
        for row in intervals:
            if json.loads(row.roster_json) != roster:
                continue
            start, end = aware(row.started_at), aware(row.last_seen_at)
            if start <= cursor:
                cursor = max(cursor, end)
        rows = db.query(VerifiedLiquidationRow).filter(VerifiedLiquidationRow.event_at >= cutoff, VerifiedLiquidationRow.event_at <= now).all()
        rows = [r for r in rows if r.wallet in roster]
        observed_long = sum(r.size_usd for r in rows if r.side == "long")
        observed_short = sum(r.size_usd for r in rows if r.side == "short")
        active = any(r.ended_at is None and aware(r.last_seen_at) >= now - timedelta(seconds=30) and json.loads(r.roster_json) == roster for r in intervals)
        complete = bool(roster) and active and cursor >= now - timedelta(seconds=30)
        large = sorted((r for r in rows if r.size_usd >= LARGE_FILL_MIN_USD),
                       key=lambda r: (r.size_usd, r.event_at, r.id), reverse=True)[:5] if include_large else []
        return {"source": "hyperliquid.userFills", "scope": "watched_wallets", "status": "ok" if complete else "partial" if active else "unavailable",
                "wallets": roster, "window_hours": hours, "as_of": now.isoformat(), "gap": not complete,
                "long_usd": observed_long if complete else None, "short_usd": observed_short if complete else None,
                "observed_long_usd": observed_long, "observed_short_usd": observed_short,
                "events": len(rows), "market_coverage": "unavailable", "paper_compatible": False,
                "large_fills": [_public_fill(r) for r in large],
                "recent_events": [{**_public_fill(r), "fill": json.loads(r.raw_json)["fill"]}
                                  for r in sorted(rows, key=lambda r: r.event_at, reverse=True)[:50]],
                "intervals": [{"started_at": aware(r.started_at).isoformat(), "last_seen_at": aware(r.last_seen_at).isoformat(),
                               "ended_at": aware(r.ended_at).isoformat() if r.ended_at else None, "reason": r.reason} for r in intervals]}


def window_summary() -> dict:
    windows = {}
    recent = []
    wallets = []
    for hours in (1, 4, 24):
        result = summary(hours, include_large=hours == 24)
        wallets = result["wallets"]
        windows[f"{hours}h"] = {key: result[key] for key in (
            "status", "gap", "long_usd", "short_usd", "observed_long_usd", "observed_short_usd", "events",
        )}
        if hours == 24:
            recent = [{key: value for key, value in event.items() if key != "fill"}
                      for event in result["recent_events"]]
    return {"scope": "watched_wallets", "source": "hyperliquid.userFills", "wallets": wallets,
            "as_of": utcnow().isoformat(), "windows": windows, "recent_events": recent,
            "large_fills": result["large_fills"], "large_fill_min_usd": LARGE_FILL_MIN_USD}
