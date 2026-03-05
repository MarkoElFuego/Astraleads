#!/usr/bin/env python3
"""
analyzer.py — RenderLead AI · Dezeen Batch Analyzer v2.0
=========================================================

Uses Claude Sonnet 4.6 via the Anthropic BATCH API for async, low-cost,
parallel processing. Integrates prompt caching to reduce costs on repeated
runs. Provides full token + cost tracking per batch.

Usage:
  # Submit one batch for analysis (returns immediately, saves a job ID)
  python analyzer.py --submit dezeen_scraped/2026/batch_001

  # Check status and download results for a pending job
  python analyzer.py --poll dezeen_scraped/2026/batch_001

  # Submit ALL batches in a year folder (async, non-blocking)
  python analyzer.py --submit-year dezeen_scraped/2026

  # Check and download all pending jobs for a year
  python analyzer.py --poll-year dezeen_scraped/2026

  # List all pending / active batch jobs saved locally
  python analyzer.py --list-jobs
"""

import os
import sys
import json
import base64
import time
import argparse
from pathlib import Path
from datetime import datetime
from dotenv import load_dotenv
import anthropic

# ── 1. Configuration ──────────────────────────────────────────────────────────

load_dotenv()
ANTHROPIC_API_KEY = os.environ.get("ANTHROPIC_API_KEY")

if not ANTHROPIC_API_KEY:
    print("ERROR: ANTHROPIC_API_KEY not found in .env file.")
    print("Please add it: ANTHROPIC_API_KEY=sk-ant-...")
    sys.exit(1)

client = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)

MODEL = "claude-sonnet-4-5"      # Claude Sonnet 4.6 (Batch API name)
MAX_TOKENS = 16384                 # Max output per request — real test showed ~16k tokens per 3-project batch

# ── Pricing (Batch API — 50% discount) ───────────────────────────────────────
# Sonnet 4.6 Batch: $1.50 / MTok input,  $7.50 / MTok output
# Cache write (1h):  2x input price → $3.00 / MTok
# Cache read:        0.1x input price → $0.15 / MTok
PRICE_INPUT_PER_M      = 1.50   # batch input
PRICE_OUTPUT_PER_M     = 7.50   # batch output
PRICE_CACHE_WRITE_PER_M = 3.00  # 1-hour cache write at 2x batch input
PRICE_CACHE_READ_PER_M  = 0.15  # cache read at 0.1x batch input

# ── Output directories ────────────────────────────────────────────────────────
OUTPUT_DIR  = Path("dezeen_analysis")
JOBS_DIR    = Path("dezeen_analysis/.jobs")
OUTPUT_DIR.mkdir(exist_ok=True)
JOBS_DIR.mkdir(exist_ok=True)

MAX_IMAGES_PER_PROJECT = 3   # Never send more than 3 images per project

# ── 2. Master Prompt (cached) ─────────────────────────────────────────────────

MASTER_PROMPT = """You are an expert Senior Art Director and 3D Architectural Visualization Consultant. 
Your task is to analyze architectural project texts and images to identify potential clients for "Renderus", a high-end 3D rendering studio.

## STRICT RULES

1. NEVER mix data between projects. Images prefixed "P1_" belong ONLY to [PROJECT 1], "P2_" to [PROJECT 2], "P3_" to [PROJECT 3].
2. You MUST output complete, valid JSON for ALL 3 projects. Validate JSON structure before responding. NEVER truncate the JSON.
3. Your primary objective is to evaluate if the project is a concept/unbuilt and strictly grade the quality of the 3D visual presentation.

## OUTPUT FORMAT

Respond EXCLUSIVELY in valid JSON. No markdown formatting, no ```json blocks, no conversational text.

{
  "batch_results": [
    {
      "project_id": "P1",
      "project_metadata": {
        "architecture_studio": "Name of the studio (extract from text/credits)",
        "location_city": "City or Country",
        "project_name": "Name of the project",
        "project_status": "concept, competition, under_construction, or completed",
        "visuals_type": "render, photograph, sketch, or mixed"
      },
      "3d_lead_analysis": {
        "render_quality_score": 0,
        "suspected_software": "Guess the software used based on lighting, foliage, and materials (e.g., 'Enscape/Lumion' for plastic looks, 'V-Ray/Corona' for photorealism)",
        "critique": "Provide a 1-sentence harsh but professional critique of the 3D renders. Focus on lighting, materials (wood/concrete/glass), and overall atmosphere.",
        "pitch_angle": "Write a 1-sentence customized sales angle for Renderus. Explain why upgrading to 20-year-experience-level photorealism would help them sell this specific project better to investors."
      }
    }
  ]
}

## FIELD DEFINITIONS

- render_quality_score: 1-10 (If photographs, set to 0. If renders, 1 = basic SketchUp/Lumion, flat lighting; 10 = hyper-realistic Corona/V-Ray/Unreal, cinematic lighting).
- suspected_software: Describe the potential tools or pipelines used.
- critique: Be direct. Developers and architects need to know if their visuals are hurting property sales.
- pitch_angle: Offer Renderus as the specific solution for high-end off-plan sales.

--- PROJECT TEXTS ---
"""


