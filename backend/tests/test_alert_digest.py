import asyncio
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.config import settings
from app.db import Base
from app.models.orm import AlertDigestRow, WhaleFlowRow
from app.models.schemas import LiqProximityRow
from app.services import alert_digest, alerts, retention
from app.services.brief_schedule import current_brief_slot

NOW = datetime(2026, 12, 8, 0, 2, tzinfo=timezone.utc)


@pytest.fixture
def digest_db(tmp_path, monkeypatch):
    engine = create_engine(f"sqlite:///{tmp_path / 'digests.db'}")
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine)
    monkeypatch.setattr(alert_digest, "SessionLocal", factory)
    monkeypatch.setattr(alert_digest, "_last_empty_check", None)
    yield factory
    engine.dispose()


def test_digest_uses_net_whale_change_and_expires_without_touching_flows(digest_db, monkeypatch):
    monkeypatch.setattr(alert_digest, "verified_fills", lambda *args, **kwargs: [])
    monkeypatch.setattr(alert_digest, "_market_changes", lambda *args: [])
    monkeypatch.setattr(alert_digest, "fresh_liquidation_risks", lambda *args: [])
    slot = current_brief_slot(NOW)
    assert alert_digest.freeze_digest(slot, NOW) is None
    with digest_db() as db:
        for index, (wallet, delta) in enumerate((("a", 9_000_000), ("a", -8_000_000), ("b", 2_500_000))):
            db.add(WhaleFlowRow(id=f"flow-{index}", trader_address=wallet, asset="BTC",
                                delta_usd=delta, created_at=NOW - timedelta(hours=1)))
        db.commit()

    assert alert_digest.freeze_digest(slot, NOW + timedelta(minutes=5)) is None
    digest = alert_digest.freeze_digest(slot, NOW + timedelta(minutes=15))
    assert digest.id == "2026-12-08-asia"
    assert len(digest.items) == 1
    assert "$3.50M" in digest.items[0].headline
    assert "2 observed wallets" in digest.items[0].detail
    assert alert_digest.freeze_digest(slot, NOW + timedelta(minutes=20)) == digest
    assert alert_digest.read_digest(digest.id, now=digest.expires_at) is None
    result = retention.run_retention(now=digest.expires_at, session_factory=digest_db)
    assert result["alert_digests"] == 1
    with digest_db() as db:
        assert db.get(AlertDigestRow, digest.id) is None
        assert db.query(WhaleFlowRow).count() == 3


def test_quiet_mode_sends_observed_fill_and_recap_but_not_single_wallet_watch(monkeypatch):
    monkeypatch.setattr(settings, "telegram_digest_pilot_enabled", True)
    monkeypatch.setattr(settings, "telegram_digest_session", "asia")
    monkeypatch.setattr(settings, "alerts_enabled", True)
    monkeypatch.setattr(settings, "telegram_bot_token", "fake")
    monkeypatch.setattr(settings, "telegram_chat_id", "fake")
    monkeypatch.setattr(settings, "public_app_url", "https://example.com")
    monkeypatch.setattr(alerts, "_utcnow", lambda: NOW)
    monkeypatch.setattr(alerts, "_has_recent_event_title", lambda *args, **kwargs: False)
    monkeypatch.setattr(alert_digest, "freeze_digest", lambda slot, now: SimpleNamespace(
        id="2026-12-08-asia", label=slot.label,
        items=[SimpleNamespace(kind="whale_flow", headline="BTC positioning shifted")],
    ))
    monkeypatch.setattr(alert_digest, "verified_fills", lambda *args, **kwargs: [
        {"id": "verified-fill", "asset": "HYPE", "side": "long", "size_usd": 2_000_000,
         "price": 32.2, "event_at": (NOW - timedelta(seconds=30)).isoformat()},
    ])
    monkeypatch.setattr(alert_digest, "fresh_liquidation_risks", lambda *args: [
        LiqProximityRow(
            rank=1, trader_address="wallet", trader_alias="Whale", asset="ETH", side="long",
            size_usd=10_200_000, leverage=3, mark_price=1458, liquidation_px=1396, distance_pct=4.3,
        ),
    ])
    delivered = {}

    async def dispatch(event, title, lines, payload):
        key = alerts._delivery_dedupe_key(event, payload)
        if key in delivered:
            return None
        delivered[key] = (event, title, lines)
        return event

    monkeypatch.setattr(alerts, "_dispatch", dispatch)
    assert asyncio.run(alerts.process_alert_triggers([])) == ["verified_liquidation", "channel_digest"]
    assert asyncio.run(alerts.process_alert_triggers([])) == []
    assert alerts._alert_detail_link("channel_digest", {"id": "2026-12-08-asia"}) == (
        "https://example.com/alerts/digest/2026-12-08-asia?from=telegram"
    )


def test_recap_publishes_with_telegram_disabled(monkeypatch):
    monkeypatch.setattr(settings, "telegram_digest_pilot_enabled", True)
    monkeypatch.setattr(settings, "alerts_enabled", False)
    monkeypatch.setattr(alerts, "_utcnow", lambda: NOW)
    frozen = []
    monkeypatch.setattr(alert_digest, "freeze_digest", lambda slot, now: frozen.append(slot.slot_id))
    assert asyncio.run(alerts.process_alert_triggers([])) == []
    assert frozen == ["2026-12-08:asia"]
