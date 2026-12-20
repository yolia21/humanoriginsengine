"""Phase 6A verification suite:
1. Ancient Origins simplex-constrained G25 admixture solver:
   - Sums to 100.0%
   - Returns realistic Zagros + AASI + EHG/Steppe + Anatolian components for a South Asian G25 sample
   - Clean fit distance (< 0.045)
   - Returned inside `compute_g25_distances` alongside top matches
2. Sub-regional G25 coordinate precision:
   - Tamil_Brahmin & Brahmin_Tamil_Nadu -> Tamil Nadu (lat < 13.5)
   - Bengali_Brahmin & Brahmin_West_Bengal -> West Bengal (lng > 86.5)
   - Gujarati & Brahmin_Gujarat -> Gujarat (lng < 74.0)
   - Punjabi & Brahmin_Punjab -> Punjab (lat > 29.5)
   - Plus 100% coverage (0 generic 'Eurasia' fallbacks) across all 1,872 G25 populations
"""
from __future__ import annotations

from dna_engine import compute_ancient_origins, compute_g25_distances, load_g25_reference
from g25_coords import resolve_g25_coords


def test_ancient_origins_admixture() -> None:
    ref = load_g25_reference()
    # Preset 0 is Punjabi_Muslim_India (South Asian)
    south_asian_vec = ref["presets"][0]["vector"]
    ao = compute_ancient_origins(south_asian_vec)

    total_pct = round(sum(c["percentage"] for c in ao["components"]), 1)
    assert abs(total_pct - 100.0) <= 0.2, f"Expected ~100.0%, got {total_pct}"
    assert ao["fit_distance"] < 0.045, f"Expected clean fit < 0.045, got {ao['fit_distance']}"
    assert all(c["percentage"] >= 0.4 for c in ao["components"])

    keys = {c["group_key"] for c in ao["components"]}
    assert "Zagros_Neolithic_Farmer" in keys, f"Expected Zagros in South Asian model: {ao}"
    assert "Ancient_Ancestral_South_Indian" in keys, f"Expected AASI in South Asian model: {ao}"
    assert (
        "East_European_Hunter-Gatherer" in keys
        or "Caucasus_Hunter-Gatherer" in keys
        or "Anatolian_Neolithic_Farmer" in keys
    ), f"Expected West Eurasian component in South Asian model: {ao}"

    # Verify compute_g25_distances embeds ancient_origins
    g25_res = compute_g25_distances(south_asian_vec, top_n=10, era_filter="all")
    assert "ancient_origins" in g25_res
    assert g25_res["ancient_origins"]["fit_distance"] == ao["fit_distance"]

    print(
        f"[PASS] Ancient Origins (South Asian ref): fit={ao['fit_distance']}, "
        f"sum={total_pct}%, components={[(c['name'], c['percentage']) for c in ao['components']]}"
    )


def test_subregional_g25_coordinates() -> None:
    checks = [
        ("Tamil_Brahmin", lambda lng, lat: lat < 13.5 and 76.0 < lng < 81.0),
        ("Brahmin_Tamil_Nadu", lambda lng, lat: lat < 13.5 and 76.0 < lng < 81.0),
        ("Bengali_Brahmin", lambda lng, lat: lng > 86.5 and 20.0 < lat < 26.0),
        ("Brahmin_West_Bengal", lambda lng, lat: lng > 86.5 and 20.0 < lat < 26.0),
        ("Gujarati", lambda lng, lat: lng < 74.0 and 20.0 < lat < 25.0),
        ("Brahmin_Gujarat", lambda lng, lat: lng < 74.0 and 20.0 < lat < 25.0),
        ("Punjabi", lambda lng, lat: lat > 29.5 and 71.0 < lng < 77.0),
        ("Brahmin_Punjab", lambda lng, lat: lat > 29.5 and 71.0 < lng < 77.0),
        ("Brahmin_Kerala_Nambudiri", lambda lng, lat: lat < 13.0 and 74.5 < lng < 78.0),
        ("Brahmin_Uttar_Pradesh_Awadh", lambda lng, lat: 78.0 < lng < 83.5 and 25.0 < lat < 29.0),
        ("Pashtun_Yusufzai", lambda lng, lat: 69.0 < lng < 73.5 and 32.5 < lat < 36.0),
        ("Tamil_Sri_Lanka", lambda lng, lat: lat < 10.5 and 79.0 < lng < 82.5),
    ]
    for pop_name, pred in checks:
        lng, lat, reg = resolve_g25_coords(pop_name, "modern")
        assert pred(lng, lat), f"{pop_name} mapped poorly to ({lng}, {lat}, {reg})"
        print(f"  [OK] {pop_name:30s} -> [{lng:.2f}, {lat:.2f}] ({reg})")

    # Verify 0 Eurasia fallbacks across all 1,872 populations
    ref = load_g25_reference()
    assert len(ref["populations"]) == 1872
    fallbacks = [p["name"] for p in ref["populations"] if p["region"] == "Eurasia"]
    assert not fallbacks, f"Unexpected fallback populations: {fallbacks[:10]}"
    print("[PASS] All sub-regional coordinate checks & 1,872/1,872 G25 coverage passed.")


if __name__ == "__main__":
    test_ancient_origins_admixture()
    test_subregional_g25_coordinates()
    print("ALL PHASE 6A UNIT TESTS PASSED.")