# ── 3. Helpers ────────────────────────────────────────────────────────────────

def _encode_image(path: Path) -> tuple[str, str]:
    """Return (base64_data, media_type) for a local image file."""
    ext = path.suffix.lower()
    mime_map = {".jpg": "image/jpeg", ".jpeg": "image/jpeg",
                ".png": "image/png", ".webp": "image/webp"}
    media_type = mime_map.get(ext, "image/jpeg")
    data = base64.standard_b64encode(path.read_bytes()).decode("utf-8")
    return data, media_type


def _gather_images(p_dir: Path, p_label: str) -> list[dict]:
    """
    Collect up to MAX_IMAGES_PER_PROJECT images from a P* folder.
    Returns a list of Anthropic content blocks (image type).
    """
    imgs = []
    for ext in ["*.jpg", "*.jpeg", "*.png", "*.webp"]:
        for f in sorted(p_dir.glob(ext)):
            imgs.append(f)
    # Limit to top N
    imgs = imgs[:MAX_IMAGES_PER_PROJECT]

    blocks = []
    for img_path in imgs:
        b64, mime = _encode_image(img_path)
        blocks.append({
            "type": "image",
            "source": {
                "type": "base64",
                "media_type": mime,
                "data": b64,
            }
        })
        # Label image so AI knows the prefix
        blocks.append({
            "type": "text",
            "text": f"[Image above is: {img_path.name}]"
        })
    return blocks


def _gather_texts(batch_path: Path) -> str:
    """Read batch_XXX_prompt_input.txt (pre-built by scraper)."""
    txt_files = list(batch_path.glob("batch_*_prompt_input.txt"))
    if txt_files:
        return txt_files[0].read_text(encoding="utf-8")
    # Fallback: build from individual text files
    blocks = []
    for p_dir in sorted(batch_path.iterdir()):
        if p_dir.is_dir() and p_dir.name.startswith("P"):
            p_num = p_dir.name.split("_")[0]
            tf = p_dir / f"{p_num}_text.txt"
            if tf.exists():
                blocks.append(f"[{p_num}]\n{tf.read_text(encoding='utf-8')}\n")
    return "\n\n".join(blocks)


def _compute_cost(usage) -> dict:
    """Calculate cost breakdown from Anthropic usage object."""
    # usage has input_tokens, output_tokens, cache_creation_input_tokens, cache_read_input_tokens
    inp   = getattr(usage, "input_tokens", 0)
    out   = getattr(usage, "output_tokens", 0)
    c_wrt = getattr(usage, "cache_creation_input_tokens", 0)
    c_rd  = getattr(usage, "cache_read_input_tokens", 0)

    cost_inp   = (inp   / 1_000_000) * PRICE_INPUT_PER_M
    cost_out   = (out   / 1_000_000) * PRICE_OUTPUT_PER_M
    cost_cwrt  = (c_wrt / 1_000_000) * PRICE_CACHE_WRITE_PER_M
    cost_crd   = (c_rd  / 1_000_000) * PRICE_CACHE_READ_PER_M
    total      = cost_inp + cost_out + cost_cwrt + cost_crd

    return {
        "input_tokens":        inp,
        "output_tokens":       out,
        "cache_write_tokens":  c_wrt,
        "cache_read_tokens":   c_rd,
        "cost_input_usd":      round(cost_inp,  6),
        "cost_output_usd":     round(cost_out,  6),
        "cost_cache_write_usd": round(cost_cwrt, 6),
        "cost_cache_read_usd": round(cost_crd,  6),
        "total_cost_usd":      round(total,     6),
    }


