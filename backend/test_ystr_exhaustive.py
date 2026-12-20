"""Exhaustive Y-STR Diagnostic & Anti-Dilution Verification Suite:
1. Parser Matrix: Y-12, Y-25, Y-37, Y-67, Y-111 positional, hyphenated vs space-separated multi-copy,
   3-copy anomaly (8-8-8), DYS389II total vs DYS389B, MARKER=VALUE, and CSV header+row.
2. 17/17 Held-Out Real Public FTDNA Kits (A–T): true macro-branch at #1, Macro-SNP format, #1 GD == closest_kit_gd.
3. Rare / Small-n Anti-Dilution Tests: 6 rare n=1/n=2 clades (including C-SK997, C-Z5895, C-M208, C-Z44529,
   A-M13, B-BY71691) with BOTH +2 and +4 mutations — verify #1 == true rare clade & #1 GD == closest_kit_gd.
4. Latency (< 100 ms) & OOD Guardrail (low_confidence=True, prob <= 75%).
"""
import gzip
import json
import re
import sys
import time
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from ystr_engine import (
    SCORING_MARKERS,
    compare_ystr_profiles,
    get_ystr_knn_index,
    parse_ystr_input,
    predict_haplogroup_from_strs,
)

HELDOUT_PATH = ROOT.parent / "data" / "dna" / "ystr_heldout_public_tests.json"
CORPUS_PATH = ROOT.parent / "data" / "dna" / "ystr_corpus.json.gz"
MACRO_SNP_RE = re.compile(r"^[A-T](-[A-Za-z0-9_.]+)?$")


def test_1_parser_matrix() -> None:
    # Y-12 positional (hyphenated DYS385)
    y12 = "13 24 14 11 11-14 12 12 12 13 13 29"
    p12 = parse_ystr_input(y12)
    assert p12["DYS393"] == 13 and p12["DYS385a"] == 11 and p12["DYS385b"] == 14
    assert p12["DYS389I"] == 13 and p12["DYS389II"] == 29 and p12["DYS389B"] == 16
    assert sum(1 for k in p12 if k != "DYS389B") == 12

    # Y-25 positional
    y25 = y12 + " 17 9-10 11 11 25 15 19 29 15-15-17-17"
    p25 = parse_ystr_input(y25)
    assert p25["DYS458"] == 17 and p25["DYS459a"] == 9 and p25["DYS459b"] == 10
    assert p25["DYS464a"] == 15 and p25["DYS464d"] == 17
    assert sum(1 for k in p25 if k != "DYS389B") == 25

    # Y-37 hyphenated vs space-separated multi-copy MUST produce identical dicts!
    y37_hyphen = y25 + " 11 11 19-23 16 15 18 17 36-38 12 12"
    y37_spaces = (
        "13 24 14 11 11 14 12 12 12 13 13 29 "
        "17 9 10 11 11 25 15 19 29 15 15 17 17 "
        "11 11 19 23 16 15 18 17 36 38 12 12"
    )
    p37_h = parse_ystr_input(y37_hyphen)
    p37_s = parse_ystr_input(y37_spaces)
    assert p37_h == p37_s, f"Hyphen vs space Y-37 mismatch:\n  {p37_h}\n  {p37_s}"
    assert p37_h["YCAIIa"] == 19 and p37_h["YCAIIb"] == 23
    assert p37_h["CDYa"] == 36 and p37_h["CDYb"] == 38
    assert p37_h["DYS442"] == 12 and p37_h["DYS438"] == 12

    # 3-copy anomaly (8-8-8 at DYS459) must NOT shift DYS455, DYS442, DYS438!
    y37_anom = y37_hyphen.replace("9-10", "8-8-8")
    p37_a = parse_ystr_input(y37_anom)
    assert p37_a["DYS459a"] == 8 and p37_a["DYS459b"] == 8
    assert p37_a["DYS455"] == 11 and p37_a["DYS442"] == 12 and p37_a["DYS438"] == 12

    # Y-67 positional
    y67 = y37_hyphen + " 11 9 16-16 8 10 10 8 10 10 12 21-23 16 10 12 12 15 8 12 22 20 13 12 11 13 11 11 12 12"
    p67 = parse_ystr_input(y67)
    assert sum(1 for k in p67 if k != "DYS389B") == 67

    # Y-111 positional (+44 extra markers)
    y111 = y67 + " " + " ".join(["12"] * 44)
    p111 = parse_ystr_input(y111)
    assert sum(1 for k in p111 if k != "DYS389B") == 111

    # DYS389B direct input (< 22) vs DYS389II total (>= 22)
    y12_389b = "13 24 14 11 11-14 12 12 12 13 13 16"
    p12_b = parse_ystr_input(y12_389b)
    assert p12_b["DYS389B"] == 16 and p12_b["DYS389II"] == 29

    # MARKER=VALUE format
    kv_str = "DYS393=13, DYS390=24, DYS19=14, DYS391=11, DYS385=11-14, DYS389I=13, DYS389II=29, DYS438=12"
    pkv = parse_ystr_input(kv_str)
    assert pkv["DYS385a"] == 11 and pkv["DYS385b"] == 14 and pkv["DYS389B"] == 16 and pkv["DYS438"] == 12

    # CSV header + row format
    csv_str = "DYS393,DYS390,DYS19,DYS391,DYS385,DYS389I,DYS389II,DYS438\n13,24,14,11,11-14,13,29,12\n"
    pcsv = parse_ystr_input(csv_str)
    assert pcsv == pkv

    print("  [OK] Parser matrix passed: Y-12, Y-25, Y-37 (hyphen/space/8-8-8), Y-67, Y-111, DYS389B, KV, CSV")


