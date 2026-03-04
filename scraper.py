#!/usr/bin/env python3
"""
scraper.py — RenderLead AI · Dezeen Scraper v1.0
=================================================

Main entry point. Orchestrates the full pipeline:
  sitemap → date filter → relevance filter → scrape → download → batch

Usage examples:
  python scraper.py                                         # last 30 days
  python scraper.py --days 7                                # last 7 days
  python scraper.py --from 2026-01-01 --to 2026-01-31      # date range
  python scraper.py --url https://www.dezeen.com/...        # single article
  python scraper.py --batch-size 5                          # 5 articles per batch
  python scraper.py --resume                                # skip already-scraped URLs
  python scraper.py --dry-run                               # preview only, no downloads
"""

import argparse
import sys
import time
from datetime import date, datetime, timedelta
from pathlib import Path

# ── Local modules ─────────────────────────────────────────────────────────────
from sitemap import get_sitemap_entries, SitemapEntry
from article import fetch_article, ArticleData
from downloader import download_images
from organizer import BatchOrganizer
from filters import is_relevant
from state import (
    load_scraped_urls,
    save_scraped_url,
    load_skipped_urls,
    save_skipped_url,
    log,
    log_separator,
)

BANNER = r"""
  ____                _           _                     _
 |  _ \ ___ _ __   __| | ___ _ __| |    ___  __ _  __| |
 | |_) / _ \ '_ \ / _` |/ _ \ '__| |   / _ \/ _` |/ _` |
 |  _ <  __/ | | | (_| |  __/ |  | |__|  __/ (_| | (_| |
 |_| \_\___|_| |_|\__,_|\___|_|  |_____\___|\__,_|\__,_|

  Dezeen Scraper v1.0  ·  www.dezeen.com  ·  RenderLead AI
"""


# ── CLI ───────────────────────────────────────────────────────────────────────

