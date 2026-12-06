import argparse
import asyncio
import functools
import inspect
import json
import logging
import re
from typing import Annotated, Literal, Optional, TypeVar, Union

from pydantic import BeforeValidator
from mcp.server import MCPServer
from mcp.server.caching import CacheHint
from mcp.server.mcpserver import Image
from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import ToolAnnotations

from vinted import api, catalog, matching, pages, summaries
from vinted.api import Country

HOST = "127.0.0.1"
PORT = 8020
MCP_PATH = "/mcp"

# Sent once when a client connects, so what every tool shares is said here
# instead of in each tool's description, which the model reads on every turn.
INSTRUCTIONS = """\
Vinted, the second-hand marketplace for clothes, shoes, kids' things, home \
goods, electronics, books and more, on one site per country.

Which tool to use:
- something to buy: search_vinted. Scope it with a category from \
list_categories; brand ids come from search_brands, size and material ids from \
list_filter_values.
- one item in full: get_item_detail (description, attributes, shipping cost, \
sold or reserved), get_item_images (the photos themselves; detail="high" to \
judge damage) or get_seller (who sells it).

Shared parameters: site is the Vinted country site. Pick the one where the \
user lives, as far as you can tell (their language, a city, a currency they \
name), so prices and shipping fit, and ask if it is unclear: "at" (default), \
"de", "fr", "it", "es", "nl", "be", "lu", "pl", "cz", "sk", "lt", "pt", "hu", \
"ro", "se", "dk", "fi", "gr", "hr", "ie", "uk" or "us". Category, brand, size \
and condition ids are the same on every site. Category names and search \
labels come in English; titles and descriptions are as the seller wrote them, \
and an item's attributes, listed_ago and a seller's location in the site's \
language. Prices and price filters are in the site's currency: EUR unless a \
result names its currency.

rows is at most 50; page on with the next_offset a result returns, has_more \
says whether anything is left. Vinted ends every search at its 960th hit.

price is what the seller asks. total_price adds Vinted's buyer protection fee, \
which the buyer pays. Shipping comes on top and is not in search hits: \
get_item_detail gives shipping_from (cheapest option), for up to 10 ids at once.

Hits come from sellers in many countries, and the keyword also matches \
descriptions and brand names: use title_only, and exclude for accessories and \
wanted ads (["case", "dock", "suche", "recherche"]). get_seller tells where a \
seller is. Sizes are what the seller picked: check them against the \
description or the photos before you recommend an item.

Fields without a value are left out of results. Every hit and item has a url: \
whenever you name an item to the user, give its link.
"""

# The tool list only changes with a new release, so clients on the 2026-07-28
# protocol may keep it for a day instead of asking again on every connect.
mcp = MCPServer("vinted-mcp", instructions=INSTRUCTIONS,
                cache_hints={"tools/list": CacheHint(ttl_ms=24 * 60 * 60 * 1000, scope="public")})

logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO, format='%(asctime)s %(levelname)s: %(message)s')

MAX_ROWS = 50

T = TypeVar("T")


def _listify(value):
    return value if value is None or isinstance(value, list) else [value]


# One value or a list of them. The schema shows only the list, so an enum is
# listed once instead of twice (as a value and as list items); a bare value is
# still accepted and wrapped.
Many = Annotated[list[T], BeforeValidator(_listify)]


def _prune(value):
    """Drop the null fields from every dict in `value`; lists keep their items."""
    if isinstance(value, dict):
        return {k: _prune(v) for k, v in value.items() if v is not None}
    if isinstance(value, list):
        return [_prune(v) for v in value]
    return value


# Every tool only reads, so clients can run them without asking each time.
ONLINE = ToolAnnotations(readOnlyHint=True, openWorldHint=True)


def _slim_schema(node):
    """Cut what pydantic adds to every parameter but no model needs: a
    ``title`` that repeats the name, and for an optional parameter the
    ``"default": null`` and the ``null`` branch of its ``anyOf`` (leaving it out
    is how it is omitted). Validation still runs on the full Python signature,
    so this only shortens what the model reads on every turn."""
    if not isinstance(node, dict):
        return node
    node.pop("title", None)
    if "default" in node and node["default"] is None:
        del node["default"]
        branches = [b for b in node.get("anyOf", []) if b != {"type": "null"}]
        if branches:
            del node["anyOf"]
            if len(branches) == 1:
                node.update(branches[0])
            else:
                node["anyOf"] = branches
    for key in ("properties", "$defs"):
        for child in node.get(key, {}).values():
            _slim_schema(child)
    for key in ("items", "additionalProperties"):
        _slim_schema(node.get(key))
    for branch in node.get("anyOf", []):
        _slim_schema(branch)
    return node