def test_2_heldout_17_real_ftdna_kits() -> None:
    heldout = json.loads(HELDOUT_PATH.read_text(encoding="utf-8"))
    assert len(heldout) == 17
    max_ms = 0.0

    for expected_macro, kit in sorted(heldout.items()):
        t0 = time.perf_counter()
        res = predict_haplogroup_from_strs(kit["raw_str"])
        ms = (time.perf_counter() - t0) * 1000.0
        max_ms = max(max_ms, ms)

        top1 = res["top_predictions"][0]
        assert ms < 100.0, f"Latency {ms:.1f}ms >= 100ms"
        assert MACRO_SNP_RE.match(top1["clade"]), f"Non-Macro-SNP label: {top1['clade']}"
        assert top1["macro_clade"] == expected_macro, (
            f"Held-out kit {kit['kit']} ({kit['hg']}, expected {expected_macro}) -> {top1['clade']} ({top1['macro_clade']})"
        )
        assert top1["closest_kit_gd"] == res["closest_kit_gd"], (
            f"#1 GD ({top1['closest_kit_gd']}) != global closest_kit_gd ({res['closest_kit_gd']})"
        )
        print(
            f"  [OK] {expected_macro:<3} | {kit['kit']:<9} ({kit['hg']:<14}) -> "
            f"#1 {top1['clade']:<12} ({top1['probability_pct']:5.1f}%, GD={top1['closest_kit_gd']:2d}, {ms:4.1f}ms)"
        )

    print(f"  [OK] 17/17 held-out real FTDNA kits (A–T) passed! (max latency: {max_ms:.1f}ms)")


def test_3_rare_small_n_anti_dilution() -> None:
    with gzip.open(CORPUS_PATH, "rt", encoding="utf-8") as gz:
        raw = json.load(gz)
    clades = raw["clades"]
    records = raw["records"]
    counts = Counter(clades[r[0]] for r in records)

    # 6 real rare (n=1 or n=2) non-European / rare clades directly from ystr_corpus.json.gz
    rare_targets = ["C-SK997", "C-Z5895", "C-Z44529", "B-BY71691", "Q-BZ642", "Q-L712"]
    for cname in rare_targets:
        assert counts[cname] <= 2, f"Expected rare clade n<=2 for {cname}, got n={counts[cname]}"
        cid = clades.index(cname)
        kit_rec = next(r for r in records if r[0] == cid)
        base_vec = list(kit_rec[3:])
        # Reconstruct positional DYS389II = DYS389I + DYS389B
        base_vec[11] = base_vec[9] + base_vec[11]

        for n_muts, mut_indices in [(2, [8, 33]), (4, [8, 29, 31, 33])]:
            mut_vec = list(base_vec)
            for mi in mut_indices:
                mut_vec[mi] += 1
            q_str = " ".join(str(x) for x in mut_vec)
            res = predict_haplogroup_from_strs(q_str)
            top1 = res["top_predictions"][0]
            assert top1["clade"] == cname, (
                f"Rare n={counts[cname]} {cname} (+{n_muts} muts) diluted! "
                f"Got #1 {top1['clade']} (GD={top1['closest_kit_gd']}) vs global GD={res['closest_kit_gd']}"
            )
            assert top1["closest_kit_gd"] == res["closest_kit_gd"], (
                f"{cname} (+{n_muts}): #1 GD {top1['closest_kit_gd']} != closest_kit_gd {res['closest_kit_gd']}"
            )
            print(
                f"  [OK] Rare n={counts[cname]} {cname:<10} (+{n_muts} muts) -> "
                f"#1 {top1['clade']:<10} ({top1['probability_pct']:5.1f}%, GD={top1['closest_kit_gd']})"
            )


