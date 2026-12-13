from __future__ import annotations

import asyncio
import logging
from html import escape
from math import isfinite
from datetime import datetime, timedelta, timezone
from urllib.parse import quote

import httpx

from app.config import settings
from app.models.schemas import (
    AlertHistoryItem,
    LiqProximityRow,
    MarketWatchAsset,
    LiquidationZone,
    StrategyInference,
    WhaleAlert,
)
from app.services.brief_schedule import current_brief_slot, due_market_brief_slot
from app.services.brief_sessions import published_session_brief, session_change_line
from app.services.brief_telegram import brief_send_key, format_market_brief_telegram
from app.services.store import store
from app.services.whale_alert_selection import WINDOW_SECONDS, PositionPushPolicy
from app.services.telegram_log import append_telegram_log

logger = logging.getLogger(__name__)
_brief_publish_lock = asyncio.Lock()
_quiet_channel_lock = asyncio.Lock()
_position_policy = PositionPushPolicy()
_pilot_liq_bands: dict[tuple[str, str, str], int] = {}

# One-shot "big trade" floor (above normal whale-alert min).
BIG_TRADE_MIN_USD = 2_000_000.0
# Account value heuristic for "known big whale" framing.
BIG_WHALE_ACCOUNT_MIN_USD = 5_000_000.0
# Only Hyperliquid-provided liquidation prices are safe enough for Telegram.
LIQ_PROXIMITY_WATCH_PCT = 5.0
LIQ_PROXIMITY_DANGER_PCT = 2.0
LIQ_PROXIMITY_COOLDOWN = timedelta(hours=6)
PILOT_MAX_MARK_AGE = timedelta(minutes=3)
PILOT_MAX_POSITION_AGE = timedelta(minutes=10)


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _alert_detail_link(event_type: str, payload: dict | None) -> str | None:
    """Return a safe click-through link for the evidence behind a Telegram alert."""

    base = settings.public_app_url.strip().rstrip("/")
    if not base.startswith(("https://", "http://")):
        return None

    if event_type == "channel_digest":
        return f"{base}/alerts/digest/{quote((payload or {})['id'], safe='')}?from=telegram"
    if event_type == "whale_move_cluster":
        return f"{base}/whale-alerts?asset={quote(str((payload or {}).get('asset', '')))}"
    if event_type.startswith(("whale_move_", "big_trade_")):
        address = str((payload or {}).get("trader_address") or "").strip()
        if address:
            return f"{base}/traders/{address}"
        return f"{base}/whale-alerts"
    if event_type == "market_brief" and (payload or {}).get("slot_id"):
        return f"{base}/insights?session={quote(payload['slot_id'], safe='')}&from=telegram#session-brief"
    if event_type == "verified_liquidation":
        return f"{base}/liquidations#large-liquidations"
    if event_type in {"liq_proximity", "squeeze_risk", "liq_cluster_danger"}:
        return f"{base}/liquidations"
    return f"{base}/insights"


def _explorer_base(url: str) -> str | None:
    """Return an HTTP(S) explorer origin suitable for a Telegram link."""

    base = url.strip().rstrip("/")
    return base if base.startswith(("https://", "http://")) else None


def _alert_explorer_links(event_type: str, payload: dict | None) -> list[tuple[str, str]]:
    """Return public explorer links backed by the alert's actual evidence.

    Position-change alerts always retain a wallet link. Reconciled fill windows
    additionally expose their verified HyperCore transaction hashes.
    """

    data = payload or {}
    links: list[tuple[str, str]] = []
    tx_hash = str(data.get("tx_hash") or "").strip()
    if tx_hash:
        chain = str(
            data.get("chain") or data.get("source_chain") or "hypercore"
        ).strip().lower()
        if chain in {"hyperevm", "evm"}:
            base = _explorer_base(settings.hyperevm_explorer_url)
            label = "View HyperEVM tx"
        else:
            base = _explorer_base(settings.hypercore_explorer_url)
            label = "View HyperCore tx"
        if base:
            links.append((label, f"{base}/tx/{quote(tx_hash, safe='')}"))

    execution = data.get("execution")
    if isinstance(execution, dict) and execution.get("verified"):
        base = _explorer_base(settings.hypercore_explorer_url)
        hashes = execution.get("tx_hashes")
        if base and isinstance(hashes, list):
            valid_hashes = [str(item).strip() for item in hashes if str(item).strip()]
            for idx, verified_hash in enumerate(valid_hashes[:3], start=1):
                links.append(
                    (
                        f"View verified tx {idx}/{len(valid_hashes)}",
                        f"{base}/tx/{quote(verified_hash, safe='')}",
                    )
                )

    if event_type.startswith(("whale_move_", "big_trade_", "liq_proximity")):
        address = str(data.get("trader_address") or data.get("address") or "").strip()
        base = _explorer_base(settings.hypurrscan_url)
        if address and base:
            links.append(("View wallet", f"{base}/address/{quote(address, safe='')}"))
    return links


def _alert_explorer_link(event_type: str, payload: dict | None) -> tuple[str, str] | None:
    """Backward-compatible first explorer link for callers that only need one."""

    links = _alert_explorer_links(event_type, payload)
    return links[0] if links else None


async def _send_telegram_once(message: str) -> bool:
    if not settings.telegram_configured:
        return False
    url = f"https://api.telegram.org/bot{settings.telegram_bot_token}/sendMessage"
    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            response = await client.post(
                url,
                json={
                    "chat_id": settings.telegram_chat_id,
                    "text": message,
                    "parse_mode": "HTML",
                    "disable_web_page_preview": True,
                },
            )
            response.raise_for_status()
            return True
    except Exception as exc:
        logger.warning("Telegram send failed: %s", exc)
        return False


async def _send_telegram(message: str) -> bool:
    """Send with a bounded retry for transient Telegram/network failures."""

    attempts = max(1, settings.telegram_send_attempts)
    for attempt in range(1, attempts + 1):
        if await _send_telegram_once(message):
            return True
        if attempt < attempts:
            logger.warning("Telegram send attempt %d/%d failed; retrying", attempt, attempts)
            if settings.telegram_retry_delay_seconds > 0:
                await asyncio.sleep(settings.telegram_retry_delay_seconds)
    return False


def _record_alert(
    event_type: str,
    title: str,
    message: str,
    status: str,
    payload: dict | None = None,
    dedupe_key: str | None = None,
    evidence: tuple[str, str] | None = None,
) -> AlertHistoryItem:
    now = _utcnow()
    item = AlertHistoryItem(
        id=store.new_id("al"),
        digest_id=(payload or {}).get("id") if event_type == "channel_digest" else None,
        channel="telegram",
        event_type=event_type,
        title=title,
        message=message,
        status=status,
        created_at=now,
        sent_at=now if status == "sent" else None,
    )
    store.persist_alert(item, payload, dedupe_key, evidence=evidence)
    with store._lock:
        store.alerts.insert(0, item)
        store.alerts = store.alerts[:100]
        store.last_alert_at = now
    store.refresh_dashboard()
    return item


