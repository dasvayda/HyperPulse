import asyncio
import json
from datetime import timedelta

import pytest

from app.config import settings
from app.db import SessionLocal
from app.models.orm import (MarketSnapshotRow, PaperDecisionRow, PaperOrderRow, PaperPositionRow,
                            PaperStrategyRow, PaperFundingPaymentRow, PaperFundingRateRow, PaperRunStateRow)
from app.services import paper_portfolio as p
from app.services.paper_forward import settle_funding, InputUnavailable
from app.services.store import store
from tests.test_paper_portfolio import AT, _clear, _seed_long_case, healthy


@pytest.fixture(autouse=True)
def isolate(monkeypatch):
    _clear()
    for attr in ("collectors", "market_ticks", "whale_observed_at"):
        monkeypatch.setattr(store, attr, {})
    for attr in ("rankings", "whale_positions", "traders"):
        monkeypatch.setattr(store, attr, [])
    monkeypatch.setattr(settings, "use_mock_data", False)
    monkeypatch.setattr(settings, "paper_portfolio_enabled", True)
    monkeypatch.setattr(p, "_utcnow", lambda: AT)
    _seed_long_case()


def quote(at, btc=104):
    with SessionLocal() as db:
        for asset, price in (("BTC", btc), ("ETH", 4000), ("SOL", 200)):
            db.add(MarketSnapshotRow(asset=asset, mark_price=price, funding_rate=0, timestamp=at))
        db.commit()


def signal():
    healthy(AT)
    assert p.run_paper_portfolio(AT)
    later = AT + timedelta(hours=1)
    healthy(later)
    assert p.run_paper_portfolio(later)
    return later


def test_fresh_run_ignores_liquidation_failure_and_preserves_paused_v2():
    with SessionLocal() as db:
        previous_id = "top5_whale_trend_v2"
        db.add(PaperStrategyRow(id=previous_id, version="2.0", config_hash="frozen", cash=1234))
        db.add(PaperRunStateRow(strategy_id=previous_id, funding_through=AT - timedelta(days=1),
                                checked_at=AT, pause_reason="Waiting for BTC funding/mark"))
        db.commit()
    healthy(AT)
    store.collectors["liquidations"] = store.collectors["market"].model_copy(update={"status": "error"})
    assert p.run_paper_portfolio(AT)
    with SessionLocal() as db:
        assert db.get(PaperStrategyRow, previous_id).cash == 1234
        assert db.get(PaperRunStateRow, previous_id).pause_reason == "Waiting for BTC funding/mark"
        assert db.get(PaperStrategyRow, p.STRATEGY_ID).version == "2.1"
        assert db.get(PaperStrategyRow, p.STRATEGY_ID).cash == 1000
        assert db.get(PaperRunStateRow, p.STRATEGY_ID).pause_reason is None
        assert len(db.query(PaperDecisionRow).all()) == 3


def test_decisions_store_only_inputs_used_by_their_asset():
    healthy(AT)
    assert p.run_paper_portfolio(AT)
    with SessionLocal() as db:
        for row in db.query(PaperDecisionRow).all():
            inputs = json.loads(row.risk_json)["inputs"]
            assert set(inputs["market"]) == {row.asset}
            assert all(position["asset"] == row.asset for position in inputs["positions"])
            if row.asset == "BTC":
                assert inputs["positions"]
            assert len(inputs["flow"]) <= p.CONFIG["flow_size"]
            assert all(flow["asset"] == row.asset for flow in inputs["flow"])
            assert "net_snapshot_delta" in inputs["flow_source"]
            assert len(row.risk_json) < 20_000


def test_post_signal_price_and_restart_are_idempotent():
    later = signal()
    assert p.get_trades() == []
    assert {row["order_status"] for row in p.get_paper_summary().last_decisions} == {"pending"}
    observed = later + timedelta(minutes=1)
    quote(observed, btc=110)
    healthy(observed)
    p.run_paper_portfolio(observed)
    trades = p.get_trades()
    assert len(trades) == 1 and trades[0].mark_price == 110
    assert trades[0].fill_price > 110
    by_asset = {row["asset"]: row for row in p.get_paper_summary().last_decisions}
    assert by_asset["BTC"]["order_status"] == "filled"
    assert by_asset["BTC"]["fills"][0]["price"] == trades[0].fill_price
    assert by_asset["ETH"]["fills"] == []
    p.run_paper_portfolio(observed)  # New session, no repeated order/fee.
    assert len(p.get_trades()) == 1
    with SessionLocal() as db:
        order = db.get(PaperOrderRow, f"{p.STRATEGY_ID}:{p._hour_bucket(later)}")
        assert order.status == "filled"
        source = db.query(PaperDecisionRow).filter_by(bucket=order.bucket, asset="BTC").one()
        assert source.mark_price == 103  # recorded decision price never overwritten
        assert json.loads(source.risk_json)["liquidation_filter"] is False


