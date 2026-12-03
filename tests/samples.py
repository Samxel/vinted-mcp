"""Canned Vinted responses, shaped like the real ones but cut down."""

import json

TREE = {"catalogs": [
    {"id": 5, "title": "Herren", "catalogs": [
        {"id": 2050, "title": "Kleidung", "catalogs": [
            {"id": 257, "title": "Jeans", "catalogs": [
                {"id": 1819, "title": "Gerade geschnittene Jeans", "catalogs": []},
            ]},
            {"id": 1206, "title": "Jacken & Mäntel", "catalogs": []},
        ]},
    ]},
    {"id": 1904, "title": "Damen", "catalogs": [
        {"id": 4, "title": "Kleidung", "catalogs": [
            {"id": 183, "title": "Jeans", "catalogs": []},
        ]},
    ]},
]}


def item(i: int, title: str = "Levi's 501", *, price: str = "20.0", promoted: bool = False,
         second_line: str = "W32 | DE 46 · Sehr gut") -> dict:
    return {
        "id": i, "title": title, "url": f"https://www.vinted.at/items/{i}-x",
        "price": {"amount": price, "currency_code": "EUR"},
        "total_item_price": {"amount": str(float(price) + 1.7), "currency_code": "EUR"},
        "favourite_count": 3, "view_count": 0, "promoted": promoted,
        "item_box": {"first_line": "Levi's", "second_line": second_line},
        "photo": {"url": "https://images1.vinted.net/t/x/f800/a.webp"},
        "user": {"id": 77, "login": "anna", "business": False},
    }


def page(items: list, total: int = 960) -> dict:
    return {"items": items, "pagination": {"current_page": 1, "per_page": len(items),
                                           "total_entries": total, "total_pages": 1}}


def _push(obj) -> str:
    """One flight chunk as Next.js writes it: a JSON string literal."""
    text = obj if isinstance(obj, str) else json.dumps(obj)
    return f'<script>self.__next_f.push([1,{json.dumps(text)}])</script>'


ITEM_HTML = "".join([
    '<script type="application/ld+json">' + json.dumps({
        "@type": "Product", "name": "Levi's 501", "description": "Kurz",
        "image": "https://images1.vinted.net/t/a/f800/1.webp",
        "offers": {"price": 25, "priceCurrency": "EUR", "availability": "InStock"},
        "category": "Herren Gerade geschnittene Jeans",
    }) + "</script>",
    _push('0:["$","div",null,'),
    _push({"brand_dto": {"id": "10", "title": "Levi's"}, "business": False, "catalog_id": "1819",
           "id": 42, "is_hidden": False, "is_reserved": False, "price": {"amount": "25.0"},
           "seller_id": "77", "title": "Levi's 501 W32"}),
    _push(',"x":'),
    _push({"data": {"attributes": [
        {"code": "brand", "data": {"title": "Marke", "value": "Levi's"}},
        {"code": "size", "data": {"title": "Größe", "value": "W32 | DE 46"}},
        {"code": "status", "data": {"title": "Zustand", "value": "Sehr gut"}},
        {"code": "material", "data": {"title": "Material", "value": "Denim"}},
        {"code": "upload_date", "data": {"title": "Hochgeladen", "value": "2 Tage"}},
    ], "item_id": "42"}, "name": "attributes", "type": "attributes"}),
    _push({"data": {"description": "Die ganze​ Beschreibung", "item_id": "42"},
           "name": "description", "type": "description"}),
    _push({"data": {"name": "anna", "feedback_reputation": 0.96, "feedback_count": 12},
           "name": "user_info_header", "type": "user_info_header"}),
    _push({"is_closed": False, "item_id": "42", "photos": [
        {"url": "https://images1.vinted.net/t/a/f800/1.webp",
         "thumbnails": [{"type": "thumb310x430", "url": "https://images1.vinted.net/t/a/310x430/1.webp"}]},
        {"url": "https://images1.vinted.net/t/b/f800/2.webp", "thumbnails": []},
    ]}),
])

MEMBER_HTML = _push({"id": 77, "login": "anna", "feedback_reputation": 0.9, "feedback_count": 40,
                     "negative_feedback_count": 1, "item_count": 12, "city": "Wien",
                     "country_title": "Österreich", "last_loged_on_ts": "2026-12-01T10:00:00+01:00",
                     "is_on_holiday": False, "business": False, "email": "anna@example.org",
                     "real_name": "Anna Beispiel", "birthday": "1990-01-01",
                     "verification": {"email": {"valid": True}, "google": {"valid": False}},
                     "about": "Hallo"})

PRICING = {"services": {"buyer_protection": {"final_price": {"amount": "1.95"}},
                        "shipping": {"final_price": {"amount": "4.55"}, "pickup_only": False}},
           "total_amount": {"amount": "26.95"}, "pickup_only": False}

BRAND_FACETS = {"filter_code": "brand", "options": [
    {"id": "10", "title": "Levi's", "items_count": 80000, "type": "default"},
    {"id": "12", "title": "Zara", "items_count": 300, "type": "default"},
    {"id": "6413639", "title": "Levi Strauss & Co.", "items_count": 1500, "type": "default"},
]}

SIZE_FACETS = {"filter_code": "size", "options": [
    {"id": "MEN", "title": "Größen Männer", "type": "group", "options": [
        {"id": "209", "title": "L", "items_count": 50, "type": "default"}]},
]}
