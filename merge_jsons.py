import json
import argparse
from pathlib import Path

def merge_json_files(output_name="all_batches_merged.json"):
    base_dir = Path("dezeen_analysis")
    merged_results = []
    total_input_tokens = 0
    total_output_tokens = 0
    
    # Find all *_analysis.json files
    files = sorted(base_dir.glob("*_analysis.json"))
    
    print(f"Found {len(files)} JSON analysis files to merge.")
    
    for fpath in files:
        try:
            with open(fpath, "r", encoding="utf-8") as f:
                data = json.load(f)
                
                analysis = data.get("analysis", {})
                batch_results = None
                
                # Check for the batch results structure
                if isinstance(analysis, dict) and "batch_results" in analysis:
                    batch_results = analysis["batch_results"]
                elif isinstance(analysis, dict) and "raw" in analysis:
                    raw_text = analysis["raw"].strip()
                    if raw_text.startswith("```json"):
                        raw_text = raw_text[7:]
                    if raw_text.endswith("```"):
                        raw_text = raw_text[:-3]
                    try:
                        parsed = json.loads(raw_text)
                        if isinstance(parsed, dict) and "batch_results" in parsed:
                            batch_results = parsed["batch_results"]
                        elif isinstance(parsed, list):
                            batch_results = parsed
                    except json.JSONDecodeError as e:
                        print(f"Skipping {fpath.name} due to raw parsing error: {e}")
                        continue
                        
                if batch_results:
                    merged_results.extend(batch_results)
                    
                tu = data.get("token_usage", {})
                total_input_tokens += tu.get("input_tokens", 0)
                total_output_tokens += tu.get("output_tokens", 0)
        except Exception as e:
            print(f"Error reading {fpath.name}: {e}")
            
    out_path = base_dir / output_name
    print(f"\nExtracted {len(merged_results)} total projects.")
    print(f"Total Input tokens (approx): {total_input_tokens}")
    print(f"Total Output tokens (approx): {total_output_tokens}")
    
    print(f"\nWriting to {out_path} ...")
    
    # Wrapping it in a clean overall dict
    final_output = {
        "total_projects": len(merged_results),
        "total_input_tokens": total_input_tokens,
        "total_output_tokens": total_output_tokens,
        "results": merged_results
    }
    
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(final_output, f, indent=2, ensure_ascii=False)
        
    print("Done!")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Merge Dezeen JSON analysis files.")
    parser.add_argument("--out", default="all_batches_merged.json", help="Output filename in dezeen_analysis folder")
    args = parser.parse_args()
    
    merge_json_files(args.out)
