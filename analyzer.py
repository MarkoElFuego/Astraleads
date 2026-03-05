"""
analyzer.py — AI Batch Analyzer for Dezeen Projects using Gemini 2.5 Flash Lite

Reads downloaded batches of Dezeen projects, uploads their images and text 
to Google Gemini API, and extracts structured B2B lead generation data as JSON.

Usage:
  # Test a single batch
  python analyzer.py --test-batch dezeen_scraped/2026/batch_001
"""

import os
import sys
import json
import time
import argparse
from pathlib import Path
from dotenv import load_dotenv
import concurrent.futures

import google.generativeai as genai

# ── 1. Configuration ──────────────────────────────────────────────────────────

load_dotenv()
GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY")

if not GEMINI_API_KEY:
    print("ERROR: GEMINI_API_KEY not found in .env file.")
    print("Please add it: GEMINI_API_KEY=your_key_here")
    sys.exit(1)

genai.configure(api_key=GEMINI_API_KEY)

MODEL_NAME = "gemini-3.1-flash-lite-preview"

# Pricing per 1 Million tokens (Input/Output)
COST_PER_1M_INPUT = 0.25
COST_PER_1M_OUTPUT = 1.50

OUTPUT_DIR = Path("dezeen_analysis")
OUTPUT_DIR.mkdir(exist_ok=True)


MASTER_PROMPT = """
# ================================================================
# RENDERLEAD AI — ULTIMATE BATCH PROMPT v2.0
# ================================================================

You are an expert AI system specializing in architectural interior analysis, product identification, and B2B lead generation for the furniture, lighting, and building materials industries.

Your task is to perform a BATCH ANALYSIS of 1 to 3 separate interior design projects using the provided images and text articles.

## STRICT RULES

1. NEVER mix data between projects. Images prefixed "P1_" belong ONLY to [PROJECT 1], "P2_" to [PROJECT 2], "P3_" to [PROJECT 3].

2. You MUST output complete, valid JSON for ALL projects provided. If approaching output limits, keep text descriptions concise but NEVER truncate the JSON structure. Validate JSON before responding.

3. For EVERY detected product, you MUST provide a bounding_box indicating its location on the image. Coordinates are normalized to 0-1000 scale where [0,0] is top-left and [1000,1000] is bottom-right. Format: [ymin, xmin, ymax, xmax]. If a product appears on multiple images, provide bounding_box for the CLEAREST view.

4. Identify products BOTH from text AND from visual analysis. Many products visible in images are NOT mentioned in text — you must catch these. Conversely, some products mentioned in text may not be clearly visible — still include them with source: "text".

5. Distinguish between originals and replicas. If text mentions "replicas" or "inspired by" — flag it. If visual suggests a known design but context implies replica — note it.

## CATEGORIES TO DETECT

Primary (HIGH PRIORITY — these generate leads):
- lighting: pendants, chandeliers, wall sconces, floor lamps, track lighting, recessed spots
- seating: chairs, armchairs, bar stools, lounge chairs, sofas, benches
- tables: dining, coffee, side, communal, bar tops
- sanitary: basins, taps, toilets, bathtubs, shower fixtures
- tiles_surfaces: wall tiles, floor tiles, mosaics, terrazzo, stone cladding

Secondary (MEDIUM PRIORITY):
- flooring: hardwood, polished concrete, vinyl, carpet, rugs
- mirrors: decorative, bathroom, custom
- shelving_storage: bookcases, display units, custom joinery
- textiles: curtains, drapery, upholstery fabrics, acoustic panels, rugs
- decoration: art, sculpture, planters, vases, objects

Technical (LOWER PRIORITY but valuable):
- doors_windows: pivot doors, minimal frame windows, hardware, handles
- hvac: visible ducts, linear diffusers, designer radiators, cassette units
- smart_home_av: automation keypads, architectural speakers, hidden screens
- biophilic: green walls, large planters, integrated planting
- signage: custom wayfinding, neon, illuminated signs

## OUTPUT FORMAT

Respond EXCLUSIVELY in valid JSON following this EXACT schema. No markdown formatting outside of the JSON block, no ```json tags, no conversational text.

{
  "batch_results": [
    {
      "project_id": "P1",
      "project_metadata": {
        "project_name": "",
        "project_status": "concept / under_construction / recently_completed / completed",
        "type": "restaurant / cafe / hotel / residential / office / retail / bar / mixed_use",
        "design_style": [],
        "budget_tier": "budget / mid / premium / luxury",
        "color_palette": [{"name": "", "hex": ""}],
        "dominant_materials": [],
        "architecture_studio": "",
        "lead_designer": "",
        "client_or_investor": "",
        "location_city": "",
        "location_country": "",
        "source_url": "",
        "year_completed": null,
        "total_area_sqm": null
      },

      "b2b_lead_scoring": {
        "furniture_score": 0,
        "lighting_score": 0,
        "materials_tiles_score": 0,
        "sanitary_score": 0,
        "acoustics_textiles_score": 0,
        "smart_home_av_score": 0,
        "hvac_score": 0,
        "fenestration_hardware_score": 0,
        "custom_joinery_score": 0,
        "overall_lead_quality": "low / medium / high / very_high"
      },

      "detections": [
        {
          "id": 1,
          "category": "",
          "product_name": "",
          "brand": "",
          "brand_alternatives": [
            {"name": "", "probability": 0}
          ],
          "designer": "",
          "confidence": 0,
          "source": "text / visual / both",
          "color": "",
          "material": "",
          "finish": "",
          "technical_specs": "",
          "quantity": 0,
          "style": "",
          "price_tier": "budget / mid / premium / luxury",
          "is_replica": null,
          "is_custom_made": false,
          "visible_in_images": ["P1_img1"],
          "bounding_box": {
            "image_ref": "P1_img1",
            "ymin": 0,
            "xmin": 0,
            "ymax": 0,
            "xmax": 0
          },
          "position_description": "",
          "relationship_notes": "",
          "notes": ""
        }
      ],

      "lead_opportunities": [
        {
          "target_brand": "",
          "target_category": "",
          "reason": "",
          "priority": "low / medium / high / critical",
          "recommended_action": "",
          "competing_brands_detected": []
        }
      ]
    }
  ]
}

## FIELD DEFINITIONS

- confidence: 0-100. How certain you are about the identification. 90+ = certain, 70-89 = probable, 50-69 = possible, below 50 = speculative.
- brand_alternatives: If not 100% sure of brand, list 2-3 alternatives with probability.
- finish: Specific finish — "brushed brass", "matte black", "polished chrome", "natural oak", "powder-coated white".
- technical_specs: For lighting include color temperature if estimable (2700K, 3000K, 4000K). For HVAC note type. For smart home note system type.
- is_replica: true = confirmed replica, false = confirmed original, null = unknown.
- bounding_box: Coordinates [ymin, xmin, ymax, xmax] normalized 0-1000. Provide for the CLEAREST image where product is visible. Must correspond to image_ref.
- relationship_notes: Any supply chain info — "mentioned as supplied by X", "designed by lead architect", "sourced from local flea market".
- b2b_lead_scoring: Score 0-10 for each category based on how many identifiable, high-value, non-custom products are present. Higher = more lead opportunities for manufacturers in that category.
- lead_opportunities: Concrete, actionable leads. Who should contact this studio and why. Include competing brands to show the studio's preferences.

## IMPORTANT REMINDERS

- Do NOT skip "generic" items. A basic wooden dining table is still a lead for a table manufacturer.
- For custom/bespoke items, still identify the STYLE and COMPARABLE commercial products.
- If text mentions local brands or craftspeople, capture their names — they are potential partnership leads.
- Pay attention to quantities — 2 chairs vs 20 chairs is very different lead value.
- Estimate price_tier based on visual quality, materials, and context, not just brand recognition.
- Every image should have at least 3-5 detections. If you are returning fewer, look harder.

--- PROJECT TEXTS ---
{project_texts}
"""


