"""
sitemap.py — Dezeen article URL discovery via Jina.ai Reader API.

Dezeen uses Cloudflare WAF which blocks Python HTTP clients on sitemap/index
pages. Individual article pages (/YYYY/MM/DD/slug/) work fine.

SOLUTION: Use Jina.ai's reader API (https://r.jina.ai/) which fetches any URL
through Jina's servers and returns clean, readable content — bypassing
Cloudflare entirely.

Usage:
  - No API key required for moderate use (rate limit: ~10 req/min free)
  - Optional: set JINA_API_KEY env var or edit JINA_API_KEY below for higher limits

Fallback:
  --urls-file path/to/urls.txt  — user-provided list, one URL per line
  (use get_urls_helper.js in browser console to generate this file)
"""

import os
import re
import time
import random
from dataclasses import dataclass
from datetime import date
from typing import Optional
from pathlib import Path

import requests
from dotenv import load_dotenv

from state import log

# Load .env file (if it exists) so JINA_API_KEY is available via os.environ
load_dotenv()

# ── Jina.ai config ────────────────────────────────────────────────────────────
JINA_BASE = "https://r.jina.ai/"

# Set JINA_API_KEY in your .env file for higher rate limits.
# Free tier works without a key (~10 req/min).
JINA_API_KEY: Optional[str] = os.environ.get("JINA_API_KEY") or None

REQUEST_TIMEOUT = 90  # Jina.ai can be slow on large XML files



def _jina_headers() -> dict:
    """Return headers for Jina.ai requests."""
    h = {
        "Accept": "text/plain, text/markdown, */*",
        "User-Agent": "Mozilla/5.0 (compatible; RenderLeadScraper/1.0)",
        "X-Engine": "browser",                  # Forces real browser engine to render full XML
        "X-Retain-Images": "none",              # Faster rendering
    }
    if JINA_API_KEY:
        h["Authorization"] = f"Bearer {JINA_API_KEY}"
    return h


# ── Data model ────────────────────────────────────────────────────────────────

@dataclass
class SitemapEntry:
    url: str
    last_modified: Optional[date]
    has_image: bool


# ── URL utilities ─────────────────────────────────────────────────────────────

ARTICLE_URL_RE = re.compile(
    r"https://www\.dezeen\.com/(\d{4})/(\d{2})/(\d{2})/[\w\-]+/?"
)
SUB_SITEMAP_URL_RE = re.compile(
    r"https://www\.dezeen\.com/post-sitemap(\d+)\.xml"
)


def _parse_date_from_url(url: str) -> Optional[date]:
    """Extract publication date from /YYYY/MM/DD/ in the article URL."""
    m = ARTICLE_URL_RE.search(url)
    if m:
        try:
            return date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
        except ValueError:
            pass
    return None


def _extract_urls_from_text(text: str, pattern: re.Pattern) -> list[str]:
    """Find all non-overlapping URL matches in a block of text."""
    return list(dict.fromkeys(pattern.findall(text)))  # preserving order, dedup


# ── Jina.ai fetch helpers ─────────────────────────────────────────────────────

def _jina_get(url: str, retries: int = 3) -> Optional[str]:
    """
    Fetch a URL via Jina.ai reader and return the plain-text/markdown body.
    Returns None on failure.
    """
    jina_url = JINA_BASE + url
    for attempt in range(1, retries + 1):
        try:
            resp = requests.get(jina_url, headers=_jina_headers(), timeout=REQUEST_TIMEOUT)
            if resp.status_code == 429:
                wait = 10 * attempt
                log(f"  Jina.ai rate limit hit — waiting {wait}s...")
                time.sleep(wait)
                continue
            resp.raise_for_status()
            return resp.text
        except requests.exceptions.RequestException as e:
            log(f"  Jina.ai error (attempt {attempt}/{retries}): {e}")
            if attempt < retries:
                time.sleep(3 * attempt)
    return None


def _get_sub_sitemap_urls() -> list[str]:
    """
    Return sub-sitemap URLs to scan, newest first.

    Strategy A: Fetch the main index via Jina.ai and extract sub-sitemap URLs.
    Strategy B (fast fallback): Return a descending candidate list starting from
                START_N=70 downward. The fetch loop will skip empty/non-existent ones
                and stop as soon as the requested date range is covered.

    Why no binary search: each probe costs one slow Jina.ai request (~5-30s).
    A descending scan is faster because we almost always need only 1-3 sitemaps
    for recent-article runs (7-30 days).
    """
    START_N = 70   # Safe upper bound (Dezeen had ~62 in early 2026)
    MAIN = "https://www.dezeen.com/post-sitemap.xml"

    log(f"Fetching sitemap index via Jina.ai: {MAIN}")
    text = _jina_get(MAIN)

    if text:
        nums = sorted(set(int(n) for n in SUB_SITEMAP_URL_RE.findall(text)))
        if nums:
            sub_urls = [f"https://www.dezeen.com/post-sitemap{n}.xml" for n in nums]
            log(f"  Found {len(sub_urls)} sub-sitemaps via index (latest: post-sitemap{nums[-1]}.xml)")
            return sub_urls

    # Fallback: descending candidate list — caller skips empty ones and stops early
    # (Dezeen currently ends at 61 as of early 2026. Setting START_N=62 gives slight future-proofing).
    START_N = 62
    log(f"  Index unavailable. Scanning downward from post-sitemap{START_N}.xml")
    return [f"https://www.dezeen.com/post-sitemap{n}.xml" for n in range(START_N, 0, -1)]



