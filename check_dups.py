import json
from pathlib import Path
from collections import defaultdict

def main():
    root = Path(r"f:\github\Astralead\dezeen_scraped")
    metas = root.rglob("P*_meta.json")
    
    titles = defaultdict(list)
    urls = defaultdict(list)
    slugs = defaultdict(list)
    
    for p in metas:
        try:
            data = json.loads(p.read_text(encoding='utf-8'))
            title = data.get('title')
            url = data.get('url')
            folder_name = p.parent.name
            
            if title:
                titles[title].append(str(p))
            if url:
                urls[url].append(str(p))
            if folder_name:
                slugs[folder_name].append(str(p))
                
        except Exception as e:
            print(f"Error reading {p}: {e}")

    dup_titles = {t: paths for t, paths in titles.items() if t and len(paths) > 1}
    dup_urls = {u: paths for u, paths in urls.items() if u and len(paths) > 1}
    dup_slugs = {s: paths for s, paths in slugs.items() if s and len(paths) > 1}

    print("=== DEDUPLICATION REPORT ===")
    print(f"Total discovered valid project JSONs: {sum(len(v) for v in titles.values())}")
    print(f"Unique Titles: {len(titles)} (Duplicates: {len(dup_titles)})")
    print(f"Unique URLs: {len(urls)} (Duplicates: {len(dup_urls)})")
    print(f"Unique Slugs: {len(slugs)} (Duplicates: {len(dup_slugs)})")
    
    if dup_titles:
        print("\n--- Duplicate Titles ---")
        for t, paths in list(dup_titles.items())[:10]:
            print(f"Title: {t}")
            for p in paths:
                print(f"  {p}")
        if len(dup_titles) > 10:
            print(f"... and {len(dup_titles) - 10} more.")
            
    if dup_urls:
        print("\n--- Duplicate URLs ---")
        for u, paths in list(dup_urls.items())[:10]:
            print(f"URL: {u}")
            for p in paths:
                print(f"  {p}")
        if len(dup_urls) > 10:
            print(f"... and {len(dup_urls) - 10} more.")

if __name__ == '__main__':
    main()
