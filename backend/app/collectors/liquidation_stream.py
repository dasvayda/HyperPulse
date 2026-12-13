"""Opt-in bounded stream. No REST sweep and no market-pressure publication."""
from __future__ import annotations

import asyncio
import json
import logging
from datetime import datetime, timezone

from app.config import settings
from app.services.verified_liquidations import coverage_start, coverage_touch, ingest, watch_addresses
from app.services.store import store

logger = logging.getLogger(__name__)


class LiquidationStreamError(ValueError):
    """Only fixed internal reason codes may be exposed in runtime logs."""


async def run_liquidation_stream():
    fixed = watch_addresses()
    if not settings.liquidation_followup_slots:
        await _run_stream(fixed)
        return
    workers = [asyncio.create_task(_run_stream(fixed)),
               asyncio.create_task(_run_stream(fixed, temporary=True))]
    try:
        await asyncio.gather(*workers)
    finally:
        for worker in workers:
            worker.cancel()
        await asyncio.gather(*workers, return_exceptions=True)


async def _run_stream(fixed: list[str], *, temporary: bool = False):
    from websockets.asyncio.client import connect
    from app.services.liquidation_outcomes import followup_wallets

    async def roster_now():
        return await asyncio.to_thread(
            followup_wallets, fixed, settings.liquidation_followup_slots, now=datetime.now(timezone.utc),
        ) if temporary else fixed

    def record(received: int, expected: int) -> None:
        if not temporary:
            store.record_collection("watched_liquidations", received, expected)

    record(0, len(fixed))
    delay = 1
    while True:
        key = None
        roster = fixed
        reason = "stream_gap"
        try:
            roster = await roster_now()
            if not roster:
                await asyncio.sleep(10)
                continue
            async with connect(settings.hyperliquid_ws_url, open_timeout=10, close_timeout=5,
                               ping_interval=20, ping_timeout=10, max_size=4 * 1024 * 1024) as ws:
                for wallet in roster:
                    await ws.send(json.dumps({"method": "subscribe", "subscription": {
                        "type": "userFills", "user": wallet, "aggregateByTime": False}}))
                initialized = set()
                check_after = asyncio.get_running_loop().time() + 10
                while True:
                    clock = asyncio.get_running_loop().time()
                    if temporary and clock >= check_after:
                        if await roster_now() != roster:
                            reason = "roster_changed"
                            delay = 1
                            break
                        check_after = clock + 10
                    try:
                        raw = await asyncio.wait_for(ws.recv(), timeout=15)
                    except asyncio.TimeoutError:
                        pong = await ws.ping()
                        await asyncio.wait_for(pong, timeout=10)
                        if key:
                            await asyncio.to_thread(coverage_touch, key)
                            record(len(roster), len(roster))
                        else:
                            raise TimeoutError("Subscription initialization incomplete")
                        continue
                    message = json.loads(raw)
                    if message.get("channel") == "error":
                        raise LiquidationStreamError("subscription_rejected")
                    if message.get("channel") != "userFills":
                        continue
                    data = message["data"]
                    wallet = str(data.get("user", "")).lower()
                    if wallet not in roster or not isinstance(data.get("fills"), list):
                        raise LiquidationStreamError("unexpected_fills_envelope")
                    _, rejected = await asyncio.to_thread(ingest, wallet, data["fills"])
                    if rejected:
                        raise LiquidationStreamError("ambiguous_liquidation_quarantined")
                    if data.get("isSnapshot") is True:
                        initialized.add(wallet)
                    if key:
                        await asyncio.to_thread(coverage_touch, key)
                        record(len(roster), len(roster))
                    elif initialized == set(roster):
                        key = await asyncio.to_thread(coverage_start, roster, temporary=temporary)
                        record(len(roster), len(roster))
                        logger.info("Liquidation watch initialized: %d wallets (%s)", len(roster),
                                    "warning follow-up" if temporary else "fixed sample")
                        delay = 1
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            # No raw messages or URLs in the log.
            logger.warning("Liquidation stream interrupted: %s",
                           str(exc) if isinstance(exc, LiquidationStreamError) else type(exc).__name__)
        finally:
            record(0, len(roster))
            if key:
                try:
                    await asyncio.to_thread(coverage_touch, key, end=reason)
                except Exception as exc:
                    # DB outage must not kill the reconnect loop. A stale
                    # heartbeat already makes coverage unavailable to readers.
                    logger.warning("Liquidation coverage close failed: %s", type(exc).__name__)
        await asyncio.sleep(delay)
        delay = min(delay * 2, 60)
