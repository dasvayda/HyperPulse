from datetime import datetime, timedelta, timezone

from app.config import settings
from app.services import liquidation_outcomes, verified_liquidations

START = datetime(2026, 12, 9, 14, 37, tzinfo=timezone.utc)
WALLET = "0x" + "a" * 40
WARNING = {"trader_address": WALLET, "asset": "BTC", "side": "short"}
TX = "0x" + "b" * 64


def fill(tid, offset, before, size, side="B", *, liquidation=False, price=50_000):
    row = {
        "coin": "BTC", "tid": tid, "time": int((START + timedelta(seconds=offset)).timestamp() * 1000),
        "startPosition": str(before), "sz": str(size), "px": str(price), "side": side, "hash": TX,
    }
    if liquidation:
        row["liquidation"] = {"liquidatedUser": WALLET, "method": "market", "markPx": str(price)}
    return row


def test_closed_then_reentered_and_partially_liquidated():
    records = [
        fill(1, 120, -121.92, 121.92),
        fill(2, 180, 0, 75.84, "A"),
        fill(3, 1000, -75.84, 10, liquidation=True, price=50_692),
        fill(4, 1000, -65.84, 5.168, liquidation=True, price=50_692),
    ]
    outcome = liquidation_outcomes.resolve_position(WARNING, records, START, START + timedelta(hours=1))
    assert outcome["status"] == "reentry_liquidation"
    assert len(outcome["events"]) == 1
    event = outcome["events"][0]
    assert event["size_usd"] == 768896.26
    assert event["remaining_quantity"] == 60.672
    assert event["partial"] and event["relation"] == "reentered"


def test_close_and_reentry_without_liquidation_and_unavailable_evidence():
    records = [fill(1, 120, -120, 120), fill(2, 150, 0, 58, "A"), fill(3, 600, -58, 139, "A")]
    window = START + timedelta(hours=1)
    assert liquidation_outcomes.resolve_position(WARNING, records, START, window)["status"] == "closed_reentered"
    assert liquidation_outcomes.resolve_position(WARNING, None, START, window)["status"] == "unconfirmed"


def test_push_qualification_sums_transaction_fills_before_filtering(monkeypatch):
    end = datetime.now(timezone.utc)
    start = end - timedelta(minutes=2)
    monkeypatch.setattr(settings, "verified_liquidations_enabled", True)
    monkeypatch.setattr(settings, "liquidation_watch_addresses", WALLET)
    rows = [
        fill(41, 1, -40, 11, liquidation=True),
        fill(42, 1, -29, 10, liquidation=True),
    ]
    for row in rows:
        row["time"] = int((end - timedelta(minutes=1)).timestamp() * 1000)
        row["hash"] = "0x" + "c" * 64
    assert verified_liquidations.ingest(WALLET, rows + rows) == (2, 0)
    events = verified_liquidations.recent_large_fills(start, end, assets=("BTC",))
    assert len(events) == 1
    assert events[0]["size_usd"] == 1_050_000 and events[0]["fill_count"] == 2



def test_automatic_warning_link_requires_stream_continuity_and_detects_reentry(monkeypatch):
    import json

    from app.db import SessionLocal
    from app.models.orm import AlertRow, LiquidationCoverageRow, LiquidationPositionExitRow

    issued = START + timedelta(seconds=3)
    observed = START
    at = START + timedelta(minutes=20)
    warning = "d" * 64
    event = {"wallet": WALLET, "asset": "BTC", "side": "short", "event_at": at.isoformat(), "partial": True}
    monkeypatch.setattr(liquidation_outcomes, "retrieve", lambda key: {
        "created_at": issued.isoformat(), "context": {"wallet_observed_at": {WALLET: observed.isoformat()}},
    })
    with SessionLocal() as db:
        db.add(AlertRow(id="warning-test", channel="telegram", event_type="liq_cluster_danger", status="sent",
                        title="Test warning", message="Warning", evidence_id=warning,
                        payload=json.dumps({"positions": [WARNING]}), created_at=issued))
        db.commit()
        assert liquidation_outcomes.match_prior_warning(event) == (warning, "unconfirmed")
        db.add(LiquidationCoverageRow(id="coverage-test", roster_json=json.dumps([WALLET]),
                                      started_at=START - timedelta(seconds=1), last_seen_at=at))
        db.commit()
        assert liquidation_outcomes.match_prior_warning(event) == (warning, "original")
        db.add(LiquidationPositionExitRow(id="exit-test", wallet=WALLET, asset="BTC", side="short",
                                          event_at=START + timedelta(minutes=2)))
        db.commit()
        assert liquidation_outcomes.match_prior_warning(event) == (warning, "reentered")
        db.delete(db.get(AlertRow, "warning-test"))
        db.delete(db.get(LiquidationCoverageRow, "coverage-test"))
        db.delete(db.get(LiquidationPositionExitRow, "exit-test"))
        db.commit()


def test_verified_same_transaction_aggregates_distinct_wallets(monkeypatch):
    now = datetime.now(timezone.utc)
    other = "0x" + "d" * 40
    monkeypatch.setattr(settings, "verified_liquidations_enabled", True)
    monkeypatch.setattr(settings, "liquidation_watch_addresses", f"{WALLET},{other}")
    for index, wallet in enumerate((WALLET, other)):
        row = fill(100 + index, 1, -35, 18, liquidation=True)
        row["hash"] = "0x" + "e" * 64
        row["time"] = int((now - timedelta(seconds=25)).timestamp() * 1000)
        row["liquidation"]["liquidatedUser"] = wallet
        assert verified_liquidations.ingest(wallet, [row]) == (1, 0)
    events = verified_liquidations.recent_large_fills(now - timedelta(seconds=30), now, assets=("BTC",))
    assert len(events) == 1
    assert events[0]["size_usd"] == 1_800_000
    assert len(events[0]["wallet_events"]) == 2
