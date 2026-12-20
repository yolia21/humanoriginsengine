"""Phase 6C Verification Suite:
1. Deep Haplogroup Search across all 9,846 Y-DNA + 5,435 mtDNA clades (C-Z5899, Z5899, G1a1, P20, R-Z93, M30).
2. Multi-waypoint Globetrekker migration paths on every returned migration_anchor.
3. Expanded Historical Epochs (-3000, -2000, -1000, -500, -1, 100, 800, 1279, 1500, 1800, 2000) + ranked major polities.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from dotenv import load_dotenv
load_dotenv(ROOT / ".env")

from fastapi.testclient import TestClient

from database import SessionLocal
from historian import gather_context
from main import app


def test_deep_haplogroup_search() -> None:
    client = TestClient(app)
    queries = [
        ("C-Z5899", "Y-DNA", "C1b"),
        ("Z5899", "Y-DNA", "C1b"),
        ("G1a1", "Y-DNA", "G1a1"),
        ("P20", "Y-DNA", "G1a1"),
        ("R-Z93", "Y-DNA", "R1a"),
        ("M30", "mtDNA", "M"),
    ]
    for q, expected_type, expected_anchor in queries:
        resp = client.get("/api/haplogroups/search", params={"q": q})
        assert resp.status_code == 200, f"Search failed for {q}: {resp.status_code}"
        data = resp.json()
        assert data["results"], f"No results returned for {q}"
        top = data["results"][0]
        assert top["type"] == expected_type, f"{q}: expected type {expected_type}, got {top['type']}"
        assert len(top.get("phylogenetic_path") or []) >= 2, f"{q}: missing phylogenetic_path: {top}"
        anchor = top.get("migration_anchor")
        assert anchor is not None, f"{q}: missing migration_anchor"
        assert anchor["id"] == expected_anchor, (
            f"{q}: expected anchor {expected_anchor}, got {anchor['id']}"
        )
        wps = anchor.get("waypoints") or []
        assert len(wps) >= 4, f"{q}: expected >= 4 Globetrekker waypoints, got {len(wps)}"
        for w in wps:
            assert w.get("label") and w.get("date_label") and w.get("clade_stage")
        print(
            f"  [OK] '{q:<8}' -> id={top['id']} ({top['clade_name']}, {top['type']}) | "
            f"path_len={len(top['phylogenetic_path'])} | anchor={anchor['id']} ({len(wps)} waypoints)"
        )


def test_expanded_historical_epochs() -> None:
    client = TestClient(app)
    resp = client.get("/api/years")
    assert resp.status_code == 200
    years = resp.json()
    expected = [-3000, -2000, -1000, -500, -1, 100, 800, 1279, 1500, 1800, 2000]
    assert years == expected, f"Expected chronological years {expected}, got {years}"
    print(f"  [OK] /api/years chronological order: {years}")

    db = SessionLocal()
    try:
        for yr in [-3000, -2000, -1000, -500, -1, 2000]:
            emp_resp = client.get("/api/empires", params={"year": yr})
            assert emp_resp.status_code == 200, f"/api/empires?year={yr} failed"
            feats = emp_resp.json().get("features", [])
            assert len(feats) > 0, f"Empty GeoJSON features for year {yr}"

            ctx, sources = gather_context(
                db,
                year=yr,
                surname=None,
                language_id=None,
                haplogroup_id=None,
                g25_top_match=None,
            )
            epoch = ctx.get("historical_epoch")
            assert epoch is not None, f"No historical_epoch context for {yr}"
            majors = epoch.get("major_polities") or []
            assert len(majors) >= 3, f"Expected >= 3 ranked major polities for {yr}, got {majors}"
            print(
                f"  [OK] Epoch {epoch['label']:<9} ({len(feats):3d} features) -> "
                f"Top empires: {', '.join(majors[:5])}"
            )
    finally:
        db.close()


if __name__ == "__main__":
    print("=== Phase 6C Test 1: Deep Haplogroup Search & Globetrekker Paths ===")
    test_deep_haplogroup_search()
    print("\n=== Phase 6C Test 2: Expanded Historical Epochs (3000 BCE - 2000 CE) ===")
    test_expanded_historical_epochs()
    print("\nALL PHASE 6C TESTS PASSED!")
