"""Short-lived session recaps built from existing observed market data."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from math import isfinite
import re

from pydantic import BaseModel, Field
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError

from app.config import settings
from app.db import SessionLocal
from app.models.orm import AlertDigestRow, WhaleFlowRow
from app.models.schemas import LiqProximityRow
from app.services.brief_schedule import BriefSlot
from app.services.liq_proximity import list_liq_proximity
from app.services.market_pulse import market_watch
from app.services.store import store
from app.services.verified_liquidations import recent_large_fills

DIGEST_ASSETS = ("BTC", "ETH", "HYPE")
MIN_FLOW_USD = 2_000_000
MAX_MARK_AGE = timedelta(minutes=3)
MAX_WALLET_AGE = timedelta(minutes=10)
EMPTY_RECHECK_INTERVAL = timedelta(minutes=15)
_last_empty_check: tuple[str, datetime] | None = None


class DigestReference(BaseModel):
    label: str = Field(max_length=120)
    href: str


class DigestItem(BaseModel):
    kind: str
    asset: str
    headline: str = Field(max_length=180)
    detail: str = Field(max_length=430)
    link: str
    observed_at: datetime | None = None
    observed_from: datetime | None = None
    references: list[DigestReference] = Field(default_factory=list, max_length=3)


class AlertDigest(BaseModel):
    id: str
    label: str
    as_of: datetime
    expires_at: datetime
    items: list[DigestItem] = Field(max_length=12)


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _aware(value: datetime) -> datetime:
    return value if value.tzinfo else value.replace(tzinfo=timezone.utc)


def _fresh(value: datetime | None, now: datetime, age: timedelta) -> bool:
    return isinstance(value, datetime) and timedelta(0) <= now - _aware(value) <= age


def _money(value: float) -> str:
    return f"${value / 1_000_000:,.2f}M"


def fresh_liquidation_risks(now: datetime) -> list[LiqProximityRow]:
    with store._lock:
        positions = [p for p in store.whale_positions if p.asset in DIGEST_ASSETS]
        wallet_times = dict(store.whale_observed_at)
        ticks = dict(store.market_ticks)
        aliases = {trader.address: trader.alias for trader in store.traders}
    marks = {
        asset: tick["mark_price"] for asset, tick in ticks.items()
        if tick.get("mark_price") and _fresh(tick.get("updated_at"), now, MAX_MARK_AGE)
    }
    positions = [p for p in positions if _fresh(wallet_times.get(p.trader_address.lower()), now, MAX_WALLET_AGE)]
    return [
        row for row in list_liq_proximity(positions, marks=marks, traders_by_addr=aliases, limit=len(positions))
        if row.source == "liquidationPx"
        and 0 < row.distance_pct <= 5
        and row.size_usd >= settings.alert_min_size_usd
    ]


def _whale_flows(now: datetime) -> list[DigestItem]:
    with SessionLocal() as db:
        rows = db.query(
            WhaleFlowRow.asset, WhaleFlowRow.trader_address, func.sum(WhaleFlowRow.delta_usd),
        ).filter(
            WhaleFlowRow.created_at > now - timedelta(hours=24),
            WhaleFlowRow.created_at <= now,
            WhaleFlowRow.asset.in_(DIGEST_ASSETS),
        ).group_by(WhaleFlowRow.asset, WhaleFlowRow.trader_address).all()
    items = []
    for asset in DIGEST_ASSETS:
        deltas = [(address, float(delta)) for symbol, address, delta in rows if symbol == asset and isfinite(delta)]
        net = sum(delta for _, delta in deltas)
        if abs(net) < MIN_FLOW_USD:
            continue
        direction = "toward longs" if net > 0 else "toward shorts"
        contributing = sorted(
            ((address, delta) for address, delta in deltas if delta * net > 0),
            key=lambda row: (-abs(row[1]), row[0]),
        )
        references = [
            DigestReference(label=f"{address[:6]}…{address[-4:]} · {_money(abs(delta))} {direction}",
                            href=f"/traders/{address}")
            for address, delta in contributing[:3] if re.fullmatch(r"0x[0-9a-f]{40}", address, re.I)
        ]
        items.append(DigestItem(
            kind="whale_flow", asset=asset,
            headline=f"{asset} tracked whale exposure shifted {direction} by {_money(abs(net))}",
            detail=(
                f"Net change over 24h across {len(deltas)} observed wallets; {len(contributing)} shifted {direction}. "
                "Position snapshots can include entries, reductions, and exits. Fill prices are unavailable from this measure."
            ),
            link=f"/whale-alerts?asset={asset}", observed_at=now,
            observed_from=now - timedelta(hours=24), references=references,
        ))
    return items


def _market_changes(now: datetime) -> list[DigestItem]:
    from app.services.alerts import market_acceleration_direction

    items = []
    for row in market_watch(now=now, assets=DIGEST_ASSETS):
        direction = market_acceleration_direction(row, now)
        if direction:
            items.append(DigestItem(
                kind="market_change", asset=row.asset,
                headline=f"{row.asset} price {row.price_change_1h_pct:+.2f}% · open interest {row.open_interest_change_1h_pct:+.2f}%",
                detail=f"Hourly funding {row.funding_rate:+.4%} ({row.funding_change_1h * 100:+.4f} percentage points). Open interest is measured in contracts.",
                link="/insights", observed_at=row.observed_at, observed_from=row.baseline_at,
            ))
    return items


def verified_fills(now: datetime, *, max_age: timedelta) -> list[dict]:
    return recent_large_fills(now - max_age, now, assets=DIGEST_ASSETS)


def _items(now: datetime) -> list[DigestItem]:
    from app.services.alerts import _alert_explorer_links

    fills = verified_fills(now, max_age=timedelta(hours=24))
    items = [
        DigestItem(
            kind="verified_liquidation", asset=fill["asset"],
            headline=f"{fill['asset']} {fill['side']} liquidation · {_money(fill['size_usd'])}",
            detail=f"Verified event at average ${fill['price']:,.2f} from the watched wallet sample.",
            link="/liquidations#large-liquidations", observed_at=fill["event_at"],
            references=[DigestReference(label=label, href=url)
                        for label, url in _alert_explorer_links("verified_liquidation", fill)][:3],
        )
        for fill in fills[:3]
    ]
    items.extend(_whale_flows(now))
    items.extend(_market_changes(now))
    large_risks = [row for row in fresh_liquidation_risks(now) if row.size_usd >= 10_000_000]
    for row in large_risks[:3]:
        items.append(DigestItem(
            kind="liquidation_watch", asset=row.asset,
            headline=f"{row.asset} {row.side.value} liquidation watch · ${row.liquidation_px:,.2f}",
            detail=(
                f"Mark ${row.mark_price:,.2f} · {row.distance_pct:.1f}% away. "
                f"Tracked position {_money(row.size_usd)}. The listed size is the open position."
            ),
            link="/liquidations#tracked-liquidation-zones",
            observed_at=store.market_ticks.get(row.asset, {}).get("updated_at"),
            references=[DigestReference(
                label=f"View {row.trader_address[:6]}…{row.trader_address[-4:]}",
                href=f"/traders/{row.trader_address}",
            )],
        ))
    return items


def read_digest(digest_id: str, *, now: datetime | None = None) -> AlertDigest | None:
    with SessionLocal() as db:
        row = db.get(AlertDigestRow, digest_id)
        if row and _aware(row.expires_at) > (now or _utcnow()):
            return AlertDigest.model_validate_json(row.body)
    return None


def freeze_digest(slot: BriefSlot, now: datetime) -> AlertDigest | None:
    global _last_empty_check
    digest_id = slot.slot_id.replace(":", "-")
    existing = read_digest(digest_id, now=now)
    if existing:
        return existing
    if _last_empty_check and _last_empty_check[0] == digest_id and now < _last_empty_check[1]:
        return None
    items = _items(now)
    if not items:
        _last_empty_check = (digest_id, now + EMPTY_RECHECK_INTERVAL)
        return None
    digest = AlertDigest(
        id=digest_id, label=slot.label, as_of=now,
        expires_at=now + timedelta(days=max(1, min(30, settings.telegram_digest_retention_days))),
        items=items,
    )
    with SessionLocal() as db:
        db.add(AlertDigestRow(id=digest.id, body=digest.model_dump_json(), expires_at=digest.expires_at))
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            existing = read_digest(digest.id, now=now)
            if existing:
                return existing
            raise
    return digest
