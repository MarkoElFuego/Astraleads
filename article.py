"""
article.py — Dezeen article HTML parser.

Fetches a single article page and extracts:
  - Title, author, date
  - Tag list (for relevance filtering)
  - Clean article text (plaintext, no HTML)
  - Full-resolution image URLs (from lightbox hrefs, not thumbnails)

Returns an ArticleData dataclass.
"""

import re
import time
import random
from dataclasses import dataclass, field
from datetime import date
from typing import Optional

import requests
from bs4 import BeautifulSoup, Tag

from state import log

# ── HTTP config ───────────────────────────────────────────────────────────────
HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/122.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "en-US,en;q=0.9",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Referer": "https://www.dezeen.com/",
}
REQUEST_TIMEOUT = 30
MAX_RETRIES = 3
RETRY_BACKOFF = 2.0  # seconds multiplier

# Dezeen Showroom disclaimer — strip this from article body
SHOWROOM_DISCLAIMER_START = "Dezeen Showroom offers an affordable space"


@dataclass
class ArticleData:
    url: str
    title: str
    author: str
    date_published: Optional[date]
    tags: list[str]
    text: str               # clean plaintext
    image_urls: list[str]   # full-resolution image URLs, deduplicated
    word_count: int = 0

    def __post_init__(self):
        self.word_count = len(self.text.split())


# ── Internal helpers ──────────────────────────────────────────────────────────

def _fetch_html(url: str) -> Optional[BeautifulSoup]:
    """Fetch article HTML with retry logic. Returns BeautifulSoup or None."""
    for attempt in range(1, MAX_RETRIES + 1):
        try:
            resp = requests.get(url, headers=HEADERS, timeout=REQUEST_TIMEOUT)
            if resp.status_code == 404:
                log(f"  404 Not Found: {url}")
                return None
            resp.raise_for_status()
            return BeautifulSoup(resp.text, "lxml")
        except requests.exceptions.HTTPError as e:
            log(f"  HTTP error (attempt {attempt}/{MAX_RETRIES}): {e}")
        except requests.exceptions.RequestException as e:
            log(f"  Request error (attempt {attempt}/{MAX_RETRIES}): {e}")

        if attempt < MAX_RETRIES:
            sleep = RETRY_BACKOFF * attempt
            time.sleep(sleep)

    log(f"  FAILED after {MAX_RETRIES} attempts: {url}")
    return None


def _extract_title(soup: BeautifulSoup) -> str:
    """Extract article <h1 class='article-title'> title (NOT the site logo h1)."""
    # Primary: <h1 class="article-title"> inside <article>
    h1 = soup.find("h1", class_="article-title")
    if h1:
        return h1.get_text(strip=True)
    # Fallback: first <h1> inside <article> element
    article = soup.find("article")
    if article:
        h1 = article.find("h1")
        if h1:
            return h1.get_text(strip=True)
    return "Unknown Title"


def _extract_author_date(soup: BeautifulSoup) -> tuple[str, Optional[date]]:
    """Extract author name and publication date from author-info div."""
    author = "Dezeen staff"
    pub_date = None

    author_div = soup.find("div", class_="author-info")
    if author_div:
        # Author name is usually in a link
        author_link = author_div.find("a", class_=lambda c: c and "author" in c)
        if not author_link:
            author_link = author_div.find("a")
        if author_link:
            author = author_link.get_text(strip=True)

    # Try <time> tag with datetime attribute
    time_tag = soup.find("time")
    if time_tag and time_tag.get("datetime"):
        raw = time_tag["datetime"][:10]
        try:
            from datetime import datetime
            pub_date = datetime.strptime(raw, "%Y-%m-%d").date()
        except ValueError:
            pass

    return author, pub_date


def _extract_tags(soup: BeautifulSoup) -> list[str]:
    """Extract article tags from the tags div."""
    tags = []
    tag_div = soup.find("div", class_="article-tags")
    if not tag_div:
        # Fallback: look for any tag/category links
        tag_div = soup.find("ul", class_=lambda c: c and "tag" in (c or "").lower())

    if tag_div:
        for link in tag_div.find_all("a"):
            text = link.get_text(strip=True)
            if text:
                tags.append(text)

    return tags


