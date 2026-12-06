"""The tools end to end against a fake Vinted."""

import pytest

from tests import samples
from tests.conftest import ToolFailed

pytestmark = pytest.mark.anyio

SEARCH = "/svc-catalogue/items"


async def test_search_maps_filters(vinted, call):
    vinted.on(SEARCH, samples.page([samples.item(1)]))
    result = await call("search_vinted", keyword="levis 501", category="Herren > Jeans",
                        brand=10, size=[209, 210], condition=["very_good", "good"], color="blue",
                        pattern="stripes", price_from=5, price_to=30, sort_by="price_asc", rows=1)
    sent = vinted.sent(SEARCH)[0]
    assert sent["search_text"] == "levis 501"
    assert sent["attribute_ids[catalog]"] == "257"
    assert sent["attribute_ids[brand]"] == "10"
    assert sent["attribute_ids[size]"] == "209,210"
    assert sent["attribute_ids[status]"] == "2,3"
    assert sent["attribute_ids[color]"] == "9"
    assert sent["attribute_ids[patterns]"] == "22"
    assert (sent["price_from"], sent["price_to"]) == (5, 30)
    assert sent["order"] == "price_low_to_high"
    assert sent["per_page"] == 1 and sent["page"] == 1
    hit = result["results"][0]
    assert hit == {"id": 1, "title": "Levi's 501", "price": 20.0, "total_price": 21.7,
                   "brand": "Levi's", "size": "W32 | DE 46", "condition": "very_good",
                   "favourites": 3, "seller": "anna", "seller_id": 77,
                   "url": "https://www.vinted.at/items/1"}
    assert result["capped"] is True and result["has_more"] is True and result["next_offset"] == 1


async def test_search_needs_keyword_or_category(vinted, call):
    with pytest.raises(ToolFailed, match="keyword"):
        await call("search_vinted")


async def test_inverted_price_range_is_refused(vinted, call):
    with pytest.raises(ToolFailed, match="swap"):
        await call("search_vinted", keyword="x", price_from=50, price_to=10)


async def test_offset_past_the_cap_is_refused(vinted, call):
    with pytest.raises(ToolFailed, match="960"):
        await call("search_vinted", keyword="x", offset=960)


async def test_unaligned_offset_reads_a_full_page(vinted, call):
    vinted.on(SEARCH, lambda p: samples.page([samples.item(i) for i in range(1, 97)]))
    result = await call("search_vinted", keyword="x", rows=4, offset=6)
    sent = vinted.sent(SEARCH)[0]
    assert sent["per_page"] == 96 and sent["page"] == 1
    assert [h["id"] for h in result["results"]] == [7, 8, 9, 10]
    assert result["next_offset"] == 10


async def test_exclude_and_title_only_page_on(vinted, call):
    def pages(params):
        first = (params["page"] - 1) * 96
        titles = ["iPhone 13 Pro", "Hülle iPhone 13", "iPhone 13"]
        return samples.page([samples.item(first + i, titles[(first + i) % 3]) for i in range(96)])
    vinted.on(SEARCH, pages)
    result = await call("search_vinted", keyword="iphone 13", title_only=True, exclude=["pro", "hülle"],
                        hide_promoted=True, rows=50)
    titles = {h["title"] for h in result["results"]}
    assert "iPhone 13 Pro" not in titles and len(result["results"]) == 50
    assert result["scanned"] > 96  # needed a second page
    assert len(vinted.sent(SEARCH)) == 2


async def test_promoted_hits_are_flagged_or_hidden(vinted, call):
    vinted.on(SEARCH, samples.page([samples.item(1, promoted=True), samples.item(2)]))
    shown = await call("search_vinted", keyword="x", rows=2)
    assert shown["results"][0]["promoted"] is True and "promoted" not in shown["results"][1]
    hidden = await call("search_vinted", keyword="x", rows=1, hide_promoted=True)
    assert [h["id"] for h in hidden["results"]] == [2]


async def test_condition_only_line_has_no_size(vinted, call):
    vinted.on(SEARCH, samples.page([samples.item(1, second_line="Neu, mit Etikett")]))
    hit = (await call("search_vinted", keyword="x", rows=1))["results"][0]
    assert hit["condition"] == "new_with_tags" and "size" not in hit


