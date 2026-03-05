#!/usr/bin/env python3
"""
uploader.py — RenderLead AI · Supabase Uploader
================================================

Reads dezeen_analysis/*.json files and upserts them into Supabase.
Idempotent — safe to run multiple times, won't create duplicates.

Usage:
  # Upload all analysis JSON files
  python uploader.py

  # Upload a specific file
  python uploader.py dezeen_analysis/2026_batch_001_analysis.json

  # Dry run — show what would be uploaded without writing to Supabase
  python uploader.py --dry-run

  # Test Supabase connection only
  python uploader.py --test-connection
"""

import os
import sys
import json
import argparse
from pathlib import Path
from datetime import datetime
from dotenv import load_dotenv

try:
    from supabase import create_client, Client
except ImportError:
    print("ERROR: supabase-py not installed. Run: pip install supabase")
    sys.exit(1)

# ── Config ────────────────────────────────────────────────────────────────────

load_dotenv()

SUPABASE_URL         = os.environ.get("SUPABASE_URL", "")
SUPABASE_SERVICE_KEY = os.environ.get("SUPABASE_SERVICE_KEY", "")
ANALYSIS_DIR         = Path("dezeen_analysis")

if not SUPABASE_URL or not SUPABASE_SERVICE_KEY or "your-project" in SUPABASE_URL:
    print("ERROR: Please set SUPABASE_URL and SUPABASE_SERVICE_KEY in your .env file.")
    print("  SUPABASE_URL=https://your-project-id.supabase.co")
    print("  SUPABASE_SERVICE_KEY=eyJ...")
    sys.exit(1)


# ── Helpers ───────────────────────────────────────────────────────────────────

def _safe_int(val):
    try:
        return int(val) if val is not None else None
    except (ValueError, TypeError):
        return None


def _safe_bool(val):
    if val is None:
        return None
    if isinstance(val, bool):
        return val
    if isinstance(val, str):
        return val.lower() in ("true", "1", "yes")
    return bool(val)


def _parse_batch_key(filename: str) -> tuple[str, int, int]:
    """
    '2026_batch_001_analysis.json' → ('2026_batch_001', 2026, 1)
    """
    stem = Path(filename).stem.replace("_analysis", "")
    parts = stem.split("_")
    try:
        year = int(parts[0])
        batch_num = int(parts[2])
    except (IndexError, ValueError):
        year, batch_num = 0, 0
    return stem, year, batch_num


# ── Parsing ───────────────────────────────────────────────────────────────────

def parse_analysis_file(filepath: Path) -> dict:
    """Parse a single analysis JSON file into a dict ready for upload."""
    raw = json.loads(filepath.read_text(encoding="utf-8"))

    # The file may have a wrapping 'analysis' key (from analyzer.py)
    data = raw.get("analysis", raw)
    
    # If the analysis failed to parse in analyzer.py, it stores the raw string
    if "raw" in data and isinstance(data["raw"], str):
        raw_str = data["raw"].strip()
        if raw_str.startswith("```json"):
            raw_str = raw_str[7:]
        elif raw_str.startswith("```"):
            raw_str = raw_str[3:]
        if raw_str.endswith("```"):
            raw_str = raw_str[:-3]
        
        try:
            parsed_data = json.loads(raw_str.strip())
            batch_results = parsed_data.get("batch_results", [])
        except json.JSONDecodeError as e:
            print(f"  ⚠  Failed to decode raw string payload in {filepath.name}: {e}")
            batch_results = []
    else:
        batch_results = data.get("batch_results", [])

    token_usage   = raw.get("token_usage", {})

    batch_key, year, batch_num = _parse_batch_key(filepath.name)

    return {
        "batch_key":    batch_key,
        "year":         year,
        "batch_num":    batch_num,
        "source_file":  filepath.name,
        "token_usage":  token_usage,
        "projects":     batch_results,
    }


def build_visualization_row(lead: dict, batch_key: str, batch_run_id: str) -> dict:
    return {
        "batch_run_id":               batch_run_id,
        "batch_key":                  batch_key,
        "project_id":                 lead.get("project_id", "Unknown"),
        "architecture_studio":        lead.get("architecture_studio"),
        "location_city":              lead.get("location_city"),
        "project_name":               lead.get("project_name"),
        "project_status":             lead.get("project_status"),
        "visuals_type":               lead.get("visuals_type"),
        "render_quality_score":       _safe_int(lead.get("render_quality_score")),
        "suspected_software":         lead.get("suspected_software"),
        "critique":                   lead.get("critique"),
        "pitch_angle":                lead.get("pitch_angle"),
        "status":                     "new",
    }