def _register(fn, annotations: ToolAnnotations):
    """Register `fn` (its docstring dedented, since only Python 3.13+ does that
    itself) and slim its parameter schema."""
    mcp.tool(description=inspect.cleandoc(fn.__doc__ or ""), annotations=annotations,
             structured_output=False)(fn)
    tool = mcp._tool_manager.get_tool(fn.__name__)
    tool.parameters = _slim_schema(tool.parameters)
    return fn


def _tool(fn):
    """Register `fn` as a tool whose dict result goes out as compact JSON with
    its null fields left out. Left to the SDK, a dict is pretty-printed with a
    two-space indent, which is about a third of a typical result's tokens.
    structured_output stays off: it would send every result a second time as
    structuredContent and add an output schema to the tool listing."""
    @functools.wraps(fn)
    async def wrapper(*args, **kwargs):
        result = await fn(*args, **kwargs)
        return json.dumps(_prune(result), ensure_ascii=False, separators=(",", ":"))
    return _register(wrapper, ONLINE)


def _content_tool(fn):
    """Register `fn` as is, for a tool that returns content blocks rather than a
    dict."""
    return _register(fn, ONLINE)


def _rows(rows: int, offset: int = 0) -> int:
    """Validate a page size rather than quietly clamping 0 up to 1, and the
    offset that goes with it."""
    rows = int(rows)
    if rows < 1:
        raise ToolError(f"rows must be at least 1 (got {rows}).")
    if offset < 0:
        raise ToolError(f"offset must not be negative (got {offset}).")
    if offset >= api.MAX_HITS:
        raise ToolError(f"Vinted serves no hit past the {api.MAX_HITS}th (offset {offset}); "
                        f"narrow the search with a category, brand or price range instead.")
    return min(rows, MAX_ROWS)


# A list tool must not be able to flood the model's context: the whole
# category tree is ~150k tokens. Larger asks are clamped; `query` narrows the rest.
MAX_LIST = 100


def _limit(limit: int) -> int:
    if limit < 1:
        raise ToolError(f"limit must be at least 1 (got {limit}).")
    return min(limit, MAX_LIST)


def _site(site: str) -> str:
    return api.SITES[site]["web"]


# ---------------------------------------------------------------------------
# Search
# ---------------------------------------------------------------------------
# A title or exclude filter runs here, not at Vinted, so pages are pulled until
# enough hits pass -- bounded, to stay polite.
FILTER_MAX_SCAN = 480


_FILTER_CODE = re.compile("[a-z_]+")


def _attribute_ids(**ids) -> dict:
    return {f"attribute_ids[{code}]": ",".join(str(v) for v in values)
            for code, values in ids.items() if values}


async def _filter_params(site: Country, *, keyword=None, category=None, brand=None, size=None,
                         material=None, condition=None, color=None, pattern=None,
                         price_from=None, price_to=None, filters=None) -> dict:
    """The query Vinted's search, filter and facet endpoints share."""
    for name, value in (("price_from", price_from), ("price_to", price_to)):
        if value is not None and value < 0:
            raise ToolError(f"{name} must not be negative (got {value}).")
    if price_from is not None and price_to is not None and price_from > price_to:
        raise ToolError(f"price_from ({price_from}) is above price_to ({price_to}); swap them.")
    categories = None
    if category:
        tree = await api.category_tree(site)
        categories = [catalog.resolve(tree, c) for c in category]
    params = {"currency": "EUR"}
    if keyword:
        params["search_text"] = keyword
    params.update(_attribute_ids(
        catalog=categories, brand=brand, size=size, material=material,
        status=[catalog.condition_id[c] for c in condition or []],
        color=[catalog.color_id[c] for c in color or []],
        patterns=[catalog.pattern_id[p] for p in pattern or []],
    ))
    for code, ids in (filters or {}).items():
        if not _FILTER_CODE.fullmatch(str(code)):
            raise ToolError(f"{code!r} is no filter code; list_filter_values names them.")
        params.update(_attribute_ids(**{code: ids if isinstance(ids, list) else [ids]}))
    if price_from is not None:
        params["price_from"] = price_from
    if price_to is not None:
        params["price_to"] = price_to
    return params


