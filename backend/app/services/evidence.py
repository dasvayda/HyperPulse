"""Append-only, content-addressed signal inputs and emitted decisions."""
from __future__ import annotations

import copy
import base64
import hashlib
import json
import zlib
from datetime import datetime, timezone
from sqlalchemy import func

from app.db import SessionLocal
from app.config import settings
from app.models.orm import EvidenceRow, WhaleFlowRow
from app.services.store import store

COMPRESSED_PREFIX = "zlib-v1:"
FLOW_PREVIEW_LIMIT = 100
FLOW_SUMMARY_LIMIT = 2000


def capture_flows(db, now: datetime) -> dict:
    """Exact net changes plus a bounded raw preview, never an entire hour copied."""
    from datetime import timedelta
    cutoff = now - timedelta(hours=1)
    filters = (WhaleFlowRow.created_at >= cutoff, WhaleFlowRow.created_at <= now)
    total = db.query(func.count(WhaleFlowRow.id)).filter(*filters).scalar() or 0
    rows = (db.query(WhaleFlowRow).filter(*filters)
            .order_by(WhaleFlowRow.created_at.desc(), WhaleFlowRow.id.desc()).limit(FLOW_PREVIEW_LIMIT).all())
    grouped = (db.query(WhaleFlowRow.trader_address, WhaleFlowRow.asset,
                       func.sum(WhaleFlowRow.delta_usd), func.count(WhaleFlowRow.id))
               .filter(*filters).group_by(WhaleFlowRow.trader_address, WhaleFlowRow.asset)
               .order_by(WhaleFlowRow.trader_address, WhaleFlowRow.asset).limit(FLOW_SUMMARY_LIMIT + 1).all())
    return {
        "flows": [{"wallet": r.trader_address, "asset": r.asset, "previous_usd": r.previous_usd,
                   "current_usd": r.current_usd, "delta_usd": r.delta_usd, "as_of": r.created_at,
                   "previous_as_of": r.previous_at, "source": "snapshot_delta_not_fill"} for r in rows],
        "flow_summary": [{"wallet": wallet, "asset": asset, "net_delta_usd": float(net or 0),
                          "observations": count} for wallet, asset, net, count in grouped[:FLOW_SUMMARY_LIMIT]],
        "flow_capture": {"window_start": cutoff.isoformat(), "window_end": now.isoformat(),
                         "total_rows": total, "included_rows": len(rows), "truncated": total > len(rows),
                         "summary_truncated": len(grouped) > FLOW_SUMMARY_LIMIT,
                         "source": "snapshot_delta_not_fill"},
    }


def encode_body(raw: str) -> str:
    """Lossless storage compression; IDs continue to hash the original JSON."""
    packed = COMPRESSED_PREFIX + base64.b64encode(zlib.compress(raw.encode(), 6)).decode("ascii")
    return packed if len(packed) < len(raw) else raw


def decode_body(body: str) -> str:
    if body.startswith(COMPRESSED_PREFIX):
        return zlib.decompress(base64.b64decode(body[len(COMPRESSED_PREFIX):], validate=True)).decode()
    return body  # Existing evidence remains readable without migration.


def capture_context() -> dict:
    from app.services.ranking import select_smart_money_ranks
    from app.services.verified_liquidations import summary
    with store._lock:
        smart = {r.address.lower(): r.rank for r in select_smart_money_ranks()}
        context = {
            "scope": "tracked_wallets",
            "rank_policy": "size-selected cohort sorted by smart_money_score; not a trade recommendation",
            "rankings": [{**r.model_dump(mode="json"), "smart_money_rank": smart.get(r.address.lower())} for r in store.rankings],
            "size_ranks": [{"address": t.address, "size_rank": t.rank} for t in store.traders],
            "positions": [p.model_dump(mode="json") for p in store.whale_positions],
            "wallet_observed_at": dict(store.whale_observed_at),
            "whale_alerts": [a.model_dump(mode="json") for a in store.whale_alerts],
            "liquidation_zones": [z.model_dump(mode="json") for z in store.liquidation_zones],
            "liquidation_events": [e.model_dump(mode="json") for e in store.liquidation_events] if settings.use_mock_data else [],
            "market": copy.deepcopy(store.market_ticks),
            "collectors": {k: v.model_dump(mode="json") for k, v in store.collectors.items()},
            "book": store.whale_summary.model_dump(mode="json") if store.whale_summary else None,
        }
    context["liquidation_coverage"] = summary()
    with SessionLocal() as db:
        context.update(capture_flows(db, datetime.now(timezone.utc)))
    return context


def envelope(kind: str, inputs: dict, outputs: dict | list, *, context: dict | None = None) -> tuple[str, str]:
    body = {"schema_version": 2, "engine_version": f"{kind}_v1", "kind": kind,
            "created_at": datetime.now(timezone.utc).isoformat(), "inputs": inputs,
            "context": context if context is not None else capture_context(), "outputs": outputs}
    raw = json.dumps(body, sort_keys=True, separators=(",", ":"), default=str, allow_nan=False)
    return hashlib.sha256(raw.encode()).hexdigest(), raw


def save(db, evidence: tuple[str, str]) -> str:
    key, raw = evidence
    if db.get(EvidenceRow, key) is None:
        body = encode_body(raw)
        if len(body.encode("utf-8")) > max(1, settings.evidence_max_stored_bytes):
            raise ValueError("Evidence exceeds configured storage limit")
        db.add(EvidenceRow(id=key, body=body))
    return key


def retrieve(key: str) -> dict | None:
    with SessionLocal() as db:
        row = db.get(EvidenceRow, key)
        if row is None:
            return None
        raw = decode_body(row.body)
        if hashlib.sha256(raw.encode()).hexdigest() != key:
            raise ValueError("Evidence digest mismatch")
        return {"id": key, **json.loads(raw)}