def _delivery_dedupe_key(event_type: str, payload: dict | None) -> str | None:
    """Stable source-event key for deliveries that must never be sent twice."""

    body = payload or {}
    source_id = str(body.get("id") or "").strip()
    if source_id and event_type in {"channel_digest", "verified_liquidation", "liq_cluster_danger"}:
        return f"{event_type}:{source_id}"
    if source_id.startswith("batch-") and body.get("grouped_event_ids") and event_type.startswith(("whale_move_", "big_trade_")):
        return f"position_batch:{source_id}"
    if event_type.startswith(("whale_move_", "big_trade_", "liq_proximity", "squeeze_risk")) and source_id:
        return f"{event_type}:{source_id}"
    if event_type == "market_brief":
        snapshot_hash = str(body.get("snapshot_hash") or "").strip()
        slot_id = str(body.get("slot_id") or "").strip()
        if snapshot_hash and slot_id:
            return f"market_brief:{slot_id}:{snapshot_hash}"
    if event_type == "market_consensus":
        mood = str(body.get("mood") or "").strip()
        if mood:
            return f"market_consensus:{mood}"
    return None


def _is_recent_duplicate(
    event_type: str,
    title: str,
    message: str,
    max_age_seconds: int = 3600,
) -> bool:
    cutoff = _utcnow() - timedelta(seconds=max_age_seconds)
    for existing in store.alerts:
        created_at = existing.created_at
        if isinstance(created_at, datetime) and created_at.tzinfo is None:
            created_at = created_at.replace(tzinfo=timezone.utc)
        try:
            if created_at < cutoff:
                break
        except TypeError:
            continue
        if (
            existing.event_type == event_type
            and existing.title == title
            and existing.message == message
            and existing.status in {"sent", "queued"}
        ):
            return True
    return False


def _has_recent_event_title(
    event_type: str,
    title: str,
    *,
    window: timedelta,
) -> bool:
    """Stable-key cooldown even when live distance text changes."""
    cutoff = _utcnow() - window
    for existing in store.alerts:
        created_at = existing.created_at
        if isinstance(created_at, datetime) and created_at.tzinfo is None:
            created_at = created_at.replace(tzinfo=timezone.utc)
        try:
            if created_at < cutoff:
                break
        except TypeError:
            continue
        if (
            existing.event_type == event_type
            and existing.title == title
            and existing.status in {"sent", "queued"}
        ):
            return True
    return False


def _is_rate_limited(max_per_hour: int) -> bool:
    """Global hourly cap across every Telegram alert."""
    if max_per_hour <= 0:
        return False
    return _count_recent_alerts() >= max_per_hour


def _count_recent_alerts(
    *,
    event_prefixes: tuple[str, ...] | None = None,
    window: timedelta = timedelta(hours=1),
) -> int:
    cutoff = _utcnow() - window
    recent = 0
    for existing in store.alerts:
        created_at = existing.created_at
        if isinstance(created_at, datetime) and created_at.tzinfo is None:
            created_at = created_at.replace(tzinfo=timezone.utc)
        try:
            if created_at < cutoff:
                break
        except TypeError:
            continue
        if existing.status not in {"sent", "queued"}:
            continue
        if event_prefixes is not None and not any(
            existing.event_type == p or existing.event_type.startswith(p)
            for p in event_prefixes
        ):
            continue
        recent += 1
    return recent


def _limit_key_for_event(event_type: str) -> str:
    if event_type.startswith("big_trade"):
        return "big_trade"
    if event_type.startswith("whale_move"):
        return "whale_move"
    if event_type == "market_consensus":
        return "consensus"
    if event_type == "market_brief":
        return "market_brief"
    if event_type == "squeeze_risk":
        return "squeeze"
    if event_type in {"channel_digest", "verified_liquidation", "liq_cluster_danger", "liq_proximity", "market_acceleration"}:
        return event_type
    if event_type == "strategy_inference":
        return "style"
    return "other"


def _type_limit(limit_key: str) -> int:
    mapping = {
        "big_trade": settings.alert_limit_big_trade_per_hour,
        "whale_move": settings.alert_limit_whale_move_per_hour,
        "consensus": settings.alert_limit_consensus_per_hour,
        "market_brief": settings.alert_limit_market_brief_per_hour,
        "squeeze": settings.alert_limit_squeeze_per_hour,
        "liq_proximity": settings.alert_limit_liq_proximity_per_hour,
        "style": settings.alert_limit_style_per_hour,
        "market_acceleration": 1,
        "channel_digest": 1,
        "verified_liquidation": 2,
        "liq_cluster_danger": 1,
    }
    return mapping.get(limit_key, settings.alert_max_per_hour)


def _type_prefixes(limit_key: str) -> tuple[str, ...]:
    mapping = {
        "big_trade": ("big_trade",),
        "whale_move": ("whale_move",),
        "consensus": ("market_consensus",),
        "market_brief": ("market_brief",),
        "squeeze": ("squeeze_risk",),
        "liq_proximity": ("liq_proximity",),
        "style": ("strategy_inference",),
    }
    return mapping.get(limit_key, (limit_key,))


def _is_type_rate_limited(event_type: str) -> bool:
    """Tighter caps on noisier streams (big_trade > whale_move > consensus)."""
    key = _limit_key_for_event(event_type)
    limit = _type_limit(key)
    if limit <= 0:
        return True
    return _count_recent_alerts(event_prefixes=_type_prefixes(key)) >= limit


def _format_usd_short(value: float) -> str:
    abs_v = abs(value)
    if abs_v >= 1_000_000_000:
        return f"${abs_v / 1_000_000_000:.2f}B"
    if abs_v >= 1_000_000:
        return f"${abs_v / 1_000_000:.1f}M"
    if abs_v >= 1_000:
        return f"${abs_v / 1_000:.0f}K"
    return f"${abs_v:.0f}"


