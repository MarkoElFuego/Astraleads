import json

with open('dezeen_analysis/ociscena_baza_lidova.json', 'r', encoding='utf-8') as f:
    data = json.load(f)

projects = data.get("analysis", {}).get("batch_results", [])
target_brands = []
existing_brands = []

for p in projects:
    for l in p.get("lead_opportunities", []):
        tb = l.get("target_brand")
        if tb:
            target_brands.append(tb)
    for d in p.get("detections", []):
        eb = d.get("brand")
        if eb and eb.strip() and eb.lower() != "custom":
            existing_brands.append(eb)

import collections
print("--- TARGET BRANDS ---")
for b, c in collections.Counter(target_brands).most_common(20):
    print(f"{c}x : {b}")

print("\n--- EXISTING BRANDS ---")
for b, c in collections.Counter(existing_brands).most_common(20):
    print(f"{c}x : {b}")
