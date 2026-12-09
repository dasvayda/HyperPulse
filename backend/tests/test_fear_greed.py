"""Fear & Greed fetch + schema smoke."""

import asyncio

import pytest

from app.models.schemas import FearGreedIndex
from app.services.fear_greed import _tone


def test_tone_mapping():
    assert _tone("Greed") is True
    assert _tone("Extreme Greed") is True
    assert _tone("Fear") is False
    assert _tone("Extreme Fear") is False
    assert _tone("Neutral") is None


@pytest.mark.live
def test_fetch_fear_greed_live():
    from app.services.fear_greed import fetch_fear_greed

    item = asyncio.run(fetch_fear_greed(force=True))
    if item is None:
        pytest.skip("CMC unreachable")
    assert isinstance(item, FearGreedIndex)
    assert 0 <= item.value <= 100
    assert item.classification
    assert item.source == "cmc"


def test_latest_survives_failed_history_and_cached_value_survives_provider_error(monkeypatch):
    import httpx

    from app.services import fear_greed

    cache = {}
    timeouts = []
    fail_latest = False

    async def request(self, url, **kwargs):
        timeouts.append(kwargs.get("timeout"))
        req = httpx.Request("GET", url)
        if url.endswith("historical"):
            raise httpx.ReadTimeout("test", request=req)
        if fail_latest:
            return httpx.Response(429, request=req, json={})
        return httpx.Response(200, request=req, json={"data": {
            "value": 5, "value_classification": "Extreme fear",
            "update_time": "2026-12-09T13:38:10Z",
        }})

    monkeypatch.setattr(httpx.AsyncClient, "get", request)
    monkeypatch.setattr(fear_greed, "cache_get", cache.get)
    monkeypatch.setattr(fear_greed, "cache_set", lambda key, value, ttl: cache.update({key: value}))
    item = asyncio.run(fear_greed.fetch_fear_greed(force=True))
    assert item.value == 5 and not item.cached
    assert item.yesterday_value is None
    assert 2.0 in timeouts
    del cache[fear_greed.CACHE_KEY]
    fail_latest = True
    cached = asyncio.run(fear_greed.fetch_fear_greed())
    assert cached.value == 5 and cached.cached and cached.as_of == item.as_of
    request_count = len(timeouts)
    assert asyncio.run(fear_greed.fetch_fear_greed()).cached
    assert len(timeouts) == request_count


def test_empty_provider_payload_does_not_become_zero(monkeypatch):
    import httpx

    from app.services import fear_greed

    async def request(self, url, **kwargs):
        return httpx.Response(200, request=httpx.Request("GET", url), json={"data": {}})

    monkeypatch.setattr(httpx.AsyncClient, "get", request)
    monkeypatch.setattr(fear_greed, "cache_get", lambda key: None)
    assert asyncio.run(fear_greed.fetch_fear_greed(force=True)) is None