def test_missing_follow_up_quote_expires_instead_of_filling_at_signal():
    later = signal()
    expired = later + timedelta(minutes=11)
    quote(expired)
    healthy(expired)
    p.run_paper_portfolio(expired)
    assert p.get_trades() == []
    assert {row["order_status"] for row in p.get_paper_summary().last_decisions} == {"expired"}
    with SessionLocal() as db:
        assert db.get(PaperOrderRow, f"{p.STRATEGY_ID}:{p._hour_bucket(later)}").status == "expired"


def test_missing_funding_rolls_back_and_retries_once_available(monkeypatch):
    later = signal()
    opened = later + timedelta(minutes=1)
    quote(opened)
    healthy(opened)
    p.run_paper_portfolio(opened)
    hour = later + timedelta(hours=1)
    quote(hour, btc=105)
    healthy(hour)
    monkeypatch.setattr(p, "_utcnow", lambda: hour)
    assert p.run_paper_portfolio(hour) is False
    assert "funding/mark" in p.get_paper_summary().pause_reason
    with SessionLocal() as db:
        assert db.query(PaperFundingPaymentRow).count() == 0
        assert db.query(PaperOrderRow).filter_by(bucket=p._hour_bucket(hour)).count() == 0
    with SessionLocal() as db:
        strategy = db.get(PaperStrategyRow, p.STRATEGY_ID)
        state = db.get(PaperRunStateRow, p.STRATEGY_ID)
        before = strategy.cash
        with pytest.raises(InputUnavailable): settle_funding(db, strategy, state, hour)
        db.rollback()
        db.add(PaperFundingRateRow(id=f"BTC:{int(hour.timestamp())}", asset="BTC", funded_at=hour, rate=0.001))
        db.commit()
    healthy(hour)
    # Need 10:00 price for the 4h trend at 14:00; the fixture already has it.
    assert p.run_paper_portfolio(hour)
    assert not p.run_paper_portfolio(hour)
    with SessionLocal() as db:
        payments = db.query(PaperFundingPaymentRow).all()
        assert len(payments) == 1 and payments[0].amount < 0
        assert db.get(PaperStrategyRow, p.STRATEGY_ID).cash == pytest.approx(before + payments[0].amount)


def test_missing_core_data_pauses_but_no_unrelated_collector_is_required():
    healthy(AT)
    store.collectors["whales"].status = "partial"
    assert not p.run_paper_portfolio(AT)
    summary = p.get_paper_summary()
    assert summary.evaluation_paused and "whales" in summary.pause_reason


def test_gap_in_evaluations_does_not_count_as_second_confirmation():
    healthy(AT)
    assert p.run_paper_portfolio(AT)
    later = AT + timedelta(hours=2)
    quote(later)
    healthy(later)
    assert p.run_paper_portfolio(later)
    with SessionLocal() as db:
        decision = db.query(PaperDecisionRow).filter_by(bucket=p._hour_bucket(later), asset="BTC").one()
        assert decision.raw_action == "long"
        assert decision.action == "wait" and decision.target_weight == 0


def test_historical_rates_collector_is_bounded_validated_and_deduplicated(monkeypatch):
    from app.collectors import paper_funding
    calls = []
    monkeypatch.setattr(paper_funding, "_last_attempt", None)
    async def history(request):
        calls.append(request)
        delay_ms = 60 if request["coin"] != "SOL" else 60_000
        return [{"coin": request["coin"], "time": int(AT.timestamp() * 1000) + delay_ms, "fundingRate": "-0.001"}]
    monkeypatch.setattr(paper_funding, "info", history)
    collected_at = AT + timedelta(minutes=2)
    asyncio.run(paper_funding.collect_paper_funding(collected_at))
    asyncio.run(paper_funding.collect_paper_funding(collected_at))
    assert len(calls) == 3
    with SessionLocal() as db:
        assert {row.id for row in db.query(PaperFundingRateRow)} == {
            f"{asset}:{int(AT.timestamp())}" for asset in ("BTC", "ETH")
        }
    asyncio.run(paper_funding.collect_paper_funding(collected_at + timedelta(minutes=1)))
    with SessionLocal() as db:
        assert db.query(PaperFundingRateRow).count() == 2