async def test_ambiguous_category_names_its_options(vinted, call):
    with pytest.raises(ToolFailed, match=r"257 Herren > Kleidung > Jeans.*183 Damen"):
        await call("search_vinted", keyword="x", category="Jeans")


async def test_unknown_category(vinted, call):
    with pytest.raises(ToolFailed, match="list_categories"):
        await call("search_vinted", keyword="x", category=999999)


async def test_german_site(vinted, call):
    vinted.on(SEARCH, samples.page([samples.item(1)]))
    result = await call("search_vinted", keyword="x", rows=1, site="de")
    assert vinted.calls[-1][2] == "de"
    assert result["results"][0]["url"] == "https://www.vinted.de/items/1"


async def test_item_detail(vinted, call):
    vinted.page("/items/42", samples.ITEM_HTML)
    vinted.on("/pricing/public/api/v1/items/42/services", samples.PRICING)
    item = await call("get_item_detail", item_id=42)
    assert item == {
        "id": 42, "title": "Levi's 501 W32", "description": "Die ganze Beschreibung",
        "price": 25.0, "buyer_fee": 1.95, "shipping_from": 4.55, "total_price": 26.95,
        "condition": "very_good", "brand": "Levi's", "size": "W32 | DE 46",
        "category": "Herren > Kleidung > Jeans > Gerade geschnittene Jeans", "category_id": 1819,
        "attributes": {"material": "Denim"}, "listed_ago": "2 Tage",
        "seller": "anna", "seller_id": 77, "seller_rating": 4.8, "seller_reviews": 12,
        "image_count": 2, "url": "https://www.vinted.at/items/42",
    }


async def test_sold_item_without_pricing(vinted, call):
    vinted.page("/items/42", samples.ITEM_HTML.replace('\\"is_closed\\": false', '\\"is_closed\\": true'))
    item = await call("get_item_detail", item_id=42)
    assert item["status"] == "sold" and "total_price" not in item


async def test_several_items_list_the_failures(vinted, call):
    vinted.page("/items/42", samples.ITEM_HTML)
    result = await call("get_item_detail", ids=[42, 7, 42])
    assert result["count"] == 1 and result["failed"][0]["id"] == 7


async def test_detail_needs_exactly_one_way(vinted, call):
    with pytest.raises(ToolFailed, match="either"):
        await call("get_item_detail")
    with pytest.raises(ToolFailed, match="At most 10"):
        await call("get_item_detail", ids=list(range(11)))


async def test_seller_keeps_private_fields_out(vinted, call):
    vinted.page("/member/77", samples.MEMBER_HTML)
    seller = await call("get_seller", seller_id=77)
    assert seller == {"id": 77, "name": "anna", "rating": 4.5, "reviews": 40, "negative_reviews": 1,
                      "items_for_sale": 12, "location": "Wien, Österreich", "last_seen": "2026-12-01",
                      "verified": ["email"], "about": "Hallo", "url": "https://www.vinted.at/member/77"}


async def test_seller_from_an_item(vinted, call):
    vinted.page("/items/42", samples.ITEM_HTML).page("/member/77", samples.MEMBER_HTML)
    assert (await call("get_seller", item_id=42))["name"] == "anna"


async def test_list_categories(vinted, call):
    top = await call("list_categories")
    assert [c["path"] for c in top["categories"]] == ["Herren", "Damen"]
    found = await call("list_categories", query="jeans")
    assert [c["id"] for c in found["categories"]] == [257, 1819, 183]
    kids = await call("list_categories", parent_id=2050)
    assert kids["categories"][0] == {"id": 257, "path": "Herren > Kleidung > Jeans", "has_children": True}


async def test_search_brands_keeps_name_matches(vinted, call):
    vinted.on("/svc-filters/filters/facets", samples.BRAND_FACETS)
    result = await call("search_brands", term="levi")
    assert [b["id"] for b in result["brands"]] == [10, 6413639]
    assert vinted.sent("/svc-filters/filters/facets")[0]["filter_code"] == "brand"