@_tool
async def search_vinted(
    keyword: Optional[str] = None,
    *,
    category: Optional[Many[Union[int, str]]] = None,
    brand: Optional[Many[int]] = None,
    size: Optional[Many[int]] = None,
    condition: Optional[Many[catalog.Condition]] = None,
    color: Optional[Many[catalog.Color]] = None,
    pattern: Optional[Many[catalog.Pattern]] = None,
    material: Optional[Many[int]] = None,
    filters: Optional[dict[str, Many[int]]] = None,
    price_from: Optional[float] = None,
    price_to: Optional[float] = None,
    sort_by: catalog.SortBy = "relevance",
    title_only: bool = False,
    exclude: Optional[list[str]] = None,
    hide_promoted: bool = False,
    site: Country = "at",
    rows: int = 5,
    offset: int = 0,
) -> dict:
    """Search Vinted. Needs a ``keyword``, a ``category`` or both.

    A bare keyword also matches descriptions and drags in accessories, so
    scope to a category when you can. Sizes are category-specific: look the
    ids up with list_filter_values for that category.

    These filters run here, paging on until ``rows`` matches turn up or 480
    items were scanned (``scanned``):
    - ``title_only``: every keyword word must be in the title, so use the
      spelling sellers use ("ps5", not "playstation 5"), or search once per
      spelling.
    - ``exclude``: drop titles carrying any of these words, e.g. ``["pro",
      "max"]`` to keep a base model clean of its trim levels. A word also hits
      the tail of a compound ("jacke" in "Lederjacke").
    - ``hide_promoted``: drop paid placements (``promoted``).

    Args:
        keyword: Search words.
        category: Category id(s) or name; includes subcategories.
        brand / size / material: Ids from search_brands / list_filter_values.
        filters: The category's other filters, code to ids, e.g.
            ``{"video_game_platform": [1281]}`` or
            ``{"internal_memory_capacity": [...]}``; list_filter_values
            without ``filter`` names them for a category.
        condition: "new_with_tags", "new" (without tags), "very_good",
            "good", "satisfactory" or, in electronics, "not_fully_functional".
        price_from / price_to: Price bounds in the site's currency.
    """
    if not keyword and not category:
        raise ToolError("Provide 'keyword' and/or 'category'.")
    rows = _rows(rows, offset)
    params = await _filter_params(site, keyword=keyword, category=category, brand=brand, size=size,
                                  material=material, condition=condition, color=color,
                                  pattern=pattern, price_from=price_from, price_to=price_to,
                                  filters=filters)
    params["order"] = catalog.sort[sort_by]

    wanted = matching.tokens(keyword) if (title_only and keyword) else set()
    excluded = [t for t in (exclude or []) if str(t).strip()]

    def keep(item: dict) -> bool:
        if hide_promoted and item.get("promoted"):
            return False
        words = matching.tokens(item.get("title") or "")
        if wanted and not wanted <= words:
            return False
        return not any(matching.has_term(words, t) for t in excluded)

    post_filtered = bool(wanted or excluded or hide_promoted)
    # Vinted pages in fixed sizes, so read whole pages of 96 and cut out the
    # window asked for -- unless one page of exactly `rows` lines up with it.
    per_page = rows if (not post_filtered and offset % rows == 0) else api.MAX_PER_PAGE
    page = offset // per_page + 1
    skip = offset - (page - 1) * per_page
    site_url = _site(site)
    conditions = await api.condition_titles(site)

    results, cursor, total = [], offset, None
    while True:
        data = await api.search({**params, "per_page": per_page, "page": page}, country=site)
        total = (data.get("pagination") or {}).get("total_entries")
        items = (data.get("items") or [])[skip:]
        skip = 0
        for item in items:
            cursor += 1
            if keep(item):
                results.append(summaries.hit(item, site_url, conditions))
                if len(results) >= rows:
                    break
        if len(results) >= rows or not items or not post_filtered:
            break
        if cursor - offset >= FILTER_MAX_SCAN or (total is not None and cursor >= min(total, api.MAX_HITS)):
            break
        page += 1

    end = min(total if total is not None else api.MAX_HITS, api.MAX_HITS)
    more = cursor < end
    result = {
        "rows_found": total,
        # total_entries stops at 960 however many items match
        "capped": True if total is not None and total >= api.MAX_HITS else None,
        "rows_returned": len(results),
        "next_offset": cursor if more else None,
        "has_more": more,
        "results": results,
    }
    if post_filtered:
        result["scanned"] = cursor - offset
        if more and len(results) < rows:
            # cheap accessories can fill hundreds of hits before the real thing
            result["hint"] = (f"Only {len(results)} of {cursor - offset} scanned items passed the "
                              f"title filters. Page on with next_offset, or set price_from to skip "
                              f"accessories, or try another spelling.")
    return result