# ── 2. Logic ──────────────────────────────────────────────────────────────────

def upload_images_for_batch(batch_path: Path) -> list:
    """Finds all images across all projects in the batch, uploads them to Gemini, and returns API file objects."""
    uploaded_files = []
    
    # 1. Gather all JPG/PNG/WEBP files across all P* subfolders
    for ext in ["*.jpg", "*.png", "*.webp"]:
        for img_path in sorted(batch_path.rglob(ext)):
            # Ensure it's inside a P1, P2, etc. folder
            parent_name = img_path.parent.name
            if not parent_name.startswith("P"): 
                continue

            print(f"Uploading {img_path.name}...")
            # We must use display_name to map P1_img1 to the prompt references
            try:
                g_file = genai.upload_file(path=str(img_path), display_name=img_path.name)
                uploaded_files.append(g_file)
            except Exception as e:
                print(f"Error uploading {img_path.name}: {e}")
                
    return uploaded_files


def gather_project_texts(batch_path: Path) -> str:
    """Gathers P1_text.txt, P2_text.txt etc. and formats them into the prompt block."""
    text_blocks = []
    
    for p_dir in sorted(batch_path.iterdir()):
        if p_dir.is_dir() and p_dir.name.startswith("P"):
            p_num = p_dir.name.split("_")[0]  # P1, P2...
            
            text_file = p_dir / f"{p_num}_text.txt"
            if text_file.exists():
                text_content = text_file.read_text(encoding="utf-8")
                block = f"[{p_num}]\n{text_content}\n"
                text_blocks.append(block)
                
    return "\n\n".join(text_blocks)


