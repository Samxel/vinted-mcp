"""Reading the server-rendered pages."""

from tests import samples
from vinted import pages, summaries


def test_flight_joins_and_decodes_the_chunks():
    flight = pages.flight(samples.ITEM_HTML)
    assert '"brand_dto"' in flight and "self.__next_f" not in flight


def test_find_object_skips_lookalikes():
    flight = pages.flight(samples.ITEM_HTML)
    assert pages.plugin(flight, "description")["description"].startswith("Die ganze")
    assert pages.plugin(flight, "missing") == {}


def test_photos_by_detail():
    assert summaries.item_photos(samples.ITEM_HTML, "low") == [
        "https://images1.vinted.net/t/a/310x430/1.webp", "https://images1.vinted.net/t/b/f800/2.webp"]
    assert summaries.item_photos(samples.ITEM_HTML, "high")[0].endswith("/f800/1.webp")


def test_photos_fall_back_to_ld_json():
    html = samples.ITEM_HTML.split("<script>self.__next_f")[0]
    assert summaries.item_photos(html, "low") == ["https://images1.vinted.net/t/a/f800/1.webp"]


def test_page_without_profile():
    assert summaries.seller("<html></html>", "https://www.vinted.at") is None