# ---------------------------------------------------------------------------
# Items and sellers
# ---------------------------------------------------------------------------
MAX_DETAILS = 10


async def _detail(item_id: int, site: Country) -> dict:
    html, pricing, conditions = await asyncio.gather(
        api.get_page(f"/items/{item_id}", country=site), _pricing(item_id, site),
        api.condition_titles(site, page=True))
    detail = summaries.item_detail(html, item_id, _site(site), pricing, conditions)
    # the page names the category without separators; the tree has the real path
    try:
        found = catalog.find(await api.category_tree(site), detail.get("category_id"))
    except ToolError:
        found = None
    if found:
        detail["category"] = " > ".join(found[1])
    return detail


async def _pricing(item_id: int, site: Country) -> Optional[dict]:
    # shipping and fee are extras: a sold item has none, and the rest still stands
    try:
        return await api.pricing(item_id, country=site)
    except ToolError:
        return None


@_tool
async def get_item_detail(item_id: Optional[int] = None, ids: Optional[list[int]] = None,
                          site: Country = "at") -> dict:
    """One item in full: the complete description, condition, brand, size,
    every other attribute (material, colour, ...), category, the seller with
    rating, ``image_count`` and what it costs: ``buyer_fee``,
    ``shipping_from`` (cheapest option) and ``total_price`` without shipping.
    ``status`` is "sold", "reserved" or "hidden", left out while it is for
    sale. To compare several, pass up to 10 ``ids`` instead; they come back as
    ``{count, items, failed}``.

    Args:
        item_id: The item id from a search.
        ids: Several item ids, instead of ``item_id``.
    """
    if (item_id is None) == (not ids):
        raise ToolError("Pass either 'item_id' or 'ids'.")
    if not ids:
        return await _detail(item_id, site)
    if len(ids) > MAX_DETAILS:
        raise ToolError(f"At most {MAX_DETAILS} ids per call (got {len(ids)}).")

    # one item that fails (deleted) is listed rather than failing the rest
    async def one(i):
        try:
            return await _detail(i, site), None
        except ToolError as exc:
            return None, {"id": i, "error": str(exc)}

    done = await asyncio.gather(*(one(i) for i in dict.fromkeys(ids)))
    items = [item for item, _ in done if item]
    return {"count": len(items), "items": items, "failed": [e for _, e in done if e] or None}


_CONTENT_TYPE_FORMAT = {
    "image/webp": "webp",
    "image/jpeg": "jpeg",
    "image/jpg": "jpeg",
    "image/png": "png",
    "image/gif": "gif",
}