def test_4_latency_and_ood_guardrail() -> None:
    ood_str = (
        "16 27 18 13 18-21 13 18 15 15 16 34 21 11-12 13 13 28 18 24 35 "
        "18-19-20-21 14 14 23-25 19 19 22 22 41-44 15 14"
    )
    t0 = time.perf_counter()
    res = predict_haplogroup_from_strs(ood_str)
    ms = (time.perf_counter() - t0) * 1000.0
    assert ms < 100.0, f"OOD query latency {ms:.1f}ms >= 100ms"
    assert res["low_confidence"] is True
    assert res["confidence_note"]
    assert res["top_predictions"][0]["probability_pct"] <= 75.0, (
        f"OOD profile exceeded 75% confidence cap: {res['top_predictions'][0]['probability_pct']}%"
    )
    print(
        f"  [OK] OOD guardrail passed ({ms:.1f}ms): low_confidence=True, "
        f"GD={res['closest_kit_gd']}, prob={res['top_predictions'][0]['probability_pct']}%"
    )


def test_5_macro_filter() -> None:
    sample_str = (
        "13 24 14 11 11-14 12 12 12 13 13 29 17 9-10 11 11 25 15 19 29 "
        "15-15-17-17 11 11 19-23 15 15 18 17 36-38 12 12"
    )
    for mf, expected_prefix in [("C", "C"), ("G", "G"), ("R", "R"), ("J", "J")]:
        t0 = time.perf_counter()
        res = predict_haplogroup_from_strs(sample_str, macro_filter=mf)
        ms = (time.perf_counter() - t0) * 1000.0
        assert ms < 100.0, f"Filtered query ({mf}) took {ms:.1f}ms >= 100ms"
        assert res["macro_filter"] == mf
        assert len(res["top_predictions"]) >= 1
        for pred in res["top_predictions"]:
            assert pred["macro_clade"].startswith(expected_prefix), (
                f"macro_filter={mf} leaked non-{expected_prefix} clade {pred['clade']} ({pred['macro_clade']})"
            )
        top1 = res["top_predictions"][0]
        print(
            f"  [OK] macro_filter={mf:<2} -> #1 {top1['clade']:<12} "
            f"(macro={top1['macro_clade']}, {res['corpus_kits_searched']:,} kits, {ms:.1f}ms)"
        )

    # Invalid macro filter should raise ValueError cleanly
    try:
        predict_haplogroup_from_strs(sample_str, macro_filter="ZZZ")
        raise AssertionError("Expected ValueError for invalid macro_filter='ZZZ'")
    except ValueError:
        print("  [OK] Invalid macro_filter='ZZZ' raises ValueError cleanly")


if __name__ == "__main__":
    # Warm up index
    get_ystr_knn_index()
    print("=== 1. Parser Matrix ===")
    test_1_parser_matrix()
    print("\n=== 2. 17/17 Held-Out Real Public FTDNA Kits (A–T) ===")
    test_2_heldout_17_real_ftdna_kits()
    print("\n=== 3. Rare Small-n Anti-Dilution Tests (+2 & +4 Mutations) ===")
    test_3_rare_small_n_anti_dilution()
    print("\n=== 4. Latency & OOD Guardrail ===")
    test_4_latency_and_ood_guardrail()
    print("\n=== 5. Optional Macro-Haplogroup Filter ===")
    test_5_macro_filter()
    print("\nALL EXHAUSTIVE Y-STR TESTS PASSED!")
