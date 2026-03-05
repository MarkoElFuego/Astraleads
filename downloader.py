"""
downloader.py — Full-resolution image downloader for Dezeen articles.

Features:
  - Downloads images from CDN links extracted by article.py
  - Skips images smaller than MIN_DIMENSION (icons/bullets)
  - Renames to P{N}_img{M}.jpg format
  - Retry logic (max 3 attempts)
  - Graceful handling of 404s and corrupt files
"""

import io
import time
import random
from pathlib import Path
from typing import Optional

import requests
from PIL import Image, UnidentifiedImageError

from state import log

# ── Config ────────────────────────────────────────────────────────────────────
HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/122.0.0.0 Safari/537.36"
    ),
    "Referer": "https://www.dezeen.com/",
    "Accept": "image/webp,image/apng,image/*,*/*;q=0.8",
}
REQUEST_TIMEOUT = 60
MAX_RETRIES = 3
RETRY_BACKOFF = 2.0
MIN_DIMENSION = 200  # pixels — skip anything smaller (icons, bullets)


def _download_bytes(url: str) -> Optional[bytes]:
    """Download raw bytes from a URL with retry logic, resilient to chunk drops."""
    for attempt in range(1, MAX_RETRIES + 1):
        try:
            resp = requests.get(url, headers=HEADERS, timeout=REQUEST_TIMEOUT, stream=True)
            if resp.status_code == 404:
                log(f"    Image 404: {url}")
                return None
            resp.raise_for_status()
            
            # Read in chunks to avoid ChunkedEncodingError crashing the whole script
            content = bytearray()
            for chunk in resp.iter_content(chunk_size=8192):
                if chunk:
                    content.extend(chunk)
            return bytes(content)
            
        except (requests.exceptions.RequestException, requests.exceptions.ChunkedEncodingError) as e:
            log(f"    Image download error (attempt {attempt}/{MAX_RETRIES}): {type(e).__name__}")
            if attempt < MAX_RETRIES:
                time.sleep(RETRY_BACKOFF * attempt)

    log(f"    FAILED to download image after {MAX_RETRIES} attempts: {url}")
    return None


def _is_large_enough(data: bytes) -> tuple[bool, str]:
    """
    Check if image dimensions meet the minimum threshold.

    Returns (ok: bool, dimension_str: str) for logging.
    """
    try:
        img = Image.open(io.BytesIO(data))
        w, h = img.size
        desc = f"{w}x{h}"
        return (w >= MIN_DIMENSION and h >= MIN_DIMENSION), desc
    except UnidentifiedImageError:
        return False, "unidentified format"
    except Exception as e:
        return False, f"error: {e}"


def download_images(
    image_urls: list[str],
    dest_folder: Path,
    project_num: int,
    delay_range: tuple[float, float] = (0.5, 1.5),
    dry_run: bool = False,
) -> list[str]:
    """
    Download a list of image URLs into dest_folder.

    Files are saved as P{project_num}_img1.jpg, P{project_num}_img2.jpg, ...

    Args:
        image_urls:    List of full-resolution URLs to download.
        dest_folder:   Directory to save images into (created if needed).
        project_num:   Project number N for file naming (P{N}_img{M}).
        delay_range:   (min, max) seconds to sleep between downloads.
        dry_run:       If True, skip actual downloading — just return planned paths.

    Returns:
        List of saved file paths (as strings). Empty list if nothing saved.
    """
    if not image_urls:
        return []

    saved_paths = []
    img_counter = 1

    for url in image_urls:
        if dry_run:
            filename = f"P{project_num}_img{img_counter}.jpg"
            saved_paths.append(str(dest_folder / filename))
            img_counter += 1
            continue

        data = _download_bytes(url)
        if data is None:
            continue

        ok, dims = _is_large_enough(data)
        if not ok:
            log(f"    Skipping small/invalid image ({dims}): {url}")
            continue

        # Determine extension from URL (default .jpg)
        url_lower = url.lower().split("?")[0]
        if url_lower.endswith(".png"):
            ext = ".png"
        elif url_lower.endswith(".webp"):
            ext = ".webp"
        else:
            ext = ".jpg"

        filename = f"P{project_num}_img{img_counter}{ext}"
        dest_folder.mkdir(parents=True, exist_ok=True)
        dest_path = dest_folder / filename

        try:
            dest_path.write_bytes(data)
            saved_paths.append(str(dest_path))
            img_counter += 1
        except OSError as e:
            log(f"    Failed to write image {filename}: {e}")
            continue

        if delay_range != (0, 0):
            time.sleep(random.uniform(*delay_range))

    return saved_paths