@_content_tool
async def get_item_images(item_id: int, max_images: int = 4, offset: int = 0,
                          detail: Literal["low", "high"] = "low", site: Country = "at") -> list:
    """The item's photos as images you can look at, up to ``max_images`` (at
    most 10) from ``offset`` on. Use them whenever the answer depends on what the item looks
    like: condition, damage, completeness, or details only a picture shows,
    such as a label or a screen.

    Args:
        item_id: The item id from a search.
        max_images: How many photos to fetch. Default 4.
        detail: "low" (310x430) for a first look: what the item is, colour,
            completeness. "high" (600x800, the largest Vinted keeps, about
            four times the tokens) whenever damage matters, such as cracks,
            scratches, stains, wear or dead pixels, and to read a label,
            size tag or screen. Don't rule out damage from "low" photos.
    """
    max_images = max(1, min(int(max_images), 10))
    html = await api.get_page(f"/items/{item_id}", country=site)
    all_urls = summaries.item_photos(html, detail)
    offset = max(0, int(offset))
    urls = all_urls[offset:offset + max_images]
    if not urls:
        if all_urls:
            return [f"Item {item_id} has only {len(all_urls)} photo(s)."]
        return [f"No images found for item {item_id}."]

    async def fetch(u: str):
        try:
            data, ctype = await api.get_bytes(u)
            fmt = _CONTENT_TYPE_FORMAT.get(ctype.split(";")[0].strip().lower(), "jpeg")
            return Image(data=data, format=fmt)
        except Exception as exc:  # a single broken image shouldn't fail the tool
            logger.warning("image download failed (%s): %s", u, exc)
            return None

    pictures = [img for img in await asyncio.gather(*(fetch(u) for u in urls)) if img is not None]
    title = pages.ld_json(html).get("name") or f"item {item_id}"
    end = offset + len(urls)
    head = f'Photos {offset + 1}-{end} of {len(all_urls)} for "{title}" (item {item_id})'
    if len(pictures) < len(urls):
        head += f", {len(urls) - len(pictures)} failed to load"
    if end < len(all_urls):
        head += f", more at offset={end}"
    return [head + ":", *pictures]


@_tool
async def get_seller(seller_id: Optional[int] = None, item_id: Optional[int] = None,
                     site: Country = "at") -> dict:
    """Who sells: name, private or ``business``, star ``rating`` (of 5) with
    the number of ``reviews``, items for sale, location, ``last_seen``,
    ``on_holiday`` and how the account is ``verified``. For a trust check the
    item itself does not answer.

    Args:
        seller_id: A hit's ``seller_id``.
        item_id: An item id, when the seller id is not at hand.
    """
    if (seller_id is None) == (item_id is None):
        raise ToolError("Pass either 'seller_id' or 'item_id'.")
    if seller_id is None:
        detail = await _detail(item_id, site)
        seller_id = detail.get("seller_id")
        if not seller_id:
            raise ToolError(f"Item {item_id} names no seller.")
    html = await api.get_page(f"/member/{seller_id}", country=site)
    profile = summaries.seller(html, _site(site))
    if not profile:
        raise ToolError(f"Vinted shows no profile for seller {seller_id}.")
    return profile


# ---------------------------------------------------------------------------
# Lookups
# ---------------------------------------------------------------------------
@_tool
async def list_categories(query: Optional[str] = None, parent_id: Optional[int] = None,
                          limit: int = 50, site: Country = "at") -> dict:
    """Find category ids for ``search_vinted``. Returns
    ``{count, categories: [{id, path, has_children}]}``.

    Args:
        query: Part of a category name; searches the whole tree.
        parent_id: List the subcategories of this id. Omit both for the top
            level.
        limit: At most 100. Default 50.
    """
    limit = _limit(limit)
    tree = await api.category_tree(site)
    if query:
        q = matching.fold(query).strip()
        found = [(n, p) for n, p in catalog.walk(tree) if q in matching.fold(p[-1])]
    elif parent_id is not None:
        parent = catalog.find(tree, parent_id)
        if not parent:
            raise ToolError(f"No category with id {parent_id}.")
        node, path = parent
        found = [(c, (*path, c.get("title") or "")) for c in node.get("catalogs") or []]
    else:
        found = [(n, (n.get("title") or "",)) for n in tree]
    results = [{"id": n.get("id"), "path": " > ".join(p), "has_children": bool(n.get("catalogs"))}
               for n, p in found[:limit]]
    out = {"count": len(found), "returned": len(results), "categories": results}
    if query and not found:
        out["hint"] = ("Category names are English and fairly coarse: try an English or broader word "
                       "(\"Jackets\", \"Consoles\") and narrow the search with keyword instead.")
    return out


# Filters search_vinted takes as their own parameter; the rest go in `filters`
_FILTER_USE = {"size": "size", "brand": "brand", "material": "material", "status": "condition",
               "color": "color", "patterns": "pattern", "catalog": "category"}


