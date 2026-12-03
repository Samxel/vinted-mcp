"""Smoke tests against the real Vinted. The endpoints and page layouts are
undocumented, so these are what notices Vinted changing them; they only run
with VINTED_LIVE=1 (the scheduled CI job sets it)."""

import os

import httpx
import pytest

import vinted.api

pytestmark = [
    pytest.mark.anyio,
    pytest.mark.skipif(not os.environ.get("VINTED_LIVE"), reason="set VINTED_LIVE=1 to hit the real Vinted"),
]


@pytest.fixture(autouse=True)
async def fresh_client(monkeypatch):
    """vinted.api.client binds to the first event loop it runs on, and every test
    gets its own loop."""
    client = httpx.AsyncClient(http2=True, follow_redirects=True, timeout=30,
                               headers={"user-agent": vinted.api.USER_AGENT})
    monkeypatch.setattr(vinted.api, "client", client)
    monkeypatch.setattr(vinted.api, "_tokens", {})
    yield
    await client.aclose()


async def test_search_detail_and_seller(call):
    result = await call("search_vinted", keyword="levis 501", category="Herren > Jeans", rows=3,
                        condition="very_good")
    assert result["rows_found"] > 0 and len(result["results"]) == 3
    hit = result["results"][0]
    assert hit["price"] > 0 and hit["condition"] == "very_good"
    item = await call("get_item_detail", item_id=hit["id"])
    assert item["title"] and item["description"] and item["image_count"] >= 1
    assert item["total_price"] >= item["price"]
    seller = await call("get_seller", seller_id=item["seller_id"])
    assert seller["name"] == item["seller"]


async def test_lookups(call):
    categories = await call("list_categories", query="jeans")
    assert categories["count"] > 3
    brands = await call("search_brands", term="levi")
    assert brands["brands"][0]["id"] == 10
    sizes = await call("list_filter_values", filter="size", category=categories["categories"][0]["id"])
    assert sizes["count"] > 0
