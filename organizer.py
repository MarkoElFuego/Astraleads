"""
organizer.py — Batch folder builder and file writer.

Manages:
  - dezeen_scraped/YYYY/batch_XXX/P{N}_slug/ folder structure
  - P{N}_text.txt   — clean article plaintext
  - P{N}_meta.json  — article metadata
  - batch_XXX_prompt_input.txt — ready-to-paste AI prompt input

Articles are grouped by publication year, then by batch within each year.
"""

import json
import re
from datetime import datetime
from pathlib import Path

from state import OUTPUT_ROOT, log

# ── Helpers ───────────────────────────────────────────────────────────────────

def _slugify(text: str, max_len: int = 50) -> str:
    """Convert a title to a filesystem-safe slug."""
    text = text.lower()
    text = re.sub(r"[^\w\s-]", "", text)
    text = re.sub(r"[\s_]+", "-", text).strip("-")
    return text[:max_len]


def _year_folder(year: int) -> Path:
    return OUTPUT_ROOT / str(year)


def _batch_folder(year: int, batch_num: int) -> Path:
    return _year_folder(year) / f"batch_{batch_num:03d}"


def _project_folder(year: int, batch_num: int, project_num_in_batch: int, title: str) -> Path:
    slug = _slugify(title)
    return _batch_folder(year, batch_num) / f"P{project_num_in_batch}_{slug}"


def _detect_resume_state(year: int) -> tuple[int, int]:
    """
    Scan dezeen_scraped/YYYY/ and return (next_batch_num, next_pos_in_batch).

    Looks at existing batch_NNN folders and counts P{N}_* subfolders.
    If the last batch is full (>= batch_size), starts a new batch.
    If it's partial, continues from the next free slot.

    Returns (1, 1) if the year directory is empty or doesn't exist.
    """
    year_dir = _year_folder(year)
    if not year_dir.exists():
        return 1, 1

    batch_dirs = sorted(year_dir.glob("batch_*"))
    if not batch_dirs:
        return 1, 1

    # Find the highest batch number
    last_batch_dir = batch_dirs[-1]
    try:
        batch_num = int(last_batch_dir.name.split("_")[1])
    except (IndexError, ValueError):
        return 1, 1

    # Count existing P* project folders in that batch
    p_folders = [d for d in last_batch_dir.iterdir()
                 if d.is_dir() and re.match(r"P\d+_", d.name)]
    pos_in_batch = len(p_folders) + 1   # next free slot

    log(f"  Resuming {year}: batch_{batch_num:03d}, next position P{pos_in_batch}")
    return batch_num, pos_in_batch


# ── Core writer functions ─────────────────────────────────────────────────────

def save_text(folder: Path, project_num: int, text: str, dry_run: bool = False):
    """Write P{N}_text.txt."""
    if dry_run:
        return
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"P{project_num}_text.txt"
    path.write_text(text, encoding="utf-8")


def save_meta(
    folder: Path,
    project_num: int,
    title: str,
    url: str,
    date_published,
    author: str,
    tags: list[str],
    image_urls: list[str],
    word_count: int,
    dry_run: bool = False,
) -> dict:
    """Write P{N}_meta.json and return the dict."""
    meta = {
        "project_id": f"P{project_num}",
        "title": title,
        "url": url,
        "date": str(date_published) if date_published else None,
        "author": author,
        "tags": tags,
        "image_count": len(image_urls),
        "image_urls": image_urls,
        "word_count": word_count,
        "scraped_at": datetime.now().strftime("%Y-%m-%dT%H:%M:%S"),
    }
    if dry_run:
        return meta
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"P{project_num}_meta.json"
    path.write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")
    return meta


