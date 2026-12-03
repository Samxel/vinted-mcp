"""Reads the data the item and member pages carry for the browser: the
schema.org ld+json block and the Next.js flight payload, a stream of JSON
fragments pushed by ``self.__next_f.push([1, "..."])`` scripts."""

import json
import re
from typing import Iterable, Optional

_PUSH = re.compile(r'self\.__next_f\.push\(\[1,"(.*?)"\]\)</script>', re.S)
_LD_JSON = re.compile(r'<script type="application/ld\+json"[^>]*>(.*?)</script>', re.S)
_decoder = json.JSONDecoder()
# how far back from a key to look for the "{" that opens its object
_MAX_BACKTRACK = 400


def flight(html: str) -> str:
    """The flight payload: every pushed chunk is a JSON string literal."""
    chunks = []
    for chunk in _PUSH.findall(html):
        try:
            chunks.append(json.loads('"' + chunk + '"'))
        except ValueError:
            continue
    return "".join(chunks)


def ld_json(html: str, kind: str = "Product") -> dict:
    for block in _LD_JSON.findall(html):
        try:
            data = json.loads(block)
        except ValueError:
            continue
        if isinstance(data, dict) and data.get("@type") == kind:
            return data
    return {}


def _enclosing(s: str, idx: int, need: Iterable[str]) -> Optional[dict]:
    """The smallest JSON object around position `idx` that has all `need` keys."""
    need = tuple(need)
    pos = idx
    for _ in range(_MAX_BACKTRACK):
        pos = s.rfind("{", 0, pos)
        if pos < 0:
            return None
        try:
            obj, end = _decoder.raw_decode(s, pos)
        except ValueError:
            continue
        if end > idx and isinstance(obj, dict) and all(k in obj for k in need):
            return obj
    return None


def find_object(s: str, key: str, need: Iterable[str] = (), *, where=None) -> Optional[dict]:
    """First object holding `"key"` (and the `need` keys) that `where` accepts."""
    need = (key, *need)
    marker = f'"{key}"'
    start = 0
    while True:
        idx = s.find(marker, start)
        if idx < 0:
            return None
        obj = _enclosing(s, idx, need)
        if obj is not None and (where is None or where(obj)):
            return obj
        start = idx + len(marker)


def plugin(s: str, name: str) -> dict:
    """The ``data`` of the item page's section (plugin) called `name`."""
    obj = find_object(s, "name", ("data", "type"),
                      where=lambda o: o.get("name") == name and isinstance(o.get("data"), dict))
    return (obj or {}).get("data") or {}
