"""
filters.py — Relevance filtering for Dezeen articles.

Decides whether an article is worth scraping based on its tag list.
"""

# ── Tags that make an article relevant ──────────────────────────────────────
ACCEPT_TAGS = {
    "interiors",
    "interior",
    "residential",
    "restaurant",
    "hotel",
    "cafe",
    "bar",
    "office",
    "retail",
    "hospitality",
    "house",
    "apartment",
    "renovation",
    "refurbishment",
    "dezeen showroom",
    "showroom",
    "living room",
    "bedroom",
    "kitchen",
    "bathroom",
    "lobby",
    "workspace",
    "co-working",
}

# ── Tags that disqualify an article (unless an ACCEPT tag is also present) ──
REJECT_TAGS = {
    "opinion",
    "interview",
    "video",
    "podcast",
    "events",
    "competitions",
    "jobs",
    "climate",
    "sustainability",
    "politics",
    "obituary",
}


def is_relevant(tags: list[str]) -> tuple[bool, str]:
    """
    Decide whether an article is relevant for scraping.

    Args:
        tags: List of tag strings as extracted from the article HTML.

    Returns:
        (is_relevant: bool, reason: str) — reason is used for logging.
    """
    normalised = {t.lower().strip() for t in tags}

    has_accept = bool(normalised & ACCEPT_TAGS)
    has_reject = bool(normalised & REJECT_TAGS)

    if has_accept and has_reject:
        # Accept tags win — e.g. "interiors" + "sustainability" is still useful
        return True, "accepted (mixed tags, accept wins)"

    if has_accept:
        return True, "accepted"

    if has_reject:
        matched = normalised & REJECT_TAGS
        return False, f"rejected ({', '.join(sorted(matched))})"

    # No matching tags either way: skip (news, tech, etc.)
    return False, "no relevant tags"