# ── Sub-sitemap parsing ───────────────────────────────────────────────────────

def _fetch_sub_sitemap(url: str, delay_range: tuple[float, float]) -> list[SitemapEntry]:
    """
    Fetch one sub-sitemap via Jina.ai and return its SitemapEntry list.
    """
    log(f"  Fetching: {url}")
    text = _jina_get(url)
    if not text:
        return []

    # Extract all article URLs from the Jina-rendered text
    # Use finditer (not findall) to get full match strings, not capture-group tuples
    article_urls = list(dict.fromkeys(m.group(0) for m in ARTICLE_URL_RE.finditer(text)))
    
    # Dezeen 404 pages still contain ~23-30 URLs in the footer/sidebar.
    # Real sitemaps contain 500-1000 URLs. If we see < 50, it's a 404 page.
    if len(article_urls) < 50:
        log(f"    → Skipped: likely 404 page ({len(article_urls)} URLs found, threshold 50)")
        return []

    entries = []
    for article_url in article_urls:
        pub_date = _parse_date_from_url(article_url)
        entries.append(SitemapEntry(
            url=article_url,
            last_modified=pub_date,
            has_image=True,  # sitemap entries without images are rare
        ))

    log(f"    → {len(entries)} URLs parsed")
    time.sleep(random.uniform(*delay_range))
    return entries


# ── Strategy 2: User-provided URLs file ──────────────────────────────────────

def _entries_from_file(path: Path) -> list[SitemapEntry]:
    """Load Dezeen article URLs from a plain-text file (one URL per line)."""
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except Exception as e:
        log(f"ERROR reading {path}: {e}")
        return []

    entries = []
    for line in lines:
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if ARTICLE_URL_RE.match(line):
            entries.append(SitemapEntry(
                url=line,
                last_modified=_parse_date_from_url(line),
                has_image=True,
            ))
    log(f"Loaded {len(entries)} article URLs from {path.name}")
    return entries


# ── Public API ────────────────────────────────────────────────────────────────

def get_sitemap_entries(
    date_from: date,
    date_to: date,
    delay_range: tuple[float, float] = (1.5, 3.0),
    urls_file: Optional[Path] = None,
) -> list[SitemapEntry]:
    """
    Discover Dezeen article URLs within date_from..date_to.

    Priority:
      1. --urls-file (user provided) — instant, no API calls
      2. Jina.ai + Dezeen sitemaps — automatic, bypasses Cloudflare

    Args:
        date_from:   Earliest article date to include.
        date_to:     Latest article date to include.
        delay_range: (min, max) seconds between Jina.ai requests.
        urls_file:   Optional path to a text file with one URL per line.

    Returns:
        Deduplicated list of SitemapEntry within the date range, newest first.
    """
    all_entries: dict[str, SitemapEntry] = {}

    # ── 1. User-provided file ─────────────────────────────────────────────────
    if urls_file is not None:
        raw = _entries_from_file(urls_file)
        for e in raw:
            if e.last_modified and date_from <= e.last_modified <= date_to:
                all_entries[e.url] = e
        log(f"After date filter: {len(all_entries)} entries")

    # ── 2. Jina.ai + sitemaps ─────────────────────────────────────────────────
    else:
        if JINA_API_KEY:
            log("Using Jina.ai reader (API key configured)")
        else:
            log("Using Jina.ai reader (free tier — set JINA_API_KEY for higher limits)")

        sub_urls = _get_sub_sitemap_urls()
        if not sub_urls:
            log("ERROR: Could not discover any sub-sitemaps.")
            log("TIP: Use --urls-file with results from get_urls_helper.js")
            return []

        # Iterate newest → oldest (sub_urls already in newest-first order)
        for sub_url in sub_urls:
            entries = _fetch_sub_sitemap(sub_url, delay_range)

            # Skip non-existent sitemaps (Jina returns nothing for 404s)
            if not entries:
                continue

            in_range = [
                e for e in entries
                if e.last_modified and date_from <= e.last_modified <= date_to
            ]
            for e in in_range:
                all_entries[e.url] = e

            # Stop if the NEWEST entry here is before date_from.
            # We use max(), not min(), because sitemaps contain recently modified old articles.
            # We only want to stop when an entire sitemap is completely older than date_from.
            dated = [e.last_modified for e in entries if e.last_modified]
            if dated and max(dated) < date_from:
                log(f"  Reached sitemap where newest article is older than {date_from} -- stopping.")
                break

    # Sort newest first
    result = list(all_entries.values())
    result.sort(key=lambda e: e.last_modified or date.min, reverse=True)
    log(f"Total entries in date range: {len(result)}")
    return result