def _ordinal(n: int) -> str:
    if 10 <= (n % 100) <= 20:
        suffix = "th"
    else:
        suffix = {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th")
    return f"{n}{suffix}"


def _format_price(value: float | None) -> str | None:
    if value is None:
        return None
    if value >= 1000:
        return f"${value:,.0f}"
    if value >= 1:
        return f"${value:,.2f}"
    return f"${value:.4f}"


def _short_addr(address: str) -> str:
    if len(address) < 12:
        return address
    return f"{address[:6]}…{address[-4:]}"


def _trader_for(alert: WhaleAlert):
    needle = alert.trader_address.lower()
    for t in store.traders:
        if t.address.lower() == needle:
            return t
    return None


def _is_known_big_whale(alert: WhaleAlert) -> bool:
    """Large tracked account / smart-money style whale (not just size)."""
    trader = _trader_for(alert)
    if trader and trader.account_value_usd >= BIG_WHALE_ACCOUNT_MIN_USD:
        return True
    try:
        from app.services.ranking import select_smart_money_ranks

        smart = {r.address.lower() for r in select_smart_money_ranks()}
        if alert.trader_address.lower() in smart:
            return True
    except Exception:
        pass
    return False


def classify_position_alert(alert: WhaleAlert) -> str | None:
    """Split position events into whale-move vs one-shot big trade.

    Returns: 'big_whale_move' | 'big_trade' | None (skip).
    """
    size = max(alert.size_usd, abs(alert.size_delta_usd or 0),
               alert.size_usd - (alert.size_delta_usd or 0) if alert.position_change == "reduce" else 0)
    if size < settings.alert_min_size_usd:
        return None
    if _alert_is_stale(alert, max_age_minutes=90):
        return None
    if _is_known_big_whale(alert):
        return "big_whale_move"
    if size >= BIG_TRADE_MIN_USD:
        return "big_trade"
    # Mid-size tracked move without big-whale identity → still a trade pulse.
    if size >= settings.alert_min_size_usd * 2:
        return "big_trade"
    return None


def _enrich_alert_for_send(alert: WhaleAlert) -> WhaleAlert:
    from app.collectors.whales import _latest_mark_price
    from app.services.store import _position_roi

    updates: dict = {}
    mark = alert.mark_price
    if mark is None:
        mark = _latest_mark_price(alert.asset)
        if mark is not None:
            updates["mark_price"] = mark
    if (
        alert.entry_price
        and mark is not None
        and (alert.roi_pct is None or alert.unrealized_pnl_usd is None)
    ):
        roi_pct, upnl = _position_roi(
            side=alert.side,
            entry_price=alert.entry_price,
            mark_price=mark,
            size_usd=alert.size_usd,
            leverage=alert.leverage,
        )
        if alert.roi_pct is None and roi_pct is not None:
            updates["roi_pct"] = roi_pct
        if alert.unrealized_pnl_usd is None and upnl is not None:
            updates["unrealized_pnl_usd"] = upnl
    if alert.whale_long_pct is None and store.whale_summary:
        asset_summary = store.whale_summary.by_asset.get(alert.asset)
        if asset_summary:
            updates["whale_long_pct"] = asset_summary.long_pct
    return alert.model_copy(update=updates) if updates else alert


def _alert_is_stale(alert: WhaleAlert, max_age_minutes: int = 45) -> bool:
    ts = alert.timestamp
    if isinstance(ts, datetime) and ts.tzinfo is None:
        ts = ts.replace(tzinfo=timezone.utc)
    try:
        return (_utcnow() - ts) > timedelta(minutes=max_age_minutes)
    except TypeError:
        return False


CONSENSUS_TOP_N = 3


def _top_assets_by_volume(n: int = CONSENSUS_TOP_N) -> list[str]:
    """Top-N coins by HL 24h notional volume (usually BTC/ETH/SOL)."""
    ticks = store.market_ticks or {}
    rows: list[tuple[str, float]] = []
    for asset, tick in ticks.items():
        try:
            vol = float(tick.get("day_volume_usd") or 0.0)
        except (TypeError, ValueError):
            continue
        if vol > 0:
            rows.append((str(asset), vol))
    rows.sort(key=lambda item: item[1], reverse=True)
    return [asset for asset, _ in rows[:n]]


def _asset_whale_share_line(asset: str, long_pct: float) -> str:
    """Retail-friendly: this coin's tracked-whale long/short $ share."""
    short_pct = max(0.0, 100.0 - long_pct)
    if long_pct >= 55:
        return f"Tracked {asset} whales: {long_pct:.0f}% long / {short_pct:.0f}% short"
    if long_pct <= 45:
        return f"Tracked {asset} whales: {short_pct:.0f}% short / {long_pct:.0f}% long"
    return f"Tracked {asset} whales: mixed ({long_pct:.0f}% long / {short_pct:.0f}% short)"


def _whale_book_share_line(long_pct: float, net_txt: str) -> str:
    """Lead with the dominant side so FEAR/BEARISH don't open on % long."""
    short_pct = 100.0 - long_pct
    if long_pct >= 55:
        return f"Whales {long_pct:.0f}% long / {short_pct:.0f}% short ({net_txt})"
    if long_pct <= 45:
        return f"Whales {short_pct:.0f}% short / {long_pct:.0f}% long ({net_txt})"
    return (
        f"Whales roughly balanced "
        f"({long_pct:.0f}% long / {short_pct:.0f}% short, {net_txt})"
    )


def compute_market_consensus() -> tuple[str, str, float] | None:
    """Return (mood_label, reason_line, long_pct) or None if no book.

    Simplest market-mood read: whale long/short share inside the top-3
    coins by HL 24h volume (usually BTC/ETH/SOL). Funding is intentionally
    excluded here — extreme funding is its own callout (BL-11).
    Moods: EXTREME BULLISH | BULLISH | NEUTRAL | BEARISH | EXTREME BEARISH
    """
    summary = store.whale_summary
    if not summary or summary.with_positions <= 0:
        return None

    top_assets = _top_assets_by_volume()
    long_usd = 0.0
    short_usd = 0.0
    used: list[str] = []
    for asset in top_assets:
        asset_summary = summary.by_asset.get(asset)
        if not asset_summary:
            continue
        long_usd += asset_summary.long_notional_usd
        short_usd += asset_summary.short_notional_usd
        used.append(asset)

    if used and (long_usd + short_usd) > 0:
        scope = f"Top3 by volume ({'/'.join(used)})"
        long_pct = long_usd / (long_usd + short_usd) * 100.0
        net = long_usd - short_usd
    else:
        # No live volume data yet — fall back to the whole tracked book.
        scope = "Whole whale book"
        long_pct = float(summary.long_pct)
        net = summary.net_notional_usd

    net_txt = f"{'+' if net >= 0 else '-'}{_format_usd_short(abs(net))} net"
    book = _whale_book_share_line(long_pct, net_txt)

    if long_pct >= 72:
        mood = "EXTREME BULLISH"
    elif long_pct >= 58:
        mood = "BULLISH"
    elif long_pct <= 28:
        mood = "EXTREME BEARISH"
    elif long_pct <= 42:
        mood = "BEARISH"
    else:
        mood = "NEUTRAL"

    reason = f"{scope}: {book}"
    return mood, reason, long_pct


async def _dispatch(event_type: str, title: str, lines: list[str], payload: dict | None) -> AlertHistoryItem | None:
    if not settings.alerts_enabled:
        return None
    if event_type != "channel_digest" and _is_rate_limited(settings.alert_max_per_hour):
        return None
    if _is_type_rate_limited(event_type):
        return None
    dedupe_key = _delivery_dedupe_key(event_type, payload)
    if dedupe_key and store.sent_alert_exists(dedupe_key):
        logger.info("Skipping already delivered Telegram event %s", dedupe_key)
        return None

    full_lines = list(lines)
    exact_evidence = event_type.startswith(("whale_move_", "big_trade_")) or event_type in {
        "liq_proximity", "market_acceleration", "verified_liquidation", "liq_cluster_danger",
    }
    detail_link = _alert_detail_link(event_type, payload)
    exact_only = settings.telegram_digest_pilot_enabled and exact_evidence and bool(detail_link)
    if detail_link and not exact_only:
        label = "Read the session recap" if event_type == "channel_digest" else "Open details"
        full_lines.append(f'<a href="{escape(detail_link, quote=True)}">{label}</a>')
    if not exact_only:
        for label, url in _alert_explorer_links(event_type, payload):
            full_lines.append(f'<a href="{escape(url, quote=True)}">{label}</a>')
    message = "\n".join(full_lines)
    plain = message.replace("<b>", "").replace("</b>", "")
    if not dedupe_key and _is_recent_duplicate(event_type, title, plain):
        return None
    evidence = None
    if event_type != "channel_digest":
        from app.services.evidence import envelope, save
        from app.db import SessionLocal
        evidence = envelope("alert", {"trigger": payload or {}},
                            {"event_type": event_type, "title": title, "message": plain})
        with SessionLocal() as db:
            key = save(db, evidence)
            db.commit()
        payload = {**(payload or {}), "evidence_id": key}
        if exact_evidence and settings.public_app_url.startswith(("https://", "http://")):
            evidence_url = f"{settings.public_app_url.rstrip('/')}/evidence/{key}?from=telegram"
            message += f'\n<a href="{escape(evidence_url, quote=True)}">View alert evidence</a>'
    sent = await _send_telegram(message)
    status = "sent" if sent else ("queued" if not settings.telegram_configured else "failed")
    append_telegram_log(
        event_type=event_type,
        title=title,
        message_html=message,
        message_plain=plain,
        status=status,
    )
    if dedupe_key:
        previous_failure = store.latest_failed_alert(dedupe_key)
        if previous_failure is not None:
            return store.update_alert_delivery(
                previous_failure,
                message=plain,
                status=status,
                payload=payload,
            )
    return _record_alert(event_type, title, plain, status, payload, dedupe_key, evidence=evidence)


async def send_market_brief_alert() -> AlertHistoryItem | None:
    async with _brief_publish_lock:
        return await _send_session_brief()


async def _send_session_brief() -> AlertHistoryItem | None:
    """Desk Market Brief → Telegram, twice a day (Asia 09:00 + US 09:00).

    Insights on the website stay live. Telegram only fires inside a 90-minute
    window after each slot, once per slot. Reuses the Brief already built in
    the inference cycle (no extra LLM call here).
    """
    if not settings.alerts_enabled:
        return None
    slot = due_market_brief_slot(
        last_slot_id=getattr(store, "last_brief_telegram_slot", None),
    )
    if slot is None:
        return None
    if settings.telegram_priority_pilot_enabled and settings.telegram_priority_brief_session not in {"both", slot.key}:
        return None
    brief = await asyncio.to_thread(published_session_brief, slot.slot_id)
    if brief is None:
        return None

    send_key = brief_send_key(brief)
    dedupe_key = _delivery_dedupe_key("market_brief", {"snapshot_hash": send_key, "slot_id": slot.slot_id})
    if dedupe_key and await asyncio.to_thread(store.sent_alert_exists, dedupe_key):
        return None
    title, lines = format_market_brief_telegram(brief)
    if lines:
        lines.insert(1, f"Desk · {slot.label}")
        lines.insert(2, await asyncio.to_thread(session_change_line, slot.slot_id))
    item = await _dispatch(
        "market_brief",
        title,
        lines,
        {
            "snapshot_hash": send_key,
            "parent_evidence_id": brief.evidence_id,
            "slot_id": slot.slot_id,
            "slot_label": slot.label,
            "stance": brief.stance.value if hasattr(brief.stance, "value") else str(brief.stance),
            "source": brief.source,
            "provider": brief.provider,
            "asset": brief.asset,
        },
    )
    if item and item.status in {"sent", "queued"}:
        store.last_brief_telegram_slot = slot.slot_id
        if send_key:
            store.last_brief_telegram_hash = send_key
    return item


async def send_market_consensus_alert() -> AlertHistoryItem | None:
    """Market-wide mood pulse — fires only when the mood label changes."""
    computed = compute_market_consensus()
    if not computed:
        return None
    mood, reason, long_pct = computed
    if mood == "NEUTRAL":
        return None

    # Same mood as the last sent pulse carries no new information.
    if getattr(store, "last_consensus_label", None) == mood:
        return None
    now = _utcnow()

    title = f"CONSENSUS · {mood}"
    lines = [
        f"<b>{title}</b>",
        reason,
        f"Coverage: {store.whale_summary.with_positions}/{store.whale_summary.tracked} whales positioned",
    ]
    item = await _dispatch(
        "market_consensus",
        title,
        lines,
        {"mood": mood, "long_pct": long_pct, "reason": reason},
    )
    if item and item.status in {"sent", "queued"}:
        store.last_consensus_label = mood
        store.last_consensus_at = now
    return item


def _whale_size_context_lines(alert: WhaleAlert) -> list[str]:
    """Wallet size rank vs track-record rank — two different ladders.

    Size = account value among every tracked whale (1st = biggest wallet).
    Track record = historical score among the 15 largest wallets, not a size
    rank or a rating for the position in this alert. A whale can be 8th
    largest and still 14th on the track-record board.
    """
    trader = _trader_for(alert)
    lines: list[str] = []

    if trader and trader.account_value_usd > 0:
        size_bits = [f"Wallet {_format_usd_short(trader.account_value_usd)}"]
        by_size = sorted(
            (t for t in store.traders if t.account_value_usd > 0),
            key=lambda t: t.account_value_usd,
            reverse=True,
        )
        for idx, row in enumerate(by_size, start=1):
            if row.address.lower() == alert.trader_address.lower():
                size_bits.append(
                    f"{_ordinal(idx)} largest of {len(by_size)} tracked"
                )
                break
        lines.append(" · ".join(size_bits))
    elif alert.size_usd > 0:
        lines.append(f"Position {_format_usd_short(alert.size_usd)}")

    try:
        from app.services.ranking import SMART_MONEY_SIZE, select_smart_money_ranks

        for row in select_smart_money_ranks():
            if row.address.lower() == alert.trader_address.lower():
                lines.append(
                    "Track record: "
                    f"{_ordinal(row.rank)} of {SMART_MONEY_SIZE} large wallets "
                    "(not a trade rating)"
                )
                break
    except Exception:
        pass

    return lines


def _execution_lines(alert: WhaleAlert) -> list[str]:
    """State why the alert fired without overstating snapshot evidence."""

    evidence = alert.execution
    if evidence and evidence.verified:
        action = {"increase": "added to", "reduce": "trimmed", "flip": "opened"}.get(
            alert.position_change, "opened" if alert.alert_type.value == "entry" else "closed")
        price = _format_price(evidence.price_low)
        high = _format_price(evidence.price_high)
        if price and high and high != price:
            price = f"{price}–{high}"
        line = (
            f"This move: verified {action} {alert.side.value.upper()} "
            f"{_format_usd_short(evidence.notional_usd)}"
        )
        if price:
            line = f"{line} @ {price}"
        lines = [line, f"{evidence.fill_count} fills · {len(evidence.tx_hashes)} tx linked"]
        if alert.grouped_event_ids:
            lines.append(f"Net quantity change, valued at latest snapshot: {_format_usd_short(abs(alert.size_delta_usd or 0))}")
        return lines

    if alert.size_delta_usd:
        direction = "up" if alert.size_delta_usd > 0 else "down"
        return [
            f"This move: {alert.side.value.upper()} position {direction} "
            f"{_format_usd_short(abs(alert.size_delta_usd))} in the snapshot"
            + (" · based on quantity change" if alert.position_change in {"increase", "reduce"} else ""),
            "No confirmed fill price — check the wallet before acting.",
        ]
    return ["This move: position snapshot changed — fills not verified."]


def _position_summary_lines(alert: WhaleAlert) -> list[str]:
    """Separate the current total position from the trigger that caused the alert."""

    if alert.position_change == "close":
        return ["Total position: closed in the snapshot"]
    lines = [
        f"Total position: {alert.side.value.upper()} "
        f"{_format_usd_short(alert.size_usd)} · {alert.leverage:.0f}x"
    ]
    if alert.grouped_event_ids or alert.position_observed_at:
        observed = alert.position_observed_at or alert.timestamp
        observed = observed.replace(tzinfo=timezone.utc) if observed.tzinfo is None else observed.astimezone(timezone.utc)
        lines[0] += f" · as of {observed:%H:%M} UTC"
    position_average = _format_price(alert.entry_price)
    if position_average:
        lines.append(f"Position avg entry: {position_average} (not this fill price)")
    return lines


def _prior_reduction_lines(alert: WhaleAlert) -> list[str]:
    prior = alert.prior_reduction
    if not prior:
        return []
    execution = prior.execution
    low, high = _format_price(execution.price_low), _format_price(execution.price_high)
    price = f" @ {low}" if low else ""
    if low and high and high != low:
        price += f"–{high}"
    return [
        f"Earlier trim · {prior.observed_at:%H:%M} UTC: verified fills "
        f"{_format_usd_short(execution.notional_usd)}{price} · "
        f"{prior.previous_quantity:g} → {prior.current_quantity:g} {alert.asset}",
    ]


def _position_action(alert: WhaleAlert) -> str:
    return {"entry": "OPENED", "increase": "POSITION UP", "reduce": "TRIMMED",
            "close": "CLOSED", "flip": "FLIPPED TO"}.get(
        alert.position_change, "POSITION UP" if alert.alert_type.value == "entry" else "POSITION DOWN")


def _trigger_lines(alert: WhaleAlert) -> list[str]:
    if not alert.position_change:
        return []
    reason = {
        "entry": "new tracked position", "increase": "position quantity increased",
        "reduce": "position quantity decreased", "close": "position closed in the latest wallet snapshot",
        "flip": f"position flipped from {alert.previous_side.value.upper() if alert.previous_side else 'the prior side'}",
    }[alert.position_change]
    floor = _format_usd_short(alert.trigger_floor_usd) if alert.trigger_floor_usd else None
    if alert.grouped_event_ids and alert.previous_quantity and alert.current_quantity is not None:
        percent = abs(alert.current_quantity / alert.previous_quantity - 1) * 100
        reason += f" {percent:.1f}% · {len(alert.grouped_event_ids)} snapshots in a 5m window"
    return [f"Why now: {reason}" + (f" · {floor} threshold" if floor else "")]


def format_whale_move_lines(alert: WhaleAlert) -> tuple[str, list[str]]:
    """Title + HTML body lines for a whale-move Telegram."""
    action = _position_action(alert)
    side = alert.side.value.upper()
    title = f"WHALE MOVE · {side} {action} {alert.asset}"

    bits: list[str] = []
    if alert.whale_long_pct is not None:
        bits.append(_asset_whale_share_line(alert.asset, alert.whale_long_pct))
    if alert.roi_pct is not None:
        bits.append(f"this pos ROI {alert.roi_pct:+.1f}%")
    elif alert.unrealized_pnl_usd is not None:
        sign = "+" if alert.unrealized_pnl_usd >= 0 else "-"
        bits.append(f"this pos uPnL {sign}{_format_usd_short(abs(alert.unrealized_pnl_usd))}")

    lines = [f"<b>{title}</b>", *_trigger_lines(alert), escape(alert.trader_alias)]
    lines.extend(_execution_lines(alert))
    lines.extend(_position_summary_lines(alert))
    lines.extend(_prior_reduction_lines(alert))
    lines.extend(_whale_size_context_lines(alert))
    if bits:
        lines.append(" · ".join(bits))
    lines.append(_short_addr(alert.trader_address))
    return title, lines


async def send_big_whale_move(alert: WhaleAlert) -> AlertHistoryItem | None:
    """Known large account position move — short and directional."""
    if alert.confidence_score < settings.alert_min_confidence:
        return None
    alert = _enrich_alert_for_send(alert)
    title, lines = format_whale_move_lines(alert)
    return await _dispatch(
        f"whale_move_{alert.alert_type.value}",
        title,
        lines,
        alert.model_dump(mode="json"),
    )


async def send_big_trade(alert: WhaleAlert) -> AlertHistoryItem | None:
    """Large position change, with execution evidence when available."""
    alert = _enrich_alert_for_send(alert)
    side = alert.side.value.upper()
    action = _position_action(alert)
    title = f"BIG TRADE · {side} {action} {alert.asset}"

    lines = [
        f"<b>{title}</b>",
        *_trigger_lines(alert),
        *_execution_lines(alert),
        *_position_summary_lines(alert),
        *_prior_reduction_lines(alert),
        f"Wallet {_short_addr(alert.trader_address)}",
    ]
    if alert.whale_long_pct is not None:
        lines.append(_asset_whale_share_line(alert.asset, alert.whale_long_pct))

    return await _dispatch(
        f"big_trade_{alert.alert_type.value}",
        title,
        lines,
        alert.model_dump(mode="json"),
    )


# Backward-compatible name used by older call sites / tests.
async def send_whale_alert(alert: WhaleAlert) -> AlertHistoryItem | None:
    kind = classify_position_alert(alert)
    if kind == "big_whale_move":
        return await send_big_whale_move(alert)
    if kind == "big_trade":
        return await send_big_trade(alert)
    return None


def select_liq_proximity_alert(
    rows: list[LiqProximityRow] | None = None,
) -> LiqProximityRow | None:
    """Closest actionable tracked-whale risk using an actual HL liq price."""
    if rows is None:
        from app.services.liq_proximity import list_liq_proximity

        rows = list_liq_proximity(limit=25)
    eligible = [
        row
        for row in rows
        if row.source == "liquidationPx"
        and 0 < row.distance_pct <= LIQ_PROXIMITY_WATCH_PCT
        and row.size_usd >= settings.alert_min_size_usd
    ]
    if not eligible:
        return None
    return min(eligible, key=lambda row: (row.distance_pct, -row.size_usd))


def format_liq_proximity_lines(row: LiqProximityRow) -> tuple[str, list[str]]:
    """Retail-readable tracked-whale liquidation warning."""
    danger = row.distance_pct <= LIQ_PROXIMITY_DANGER_PCT
    level = "DANGER" if danger else "WATCH"
    side = row.side.value.upper()
    title = f"LIQ {level} · {row.asset} {side} · {_short_addr(row.trader_address)}"
    move = "falls" if row.side.value == "long" else "rises"
    pressure = "forced selling" if row.side.value == "long" else "forced buying"
    lines = [
        f"<b>{title}</b>",
        f"{escape(row.trader_alias)} · {_format_usd_short(row.size_usd)} {side} position",
        (
            f"Mark {_format_price(row.mark_price)} · liq {_format_price(row.liquidation_px)} "
            f"· {row.distance_pct:.1f}% away"
        ),
        f"Watch {pressure} if {row.asset} {move} toward the liq price.",
    ]
    return title, lines


async def send_liq_proximity_alert(
    rows: list[LiqProximityRow] | None = None,
) -> AlertHistoryItem | None:
    if rows is None:
        from app.services.liq_proximity import list_liq_proximity

        positions = store.whale_positions
        if settings.telegram_priority_pilot_enabled:
            assets = settings.telegram_pilot_assets
            positions = [position for position in positions if position.asset in assets]
            tracked = {(p.trader_address, p.asset, p.side.value) for p in positions}
            for key in _pilot_liq_bands.keys() - tracked:
                _pilot_liq_bands.pop(key)
        limit = max(25, len(positions)) if settings.telegram_priority_pilot_enabled else 25
        rows = list_liq_proximity(positions=positions, limit=limit)
    now = _utcnow()
    remaining = list(rows)
    if settings.telegram_priority_pilot_enabled:
        remaining = [
            row for row in remaining
            if row.asset in settings.telegram_pilot_assets
            and _fresh_observation(store.whale_observed_at.get(row.trader_address.lower()), now, PILOT_MAX_POSITION_AGE)
            and _fresh_observation(
                store.market_ticks.get(row.asset, {}).get("updated_at"), now, PILOT_MAX_MARK_AGE,
            )
        ]
        eligible = []
        for row in remaining:
            if row.source != "liquidationPx":
                continue
            key = (row.trader_address, row.asset, row.side.value)
            band = _pilot_liq_band(row.distance_pct)
            previous = _pilot_liq_bands.get(key, 0)
            if band < previous:
                if band == 0:
                    _pilot_liq_bands.pop(key, None)
                else:
                    _pilot_liq_bands[key] = band
            elif band > previous:
                eligible.append(row)
        remaining = eligible
    while remaining:
        row = select_liq_proximity_alert(remaining)
        if row is None:
            return None
        remaining.remove(row)
        title, lines = format_liq_proximity_lines(row)
        # WATCH and DANGER have different titles, so worsening into the <=2%
        # band can alert immediately. A cooled-down closest wallet must not
        # starve the next eligible wallet for the whole six-hour window.
        if _has_recent_event_title(
            "liq_proximity",
            title,
            window=LIQ_PROXIMITY_COOLDOWN,
        ):
            continue
        payload = row.model_dump(mode="json")
        if settings.telegram_priority_pilot_enabled:
            mark_at = store.market_ticks[row.asset]["updated_at"]
            lines.append(f"Mark observed {_observation_label(mark_at)}")
            payload["observed_at"] = mark_at.isoformat()
        item = await _dispatch("liq_proximity", title, lines, payload)
        if item and settings.telegram_priority_pilot_enabled and item.status != "failed":
            _pilot_liq_bands[(row.trader_address, row.asset, row.side.value)] = _pilot_liq_band(row.distance_pct)
        return item
    return None


async def send_squeeze_alert(zone: LiquidationZone) -> AlertHistoryItem | None:
    if zone.size_usd < 100_000_000:
        return None
    title = f"SQUEEZE · {zone.asset}"
    lines = [
        f"<b>{title}</b>",
        f"{zone.side.value.upper()} liq cluster {_format_usd_short(zone.size_usd)} @ {_format_price(zone.price) or zone.price}",
        f"Distance {zone.distance_pct:+.1f}% · OI share {zone.open_interest_pct:.1f}%",
    ]
    return await _dispatch("squeeze_risk", title, lines, zone.model_dump(mode="json"))


async def send_inference_alert(item: StrategyInference) -> AlertHistoryItem | None:
    """Deprecated for default Telegram mix — kept for manual/API use."""
    if item.confidence < settings.alert_min_confidence:
        return None
    title = f"STYLE · {item.trader_alias}"
    lines = [
        f"<b>{title}</b>",
        f"{item.strategy} · {item.trading_style}",
        f"Risk {item.risk_profile} · {item.confidence:.0f}%",
    ]
    return await _dispatch(
        "strategy_inference",
        title,
        lines,
        item.model_dump(mode="json"),
    )


def _pilot_liq_band(distance_pct: float) -> int:
    if 0 < distance_pct <= LIQ_PROXIMITY_DANGER_PCT:
        return 2
    return int(0 < distance_pct <= LIQ_PROXIMITY_WATCH_PCT)


def _fresh_observation(observed: datetime | None, now: datetime, max_age: timedelta) -> bool:
    return isinstance(observed, datetime) and observed.tzinfo is not None and timedelta(0) <= now - observed <= max_age


def _observation_label(when: datetime) -> str:
    return when.astimezone(timezone.utc).strftime("%d %b %H:%M UTC")


def market_acceleration_direction(row: MarketWatchAsset, now: datetime) -> str | None:
    price = row.price_change_1h_pct
    oi = row.open_interest_change_1h_pct
    funding = row.funding_rate
    change = row.funding_change_1h
    if row.baseline_at is None or not _fresh_observation(row.observed_at, now, PILOT_MAX_MARK_AGE):
        return None
    if price is None or oi is None or funding is None or change is None:
        return None
    if not all(isfinite(value) for value in (price, oi, funding, change)) or oi < 3:
        return None
    if price >= 1 and funding > 0 and change >= 0.00001:
        return "UP"
    if price <= -1 and funding < 0 and change <= -0.00001:
        return "DOWN"
    return None


async def send_market_acceleration_alert() -> AlertHistoryItem | None:
    from app.services.market_pulse import market_watch

    now = _utcnow()
    rows = await asyncio.to_thread(market_watch, now=now)
    for row in rows:
        if row.asset not in settings.telegram_pilot_assets:
            continue
        direction = market_acceleration_direction(row, now)
        if direction is None:
            continue
        title = f"PRICE & POSITIONING · {row.asset} {direction}"
        if _has_recent_event_title("market_acceleration", title, window=LIQ_PROXIMITY_COOLDOWN):
            continue
        lines = [
            f"<b>{title}</b>",
            f"Mark {row.price_change_1h_pct:+.2f}% to {_format_price(row.mark_price)}",
            f"Open interest {row.open_interest_change_1h_pct:+.2f}% by contracts",
            f"Hourly funding {row.funding_rate:+.4%} ({row.funding_change_1h * 100:+.4f} percentage points)",
            f"Observed {_observation_label(row.baseline_at)} to {_observation_label(row.observed_at)}",
        ]
        return await _dispatch("market_acceleration", title, lines, row.model_dump(mode="json"))
    return None


def _pilot_whale_groups(
    moves: list[WhaleAlert], trades: list[WhaleAlert], now: datetime,
) -> tuple[list[WhaleAlert], list[WhaleAlert], dict[tuple[str, str, int], list[tuple[WhaleAlert, str]]]]:
    """Hold same-direction additions to the end of their five-minute window."""
    solos = {"whale_move": [], "big_trade": []}
    groups = {}
    current_window = int(now.timestamp()) // WINDOW_SECONDS
    for kind, alerts in (("whale_move", moves), ("big_trade", trades)):
        for alert in alerts:
            if alert.position_change not in {"entry", "increase", "flip"}:
                solos[kind].append(alert)
                continue
            observed = alert.timestamp
            if observed.tzinfo is None:
                observed = observed.replace(tzinfo=timezone.utc)
            window = int(observed.timestamp()) // WINDOW_SECONDS
            if window < current_window:
                groups.setdefault((alert.asset, alert.side.value, window), []).append((alert, kind))
    return solos["whale_move"], solos["big_trade"], groups


async def _send_pilot_whale_group(
    key: tuple[str, str, int], members: list[WhaleAlert],
) -> AlertHistoryItem | None:
    asset, side, window = key
    start = datetime.fromtimestamp(window * WINDOW_SECONDS, timezone.utc)
    end = start + timedelta(seconds=WINDOW_SECONDS)
    title = f"WHALE MOVES · {asset} {side.upper()} · {_observation_label(start)}"
    payload = {
        "id": f"{asset}:{side}:{window}",
        "asset": asset, "side": side,
        "window_start": start.isoformat(), "window_end": end.isoformat(),
        "moves": [alert.model_dump(mode="json") for alert in members],
    }
    lines = [
        f"<b>{title}</b>",
        f"{len(members)} tracked wallets opened, increased, or flipped to {side} in five minutes.",
    ]
    for alert in members[:4]:
        lines.extend([f"<b>{escape(alert.trader_alias)} · {_position_action(alert)}</b>",
                      *_trigger_lines(alert), *_execution_lines(alert), *_position_summary_lines(alert)])
    if len(members) > 4:
        lines.append(f"{len(members) - 4} additional wallets in the saved evidence.")
    return await _dispatch("whale_move_cluster", title, lines, payload)


async def _bundle_pilot_whale_moves(
    moves: list[WhaleAlert], trades: list[WhaleAlert], now: datetime,
) -> tuple[list[WhaleAlert], list[WhaleAlert], list[AlertHistoryItem]]:
    moves, trades, groups = _pilot_whale_groups(moves, trades, now)
    created = []
    for key, entries in groups.items():
        source_id = ":".join(map(str, key))
        if store.sent_alert_exists(f"whale_move_cluster:{source_id}"):
            continue
        if len({alert.trader_address.lower() for alert, _ in entries}) == 1:
            for alert, kind in entries:
                (moves if kind == "whale_move" else trades).append(alert)
            continue
        remaining = [
            (alert, kind) for alert, kind in entries
            if not store.sent_alert_exists(_delivery_dedupe_key(
                f"{kind}_{alert.alert_type.value}", alert.model_dump(mode="json"),
            ))
        ]
        by_wallet = {}
        for alert, _ in sorted(remaining, key=lambda entry: abs(entry[0].size_delta_usd or 0)):
            by_wallet[alert.trader_address.lower()] = alert
        if len(by_wallet) < 2:
            for alert, kind in remaining:
                (moves if kind == "whale_move" else trades).append(alert)
            continue
        if len(created) >= settings.alert_whale_move_per_cycle:
            continue
        members = sorted(by_wallet.values(), key=lambda alert: abs(alert.size_delta_usd or 0), reverse=True)
        item = await _send_pilot_whale_group(key, members)
        if item:
            created.append(item)
    return moves, trades, created


async def _quiet_channel_triggers(source: list[WhaleAlert], now: datetime) -> list[AlertHistoryItem]:
    from app.services.alert_digest import DIGEST_ASSETS, freeze_digest, fresh_liquidation_risks, verified_fills

    created = []
    async with _quiet_channel_lock:
        slot = current_brief_slot(now)
        digest = None
        if slot is not None and slot.key == settings.telegram_digest_session:
            digest = await asyncio.to_thread(freeze_digest, slot, now)
        if not settings.alerts_enabled or not settings.telegram_configured:
            return created

        # Keep risk and fills on the fast path. The recap has a separate once-per-slot key.
        from app.services.liquidation_outcomes import match_prior_warning

        fills = await asyncio.to_thread(verified_fills, now, max_age=timedelta(minutes=5))
        for fill in sorted(fills, key=lambda row: row["size_usd"], reverse=True):
            at = datetime.fromisoformat(fill["event_at"])
            if now - at < timedelta(seconds=15):
                continue
            members = fill.get("wallet_events") or [fill]
            if any(store.sent_alert_exists(f"verified_liquidation:{member['id']}") for member in members
                   if member.get("id") != fill["id"]):
                continue
            related = []
            for member in members:
                if linked := await asyncio.to_thread(match_prior_warning, member):
                    related.append(linked)
            distinct_warnings = {key for key, _ in related}
            prior_evidence = next(iter(distinct_warnings)) if len(distinct_warnings) == 1 else None
            relation = related[0][1] if len(members) == 1 and related else None
            asset, side = fill["asset"], fill["side"].upper()
            title = f"VERIFIED LIQUIDATION · {asset} {side}"
            if _has_recent_event_title("verified_liquidation", title, window=timedelta(minutes=10)):
                continue
            label = "Partial liquidation" if fill.get("partial") else "Full liquidation" if fill.get("partial") is False else "Liquidation"
            lines = [
                f"<b>{title}</b>",
                f"{label} · {_format_usd_short(fill['size_usd'])} filled at {_format_price(fill['price'])}",
                f"Observed {_observation_label(at)}",
            ]
            wallets = {member.get("wallet") for member in members}
            if len(wallets) > 1:
                lines.append(f"{len(wallets)} wallets in the same transaction")
            if fill.get("remaining_quantity") is not None:
                lines.append(f"Remaining at this event: {fill['remaining_quantity']:,.5g} {asset}")
            if prior_evidence:
                lines.append({
                    "original": "Follow-up to the earlier risk warning.",
                    "reentered": "Earlier position closed. A reopened position was liquidated.",
                }.get(relation, "A wallet appeared in the earlier warning. Position continuity is unconfirmed."))
                origin = _explorer_base(settings.public_app_url)
                if origin:
                    prior = f"{origin}/evidence/{prior_evidence}?from=telegram"
                    lines.append(f'<a href="{escape(prior, quote=True)}">View the earlier warning</a>')
            payload = {**fill, "warning_evidence_id": prior_evidence, "position_relation": relation}
            if item := await _dispatch("verified_liquidation", title, lines, payload):
                created.append(item)
                break

        risks = fresh_liquidation_risks(now)
        for asset in DIGEST_ASSETS:
            for side in ("long", "short"):
                members = {row.trader_address: row for row in risks
                           if row.asset == asset and row.side.value == side
                           and row.distance_pct <= LIQ_PROXIMITY_DANGER_PCT}
                total = sum(row.size_usd for row in members.values())
                title = f"LIQ DANGER · {asset} {side.upper()} CLUSTER"
                has_fill = any(fill["asset"] == asset and fill["side"] == side for fill in fills)
                if has_fill or len(members) < 2 or total < 10_000_000 or _has_recent_event_title(
                    "liq_cluster_danger", title, window=LIQ_PROXIMITY_COOLDOWN,
                ):
                    continue
                closest = min(members.values(), key=lambda row: row.distance_pct)
                low = min(row.liquidation_px for row in members.values())
                high = max(row.liquidation_px for row in members.values())
                payload = {
                    "id": f"{asset}:{side}:{int(now.timestamp()) // 21600}",
                    "asset": asset, "side": side, "size_usd": total,
                    "positions": [row.model_dump(mode="json") for row in members.values()],
                }
                lines = [
                    f"<b>{title}</b>",
                    f"{len(members)} tracked wallets · {_format_usd_short(total)} in open positions",
                    f"Mark {_format_price(closest.mark_price)} · liq {_format_price(low)}–{_format_price(high)}",
                    f"Closest position {closest.distance_pct:.1f}% away",
                ]
                if item := await _dispatch("liq_cluster_danger", title, lines, payload):
                    created.append(item)
                break

        for alert in sorted(source, key=lambda row: abs(row.size_delta_usd or 0), reverse=True):
            execution = alert.execution
            tick = store.market_ticks.get(alert.asset, {})
            market_oi = (tick.get("open_interest") or 0) * (tick.get("mark_price") or 0)
            if (alert.asset not in DIGEST_ASSETS or alert.position_change != "flip"
                    or not execution or not execution.verified or not execution.tx_hashes
                    or _alert_is_stale(alert, max_age_minutes=5)
                    or not _fresh_observation(tick.get("updated_at"), now, PILOT_MAX_MARK_AGE)
                    or not isfinite(market_oi) or market_oi <= 0
                    or execution.notional_usd < max(5_000_000, market_oi * 0.0025)):
                continue
            if item := await send_big_whale_move(alert):
                created.append(item)
                break

        if digest is not None and _alert_detail_link("channel_digest", {"id": digest.id}):
            title = f"SESSION RECAP · {digest.label}"
            previews = {}
            for entry in digest.items:
                previews.setdefault(entry.kind, entry.headline)
            headlines = list(previews.values())[:3]
            if len(headlines) < 3:
                other = [entry.headline for entry in digest.items if entry.headline not in headlines]
                headlines.extend(other[:3 - len(headlines)])
            lines = [f"<b>{title}</b>", *[f"• {escape(headline)}" for headline in headlines]]
            if item := await _dispatch("channel_digest", title, lines, {"id": digest.id}):
                created.append(item)
    return created


async def process_alert_triggers(
    whale_alerts: list[WhaleAlert] | None = None,
    zones: list[LiquidationZone] | None = None,
    inferences: list[StrategyInference] | None = None,
) -> list[AlertHistoryItem]:
    """Mix alert types so Telegram is not a wall of similar whale lines.

    Per-type hourly caps (see config) — big_trade is tightest because it fires most.
    Per cycle: at most alert_*_per_cycle of each position type.
    Market Brief Telegram fires at Asia 09:00 and US 09:00 (90-minute window, once per slot).
    Strategy-inference spam is intentionally skipped in the default mix.
    """
    source = whale_alerts if whale_alerts is not None else store.whale_alerts[:200]
    if settings.telegram_digest_pilot_enabled:
        return await _quiet_channel_triggers(source, _utcnow())

    created: list[AlertHistoryItem] = []
    _ = inferences  # reserved; not mixed into Telegram by default

    pilot = settings.telegram_priority_pilot_enabled
    if pilot:
        liq_item = await send_liq_proximity_alert()
        if liq_item:
            created.append(liq_item)

    brief_item = await send_market_brief_alert()
    if brief_item:
        created.append(brief_item)

    if not pilot:
        item = await send_market_consensus_alert()
        if item:
            created.append(item)
        liq_item = await send_liq_proximity_alert()
        if liq_item:
            created.append(liq_item)

    pilot_assets = settings.telegram_pilot_assets
    if pilot:
        source = [alert for alert in source if alert.asset in pilot_assets]
    now = _utcnow()
    candidates = _position_policy.select(source, now=now, min_size=settings.alert_min_size_usd)
    moves: list[WhaleAlert] = []
    trades: list[WhaleAlert] = []
    for alert in candidates:
        if pilot and abs(alert.size_delta_usd or 0) < settings.telegram_priority_min_move_usd:
            continue
        kind = classify_position_alert(alert)
        if kind == "big_whale_move":
            moves.append(alert)
        elif kind == "big_trade":
            trades.append(alert)

    groups_sent = []
    if pilot and settings.alert_whale_move_per_cycle > 0:
        moves, trades, groups_sent = await _bundle_pilot_whale_moves(moves, trades, now)
        created.extend(groups_sent)

    move_budget = max(0, settings.alert_whale_move_per_cycle - len(groups_sent))
    for alert in moves:
        if move_budget <= 0:
            break
        if _is_rate_limited(settings.alert_max_per_hour) or _is_type_rate_limited(
            "whale_move_entry"
        ):
            break
        item = await send_big_whale_move(alert)
        if item:
            created.append(item)
            move_budget -= 1

    trade_budget = max(0, settings.alert_big_trade_per_cycle)
    move_ids = {m.id for m in moves[: settings.alert_whale_move_per_cycle]}
    for alert in trades:
        if trade_budget <= 0:
            break
        if alert.id in move_ids:
            continue
        if _is_rate_limited(settings.alert_max_per_hour) or _is_type_rate_limited(
            "big_trade_entry"
        ):
            break
        item = await send_big_trade(alert)
        if item:
            created.append(item)
            trade_budget -= 1

    if pilot and settings.telegram_priority_market_move_enabled:
        item = await send_market_acceleration_alert()
        if item:
            created.append(item)

    if not pilot and zones and not (
        _is_rate_limited(settings.alert_max_per_hour)
        or _is_type_rate_limited("squeeze_risk")
    ):
        for zone in zones[:1]:
            item = await send_squeeze_alert(zone)
            if item:
                created.append(item)
                break

    return created
