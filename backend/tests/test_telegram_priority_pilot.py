import asyncio
from datetime import datetime, timedelta, timezone

from app.config import settings
from app.models.schemas import LiqProximityRow, MarketWatchAsset
from app.services import alerts


def test_market_acceleration_requires_fresh_aligned_price_interest_and_funding():
    now = datetime(2026, 12, 8, tzinfo=timezone.utc)
    row = MarketWatchAsset(
        asset="HYPE", observed_at=now, baseline_at=now - timedelta(hours=1),
        mark_price=20, price_change_1h_pct=1, open_interest_change_1h_pct=3,
        funding_rate=0.00003, funding_change_1h=0.00001,
    )
    assert alerts.market_acceleration_direction(row, now) == "UP"
    assert alerts.market_acceleration_direction(
        row.model_copy(update={"price_change_1h_pct": -2, "funding_rate": -0.00003,
                               "funding_change_1h": -0.00002}), now,
    ) == "DOWN"
    for update in (
        {"baseline_at": None}, {"open_interest_change_1h_pct": 2.99},
        {"funding_change_1h": -0.00001}, {"funding_rate": None},
        {"observed_at": now - timedelta(minutes=4)},
    ):
        assert alerts.market_acceleration_direction(row.model_copy(update=update), now) is None


def test_liquidation_pilot_only_enters_or_escalates_with_fresh_inputs(monkeypatch):
    now = datetime(2026, 12, 8, tzinfo=timezone.utc)
    row = LiqProximityRow(
        rank=1, trader_address="0xwallet", trader_alias="Wallet", asset="BTC", side="long",
        size_usd=5_000_000, leverage=3, mark_price=100, liquidation_px=96, distance_pct=4,
    )
    delivered = []

    async def dispatch(event_type, title, lines, payload):
        delivered.append((event_type, title, payload["observed_at"]))
        return type("Delivered", (), {"status": "sent"})()

    monkeypatch.setattr(settings, "telegram_priority_pilot_enabled", True)
    monkeypatch.setattr(alerts, "_utcnow", lambda: now)
    monkeypatch.setattr(alerts, "_pilot_liq_bands", {})
    monkeypatch.setattr(alerts, "_has_recent_event_title", lambda *args, **kwargs: False)
    monkeypatch.setattr(alerts, "_dispatch", dispatch)
    monkeypatch.setattr(alerts.store, "market_ticks", {"BTC": {"updated_at": now}})
    monkeypatch.setattr(alerts.store, "whale_observed_at", {"0xwallet": now - timedelta(minutes=11)})

    assert asyncio.run(alerts.send_liq_proximity_alert([row])) is None
    monkeypatch.setattr(alerts.store, "whale_observed_at", {"0xwallet": now})
    assert asyncio.run(alerts.send_liq_proximity_alert([row.model_copy(update={"source": "estimate"})])) is None
    assert asyncio.run(alerts.send_liq_proximity_alert([row]))
    assert asyncio.run(alerts.send_liq_proximity_alert([row])) is None
    assert asyncio.run(alerts.send_liq_proximity_alert([row.model_copy(update={"distance_pct": 1.5})]))
    assert [title.split(" · ")[0] for _, title, _ in delivered] == ["LIQ WATCH", "LIQ DANGER"]
    assert all(observed == now.isoformat() for _, _, observed in delivered)


def test_pilot_can_skip_an_unselected_brief_session(monkeypatch):
    from app.services.brief_schedule import BriefSlot

    monkeypatch.setattr(settings, "alerts_enabled", True)
    monkeypatch.setattr(settings, "telegram_priority_pilot_enabled", True)
    monkeypatch.setattr(settings, "telegram_priority_brief_session", "asia")
    monkeypatch.setattr(alerts, "due_market_brief_slot", lambda **kwargs: BriefSlot("2026-12-08:us", "us", "US"))

    def unexpected_lookup(*args):
        raise AssertionError("Unselected slots should not need a delivery lookup")

    monkeypatch.setattr(alerts, "published_session_brief", unexpected_lookup)
    assert asyncio.run(alerts.send_market_brief_alert()) is None


def test_grouped_pilot_handles_one_window_and_does_not_redeliver_surviving_member(monkeypatch):
    from app.models.schemas import WhaleAlert

    now = datetime(2026, 12, 8, 12, 5, tzinfo=timezone.utc)
    row = WhaleAlert(
        id="first", trader_address="0xfirst", trader_alias="First", asset="HYPE",
        side="short", alert_type="entry", position_change="entry", size_usd=6_000_000,
        size_delta_usd=2_000_000, leverage=5, win_rate=0, inferred_strategy="",
        confidence_score=90, timestamp=now - timedelta(minutes=3),
    )
    second = row.model_copy(update={"id": "second", "trader_address": "0xsecond", "trader_alias": "Second"})
    pending = row.model_copy(update={"id": "pending", "timestamp": now})
    sent = set()
    posts = []

    async def dispatch(event_type, title, lines, payload):
        sent.add(alerts._delivery_dedupe_key(event_type, payload))
        posts.append(payload)
        return True

    monkeypatch.setattr(settings, "alert_whale_move_per_cycle", 1)
    monkeypatch.setattr(alerts.store, "sent_alert_exists", sent.__contains__)
    monkeypatch.setattr(alerts, "_dispatch", dispatch)

    assert asyncio.run(alerts._bundle_pilot_whale_moves([row, pending], [second], now)) == ([], [], [True])
    assert {move["id"] for move in posts[0]["moves"]} == {"first", "second"}
    assert asyncio.run(alerts._bundle_pilot_whale_moves([row], [], now)) == ([], [], [])
    assert len(posts) == 1
