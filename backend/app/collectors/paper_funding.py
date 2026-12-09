"""Bounded public rate history for the three paper assets; no wallet sweep."""
from __future__ import annotations

import logging
import math
from datetime import datetime, timedelta, timezone

from app.collectors.hyperliquid_client import info
from app.config import settings
from app.db import SessionLocal
from app.models.orm import PaperFundingRateRow, PaperRunStateRow, PaperStrategyRow

logger = logging.getLogger(__name__)
_last_attempt: datetime | None = None
_MAX_SETTLEMENT_DELAY = timedelta(seconds=5)


async def collect_paper_funding(at: datetime | None = None) -> None:
    global _last_attempt
    if settings.use_mock_data or not settings.paper_portfolio_enabled:
        return
    now = at or datetime.now(timezone.utc)
    if _last_attempt and (now - _last_attempt).total_seconds() < 60:
        return
    _last_attempt = now
    from app.services.paper_portfolio import ASSETS, STRATEGY_ID
    from app.services.paper_forward import aware
    with SessionLocal() as db:
        strategy = db.get(PaperStrategyRow, STRATEGY_ID)
        first_hour = (aware(strategy.started_at) if strategy else now - timedelta(hours=1)).replace(
            minute=0, second=0, microsecond=0)
        start = first_hour
        state = db.get(PaperRunStateRow, STRATEGY_ID)
        if state:
            start = max(start, aware(state.funding_through).replace(minute=0, second=0, microsecond=0))
    for asset in ASSETS:
        try:
            with SessionLocal() as db:
                latest = db.query(PaperFundingRateRow).filter(PaperFundingRateRow.asset == asset).order_by(PaperFundingRateRow.funded_at.desc()).first()
                # Inclusive overlap deduplicates hourly records, including delayed settlements.
                since = max(first_hour, min(start, aware(latest.funded_at) - timedelta(hours=1))) if latest else start
            data = await info({"type": "fundingHistory", "coin": asset,
                               "startTime": int(since.timestamp() * 1000), "endTime": int(now.timestamp() * 1000)})
            with SessionLocal() as db:
                if not isinstance(data, list):
                    raise ValueError("Invalid funding envelope")
                for item in data:
                    if not isinstance(item, dict) or type(item.get("time")) is not int or isinstance(item.get("fundingRate"), bool):
                        raise ValueError("Invalid funding record")
                    reported_at = datetime.fromtimestamp(item["time"] / 1000, tz=timezone.utc)
                    # Hyperliquid can publish the settlement milliseconds after the hour.
                    when = reported_at.replace(minute=0, second=0, microsecond=0)
                    rate = float(item["fundingRate"])
                    if (item.get("coin") != asset or not math.isfinite(rate)
                            or not since <= when <= reported_at <= now
                            or reported_at - when > _MAX_SETTLEMENT_DELAY):
                        raise ValueError("Invalid funding record")
                    key = f"{asset}:{int(when.timestamp())}"
                    if not db.get(PaperFundingRateRow, key):
                        db.add(PaperFundingRateRow(id=key, asset=asset, funded_at=when, rate=rate, received_at=now))
                        db.flush()
                db.commit()
        except Exception as exc:
            logger.warning("Paper funding unavailable for %s: %s", asset, type(exc).__name__)