def _print_cost(batch_name: str, cost: dict):
    print(f"\n{'─'*50}")
    print(f"  Batch: {batch_name}")
    print(f"  Input tokens  : {cost['input_tokens']:,}   (${cost['cost_input_usd']:.4f})")
    print(f"  Output tokens : {cost['output_tokens']:,}   (${cost['cost_output_usd']:.4f})")
    if cost['cache_write_tokens']:
        print(f"  Cache write   : {cost['cache_write_tokens']:,}   (${cost['cost_cache_write_usd']:.4f})")
    if cost['cache_read_tokens']:
        print(f"  Cache read    : {cost['cache_read_tokens']:,}   (${cost['cost_cache_read_usd']:.4f})")
    print(f"  ── TOTAL COST : ${cost['total_cost_usd']:.4f}")
    print(f"{'─'*50}")


def _job_file(batch_path: Path) -> Path:
    """Return path to the local job-state JSON for a given batch folder."""
    key = f"{batch_path.parent.name}_{batch_path.name}"
    return JOBS_DIR / f"{key}.json"


def _save_job(batch_path: Path, batch_id: str, custom_id: str):
    job = {
        "batch_id": batch_id,
        "custom_id": custom_id,
        "batch_folder": str(batch_path),
        "submitted_at": datetime.now().isoformat(),
        "status": "pending",
    }
    _job_file(batch_path).write_text(json.dumps(job, indent=2), encoding="utf-8")


def _load_job(batch_path: Path) -> dict | None:
    jf = _job_file(batch_path)
    if jf.exists():
        return json.loads(jf.read_text(encoding="utf-8"))
    return None


def _build_request_body(batch_path: Path) -> tuple[str, list]:
    """
    Build the Anthropic messages content for one batch folder.
    Returns (custom_id, messages_content_list).
    """
    # Collect images from all P* folders
    p_dirs = sorted([d for d in batch_path.iterdir()
                     if d.is_dir() and d.name.startswith("P")])

    content_blocks = []

    # ── System prompt injected as first user block with cache_control ─────────
    # We attach cache_control to the large prompt so it's cached across calls.
    content_blocks.append({
        "type": "text",
        "text": MASTER_PROMPT,
        "cache_control": {"type": "ephemeral"}   # 5-min cache (use "persistent" for 1-hour)
    })

    # ── Project images ────────────────────────────────────────────────────────
    for p_dir in p_dirs:
        p_label = p_dir.name.split("_")[0]   # "P1", "P2", "P3"
        content_blocks.append({
            "type": "text",
            "text": f"\n\n--- Images for {p_label} ---"
        })
        content_blocks.extend(_gather_images(p_dir, p_label))

    # ── Project texts (already formatted nicely by scraper) ───────────────────
    texts = _gather_texts(batch_path)
    content_blocks.append({
        "type": "text",
        "text": f"\n\n--- PROJECT TEXTS ---\n{texts}"
    })

    custom_id = f"{batch_path.parent.name}_{batch_path.name}"
    return custom_id, content_blocks


# ── 4. Submit ─────────────────────────────────────────────────────────────────

