"""Opt-in Beta visits, deduplicated by browser, event, subject and UTC day."""
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from hashlib import sha256
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field
from sqlalchemy.exc import IntegrityError

from app.db import SessionLocal
from app.models.orm import AlertDigestRow, BetaVisitRow, BriefSessionRow


_TELEGRAM_EVENTS = {"telegram_session", "telegram_evidence", "telegram_digest"}
_RETURN_WINDOW = timedelta(days=7)


class BetaVisit(BaseModel):
    visitor: UUID
    event: Literal[
        "session_view", "telegram_session", "telegram_evidence",
        "evidence_view", "scorecard_view", "home_view", "alerts_view", "telegram_digest", "digest_view",
    ]
    subject: str = Field(max_length=64, pattern=r"^[a-z0-9:-]*$")


def record_visit(visit: BetaVisit, *, now=None) -> None:
    now = now or datetime.now(timezone.utc)
    day = now.date().isoformat()
    visitor = str(visit.visitor)
    key = sha256(f"{visitor}|{visit.event}|{visit.subject}|{day}".encode()).hexdigest()
    with SessionLocal() as db:
        if visit.event in {"session_view", "telegram_session"}:
            session = db.get(BriefSessionRow, visit.subject)
            if not session or not session.published_at:
                return
        if visit.event in {"telegram_digest", "digest_view"}:
            digest = db.get(AlertDigestRow, visit.subject)
            if digest is None:
                return
        db.add(BetaVisitRow(id=key, visitor=visitor, event=visit.event, subject=visit.subject,
                            day=day, visited_at=now))
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            if db.get(BetaVisitRow, key) is None:
                raise


def visit_summary(days: int, *, now=None) -> dict:
    now = now or datetime.now(timezone.utc)
    start_day = now.date() - timedelta(days=days - 1)
    since = start_day.isoformat()
    cohort_start = (start_day - _RETURN_WINDOW).isoformat()
    mature_until = now - _RETURN_WINDOW
    with SessionLocal() as db:
        visits = db.query(BetaVisitRow).filter(
            BetaVisitRow.day >= cohort_start, BetaVisitRow.visited_at <= now,
        ).all()
        slots = [row[0] for row in db.query(BriefSessionRow.slot_id)
                 .filter(BriefSessionRow.published_at.is_not(None),
                         BriefSessionRow.published_at >= now - timedelta(days=days))
                 .order_by(BriefSessionRow.published_at, BriefSessionRow.slot_id)]
    viewers, scorecard = defaultdict(dict), defaultdict(set)
    arrivals, followups = defaultdict(list), defaultdict(list)
    arrival_browsers = defaultdict(set)
    mature_arrivals = {}
    visit_times = defaultdict(list)
    telegram_landings = 0
    for row in visits:
        visited_at = row.visited_at
        if visited_at.tzinfo is None:
            visited_at = visited_at.replace(tzinfo=timezone.utc)
        visit_times[row.visitor].append(visited_at)
        if row.event in _TELEGRAM_EVENTS and visited_at <= mature_until:
            mature_arrivals[row.visitor] = min(mature_arrivals.get(row.visitor, visited_at), visited_at)
        if row.day < since:
            continue
        if row.event in {"session_view", "telegram_session"}:
            times = viewers[row.subject]
            times[row.visitor] = min(times.get(row.visitor, row.visited_at), row.visited_at)
        elif row.event == "scorecard_view":
            scorecard[row.visitor].add(row.day)
        if row.event in _TELEGRAM_EVENTS:
            telegram_landings += 1
            arrivals[row.visitor].append(row.visited_at)
            arrival_browsers[row.event].add(row.visitor)
        if row.event in {"evidence_view", "scorecard_view"}:
            followups[row.visitor].append((row.event, row.visited_at))
    followed = defaultdict(set)
    for visitor, timestamps in arrivals.items():
        for event, visited_at in followups[visitor]:
            if any(timedelta(0) < visited_at - start <= timedelta(minutes=30) for start in timestamps):
                followed[event].add(visitor)
    returned = sum(
        any(start.date() < when.date() and when <= start + _RETURN_WINDOW for when in visit_times[visitor])
        for visitor, start in mature_arrivals.items()
    )
    pairs = list(zip(slots, slots[1:]))
    return {
        "since_utc": since, "session_pairs": len(pairs),
        "eligible_session_browser_pairs": sum(len(viewers[a]) for a, _ in pairs),
        "next_session_browser_pairs": sum(
            visitor in viewers[b] and when < viewers[b][visitor]
            for a, b in pairs for visitor, when in viewers[a].items()
        ),
        "telegram_evidence_browsers": len(arrival_browsers["telegram_evidence"]),
        "telegram_session_browsers": len(arrival_browsers["telegram_session"]),
        "telegram_digest_browsers": len(arrival_browsers["telegram_digest"]),
        "telegram_arrival_browsers": len(arrivals),
        "telegram_landings": telegram_landings,
        "telegram_mature_7d_cohort_browsers": len(mature_arrivals),
        "telegram_return_within_7d_browsers": returned,
        "telegram_return_within_7d_pct": round(100 * returned / len(mature_arrivals), 1) if mature_arrivals else None,
        "telegram_followup_evidence_browsers": len(followed["evidence_view"]),
        "telegram_followup_scorecard_browsers": len(followed["scorecard_view"]),
        "scorecard_browsers": len(scorecard),
        "scorecard_return_browsers": sum(len(dates) > 1 for dates in scorecard.values()),
    }
