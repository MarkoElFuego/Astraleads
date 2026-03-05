"""
filters.py — Relevance filtering for Dezeen articles.

Decides whether an article is worth scraping based on its tag list.
Uses substring matching: a tag CONTAINS any keyword → it matches.
This handles Dezeen's composite tags like "Residential architecture and interiors",
"Portuguese houses", "Renovations" etc.
"""

# ── Keywords: a tag is accepted if it CONTAINS any of these (case-insensitive) ─
ACCEPT_KEYWORDS = {
    # Interiors / spaces
    "interior", "interiors",
    "living room", "bedroom", "kitchen", "bathroom", "lobby",

    # Dwelling types
    "house", "houses", "home", "homes",
    "apartment", "flat", "loft", "penthouse", "villa", "cottage",
    "cabin", "farmhouse", "bungalow", "townhouse",

    # Hospitality
    "hotel", "hostel", "resort", "motel", "spa", "wellness",
    "restaurant", "cafe", "bar", "lounge", "bistro",

    # Commercial / working
    "office", "workspace", "co-working", "studio", "showroom",
    "retail", "store", "shop", "boutique", "gallery",
    "clinic", "library",

    # Transformations
    "renovation", "renovations", "refurbishment", "conversion",
    "restoration", "remodel", "revamp", "adaptive reuse",

    # Dezeen's own tags
    "dezeen showroom",
    "residential architecture",
}

# ── Keywords that disqualify an article (unless an ACCEPT keyword also hits) ─
REJECT_KEYWORDS = {
    "opinion", "podcast", "video", "jobs", "obituary",
    "competitions", "shortlist", "award",
    "dezeen agenda", "dezeen debate", "dezeen weekly",
}


def _contains_any(tag: str, keywords: set) -> bool:
    """Return True if tag contains any of the keywords (case-insensitive)."""
    t = tag.lower().strip()
    return any(kw in t for kw in keywords)


def is_relevant(tags: list[str]) -> tuple[bool, str]:
    """
    Decide whether an article is relevant for scraping.

    Args:
        tags: List of tag strings as extracted from the article HTML.

    Returns:
        (is_relevant: bool, reason: str) — reason is used for logging.
    """
    has_accept = any(_contains_any(t, ACCEPT_KEYWORDS) for t in tags)
    has_reject = any(_contains_any(t, REJECT_KEYWORDS) for t in tags)

    if has_accept and has_reject:
        # Accept wins — e.g. a hotel article tagged "dezeen debate" still counts
        return True, "accepted (mixed signals, accept wins)"

    if has_accept:
        return True, "accepted"

    if has_reject:
        matched = [t for t in tags if _contains_any(t, REJECT_KEYWORDS)]
        return False, f"rejected ({', '.join(sorted(matched[:3]))})"

    return False, "no relevant tags"
