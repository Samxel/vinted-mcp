"""Word matching for the filters that run here rather than at Vinted."""

import re
import unicodedata

_WORD = re.compile(r"[a-z0-9]+")
_FOLD = str.maketrans({"ä": "ae", "ö": "oe", "ü": "ue", "ß": "ss"})


def fold(text: str) -> str:
    """Lowercase, umlauts spelled out, other accents dropped ("Café" -> "cafe")."""
    text = str(text or "").lower().translate(_FOLD)
    return "".join(c for c in unicodedata.normalize("NFKD", text) if not unicodedata.combining(c))


def tokens(text: str) -> set[str]:
    return set(_WORD.findall(fold(text)))


def has_term(words: set[str], term: str) -> bool:
    """`term` is one of `words`, or ends one of them, so "jacke" also hits
    "Lederjacke" but "pro" spares "Prozessor"."""
    term = "".join(_WORD.findall(fold(term)))
    return bool(term) and any(w == term or (len(term) >= 3 and w.endswith(term)) for w in words)
