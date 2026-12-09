"""CMC Crypto Fear and Greed Index (keyless public API).

Docs: https://coinmarketcap.com/api/documentation/pro-api-reference/keyless-public-api
Page: https://coinmarketcap.com/charts/fear-and-greed-index/

Keyless public endpoints (no API key):
  GET https://pro-api.coinmarketcap.com/public-api/v3/fear-and-greed/latest
  GET https://pro-api.coinmarketcap.com/public-api/v3/fear-and-greed/historical?limit=2

Pro key (optional, higher limits):
  GET https://pro-api.coinmarketcap.com/v3/fear-and-greed/latest
  Header: X-CMC_PRO_API_KEY
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone

import httpx

from app.config import settings
from app.models.schemas import FearGreedIndex
from app.services.cache import cache_get, cache_set

logger = logging.getLogger(__name__)

CACHE_KEY = "cmc:fear_greed:v1"
LAST_GOOD_KEY = "cmc:fear_greed:last_good:v1"
RETRY_KEY = "cmc:fear_greed:retry:v1"
LAST_GOOD_TTL_SEC = 24 * 60 * 60
CACHE_TTL_SEC = 1800  # 30m — slow-moving index; avoid CMC public rate limits


def _latest_url() -> str:
    if settings.cmc_api_key:
        return "https://pro-api.coinmarketcap.com/v3/fear-and-greed/latest"
    return "https://pro-api.coinmarketcap.com/public-api/v3/fear-and-greed/latest"


def _historical_url() -> str:
    if settings.cmc_api_key:
        return "https://pro-api.coinmarketcap.com/v3/fear-and-greed/historical"
    return "https://pro-api.coinmarketcap.com/public-api/v3/fear-and-greed/historical"


def _headers() -> dict[str, str]:
    if settings.cmc_api_key:
        return {"X-CMC_PRO_API_KEY": settings.cmc_api_key}
    return {}


def _parse_ts(raw) -> datetime | None:
    if raw is None:
        return None
    try:
        if isinstance(raw, (int, float)) or (isinstance(raw, str) and raw.isdigit()):
            return datetime.fromtimestamp(int(raw), tz=timezone.utc)
        return datetime.fromisoformat(str(raw).replace("Z", "+00:00"))
    except (TypeError, ValueError, OSError):
        return None


def _tone(classification: str) -> bool | None:
    c = classification.lower()
    if "fear" in c:
        return False
    if "greed" in c:
        return True
    return None


def _from_cache(key: str = CACHE_KEY) -> FearGreedIndex | None:
    cached = cache_get(key)
    if isinstance(cached, dict) and "value" in cached:
        try:
            return FearGreedIndex.model_validate(cached)
        except Exception:
            return None
    return None


def _last_available() -> FearGreedIndex | None:
    item = _from_cache() or _from_cache(LAST_GOOD_KEY)
    return item.model_copy(update={"cached": True}) if item else None


async def _historical(client: httpx.AsyncClient) -> tuple[int | None, str | None]:
    """Yesterday's context is optional even if the provider is slow or unavailable."""
    try:
        response = await client.get(_historical_url(), params={"limit": 2}, timeout=2.0)
        response.raise_for_status()
        rows = response.json().get("data")
        if isinstance(rows, list) and len(rows) >= 2:
            previous = rows[1]
            value = int(previous["value"])
            if 0 <= value <= 100:
                return value, previous.get("value_classification") or None
    except (httpx.HTTPError, ValueError, TypeError, AttributeError, KeyError):
        logger.debug("CMC Fear & Greed historical snapshot unavailable")
    return None, None


async def fetch_fear_greed(*, force: bool = False) -> FearGreedIndex | None:
    if not force:
        if (hit := _from_cache()) is not None:
            return hit
        if cache_get(RETRY_KEY):
            return _last_available()

    try:
        async with httpx.AsyncClient(timeout=4.0, headers=_headers()) as client:
            response = await client.get(_latest_url())
            response.raise_for_status()
            latest = response.json()["data"]
            item = FearGreedIndex(
                value=latest["value"],
                classification=latest["value_classification"],
                as_of=_parse_ts(latest.get("update_time")) or datetime.now(timezone.utc),
                positive=_tone(latest["value_classification"]),
            )
            item.yesterday_value, item.yesterday_classification = await _historical(client)
    except (httpx.HTTPError, ValueError, TypeError, AttributeError, KeyError) as exc:
        logger.warning("CMC Fear & Greed latest snapshot unavailable (%s)", type(exc).__name__)
        cache_set(RETRY_KEY, True, 60)
        return _last_available()

    payload = item.model_dump(mode="json")
    cache_set(CACHE_KEY, payload, CACHE_TTL_SEC)
    cache_set(LAST_GOOD_KEY, payload, LAST_GOOD_TTL_SEC)
    return item
