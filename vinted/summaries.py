"""Raw Vinted items, item pages and profiles cut down to the fields the model needs."""

from datetime import datetime, timezone
from typing import Optional

from . import pages
from .catalog import CONDITION_TITLES


def currency(value) -> Optional[str]:
    """The currency code, left out for EUR, which most sites use."""
    code = value.get("currency_code") if isinstance(value, dict) else value
    return code if code and code != "EUR" else None


def to_float(value) -> Optional[float]:
    if isinstance(value, dict):
        value = value.get("amount")
    try:
        return float(str(value).replace(",", "."))
    except (TypeError, ValueError):
        return None


def _int(value) -> Optional[int]:
    return int(value) if str(value or "").isdigit() else None


def item_url(site: str, item_id) -> str:
    """Vinted redirects the bare id to the item's long address."""
    return f"{site}/items/{item_id}"


def _size_condition(line: Optional[str], conditions: dict) -> tuple[Optional[str], Optional[str]]:
    """Split a hit's second line ("W33 | DE 48 · Sehr gut", "M · Gut",
    "Neu, mit Etikett") into size and condition."""
    parts = [p.strip() for p in str(line or "").split("·") if p.strip()]
    condition = conditions.get(parts[-1]) if parts else None
    if condition:
        parts = parts[:-1]
    return (" · ".join(parts) or None), condition


def hit(item: dict, site: str, conditions: dict = CONDITION_TITLES) -> dict:
    box = item.get("item_box") or {}
    size, condition = _size_condition(box.get("second_line"), conditions)
    user = item.get("user") or {}
    price = to_float(item.get("price"))
    total = to_float(item.get("total_item_price"))
    return {
        "id": item.get("id"),
        "title": item.get("title"),
        "price": price,
        "currency": currency(item.get("price")),
        # the buyer protection fee on top; shipping comes on top of that
        "total_price": total if total != price else None,
        # some sellers' first line repeats the title instead of a brand
        "brand": box.get("first_line") if box.get("first_line") not in (None, "", item.get("title")) else None,
        "size": size,
        "condition": condition,
        "favourites": item.get("favourite_count") or None,
        # paid placement, so only the exceptions say so
        "promoted": True if item.get("promoted") else None,
        "seller": user.get("login"),
        "seller_id": user.get("id"),
        "business": True if user.get("business") else None,
        "url": item_url(site, item.get("id")),
    }


def _attributes(flight: str) -> dict:
    holder = pages.find_object(flight, "attributes", ("item_id",)) or {}
    out = {}
    for attr in holder.get("attributes") or []:
        data = attr.get("data") or {}
        if attr.get("code") and data.get("value") not in (None, ""):
            out[attr["code"]] = data["value"]
    return out


def item_detail(html: str, item_id: int, site: str, pricing: Optional[dict],
                conditions: dict = CONDITION_TITLES) -> dict:
    """An item page cut down: the ld+json product for the basics, the flight
    payload for the attributes, the full description, sold/reserved and the seller."""
    product = pages.ld_json(html)
    flight = pages.flight(html)
    core = pages.find_object(flight, "brand_dto", ("seller_id",)) or {}
    gallery = pages.find_object(flight, "is_closed", ("photos",)) or {}
    description = pages.plugin(flight, "description").get("description") or product.get("description")
    seller = pages.plugin(flight, "user_info_header")
    attrs = _attributes(flight)
    offers = product.get("offers") or {}

    status = None
    if gallery.get("is_closed"):
        status = "sold"
    elif core.get("is_reserved"):
        status = "reserved"
    elif core.get("is_hidden"):
        status = "hidden"

    condition = attrs.pop("status", None)
    condition = conditions.get(condition, condition)
    # a relative age ("3 Min.", "2 Wochen") is all the page gives
    listed = attrs.pop("upload_date", None)
    pricing = pricing or {}
    services = pricing.get("services") or {}
    shipping = services.get("shipping") or {}
    reputation = to_float(seller.get("feedback_reputation"))
    return {
        "id": item_id,
        "title": core.get("title") or product.get("name"),
        "description": (description or "").replace("​", "").strip() or None,
        "price": to_float(core.get("price")) or to_float(offers.get("price")),
        "currency": currency(core.get("price")) or currency(offers.get("priceCurrency")),
        "buyer_fee": to_float((services.get("buyer_protection") or {}).get("final_price")),
        "shipping_from": to_float(shipping.get("final_price")),
        "total_price": to_float(pricing.get("total_amount")),
        "pickup_only": True if pricing.get("pickup_only") or shipping.get("pickup_only") else None,
        # nearly every item is for sale, so only the exceptions say so
        "status": status,
        "condition": condition,
        "brand": attrs.pop("brand", None) or (core.get("brand_dto") or {}).get("title"),
        "size": attrs.pop("size_familiar", None) or attrs.pop("size", None),
        "category": product.get("category"),
        "category_id": _int(core.get("catalog_id")),
        "attributes": attrs or None,
        "listed_ago": listed,
        "seller": seller.get("name"),
        "seller_id": _int(core.get("seller_id")),
        "seller_rating": round(reputation * 5, 1) if reputation is not None else None,
        "seller_reviews": seller.get("feedback_count"),
        "business": True if core.get("business") else None,
        # the pictures themselves come from get_item_images; their urls would
        # only cost tokens here
        "image_count": len(gallery.get("photos") or []) or None,
        "url": item_url(site, item_id),
    }


def item_photos(html: str, detail: str) -> list[str]:
    """Photo urls, 310x430 for "low", the 800px original for "high"."""
    gallery = pages.find_object(pages.flight(html), "is_closed", ("photos",)) or {}
    urls = []
    for photo in gallery.get("photos") or []:
        thumbs = {t.get("type"): t.get("url") for t in photo.get("thumbnails") or []}
        url = photo.get("url") if detail == "high" else (thumbs.get("thumb310x430") or photo.get("url"))
        if url:
            urls.append(url)
    if not urls:  # pages without the gallery still name the main photo
        image = pages.ld_json(html).get("image")
        urls = [image] if isinstance(image, str) else list(image or [])
    return urls


def _iso_date(value) -> Optional[str]:
    try:
        return datetime.fromisoformat(str(value)).astimezone(timezone.utc).date().isoformat()
    except (TypeError, ValueError):
        return None


def seller(html: str, site: str) -> Optional[dict]:
    """The public part of a member page. The profile object also carries
    fields such as e-mail or birthday slots; only what the page shows anyone
    is passed on."""
    user = pages.find_object(pages.flight(html), "feedback_reputation", ("login", "id"))
    if not user:
        return None
    reputation = to_float(user.get("feedback_reputation"))
    verification = user.get("verification") or {}
    verified = sorted(k for k, v in verification.items() if isinstance(v, dict) and v.get("valid"))
    about = (user.get("about") or "").strip()
    return {
        "id": user.get("id"),
        "name": user.get("login"),
        "business": True if user.get("business") else None,
        "rating": round(reputation * 5, 1) if reputation is not None else None,
        "reviews": user.get("feedback_count"),
        "negative_reviews": user.get("negative_feedback_count") or None,
        "items_for_sale": user.get("item_count"),
        "location": ", ".join(x for x in (user.get("city"), user.get("country_title")) if x) or None,
        "last_seen": _iso_date(user.get("last_loged_on_ts")),
        "on_holiday": True if user.get("is_on_holiday") else None,
        "verified": verified or None,
        "followers": user.get("followers_count") or None,
        "about": (about[:400] + "...") if len(about) > 400 else (about or None),
        "url": f"{site}/member/{user.get('id')}",
    }
