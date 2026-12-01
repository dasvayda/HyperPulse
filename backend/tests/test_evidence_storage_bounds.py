import json
import os
from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.config import settings
from app.db import Base
from app.models.orm import EvidenceRow, WhaleFlowRow
from app.services import evidence


@pytest.fixture
def db_factory(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'bounded.db'}")
    Base.metadata.create_all(engine)
    yield sessionmaker(bind=engine)
    engine.dispose()


def test_flow_capture_bounds_raw_history_but_preserves_exact_wallet_totals(db_factory):
    now = datetime(2026, 12, 2, tzinfo=timezone.utc)
    with db_factory() as db:
        db.add_all([WhaleFlowRow(id=str(i), trader_address=f"wallet-{i % 3}", asset="BTC",
                                 delta_usd=10 if i % 3 else -5, previous_usd=100, current_usd=110,
                                 created_at=now - timedelta(seconds=i + 1)) for i in range(1200)])
        db.add_all([WhaleFlowRow(id="old", trader_address="old", asset="BTC", delta_usd=999,
                                 created_at=now - timedelta(hours=2)),
                    WhaleFlowRow(id="future", trader_address="future", asset="BTC", delta_usd=999,
                                 created_at=now + timedelta(minutes=1))])
        db.commit()
        captured = evidence.capture_flows(db, now)
    assert len(captured["flows"]) == evidence.FLOW_PREVIEW_LIMIT == 100
    assert captured["flow_capture"]["total_rows"] == 1200
    assert captured["flow_capture"]["truncated"] is True
    assert captured["flow_capture"]["summary_truncated"] is False
    totals = {r["wallet"]: r for r in captured["flow_summary"]}
    assert totals["wallet-0"]["net_delta_usd"] == -2000
    assert totals["wallet-1"]["net_delta_usd"] == 4000
    assert sum(r["observations"] for r in totals.values()) == 1200
    assert len(json.dumps(captured, default=str)) < 50_000


def test_oversized_evidence_is_rejected_before_insert(db_factory, monkeypatch):
    monkeypatch.setattr(settings, "evidence_max_stored_bytes", 1024)
    oversized = os.urandom(8000).hex()
    item = evidence.envelope("test", {"payload": oversized}, {}, context={})
    with db_factory() as db:
        with pytest.raises(ValueError, match="storage limit"):
            evidence.save(db, item)
        db.commit()
        assert db.query(EvidenceRow).count() == 0


def test_size_guard_keeps_valid_digest_and_legacy_reads(db_factory, monkeypatch):
    monkeypatch.setattr(evidence, "SessionLocal", db_factory)
    monkeypatch.setattr(settings, "evidence_max_stored_bytes", 1024)
    item = evidence.envelope("test", {"payload": "x" * 8000}, {}, context={})
    with db_factory() as db:
        key = evidence.save(db, item)
        db.commit()
    assert evidence.retrieve(key)["inputs"]["payload"] == "x" * 8000