def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(
        description="Dezeen interior/product scraper for AI batch analysis.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    date_group = p.add_mutually_exclusive_group()
    date_group.add_argument(
        "--days", type=int, default=30,
        help="Scrape articles from the last N days (default: 30).",
    )
    date_group.add_argument(
        "--from", dest="date_from", metavar="YYYY-MM-DD",
        help="Start date of the range (use with --to).",
    )
    p.add_argument(
        "--to", dest="date_to", metavar="YYYY-MM-DD",
        help="End date of the range (default: today). Requires --from.",
    )
    p.add_argument(
        "--url", metavar="URL",
        help="Scrape a single article URL (ignores date filters).",
    )
    p.add_argument(
        "--batch-size", type=int, default=3, metavar="N",
        help="Number of articles per batch folder (default: 3).",
    )
    p.add_argument(
        "--resume", action="store_true",
        help="Skip URLs already recorded in scraped_urls.json.",
    )
    p.add_argument(
        "--dry-run", action="store_true",
        help="Preview what would be scraped — no files written, no downloads.",
    )
    p.add_argument(
        "--urls-file", metavar="PATH",
        help=(
            "Path to a text file with one Dezeen URL per line. "
            "Use this when the sitemap is blocked (see get_urls_helper.js)."
        ),
    )
    return p.parse_args()


def resolve_date_range(args: argparse.Namespace) -> tuple[date, date]:
    """Return (date_from, date_to) based on CLI arguments."""
    today = date.today()

    if args.date_from:
        try:
            d_from = datetime.strptime(args.date_from, "%Y-%m-%d").date()
        except ValueError:
            sys.exit(f"ERROR: --from date '{args.date_from}' is not in YYYY-MM-DD format.")
        if args.date_to:
            try:
                d_to = datetime.strptime(args.date_to, "%Y-%m-%d").date()
            except ValueError:
                sys.exit(f"ERROR: --to date '{args.date_to}' is not in YYYY-MM-DD format.")
        else:
            d_to = today
    else:
        d_to = today
        d_from = today - timedelta(days=args.days)

    if d_from > d_to:
        sys.exit(f"ERROR: --from ({d_from}) must be before --to ({d_to}).")

    return d_from, d_to


# ── Single-article mode ───────────────────────────────────────────────────────

def scrape_single(url: str, batch_size: int, dry_run: bool):
    """Scrape exactly one article by URL."""
    log(f"Single-article mode: {url}")

    organizer = BatchOrganizer(batch_size=batch_size, dry_run=dry_run)
    scraped = load_scraped_urls()
    skipped = load_skipped_urls()

    article = fetch_article(url, delay_range=(0, 0))
    if article is None:
        log(f"FAILED: Could not fetch article {url}")
        save_skipped_url(url, "fetch_error", skipped)
        return

    log(f"  Title   : {article.title}")
    log(f"  Tags    : {', '.join(article.tags) or 'none'}")
    log(f"  Images  : {len(article.image_urls)}")
    log(f"  Words   : {article.word_count}")

    if dry_run:
        log("[DRY-RUN] No files written.")
        return

    folder = organizer.get_project_folder(
        article.title,
        year=article.date_published.year if article.date_published else 0,
    )
    pnum = organizer.project_num_in_batch

    downloaded = download_images(
        article.image_urls, folder, pnum,
        delay_range=(0.5, 1.0), dry_run=dry_run,
    )
    log(f"  → Downloaded {len(downloaded)} image(s)")

    organizer.record_project(
        title=article.title,
        url=article.url,
        date_published=article.date_published,
        author=article.author,
        tags=article.tags,
        image_urls=article.image_urls,
        word_count=article.word_count,
        text=article.text,
        folder=folder,
    )
    organizer.flush_batch()

    save_scraped_url(url, scraped)
    log(f"  → Saved to {folder}")


# ── Multi-article (sitemap) mode ─────────────────────────────────────────────

def scrape_batch(args: argparse.Namespace, d_from: date, d_to: date):
    """Full pipeline: sitemap → filter → scrape → download → batch."""

    log(f"Date range: {d_from}  →  {d_to}")
    log_separator()

    # ── 1. Load state ─────────────────────────────────────────────────────────
    scraped = load_scraped_urls() if args.resume else set()
    skipped = load_skipped_urls()

    if args.resume and scraped:
        log(f"Resuming: {len(scraped)} URLs already scraped, will skip them.")

    # ── 2. Fetch / load entries ───────────────────────────────────────────────
    urls_file = Path(args.urls_file) if args.urls_file else None
    if urls_file and not urls_file.exists():
        log(f"ERROR: --urls-file '{urls_file}' not found.")
        return

    entries = get_sitemap_entries(d_from, d_to, urls_file=urls_file)

    log_separator()
    log(f"Matching entries in date range  : {len(entries)}")

    # Filter out entries with no image in sitemap (quick pre-filter)
    entries_with_image = [e for e in entries if e.has_image]
    log(f"Entries with sitemap image flag : {len(entries_with_image)}")

    # Remove already-scraped URLs
    if args.resume:
        entries_with_image = [e for e in entries_with_image if e.url not in scraped]
        log(f"After dedup (--resume)         : {len(entries_with_image)}")

    if not entries_with_image:
        log("Nothing to scrape. Exiting.")
        return

    # ── 3. Set up organizer ───────────────────────────────────────────────────
    # Determine starting batch number (continue from existing batches)
    from state import OUTPUT_ROOT
    existing_batches = sorted(OUTPUT_ROOT.glob("batch_*")) if OUTPUT_ROOT.exists() else []
    start_batch = len(existing_batches) + 1 if args.resume and existing_batches else 1

    organizer = BatchOrganizer(
        batch_size=args.batch_size,
        start_batch=start_batch,
        dry_run=args.dry_run,
    )

    # ── 4. Scrape loop ────────────────────────────────────────────────────────
    total = len(entries_with_image)
    scraped_count = 0
    skipped_count = 0
    img_total = 0
    t_start = time.time()

    for idx, entry in enumerate(entries_with_image, start=1):
        url = entry.url
        log_separator()
        log(f"Article {idx}/{total}: {url}")

        # ── 4a. Fetch & parse article ─────────────────────────────────────────
        # Add polite delay between requests
        article = fetch_article(url, delay_range=(1.0, 2.0))

        if article is None:
            reason = "fetch_error"
            log(f"  SKIP: {reason}")
            save_skipped_url(url, reason, skipped)
            skipped_count += 1
            continue

        log(f"  Title  : {article.title}")
        log(f"  Date   : {article.date_published}")
        log(f"  Tags   : {', '.join(article.tags) or 'none'}")

        # ── 4b. Relevance filter ──────────────────────────────────────────────
        relevant, reason = is_relevant(article.tags)
        if not relevant:
            log(f"  SKIP: {reason}")
            save_skipped_url(url, reason, skipped)
            skipped_count += 1
            continue

        log(f"  Filter : {reason}")

        if not article.image_urls:
            log("  SKIP: no_images")
            save_skipped_url(url, "no_images", skipped)
            skipped_count += 1
            continue

        log(f"  Images : {len(article.image_urls)} full-res URLs found")
        log(f"  Words  : {article.word_count}")

        # ── 4c. Download images ───────────────────────────────────────────────
        folder = organizer.get_project_folder(
            article.title,
            year=article.date_published.year if article.date_published else 0,
        )
        pnum = organizer.project_num_in_batch

        downloaded = download_images(
            article.image_urls,
            folder,
            pnum,
            delay_range=(0.5, 1.5),
            dry_run=args.dry_run,
        )
        img_total += len(downloaded)

        if not downloaded:
            log("  SKIP: all images failed or too small")
            save_skipped_url(url, "no_valid_images", skipped)
            skipped_count += 1
            continue

        log(f"  → Downloaded {len(downloaded)} image(s)")

        # ── 4d. Write text + meta → record in batch ───────────────────────────
        organizer.record_project(
            title=article.title,
            url=article.url,
            date_published=article.date_published,
            author=article.author,
            tags=article.tags,
            image_urls=article.image_urls,
            word_count=article.word_count,
            text=article.text,
            folder=folder,
        )
        log(f"  → Saved to {folder}")

        if not args.dry_run:
            save_scraped_url(url, scraped)

        scraped_count += 1

    # ── 5. Flush final partial batch ──────────────────────────────────────────
    organizer.flush_batch()

    # ── 6. Summary ────────────────────────────────────────────────────────────
    elapsed = time.time() - t_start
    mins, secs = divmod(int(elapsed), 60)

    batches_done = organizer.batches_created

    log_separator()
    log("=" * 50)
    log("SUMMARY")
    log("=" * 50)
    log(f"  Scraped        : {scraped_count} articles")
    log(f"  Batches created: {batches_done}")
    log(f"  Images DL'd    : {img_total}")
    log(f"  Skipped        : {skipped_count}")
    log(f"  Total time     : {mins}m {secs}s")
    if args.dry_run:
        log("  [DRY-RUN] No files were written.")
    log("=" * 50)


# ── Entry point ───────────────────────────────────────────────────────────────

def main():
    print(BANNER)
    log_separator()

    args = parse_args()

    # ── Dry-run banner ────────────────────────────────────────────────────────
    if args.dry_run:
        log("DRY-RUN mode — no files will be written, no images downloaded.")

    # ── Single-article mode ───────────────────────────────────────────────────
    if args.url:
        scrape_single(url=args.url, batch_size=args.batch_size, dry_run=args.dry_run)
        return

    # ── Multi-article (sitemap) mode ──────────────────────────────────────────
    d_from, d_to = resolve_date_range(args)
    scrape_batch(args, d_from, d_to)


if __name__ == "__main__":
    main()