def submit_batch(batch_folder: str, force: bool = False):
    """
    Submit one batch folder to the Anthropic Batch API.
    Saves the batch_id + custom_id to a local .jobs/<key>.json file.
    Returns immediately — does NOT wait for completion.
    """
    bpath = Path(batch_folder)
    if not bpath.exists():
        print(f"ERROR: Batch folder not found: {bpath}")
        return

    # Check if already submitted
    if not force:
        existing = _load_job(bpath)
        if existing and existing.get("status") not in ("completed", "failed"):
            print(f"Already submitted: {bpath.name} (batch_id={existing['batch_id']}). "
                  f"Use --force to resubmit.")
            return

    year      = bpath.parent.name
    batch_name = bpath.name

    # Check output already exists
    out_file = OUTPUT_DIR / f"{year}_{batch_name}_analysis.json"
    if out_file.exists() and not force:
        print(f"Analysis already exists for {batch_folder}. Skipping.")
        return

    print(f"▶  Submitting {year}/{batch_name} ...")
    custom_id, content = _build_request_body(bpath)

    # Build the batch request with retry logic for connection/502 errors
    max_retries = 3
    for attempt in range(max_retries):
        try:
            message_batch = client.messages.batches.create(
                requests=[
                    {
                        "custom_id": custom_id,
                        "params": {
                            "model": MODEL,
                            "max_tokens": MAX_TOKENS,
                            "messages": [
                                {"role": "user", "content": content}
                            ],
                        }
                    }
                ]
            )
            break # Success
        except Exception as e:
            if attempt < max_retries - 1:
                print(f"   ! Connection error ({type(e).__name__}). Retrying in {2 ** attempt}s...")
                import time
                time.sleep(2 ** attempt)
            else:
                print(f"   ! Failed to submit batch after {max_retries} attempts. Error: {e}")
                return # Skip saving job if it completely failed

    _save_job(bpath, message_batch.id, custom_id)
    print(f"   ✓ Submitted! batch_id = {message_batch.id}")
    print(f"   Job saved → {_job_file(bpath)}")


# ── 5. Poll / Download ────────────────────────────────────────────────────────

def poll_batch(batch_folder: str, wait: bool = False):
    """
    Check status of a submitted batch and download results if ready.
    Set wait=True to block until done (polls every 30s).
    """
    bpath = Path(batch_folder)
    job   = _load_job(bpath)
    if not job:
        print(f"No pending job found for {bpath.name}. Submit it first.")
        return

    batch_id  = job["batch_id"]
    custom_id = job["custom_id"]
    year      = bpath.parent.name
    batch_name = bpath.name
    out_file  = OUTPUT_DIR / f"{year}_{batch_name}_analysis.json"

    while True:
        mb = client.messages.batches.retrieve(batch_id)
        status = mb.processing_status

        print(f"[{datetime.now().strftime('%H:%M:%S')}] {batch_name}: {status}")

        if status == "ended":
            # Iterate results
            total_cost = {
                "input_tokens": 0, "output_tokens": 0,
                "cache_write_tokens": 0, "cache_read_tokens": 0,
                "cost_input_usd": 0, "cost_output_usd": 0,
                "cost_cache_write_usd": 0, "cost_cache_read_usd": 0,
                "total_cost_usd": 0
            }
            results = []

            for result in client.messages.batches.results(batch_id):
                if result.custom_id != custom_id:
                    continue
                if result.result.type == "succeeded":
                    msg = result.result.message
                    cost = _compute_cost(msg.usage)
                    for k in total_cost:
                        total_cost[k] += cost.get(k, 0)

                    # Parse JSON from response
                    raw_text = msg.content[0].text
                    try:
                        data = json.loads(raw_text)
                    except json.JSONDecodeError as e:
                        print(f"   ⚠ JSON parse error: {e}")
                        data = {"raw": raw_text, "parse_error": str(e)}

                    results.append({
                        "custom_id": custom_id,
                        "analysis": data,
                        "token_usage": cost,
                        "analyzed_at": datetime.now().isoformat(),
                    })
                else:
                    print(f"   ✗ Request failed: {result.result.error}")

            if results:
                # Merge all results (should be 1 per batch call)
                final = results[0] if len(results) == 1 else {"multi": results}
                out_file.write_text(
                    json.dumps(final, indent=2, ensure_ascii=False),
                    encoding="utf-8"
                )
                print(f"\n   ✅  Analysis saved → {out_file}")
                _print_cost(batch_name, total_cost)

                # Update local job status
                job["status"] = "completed"
                job["completed_at"] = datetime.now().isoformat()
                job["total_cost_usd"] = round(total_cost["total_cost_usd"], 6)
                _job_file(bpath).write_text(json.dumps(job, indent=2), encoding="utf-8")
            else:
                print(f"   ✗  No results found for {batch_name}")
                job["status"] = "failed"
                _job_file(bpath).write_text(json.dumps(job, indent=2), encoding="utf-8")
            break

        elif status in ("canceling", "canceled"):
            print(f"   ✗ Batch was canceled: {batch_id}")
            job["status"] = "failed"
            _job_file(bpath).write_text(json.dumps(job, indent=2), encoding="utf-8")
            break

        if not wait:
            print("   Not ready yet. Run --poll again later.")
            break

        time.sleep(30)


