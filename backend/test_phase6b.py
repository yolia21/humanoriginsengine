"""Phase 6B Verification Suite:
1. Global 1,872-Population G25 Coordinate Audit (Modern + Ancient Sites).
2. Curated Surnames return native_script and evolution_notes via /api/surnames/search.
3. Gemini /api/surnames/ai-lookup returns native_script, script_name, and evolution cleanly.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from dotenv import load_dotenv
load_dotenv(ROOT / ".env")

from fastapi.testclient import TestClient

from dna_engine import get_g25_index
from g25_coords import resolve_g25_coords
from main import app


def test_global_g25_coordinates() -> None:
    # 1. Verify all 7 target populations from Phase 6B plot in their true regions
    checks = [
        # (name, era, lng_min, lng_max, lat_min, lat_max, desc)
        ("Russian_Pinega", "modern", 40.0, 47.0, 62.5, 67.0, "North Russia (Arkhangelsk/Pinega)"),
        ("Yakut", "modern", 120.0, 140.0, 58.0, 66.0, "Eastern Siberia (Yakutia)"),
        ("Han_Guangdong", "modern", 110.0, 117.0, 20.5, 25.5, "South China (Guangdong)"),
        ("Sicilian_East", "modern", 12.5, 16.0, 36.5, 38.5, "Sicily"),
        ("Turkish_Trabzon", "modern", 37.5, 42.0, 40.0, 42.0, "Black Sea (Trabzon)"),
        ("Yoruba", "modern", 1.5, 6.5, 5.5, 9.5, "Southwest Nigeria (Yoruba)"),
        ("RUS_Samara_Yamnaya", "ancient", 47.0, 53.0, 51.0, 55.5, "Volga/Samara Steppe"),
        ("Yamnaya_RUS_Samara", "ancient", 47.0, 53.0, 51.0, 55.5, "Volga/Samara Steppe (alt label)"),
        ("Yamnaya_Samara", "ancient", 47.0, 53.0, 51.0, 55.5, "Volga/Samara Steppe (short label)"),
    ]
    for name, era, lng_min, lng_max, lat_min, lat_max, desc in checks:
        lng, lat, region = resolve_g25_coords(name, era)
        assert lng_min <= lng <= lng_max and lat_min <= lat <= lat_max, (
            f"{name} ({era}) mapped to ({lng}, {lat}, {region}), expected {desc} "
            f"[{lng_min}..{lng_max}, {lat_min}..{lat_max}]"
        )
        print(f"  [OK] {name:<22} -> ({lng:7.2f}, {lat:6.2f}) [{region}]")

    # 2. Verify full 1,872 G25 dataset has zero 'Eurasia' fallback coordinates
    g25_idx = get_g25_index()
    all_pops = g25_idx["all"]
    total = len(all_pops)
    eurasia_fallbacks = [
        p["name"]
        for p in all_pops
        if p.get("region") == "Eurasia"
    ]
    assert total >= 1870, f"Expected >= 1870 G25 populations, got {total}"
    assert len(eurasia_fallbacks) == 0, (
        f"Found {len(eurasia_fallbacks)} Eurasia fallback populations: {eurasia_fallbacks[:10]}"
    )
    print(f"  [OK] Audited all {total} G25 populations: 0 'Eurasia' fallbacks")


def test_surname_native_script_and_evolution() -> None:
    client = TestClient(app)

    # 1. Standard South Asian surnames via /api/surnames/search
    for q in ["Patel", "Desai", "Sharma", "Singh", "Khan"]:
        resp = client.get("/api/surnames/search", params={"q": q})
        assert resp.status_code == 200, f"Search failed for {q}: {resp.status_code}"
        data = resp.json()
        assert data["results"], f"No results for {q}"
        top = data["results"][0]
        assert top.get("native_script"), f"Missing native_script for {q}: {top}"
        assert top.get("evolution_notes"), f"Missing evolution_notes for {q}: {top}"
        print(
            f"  [OK] DB search '{q}' -> script={top['native_script']} | "
            f"evolution={top['evolution_notes'][:65]}..."
        )

    # 2. Gemini AI lookup via /api/surnames/ai-lookup
    resp_ai = client.get("/api/surnames/ai-lookup", params={"q": "Papadopoulos"})
    assert resp_ai.status_code == 200, f"AI lookup failed: {resp_ai.status_code}"
    ai_data = resp_ai.json()
    assert "native_script" in ai_data, f"Missing native_script key: {ai_data}"
    assert "script_name" in ai_data, f"Missing script_name key: {ai_data}"
    assert ai_data.get("evolution"), f"Missing evolution text: {ai_data}"
    print(
        f"  [OK] AI lookup 'Papadopoulos' -> script={ai_data.get('native_script')} "
        f"({ai_data.get('script_name')}) | evolution={ai_data['evolution'][:65]}..."
    )


if __name__ == "__main__":
    print("=== Phase 6B Test 1: Global 1,872-Population G25 Coordinates ===")
    test_global_g25_coordinates()
    print("\n=== Phase 6B Test 2: Surname Native Script & Historical Evolution ===")
    test_surname_native_script_and_evolution()
    print("\nALL PHASE 6B TESTS PASSED!")
