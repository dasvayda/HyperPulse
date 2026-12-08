"""BL-10: market-wide OI / Vol / Liq pulse with short deltas."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from math import isfinite

from sqlalchemy.orm import Session

from app.db import SessionLocal
from app.models.orm import MarketSnapshotRow
from app.models.schemas import MarketPulse, MarketWatchAsset
from app.services.liq_windows import rollup_liq_windows
from app.services.store import store


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _tick_oi_usd(tick: dict) -> float:
    mark = tick.get("mark_price")
    oi = tick.get("open_interest")
    if mark is None or oi is None:
        return 0.0
    try:
        return float(mark) * float(oi)
    except (TypeError, ValueError):
        return 0.0


def _aggregate_live(*, top_n: int = 20) -> tuple[float, float, list[str]]:
    ticks = list((store.market_ticks or {}).values())
    ticks.sort(key=lambda t: float(t.get("day_volume_usd") or 0.0), reverse=True)
    picked = ticks[:top_n]
    oi = sum(_tick_oi_usd(t) for t in picked)
    vol = 0.0
    assets: list[str] = []
    for t in picked:
        try:
            vol += float(t.get("day_volume_usd") or 0.0)
        except (TypeError, ValueError):
            pass
        assets.append(str(t.get("asset") or ""))
    return round(oi, 2), round(vol, 2), [a for a in assets if a]


def _prior_snapshot_totals(
    db: Session,
    *,
    assets: list[str],
    hours_ago: float = 1.0,
) -> tuple[float | None, float | None]:
    """Sum OI·mark and day volume for the same assets near T−hours_ago."""
    if not assets:
        return None, None
    now = _utcnow()
    target = now - timedelta(hours=hours_ago)
    window_start = target - timedelta(minutes=45)
    window_end = target + timedelta(minutes=45)

    oi_total = 0.0
    vol_total = 0.0
    found = 0
    for asset in assets:
        row = (
            db.query(MarketSnapshotRow)
            .filter(
                MarketSnapshotRow.asset == asset,
                MarketSnapshotRow.timestamp >= window_start,
                MarketSnapshotRow.timestamp <= window_end,
            )
            .order_by(MarketSnapshotRow.timestamp.desc())
            .first()
        )
        if row is None:
            continue
        found += 1
        oi_total += float(row.mark_price) * float(row.open_interest or 0.0)
        vol_total += float(getattr(row, "day_volume_usd", 0.0) or 0.0)
    if found == 0:
        return None, None
    return round(oi_total, 2), round(vol_total, 2)


def _delta_pct(current: float, prior: float | None) -> float | None:
    if prior is None or prior <= 0:
        return None
    return round((current - prior) / prior * 100.0, 2)


def market_watch(*, now: datetime | None = None, assets: tuple[str, ...] = ("BTC", "HYPE")) -> list[MarketWatchAsset]:
    """Read watch markets using existing asset/time indexes."""
    now = now or _utcnow()
    result = []
    with SessionLocal() as db:
        for asset in assets:
            query = db.query(MarketSnapshotRow).filter(MarketSnapshotRow.asset == asset)
            newest = query.filter(MarketSnapshotRow.timestamp <= now).order_by(
                MarketSnapshotRow.timestamp.desc(), MarketSnapshotRow.id.desc()
            ).first()
            if newest is None or not isfinite(newest.mark_price) or newest.mark_price <= 0:
                continue
            observed = newest.timestamp
            if observed.tzinfo is None:
                observed = observed.replace(tzinfo=timezone.utc)
            baseline = observed - timedelta(hours=1)
            prior = query.filter(MarketSnapshotRow.timestamp.between(
                baseline - timedelta(minutes=5), baseline
            )).order_by(MarketSnapshotRow.timestamp.desc(), MarketSnapshotRow.id.desc()).first()
            price_delta = oi_delta = None
            if prior and isfinite(prior.mark_price) and prior.mark_price > 0:
                price_delta = _delta_pct(newest.mark_price, prior.mark_price)
            # Compare contract amounts so a price move alone does not change this metric.
            if prior and isfinite(prior.open_interest) and isfinite(newest.open_interest) and newest.open_interest >= 0:
                oi_delta = _delta_pct(newest.open_interest, prior.open_interest)
            prior_time = prior.timestamp if prior else None
            if prior_time is not None and prior_time.tzinfo is None:
                prior_time = prior_time.replace(tzinfo=timezone.utc)
            funding_delta = (
                newest.funding_rate - prior.funding_rate
                if prior and isfinite(prior.funding_rate) and isfinite(newest.funding_rate)
                else None
            )
            result.append(MarketWatchAsset(
                asset=asset, observed_at=observed, mark_price=newest.mark_price,
                funding_rate=newest.funding_rate if isfinite(newest.funding_rate) else None,
                price_change_1h_pct=price_delta, open_interest_change_1h_pct=oi_delta,
                baseline_at=prior_time, funding_change_1h=funding_delta,
            ))
    return result


def compute_market_pulse(*, top_n: int = 20) -> MarketPulse:
    oi_usd, vol_usd, assets = _aggregate_live(top_n=top_n)
    windows = rollup_liq_windows(_utcnow())
    w24 = windows.get("24h") or {}
    liq_usd = float(w24.get("total_usd") or 0.0)
    w1 = windows.get("1h") or {}
    # Approximate short Δ for liq: 1h total vs (24h/24) baseline rate.
    baseline_1h = liq_usd / 24.0 if liq_usd > 0 else 0.0
    liq_1h = float(w1.get("total_usd") or 0.0)
    liq_delta = _delta_pct(liq_1h, baseline_1h) if baseline_1h > 0 else None

    oi_delta = None
    vol_delta = None
    db: Session = SessionLocal()
    try:
        prior_oi, prior_vol = _prior_snapshot_totals(db, assets=assets, hours_ago=1.0)
        oi_delta = _delta_pct(oi_usd, prior_oi)
        vol_delta = _delta_pct(vol_usd, prior_vol)
    finally:
        db.close()

    return MarketPulse(
        oi_usd=oi_usd,
        oi_delta_pct=oi_delta,
        vol_usd_24h=vol_usd,
        vol_delta_pct=vol_delta,
        liq_usd_24h=round(liq_usd, 2),
        liq_delta_pct=liq_delta,
        scope=f"top{top_n}",
        as_of=_utcnow(),
    )