def save_prompt_input(
    year: int,
    batch_num: int,
    projects: list[dict],
    dry_run: bool = False,
) -> Path:
    """
    Write batch_XXX_prompt_input.txt inside dezeen_scraped/YYYY/batch_NNN/.

    projects is a list of dicts with keys: project_num, url, title, date, text
    """
    lines = []
    for p in projects:
        date_str = str(p.get("date", "")) if p.get("date") else "Unknown"
        lines.append(f"[PROJECT {p['project_num']}]")
        lines.append(f"SOURCE_URL: {p['url']}")
        lines.append(f"TITLE: {p['title']}")
        lines.append(f"DATE: {date_str}")
        lines.append("")
        lines.append(p["text"])
        lines.append("")
        lines.append("")

    content = "\n".join(lines)
    bf = _batch_folder(year, batch_num)
    out_path = bf / f"batch_{batch_num:03d}_prompt_input.txt"

    if dry_run:
        return out_path

    bf.mkdir(parents=True, exist_ok=True)
    out_path.write_text(content, encoding="utf-8")
    log(f"  → Batch {batch_num:03d} prompt input saved: {out_path}")
    return out_path


# ── High-level organiser ──────────────────────────────────────────────────────

class BatchOrganizer:
    """
    Keeps track of which batch we are in and how many projects per batch.

    Articles are grouped by publication year first, then batched within the year.
    When the year changes, the current batch is flushed and numbering resets.

    Output structure:
        dezeen_scraped/
            YYYY/
                batch_001/
                    P1_slug/   P1_text.txt   P1_meta.json
                    P2_slug/   ...
                    batch_001_prompt_input.txt
                batch_002/
                    ...
    """

    def __init__(self, batch_size: int = 3, start_batch: int = 1, dry_run: bool = False):
        self.batch_size = batch_size
        self.dry_run = dry_run

        self.current_batch = start_batch
        self.current_year: int = 0          # set on first project
        self._pos_in_batch = 1
        self._batch_projects: list[dict] = []
        self.total_scraped = 0
        self._batches_created = 0

    @property
    def project_num_in_batch(self) -> int:
        return self._pos_in_batch

    @property
    def batches_created(self) -> int:
        return self._batches_created

    def get_project_folder(self, title: str, year: int = 0) -> Path:
        """Return (and create) the folder for the current project."""
        if year == 0:
            year = self.current_year or 2000

        if year != self.current_year:
            # Either first project or year has changed
            if self.current_year:
                # Flush the old year's batch before switching
                self.flush_batch()

            # Auto-detect where to resume for this year
            batch_num, pos_in_batch = _detect_resume_state(year)
            self.current_batch = batch_num
            self._pos_in_batch = pos_in_batch

        self.current_year = year

        folder = _project_folder(year, self.current_batch, self._pos_in_batch, title)
        if not self.dry_run:
            folder.mkdir(parents=True, exist_ok=True)
        return folder

    def record_project(
        self,
        title: str,
        url: str,
        date_published,
        author: str,
        tags: list[str],
        image_urls: list[str],
        word_count: int,
        text: str,
        folder: Path,
    ):
        """Save text + meta files and register project for prompt input."""
        pnum = self._pos_in_batch

        save_text(folder, pnum, text, dry_run=self.dry_run)
        save_meta(
            folder, pnum, title, url, date_published,
            author, tags, image_urls, word_count, dry_run=self.dry_run,
        )

        self._batch_projects.append({
            "project_num": pnum,
            "url": url,
            "title": title,
            "date": date_published,
            "text": text,
        })

        self.total_scraped += 1
        self._pos_in_batch += 1

        # Auto-flush when batch is full
        if self._pos_in_batch > self.batch_size:
            self.flush_batch()

    def flush_batch(self):
        """Write prompt_input.txt for the current batch and advance to the next."""
        if not self._batch_projects:
            return

        save_prompt_input(
            self.current_year, self.current_batch,
            self._batch_projects, dry_run=self.dry_run
        )
        log(f"Batch {self.current_year}/batch_{self.current_batch:03d} complete "
            f"({len(self._batch_projects)} projects).")

        self._batches_created += 1
        self.current_batch += 1
        self._pos_in_batch = 1
        self._batch_projects = []
