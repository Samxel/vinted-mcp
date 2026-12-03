"""Anonymous access to Vinted: the public web token, the JSON API behind the
apps and the server-rendered item and member pages."""

import asyncio
import base64
import json
import logging
import time
from typing import Literal, Optional

import httpx
from mcp.server.mcpserver.exceptions import ToolError

from . import catalog

Country = Literal["at", "de", "fr", "it", "es", "nl", "be", "lu", "pl", "cz", "sk", "lt", "pt",
                  "hu", "ro", "se", "dk", "fi", "gr", "hr", "ie", "uk", "us"]

# Vinted serves each country from its own domain. The locale header picks the
# language of filter names and conditions; without it they come in French.
# site code -> domain and the site's own language. The API's locale header picks
# the market by its country and the label language by its language, so the API
# is asked in English for every market; the web pages only come in the site's language.
_DOMAINS = {
    "at": ("at", "de-AT"), "de": ("de", "de-DE"), "fr": ("fr", "fr-FR"), "it": ("it", "it-IT"),
    "es": ("es", "es-ES"), "nl": ("nl", "nl-NL"), "be": ("be", "fr-BE"), "lu": ("lu", "fr-LU"),
    "pl": ("pl", "pl-PL"), "cz": ("cz", "cs-CZ"), "sk": ("sk", "sk-SK"), "lt": ("lt", "lt-LT"),
    "pt": ("pt", "pt-PT"), "hu": ("hu", "hu-HU"), "ro": ("ro", "ro-RO"), "se": ("se", "sv-SE"),
    "dk": ("dk", "da-DK"), "fi": ("fi", "fi-FI"), "gr": ("gr", "el-GR"), "hr": ("hr", "hr-HR"),
    "ie": ("ie", "en-IE"), "uk": ("co.uk", "en-GB"), "us": ("com", "en-US"),
}
SITES = {code: {"web": f"https://www.vinted.{tld}", "api": f"https://api.edge.vinted.{tld}",
                "locale": "en-" + page_locale.split("-")[1], "page_locale": page_locale}
         for code, (tld, page_locale) in _DOMAINS.items()}

USER_AGENT = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
              "(KHTML, like Gecko) Chrome/131.0 Safari/537.36")

MAX_RETRIES = 2
RETRYABLE_STATUS = {429, 500, 502, 503, 504}
# fetch a new token this long before the old one expires
TOKEN_MARGIN = 300

client = httpx.AsyncClient(http2=True, follow_redirects=True, timeout=30,
                           headers={"user-agent": USER_AGENT, "accept-language": "de-AT,de;q=0.9"})

logger = logging.getLogger(__name__)

_tokens: dict[str, tuple[str, float]] = {}
_token_lock = asyncio.Lock()


class UpstreamError(ToolError):
    """A Vinted failure, already phrased for the caller. As a ``ToolError`` it
    reaches the model as an ``is_error`` result carrying this text."""

    def __init__(self, message: str, status: Optional[int] = None):
        super().__init__(message)
        self.status = status


class NotFound(UpstreamError):
    pass


def _expiry(token: str) -> float:
    """``exp`` of the JWT, or one hour from now when it cannot be read."""
    try:
        payload = token.split(".")[1]
        claims = json.loads(base64.urlsafe_b64decode(payload + "=" * (-len(payload) % 4)))
        return float(claims["exp"])
    except (IndexError, KeyError, ValueError, TypeError):
        return time.time() + 3600


async def token(country: str, *, renew: bool = False) -> str:
    """The anonymous ``access_token_web`` the homepage hands every visitor."""
    async with _token_lock:
        cached = _tokens.get(country)
        if cached and not renew and cached[1] - TOKEN_MARGIN > time.time():
            return cached[0]
        site = SITES[country]
        try:
            response = await client.get(site["web"] + "/", headers={"accept": "text/html"})
        except httpx.TransportError as exc:
            raise UpstreamError(f"Could not reach Vinted ({type(exc).__name__}).") from exc
        value = response.cookies.get("access_token_web") or client.cookies.get(
            "access_token_web", domain="." + site["web"].split("://www.")[1])
        if not value:
            raise UpstreamError(f"Vinted handed out no session token (HTTP {response.status_code}); "
                                f"{_blocked_hint(response)}", response.status_code)
        _tokens[country] = (value, _expiry(value))
        return value


def _blocked_hint(response: httpx.Response) -> str:
    if response.status_code == 403 and "json" not in response.headers.get("content-type", ""):
        return "Vinted's bot protection blocked this connection. Wait a while before trying again."
    return "try again later."


def _is_bot_block(response: httpx.Response) -> bool:
    return response.status_code == 403 and "json" not in response.headers.get("content-type", "")


