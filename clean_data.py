import json
import os

ULAZNI_FAJL = 'dezeen_analysis/all_batches_merged.json'
IZLAZNI_FAJL = 'dezeen_analysis/ociscena_baza_lidova.json'

def ocisti_podatke():
    try:
        with open(ULAZNI_FAJL, 'r', encoding='utf-8') as f:
            data = json.load(f)
    except Exception as e:
        print(f"Greška pri čitanju fajla: {e}")
        return

    # Podržava i "results" i "batch_results" format
    projekti = data.get('results', data.get('batch_results', []))
    
    print(f"Početak obrade za {len(projekti)} projekata...")
    
    final_leads = []

    for proj in projekti:
        meta = proj.get('project_metadata', {})
        analysis = proj.get('3d_lead_analysis', {})
        
        # Ostavljamo samo projekte koji zapravo imaju neke podatke
        if meta.get('architecture_studio') or meta.get('project_name'):
            final_leads.append({
                "project_id": proj.get("project_id", "Unknown"),
                "architecture_studio": meta.get("architecture_studio", ""),
                "location_city": meta.get("location_city", ""),
                "project_name": meta.get("project_name", ""),
                "project_status": meta.get("project_status", ""),
                "visuals_type": meta.get("visuals_type", ""),
                
                "render_quality_score": analysis.get("render_quality_score", 0),
                "suspected_software": analysis.get("suspected_software", ""),
                "critique": analysis.get("critique", ""),
                "pitch_angle": analysis.get("pitch_angle", ""),
            })

    final_data = {
        "analysis": {
            "leads": final_leads
        },
        "token_usage": data.get("token_usage", {}),
        "year": 2026,
        "batch_num": 999 
    }

    # Snimanje novog, sređenog fajla
    with open(IZLAZNI_FAJL, 'w', encoding='utf-8') as f:
        json.dump(final_data, f, indent=2, ensure_ascii=False)
        
    print(f"USPEH! {len(final_leads)} lidova je uspešno očišćeno i sačuvano kao '{IZLAZNI_FAJL}'.")

if __name__ == "__main__":
    ocisti_podatke()