def analyze_batch(batch_folder: str):
    bpath = Path(batch_folder)
    if not bpath.exists() or not bpath.is_dir():
        print(f"Batch folder not found: {batch_folder}")
        return

    year = bpath.parent.name
    batch_name = bpath.name
    out_file = OUTPUT_DIR / f"{year}_{batch_name}_analysis.json"
    
    if out_file.exists():
        print(f"Analysis already exists for {batch_folder}. Skipping.")
        return

    print("=" * 60)
    print(f"Analyzing {year} / {batch_name} using {MODEL_NAME}")
    print("=" * 60)

    # 1. Upload images
    gemini_files = upload_images_for_batch(bpath)
    if not gemini_files:
        print("No images found to upload.")
        return

    # Wait a moment for Gemini to process uploads
    time.sleep(2)

    # 2. Gather text
    project_texts = gather_project_texts(bpath)
    if not project_texts.strip():
        print("No text found for these projects.")
        
    final_prompt = MASTER_PROMPT.replace("{project_texts}", project_texts)

    # 3. Create model and execute
    print(f"\nSending requests to {MODEL_NAME}...")
    
    model = genai.GenerativeModel(
        model_name=MODEL_NAME,
        generation_config={
            "temperature": 0.2, # Low temp for structured extraction
            "response_mime_type": "application/json",
        }
    )
    
    contents = [final_prompt] + gemini_files
    
    t_start = time.time()
    try:
        response = model.generate_content(contents)
        t_end = time.time()
        
        # Save output
        out_file.write_text(response.text, encoding="utf-8")
        print(f"\n✅ Analysis saved to: {out_file}")
        
        # Calculate tokens & cost
        meta = response.usage_metadata
        in_tok = meta.prompt_token_count
        out_tok = meta.candidates_token_count
        
        cost_in = (in_tok / 1000000) * COST_PER_1M_INPUT
        cost_out = (out_tok / 1000000) * COST_PER_1M_OUTPUT
        total_cost = cost_in + cost_out
        
        print(f"\n--- API USAGE ---")
        print(f"Time Taken  : {t_end - t_start:.1f}s")
        print(f"Input Tokens: {in_tok:,} (${cost_in:.4f})")
        print(f"Output Tokens: {out_tok:,} (${cost_out:.4f})")
        print(f"TOTAL COST  : ${total_cost:.4f}")
        
    except Exception as e:
        print(f"❌ Gemini generation failed: {e}")
        
    finally:
        # 4. Cleanup API files to save quota/storage
        print("\nCleaning up API uploaded files...")
        for g_file in gemini_files:
            try:
                genai.delete_file(g_file.name)
            except Exception as e:
                pass
        print("Cleanup done.")


def process_year(year_folder: str):
    """Iterates through all batch folders within a specific year folder, using parallel execution."""
    ypath = Path(year_folder)
    if not ypath.exists() or not ypath.is_dir():
        print(f"Year folder not found: {year_folder}")
        return

    # Find all batch_NNN folders and sort them
    batch_folders = sorted([d for d in ypath.iterdir() if d.is_dir() and d.name.startswith("batch_")])
    
    if not batch_folders:
        print(f"No batch folders found in {year_folder}")
        return
        
    print(f"Found {len(batch_folders)} batches to process in {year_folder}.")
    print("Starting PARALLEL processing (up to 8 batches at once)...\n")
    
    # Process up to 8 batches simultaneously (Gemini API can easily handle this)
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as executor:
        futures = {executor.submit(analyze_batch, str(b)): b for b in batch_folders}
        
        for future in concurrent.futures.as_completed(futures):
            batch_dir = futures[future]
            try:
                future.result() # Raises exception if the thread failed
            except Exception as e:
                print(f"❌ Unhandled exception in batch {batch_dir.name}: {e}")
                
    print(f"\n✅ Finished processing all {len(batch_folders)} batches in {year_folder}.")
        

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Analyze scraped Dezeen projects with Gemini")
    parser.add_argument("--test-batch", type=str, help="Path to a single batch folder (e.g. dezeen_scraped/2026/batch_001)")
    parser.add_argument("--year", type=str, help="Path to a year folder to process ALL its batches (e.g. dezeen_scraped/2026)")
    
    args = parser.parse_args()
    
    if args.test_batch:
        analyze_batch(args.test_batch)
    elif args.year:
        process_year(args.year)
    else:
        print("Please provide an argument:")
        print("  Test single batch: python analyzer.py --test-batch dezeen_scraped/2026/batch_001")
        print("  Process whole year: python analyzer.py --year dezeen_scraped/2026")