# ── 6. Year-level helpers ─────────────────────────────────────────────────────

def submit_year(year_folder: str, force: bool = False):
    """Submit all batch folders in a year directory."""
    ypath = Path(year_folder)
    batches = sorted([d for d in ypath.iterdir() if d.is_dir() and d.name.startswith("batch_")])
    if not batches:
        print(f"No batch folders in {year_folder}")
        return
    print(f"Submitting {len(batches)} batches ...\n")
    for b in batches:
        submit_batch(str(b), force=force)
        time.sleep(0.5)   # Small pause to avoid rate-limit burst
    print(f"\nDone. All {len(batches)} batches submitted.")
    print(f"Run: python analyzer.py --poll-year {year_folder}  (to check status)")


def poll_year(year_folder: str, wait: bool = False):
    """Poll / download results for all batch folders in a year directory."""
    ypath = Path(year_folder)
    batches = sorted([d for d in ypath.iterdir() if d.is_dir() and d.name.startswith("batch_")])
    if not batches:
        print(f"No batch folders in {year_folder}")
        return
    print(f"Polling {len(batches)} batches ...\n")
    for b in batches:
        job = _load_job(b)
        if not job or job.get("status") == "completed":
            continue
        poll_batch(str(b), wait=wait)
        time.sleep(0.2)


def list_jobs():
    """Print a summary of all local job files."""
    jobs = sorted(JOBS_DIR.glob("*.json"))
    if not jobs:
        print("No jobs found.")
        return

    total_cost = 0.0
    print(f"\n{'Batch':<45} {'Status':<12} {'Cost':>10}  {'Submitted'}")
    print("─" * 90)
    for jf in jobs:
        j = json.loads(jf.read_text(encoding="utf-8"))
        cost = j.get("total_cost_usd", "?")
        cost_str = f"${cost:.4f}" if isinstance(cost, float) else str(cost)
        submitted = j.get("submitted_at", "")[:16]
        key = jf.stem
        print(f"  {key:<43} {j.get('status','?'):<12} {cost_str:>10}  {submitted}")
        if isinstance(cost, float):
            total_cost += cost
    print("─" * 90)
    print(f"  Total estimated cost: ${total_cost:.4f}")
    print()


# ── 7. Entry point ────────────────────────────────────────────────────────────

if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="RenderLead AI · Dezeen Analyzer v2.0 — Anthropic Batch API",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )

    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--submit",      metavar="BATCH_FOLDER",
                       help="Submit a single batch folder for async analysis.")
    group.add_argument("--poll",        metavar="BATCH_FOLDER",
                       help="Check status and download results for a submitted batch.")
    group.add_argument("--submit-year", metavar="YEAR_FOLDER",
                       help="Submit ALL batches in a year folder.")
    group.add_argument("--poll-year",   metavar="YEAR_FOLDER",
                       help="Poll all batches in a year folder.")
    group.add_argument("--list-jobs",   action="store_true",
                       help="List all submitted jobs and their statuses.")

    parser.add_argument("--wait",  action="store_true",
                        help="Block and wait until the batch completes (used with --poll).")
    parser.add_argument("--force", action="store_true",
                        help="Force re-submit even if a job already exists.")

    args = parser.parse_args()

    if args.submit:
        submit_batch(args.submit, force=args.force)
    elif args.poll:
        poll_batch(args.poll, wait=args.wait)
    elif args.submit_year:
        submit_year(args.submit_year, force=args.force)
    elif args.poll_year:
        poll_year(args.poll_year, wait=args.wait)
    elif args.list_jobs:
        list_jobs()