async def test_filter_values_flatten_groups(vinted, call):
    vinted.on("/svc-filters/filters/facets", samples.SIZE_FACETS)
    result = await call("list_filter_values", filter="size", category=257)
    assert result["values"] == [{"id": 209, "name": "L", "group": "Größen Männer", "items": 50}]
    with pytest.raises(ToolFailed, match="category"):
        await call("list_filter_values", filter="size", keyword="x")


async def test_category_words_without_separator(vinted, call):
    vinted.on(SEARCH, samples.page([samples.item(1)]))
    await call("search_vinted", keyword="x", category="Herren Jeans", rows=1)
    assert vinted.sent(SEARCH)[0]["attribute_ids[catalog]"] == "257"


async def test_brand_that_repeats_the_title_is_dropped(vinted, call):
    hit = samples.item(1, "Giacca di jeans")
    hit["item_box"]["first_line"] = "Giacca di jeans"
    vinted.on(SEARCH, samples.page([hit]))
    assert "brand" not in (await call("search_vinted", keyword="x", rows=1))["results"][0]


async def test_category_search_without_hits_hints_at_german(vinted, call):
    result = await call("list_categories", query="winterjacket")
    assert result["count"] == 0 and "English" in result["hint"]


async def test_negative_price_is_rejected(vinted, call):
    with pytest.raises(ToolFailed, match="price_to must not be negative"):
        await call("search_vinted", keyword="x", price_to=-5)


async def test_filter_values_narrow_by_name(vinted, call):
    vinted.on("/svc-filters/filters/facets", samples.SIZE_FACETS)
    result = await call("list_filter_values", filter="size", category=257, query="l")
    assert [v["id"] for v in result["values"]] == [209]
    assert (await call("list_filter_values", filter="size", category=257, query="xl"))["count"] == 0


async def test_category_filters_pass_through(vinted, call):
    vinted.on(SEARCH, samples.page([samples.item(1)]))
    await call("search_vinted", keyword="ps5", condition="not_fully_functional",
               filters={"video_game_platform": [1281, 8582]}, rows=1)
    sent = vinted.sent(SEARCH)[0]
    assert sent["attribute_ids[video_game_platform]"] == "1281,8582"
    assert sent["attribute_ids[status]"] == "7"


async def test_bad_filter_code_is_rejected(vinted, call):
    with pytest.raises(ToolFailed, match="no filter code"):
        await call("search_vinted", keyword="x", filters={"a b": [1]})


async def test_filter_values_without_filter_lists_the_codes(vinted, call):
    vinted.on("/svc-filters/filters", {"filters": [
        {"code": "brand", "title": "Brand"}, {"code": "price", "title": "Price"},
        {"code": "video_game_platform", "title": "Platform"}]})
    result = await call("list_filter_values", category=257)
    assert result["filters"] == [{"code": "brand", "name": "Brand", "use": "brand"},
                                 {"code": "video_game_platform", "name": "Platform", "use": "filters"}]


async def test_scan_limit_explains_itself(vinted, call):
    vinted.on(SEARCH, lambda p: samples.page([samples.item(i, "Hülle") for i in range(96)]))
    result = await call("search_vinted", keyword="iphone", title_only=True, rows=5)
    assert result["results"] == [] and result["scanned"] == 480 and "price_from" in result["hint"]


async def test_images_page_with_offset(vinted, monkeypatch):
    from mcp import Client
    from vinted import server as main
    vinted.page("/items/7", samples.ITEM_HTML)
    monkeypatch.setattr(main.summaries, "item_photos", lambda html, detail: [f"https://x/{i}.webp" for i in range(12)])

    async def get_bytes(url):
        return b"RIFFwebp", "image/webp"
    monkeypatch.setattr(main.api, "get_bytes", get_bytes)
    async with Client(main.mcp) as client:
        first = await client.call_tool("get_item_images", {"item_id": 7, "max_images": 10})
        rest = await client.call_tool("get_item_images", {"item_id": 7, "max_images": 10, "offset": 10})
        past = await client.call_tool("get_item_images", {"item_id": 7, "offset": 12})
    assert "Photos 1-10 of 12" in first.content[0].text and "offset=10" in first.content[0].text
    assert [b.type for b in rest.content] == ["text", "image", "image"]
    assert "Photos 11-12 of 12" in rest.content[0].text and "offset=" not in rest.content[0].text
    assert "only 12 photo(s)" in past.content[0].text