# ── Upload ────────────────────────────────────────────────────────────────────

def upload_file(filepath: Path, supabase: Client, dry_run: bool = False):
    print(f"\n{'─'*55}")
    print(f"Processing: {filepath.name}")

    parsed = parse_analysis_file(filepath)
    batch_key  = parsed["batch_key"]
    
    # In the new format, the list is exactly under "leads" 
    try:
        raw_data = json.loads(filepath.read_text(encoding="utf-8"))
        leads = raw_data.get("analysis", {}).get("leads", [])
    except Exception as e:
        print(f"Failed to read leads from {filepath.name}: {e}")
        return

    if not leads:
        print("  ⚠  No leads found in this file. Skipping.")
        return

    # ── Upsert batch_run ──────────────────────────────────────────────────────
    batch_run_row = {
        "batch_key":      batch_key,
        "year":           parsed.get("year", 2026),
        "batch_num":      parsed.get("batch_num", 999),
        "source_file":    filepath.name,
        "total_projects": len(leads),
        "token_usage":    parsed.get("token_usage", {}),
    }

    if dry_run:
        print(f"  [DRY-RUN] Would upsert batch_run: {batch_key}")
        print(f"  [DRY-RUN] Would upsert {len(leads)} visualization leads")
        return

    # Upsert batch_run and get its ID
    result = (
        supabase.table("batch_runs")
        .upsert(batch_run_row, on_conflict="batch_key")
        .execute()
    )
    batch_run_id = result.data[0]["id"]
    print(f"  ✓ batch_run upserted (id={batch_run_id[:8]}...)")

    # ── For each lead ───────────────────────────────────────────────────────
    for lead in leads:
        pid = lead.get("project_id", "?")

        # Upsert visualization lead
        lead_row = build_visualization_row(lead, batch_key, batch_run_id)
        proj_result = (
            supabase.table("visualization_leads")
            .upsert(lead_row, on_conflict="batch_key,project_id")
            .execute()
        )
        print(f"  ✓ {pid}: '{lead_row.get('project_name', 'unnamed')}' upserted")

    print(f"  ✅ {filepath.name} uploaded successfully")


# ── Entry point ───────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(
        description="RenderLead AI · Supabase Uploader",
    )
    parser.add_argument("file", nargs="?",
                        help="Path to a single analysis JSON file. If omitted, uploads all files in dezeen_analysis/.")
    parser.add_argument("--dry-run", action="store_true",
                        help="Show what would be uploaded without writing to Supabase.")
    parser.add_argument("--test-connection", action="store_true",
                        help="Test Supabase connection and exit.")
    args = parser.parse_args()

    # Init Supabase client (use service key for full write access)
    supabase: Client = create_client(SUPABASE_URL, SUPABASE_SERVICE_KEY)

    if args.test_connection:
        try:
            supabase.table("batch_runs").select("id").limit(1).execute()
            print("✅ Supabase connection OK!")
        except Exception as e:
            print(f"❌ Connection failed: {e}")
        return

    # Gather files
    if args.file:
        files = [Path(args.file)]
    else:
        files = sorted(ANALYSIS_DIR.glob("*_analysis.json"))
        # Skip files in subdirectories like .jobs/
        files = [f for f in files if f.is_file()]

    if not files:
        print(f"No analysis JSON files found in {ANALYSIS_DIR}/")
        return

    print(f"Found {len(files)} analysis file(s) to process.")
    if args.dry_run:
        print("[DRY-RUN MODE — no data will be written]\n")

    total_projects = 0
    for f in files:
        try:
            parsed = parse_analysis_file(f)
            total_projects += len(parsed["projects"])
            upload_file(f, supabase, dry_run=args.dry_run)
        except Exception as e:
            print(f"  ❌ Error processing {f.name}: {e}")

    print(f"\n{'═'*55}")
    print(f"  Done. Processed {len(files)} file(s), {total_projects} projects.")
    print(f"{'═'*55}")


if __name__ == "__main__":
    main()
