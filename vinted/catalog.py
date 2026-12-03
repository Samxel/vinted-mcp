"""Vinted's fixed filter ids and the category tree helpers."""

import re
from typing import Iterator, Literal, Optional, Union

from mcp.server.mcpserver.exceptions import ToolError

from . import matching

Condition = Literal["new_with_tags", "new", "very_good", "good", "satisfactory", "not_fully_functional"]
condition_id = {"new_with_tags": 6, "new": 1, "very_good": 2, "good": 3, "satisfactory": 4,
                "not_fully_functional": 7}

Color = Literal["black", "grey", "white", "cream", "beige", "apricot", "orange", "coral", "red",
                "burgundy", "pink", "rose", "purple", "lilac", "light_blue", "blue", "navy",
                "turquoise", "mint", "green", "dark_green", "khaki", "brown", "mustard", "yellow",
                "silver", "gold", "multicolour", "clear"]
color_id = {"black": 1, "grey": 3, "white": 12, "cream": 20, "beige": 4, "apricot": 21, "orange": 11,
            "coral": 22, "red": 7, "burgundy": 23, "pink": 5, "rose": 24, "purple": 6, "lilac": 25,
            "light_blue": 26, "blue": 9, "navy": 27, "turquoise": 17, "mint": 30, "green": 10,
            "dark_green": 28, "khaki": 16, "brown": 2, "mustard": 29, "yellow": 8, "silver": 13,
            "gold": 14, "multicolour": 15, "clear": 32}

Pattern = Literal["animal_print", "tie_dye", "camouflage", "plain", "ombre", "floral", "houndstooth",
                  "check", "graphic", "paisley", "dots", "stripes", "zigzag"]
pattern_id = {"animal_print": 28, "tie_dye": 119, "camouflage": 29, "plain": 21, "ombre": 590,
              "floral": 5, "houndstooth": 24, "check": 23, "graphic": 26, "paisley": 9, "dots": 6,
              "stripes": 22, "zigzag": 10}

# How a condition reads when Vinted's own list of them can't be fetched: the API
# answers in English, the German sites' pages in German
CONDITION_TITLES = {"New with tags": "new_with_tags", "New without tags": "new", "Very good": "very_good",
                    "Good": "good", "Satisfactory": "satisfactory",
                    "Not fully functional": "not_fully_functional",
                    "Neu, mit Etikett": "new_with_tags", "Neu, ohne Etikett": "new",
                    "Sehr gut": "very_good", "Gut": "good", "Zufriedenstellend": "satisfactory"}

SortBy = Literal["relevance", "newest", "price_asc", "price_desc"]
sort = {"relevance": "relevance", "newest": "newest_first", "price_asc": "price_low_to_high",
        "price_desc": "price_high_to_low"}


def walk(tree: list[dict], path: tuple = ()) -> Iterator[tuple[dict, tuple]]:
    """Every category with the titles leading to it, its own last."""
    for node in tree:
        here = (*path, node.get("title") or "")
        yield node, here
        yield from walk(node.get("catalogs") or [], here)


def find(tree: list[dict], category_id: int) -> Optional[tuple[dict, tuple]]:
    return next(((n, p) for n, p in walk(tree) if n.get("id") == category_id), None)


def _in_order(parts: list[str], path: tuple, *, exact: bool) -> bool:
    folded = [matching.fold(t) for t in path]
    last = folded[-1]
    if not parts or not (last == parts[-1] if exact else parts[-1] in last):
        return False
    rest = iter(folded[:-1])
    # ancestors match from a word start, so "men" doesn't land in "women"
    return all(any(re.search(r"\b" + re.escape(part), t) for t in rest) for part in parts[:-1])


def resolve(tree: list[dict], category: Union[int, str]) -> int:
    """A category id from an id or a name. A name must pick one category: the
    one whose title it is, else the only one whose path contains it."""
    if isinstance(category, int) or str(category).strip().isdigit():
        cid = int(category)
        if not find(tree, cid):
            raise ToolError(f"No category with id {cid}; look it up with list_categories.")
        return cid
    parts = [p.strip() for p in matching.fold(category).split(">") if p.strip()]
    nodes = list(walk(tree))
    # the last part names the category itself, any before it are ancestors in
    # order, so "Men > Jeans" finds "Men > Clothing > Jeans"
    exact = [(n, p) for n, p in nodes if _in_order(parts, p, exact=True)]
    hits = exact or [(n, p) for n, p in nodes if _in_order(parts, p, exact=False)]
    if not hits and len(parts) == 1 and " " in parts[0]:
        # "Men Jeans" without the separator: read the words as the path
        words = parts[0].split()
        hits = ([(n, p) for n, p in nodes if _in_order(words, p, exact=True)]
                or [(n, p) for n, p in nodes if _in_order(words, p, exact=False)])
    if len(hits) == 1:
        return hits[0][0]["id"]
    if not hits:
        raise ToolError(f"No category matches {category!r}; look it up with list_categories.")
    options = "; ".join(f"{n['id']} {' > '.join(p)}" for n, p in hits[:8])
    raise ToolError(f"{category!r} matches {len(hits)} categories, pass one id: {options}"
                    + (" ..." if len(hits) > 8 else ""))