async def get_json(path: str, params: Optional[dict] = None, *, country: str = "at",
                   locale: Optional[str] = None) -> dict:
    """GET an endpoint of the app API with the anonymous token, retrying
    transient failures and renewing the token once if it was turned away."""
    site = SITES[country]
    url = site["api"] + path
    renewed = False
    attempt = 0
    while True:
        headers = {"authorization": f"Bearer {await token(country, renew=renewed and attempt == 0)}",
                   "accept": "application/json", "locale": locale or site["locale"]}
        try:
            response = await client.get(url, params=params, headers=headers)
        except httpx.TransportError as exc:
            if attempt >= MAX_RETRIES:
                raise UpstreamError(f"Could not reach Vinted ({type(exc).__name__}).") from exc
        else:
            if _is_bot_block(response):
                raise UpstreamError("Vinted's bot protection blocked the request (403). "
                                    "Wait a while before trying again.", 403)
            if response.status_code in (401, 403) and not renewed:
                renewed, attempt = True, 0
                continue
            if response.status_code == 404:
                raise NotFound(f"Vinted knows no '{path}'.", 404)
            if response.status_code not in RETRYABLE_STATUS or attempt >= MAX_RETRIES:
                if response.status_code >= 500:
                    raise UpstreamError(f"Vinted could not answer (HTTP {response.status_code}); "
                                        f"this is on their side, not the arguments.", response.status_code)
                if response.status_code >= 400:
                    raise UpstreamError(f"Vinted rejected the request (HTTP {response.status_code})"
                                        f"{_reason(response)}; check the arguments you passed.",
                                        response.status_code)
                return response.json()
        delay = 0.5 * (2 ** attempt)
        logger.warning("Request to '%s' failed (attempt %d/%d), retrying in %.1fs",
                       url, attempt + 1, MAX_RETRIES + 1, delay)
        attempt += 1
        await asyncio.sleep(delay)


def _reason(response: httpx.Response) -> str:
    try:
        body = response.json() or {}
    except ValueError:
        return ""
    message = body.get("message") if isinstance(body, dict) else None
    return f": {message}" if isinstance(message, str) and message else ""


async def get_page(path: str, *, country: str = "at") -> str:
    """HTML of a page on the country's website (item and member pages)."""
    await token(country)  # the visit also sets the cookies the page wants
    url = SITES[country]["web"] + path
    for attempt in range(MAX_RETRIES + 1):
        try:
            response = await client.get(url, headers={"accept": "text/html"})
        except httpx.TransportError as exc:
            if attempt == MAX_RETRIES:
                raise UpstreamError(f"Could not reach Vinted ({type(exc).__name__}).") from exc
        else:
            if response.status_code == 404:
                raise NotFound(f"Vinted has no page {path}.", 404)
            if _is_bot_block(response):
                raise UpstreamError("Vinted's bot protection blocked the request (403). "
                                    "Wait a while before trying again.", 403)
            if response.status_code not in RETRYABLE_STATUS or attempt == MAX_RETRIES:
                if response.status_code >= 400:
                    raise UpstreamError(f"Vinted could not serve {path} (HTTP {response.status_code}).",
                                        response.status_code)
                return response.text
        await asyncio.sleep(0.5 * (2 ** attempt))


async def get_bytes(url: str) -> tuple[bytes, str]:
    """An image from Vinted's CDN, with its content type."""
    response = await client.get(url)
    response.raise_for_status()
    return response.content, response.headers.get("content-type", "")


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------
# per_page is capped at 96 and no search goes past its 960th hit: a page
# beyond that answers 400, and total_entries stops at 960.
MAX_PER_PAGE = 96
MAX_HITS = 960


async def search(params: dict, *, country: str) -> dict:
    return await get_json("/svc-catalogue/items", params, country=country)


async def facets(params: dict, filter_code: str, *, country: str) -> dict:
    return await get_json("/svc-filters/filters/facets", {**params, "filter_code": filter_code},
                          country=country)


async def pricing(item_id: int, *, country: str) -> dict:
    return await get_json(f"/pricing/public/api/v1/items/{item_id}/services", country=country)


# The category tree is ~600 KB and changes rarely, so it is kept for a day.
TREE_SECONDS = 24 * 60 * 60
_tree: dict[str, tuple[float, list[dict]]] = {}


async def category_tree(country: str) -> list[dict]:
    cached = _tree.get(country)
    if cached and time.monotonic() - cached[0] < TREE_SECONDS:
        return cached[1]
    data = await get_json("/svc-navigation/navigation_catalogs",
                          {"custom_url_entries": "false", "virtual_categories": "true"}, country=country)
    tree = data.get("catalogs") or []
    _tree[country] = (time.monotonic(), tree)
    return tree


# Conditions read as words: English in the API, the site's language on its pages.
# The status facet names them per id in either.
_conditions: dict[tuple, tuple[float, dict]] = {}
ELECTRONICS = "2994"


async def condition_titles(country: str, *, page: bool = False) -> dict:
    """Condition title -> condition key, for the API's labels or the site's pages."""
    cached = _conditions.get((country, page))
    if cached and time.monotonic() - cached[0] < TREE_SECONDS:
        return cached[1]
    keys = {str(v): k for k, v in catalog.condition_id.items()}
    locale = SITES[country]["page_locale"] if page else None
    try:
        # Electronics lists every condition, "not fully functional" included
        data = await get_json("/svc-filters/filters/facets",
                              {"filter_code": "status", "attribute_ids[catalog]": ELECTRONICS},
                              country=country, locale=locale)
    except ToolError:
        return catalog.CONDITION_TITLES
    titles = {o.get("title"): keys[str(o.get("id"))] for o in data.get("options") or []
              if str(o.get("id")) in keys and o.get("title")}
    titles = titles or catalog.CONDITION_TITLES
    _conditions[(country, page)] = (time.monotonic(), titles)
    return titles