def _flat_options(options: list, group: Optional[str] = None):
    for opt in options or []:
        if opt.get("type") == "group":
            yield from _flat_options(opt.get("options"), opt.get("title"))
        else:
            yield opt, group


@_tool
async def search_brands(term: str, category: Optional[Union[int, str]] = None, limit: int = 20,
                        site: Country = "at") -> dict:
    """Find brand ids for the ``brand`` filter of ``search_vinted``, most
    listed first, with ``items`` (how many listings carry the brand).

    Args:
        term: Part of the brand name, e.g. "levi".
        category: Category id or name, to list the brands offered there.
        limit: At most 100. Default 20.
    """
    limit = _limit(limit)
    if not term.strip():
        raise ToolError("Pass a 'term' with part of the brand name.")
    params = await _filter_params(site, keyword=term, category=[category] if category else None)
    options = (await api.facets(params, "brand", country=site)).get("options") or []
    want = matching.fold(term).replace(" ", "")
    brands = [{"id": int(o["id"]), "name": o.get("title"), "items": o.get("items_count")}
              for o, _ in _flat_options(options)
              if str(o.get("id", "")).isdigit() and want in matching.fold(o.get("title")).replace(" ", "")]
    return {"count": len(brands), "brands": brands[:limit]}





@_tool
async def list_filter_values(filter: Optional[str] = None, category: Optional[Union[int, str]] = None,
                             keyword: Optional[str] = None, query: Optional[str] = None,
                             limit: int = 60, site: Country = "at") -> dict:
    """Ids for a filter of ``search_vinted``, as offered for a category
    and/or keyword, with how many listings carry each (``items``): ``size``,
    ``material``, ``brand`` or one of the category's own filters, such as
    ``video_game_platform``, ``brand_collection`` (model) or
    ``internal_memory_capacity``. Without ``filter`` it lists which filters
    the category has. Sizes need a category: a women's "M" and a kids' "M"
    are different ids.

    Args:
        filter: Which filter's values to list; omit to list the filters.
        category: Category id or name.
        keyword: Search words, to count only matching listings.
        query: Part of a value's name, e.g. "W32" or "44", to list only those.
        limit: At most 100. Default 60.
    """
    limit = _limit(limit)
    if filter == "size" and category is None:
        raise ToolError("Sizes depend on the category; pass 'category'.")
    if category is None and not keyword:
        raise ToolError("Provide 'category' and/or 'keyword'.")
    params = await _filter_params(site, keyword=keyword, category=[category] if category else None)
    if not filter:
        listed = (await api.get_json("/svc-filters/filters", params, country=site)).get("filters") or []
        found = [{"code": f.get("code"), "name": f.get("title"),
                  "use": _FILTER_USE.get(f.get("code"), "filters")}
                 for f in listed if f.get("code") not in ("price", "sort")]
        return {"count": len(found), "filters": found}
    if not _FILTER_CODE.fullmatch(filter):
        raise ToolError(f"{filter!r} is no filter code; omit 'filter' to list them.")
    options = (await api.facets(params, filter, country=site)).get("options") or []
    values = [{"id": int(o["id"]) if str(o.get("id", "")).isdigit() else o.get("id"),
               "name": o.get("title"), "group": group, "items": o.get("items_count")}
              for o, group in _flat_options(options)]
    if query:
        q = matching.fold(query).replace(" ", "")
        values = [v for v in values if q in matching.fold(str(v["name"] or "")).replace(" ", "")]
    return {"count": len(values), "values": values[:limit]}


def main(argv: Optional[list[str]] = None) -> None:
    """Serve over streamable HTTP, or over stdio with ``--stdio``. The
    ``vinted-mcp`` command and ``python main.py`` both end up here."""
    parser = argparse.ArgumentParser(description="Vinted MCP server")
    parser.add_argument("--stdio", action="store_true",
                        help="speak MCP over stdin/stdout instead of serving HTTP")
    if parser.parse_args(argv).stdio:
        # stdout carries the protocol; the log already goes to stderr
        mcp.run("stdio")
    else:
        url = f"http://{HOST}:{PORT}{MCP_PATH}"
        logger.info("Starting vinted-mcp server on %s", url)
        mcp.run("streamable-http", host=HOST, port=PORT, streamable_http_path=MCP_PATH)