def _extract_text(soup: BeautifulSoup) -> str:
    """
    Extract clean plaintext from the article body.

    - Source: <section class="article-body"> <p> tags
    - Preserves link text (strips <a> tags but keeps text)
    - Strips Dezeen Showroom disclaimer paragraph
    - Returns newline-separated paragraphs
    """
    # Primary: <section class="article-body">
    body = soup.find("section", class_="article-body")
    if not body:
        # Older articles may use main-article-body
        body = soup.find("section", class_="main-article-body")
    if not body:
        # Fallback: entire article element
        body = soup.find("article")
    if not body:
        return ""

    paragraphs = []
    for p in body.find_all("p"):
        # Skip ad containers
        parent_classes = " ".join(p.parent.get("class", []))
        if "ad-loading" in parent_classes or "ad--" in parent_classes:
            continue

        text = p.get_text(separator=" ", strip=True)

        # Skip empty paragraphs
        if not text:
            continue

        # Stop at Dezeen Showroom disclaimer
        if text.startswith(SHOWROOM_DISCLAIMER_START):
            break

        paragraphs.append(text)

    return "\n\n".join(paragraphs)


def _extract_image_urls(soup: BeautifulSoup) -> list[str]:
    """
    Extract full-resolution image URLs.

    Dezeen uses data-lightboximage attribute on ALL <figure> tags:
      - Hero:   <figure class="hero" data-lightboximage="FULL_URL">
      - Body:   <figure data-lightboximage="FULL_URL"> (within article body)
      - Extra:  <div class="extra-lightbox-images"> <figure data-lightboximage="...">

    We collect ALL figure[data-lightboximage] values across the article,
    which catches every image category in one pass.

    Deduplicates while preserving document order.
    """
    seen = set()
    urls = []

    def _add(url: str):
        url = url.strip()
        # Only accept dezeen CDN images
        if url and url not in seen and "dezeen.com" in url:
            seen.add(url)
            urls.append(url)

    # Primary strategy: all <figure data-lightboximage="..."> in the article
    article = soup.find("article")
    search_root = article if article else soup

    for fig in search_root.find_all("figure", attrs={"data-lightboximage": True}):
        img_url = fig.get("data-lightboximage", "").strip()
        if img_url:
            _add(img_url)

    # Fallback: <a data-lightbox href> pattern (older article format)
    if not urls:
        for a in search_root.find_all("a", {"data-lightbox": True}):
            href = a.get("href", "")
            if href:
                _add(href)

    # Last resort: any static.dezeen.com link with image extension
    if not urls:
        for a in soup.find_all("a", href=True):
            href = a["href"]
            if "static.dezeen.com" in href and re.search(r"\.(jpg|jpeg|png|webp)$", href, re.I):
                _add(href)

    return urls


# ── Public API ────────────────────────────────────────────────────────────────

def fetch_article(url: str, delay_range: tuple[float, float] = (1.0, 2.0)) -> Optional[ArticleData]:
    """
    Fetch and parse a single Dezeen article.

    Args:
        url:         Full article URL.
        delay_range: (min, max) seconds to sleep before making the request
                     (pass (0, 0) to skip delay, e.g. for single --url mode).

    Returns:
        ArticleData on success, None on failure (404, parse error, etc.)
    """
    if delay_range != (0, 0):
        time.sleep(random.uniform(*delay_range))

    soup = _fetch_html(url)
    if soup is None:
        return None

    try:
        title = _extract_title(soup)
        author, pub_date = _extract_author_date(soup)
        tags = _extract_tags(soup)
        text = _extract_text(soup)
        image_urls = _extract_image_urls(soup)

        return ArticleData(
            url=url,
            title=title,
            author=author,
            date_published=pub_date,
            tags=tags,
            text=text,
            image_urls=image_urls,
        )
    except Exception as e:
        log(f"  Parse error for {url}: {e}")
        return None


def fetch_tags_only(url: str, delay_range: tuple[float, float] = (1.0, 2.0)) -> Optional[list[str]]:
    """
    Lightweight fetch: only extract tags (for pre-filtering before full scrape).

    Returns list of tags or None on failure.
    """
    if delay_range != (0, 0):
        time.sleep(random.uniform(*delay_range))

    soup = _fetch_html(url)
    if soup is None:
        return None

    try:
        return _extract_tags(soup)
    except Exception as e:
        log(f"  Tag extraction error for {url}: {e}")
        return None
