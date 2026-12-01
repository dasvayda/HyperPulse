from datetime import datetime, timedelta, timezone
import pytest

from app.db import SessionLocal
from app.models.orm import MarketSnapshotRow, PulseSignalRow
from app.models.schemas import InsightStance
from app.services.pulse import SCORECARD_ENGINE, resolve_due_pulses, save_scorecard_signal
from app.services.pulse_scorecard import scorecard


def test_scorecard_keeps_all_outcomes_and_rejects_late_observations():
    now = datetime(2097, 1, 1, tzinfo=timezone.utc)
    with SessionLocal() as db:
        for asset, vote, mark, seconds in [
            ("V07HIT", InsightStance.BUY, 101, 901),
            ("V07MISS", InsightStance.BUY, 99, 900),
            ("V07WAIT", InsightStance.HOLD, 102, 1020),
            ("V07LATE", InsightStance.SELL, 99, 1021),
            ("V07PENDING", InsightStance.BUY, None, 0),
        ]:
            at = now + timedelta(seconds=600 if asset == "V07PENDING" else 0)
            save_scorecard_signal(db, asset=asset, votes=[vote], card_stance=vote,
                                  mark_price=100, mark_at=at, now=at, evidence_id="saved")
            if mark:
                db.add(MarketSnapshotRow(asset=asset, mark_price=mark, open_interest=1,
                                         funding_rate=0, day_volume_usd=1,
                                         timestamp=now + timedelta(seconds=seconds)))
        db.add(PulseSignalRow(id="v07-old", asset="V07OLD", direction="up", mark_at_emit=100, created_at=now))
        db.commit()

    end = now + timedelta(seconds=1100)
    resolve_due_pulses(end)
    assert resolve_due_pulses(end) == 0
    result = scorecard(None, 1, 0, 2, now=end)
    assert result["counts"] == {"hit": 1, "miss": 1, "wait": 1, "pending": 1, "unavailable": 1}
    assert result["directional_evaluated"] == 2 and len(result["items"]) == 2
    late = scorecard("V07LATE", 1, 0, 25, now=end)["items"][0]
    assert late["observed_at"] is None and late["result_mark"] is None
    assert scorecard("V07OLD", 1, 0, 25, now=end)["total"] == 0
    assert scorecard("V07HIT", 7, 0, 25, now=end + timedelta(days=8), day=now.date())["total"] == 1
    assert scorecard("V07HIT", 7, 0, 25, now=end, day=(now + timedelta(days=1)).date())["total"] == 0
    # Remove only this fixture's rows, including their resolutions and marks.
    from app.models.orm import PulseResultRow
    with SessionLocal() as db:
        ids = [row.id for row in db.query(PulseSignalRow).filter(PulseSignalRow.asset.like("V07%"))]
        db.query(PulseResultRow).filter(PulseResultRow.signal_id.in_(ids)).delete(synchronize_session=False)
        db.query(PulseSignalRow).filter(PulseSignalRow.id.in_(ids)).delete(synchronize_session=False)
        db.query(MarketSnapshotRow).filter(MarketSnapshotRow.asset.like("V07%")).delete(synchronize_session=False)
        db.commit()


@pytest.mark.parametrize("local_day,zone,start,end", [
    ("2026-12-02", "Asia/Seoul", "2026-12-01T15:00:00+00:00", "2026-12-02T15:00:00+00:00"),
    ("2026-03-08", "America/New_York", "2026-03-08T05:00:00+00:00", "2026-03-09T04:00:00+00:00"),
    ("2026-11-01", "America/New_York", "2026-11-01T04:00:00+00:00", "2026-11-02T05:00:00+00:00"),
])
def test_local_calendar_day_boundaries_and_dst(local_day, zone, start, end):
    from datetime import date

    start, end = datetime.fromisoformat(start), datetime.fromisoformat(end)
    asset = "TZSCORE"
    instants = [start - timedelta(microseconds=1), start,
                end - timedelta(microseconds=1), end]
    with SessionLocal() as db:
        db.add_all([PulseSignalRow(id=f"tz-score-{i}", asset=asset, direction="up",
                                  mark_at_emit=100, evidence_id="saved", engine=SCORECARD_ENGINE,
                                  created_at=instant) for i, instant in enumerate(instants)])
        db.commit()
    try:
        result = scorecard(asset, 7, 0, 25, now=end + timedelta(days=1),
                           day=date.fromisoformat(local_day), time_zone=zone)
        assert result["since"] == start
        assert result["total"] == 2
        assert [item["id"] for item in result["items"]] == ["tz-score-2", "tz-score-1"]
        # Pagination and totals must share exactly the same local-day bounds.
        assert scorecard(asset, 7, 1, 1, now=end + timedelta(days=1),
                         day=date.fromisoformat(local_day), time_zone=zone)["items"][0]["id"] == "tz-score-1"
        # A rolling window is an elapsed interval regardless of the chosen zone.
        rolling = scorecard(asset, 1, 0, 25, now=end, time_zone=zone)
        assert rolling["since"] == end - timedelta(days=1)
    finally:
        with SessionLocal() as db:
            db.query(PulseSignalRow).filter(PulseSignalRow.asset == asset).delete(synchronize_session=False)
            db.commit()
