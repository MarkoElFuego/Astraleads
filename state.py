"""
state.py — Persistence layer for scraped/skipped URL tracking and logging.

Manages:
  - scraped_urls.json   : set of successfully scraped URLs (dedup)
  - skipped_urls.json   : {url: reason} for skipped articles
  - scraper_log.txt     : append-only run log
"""

import json
import os
import sys
from datetime import datetime
from pathlib import Path

# Ensure UTF-8 output on Windows (avoids UnicodeEncodeError with CP1252 console)
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

# ── Paths (relative to output root) ─────────────────────────────────────────
OUTPUT_ROOT = Path("dezeen_scraped")
SCRAPED_FILE = OUTPUT_ROOT / "scraped_urls.json"
SKIPPED_FILE = OUTPUT_ROOT / "skipped_urls.json"
LOG_FILE = OUTPUT_ROOT / "scraper_log.txt"


def _ensure_output_root():
    OUTPUT_ROOT.mkdir(parents=True, exist_ok=True)


# ── Scraped URLs ─────────────────────────────────────────────────────────────

def load_scraped_urls() -> set[str]:
    """Return the set of previously scraped URLs."""
    _ensure_output_root()
    if SCRAPED_FILE.exists():
        with open(SCRAPED_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        return set(data)
    return set()


def save_scraped_url(url: str, scraped: set[str]):
    """Add url to the scraped set and persist to disk."""
    scraped.add(url)
    _ensure_output_root()
    with open(SCRAPED_FILE, "w", encoding="utf-8") as f:
        json.dump(sorted(scraped), f, indent=2, ensure_ascii=False)


# ── Skipped URLs ─────────────────────────────────────────────────────────────

def load_skipped_urls() -> dict[str, str]:
    """Return {url: reason} dict for previously skipped URLs."""
    _ensure_output_root()
    if SKIPPED_FILE.exists():
        with open(SKIPPED_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return {}


def save_skipped_url(url: str, reason: str, skipped: dict[str, str]):
    """Record a skipped URL with its reason and persist."""
    skipped[url] = reason
    _ensure_output_root()
    with open(SKIPPED_FILE, "w", encoding="utf-8") as f:
        json.dump(skipped, f, indent=2, ensure_ascii=False)


# ── Logging ──────────────────────────────────────────────────────────────────

def log(message: str, print_also: bool = True):
    """Append a timestamped line to scraper_log.txt."""
    _ensure_output_root()
    timestamp = datetime.now().strftime("%Y-%m-%dT%H:%M:%S")
    line = f"[{timestamp}] {message}"
    if print_also:
        print(line)
    with open(LOG_FILE, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def log_separator():
    """Write a visual separator to the log."""
    log("-" * 60)
