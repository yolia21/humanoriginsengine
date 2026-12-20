"""Phase 6E Verification Suite (Direct k-NN Corpus Matching + FTDNA Macro-SNP Standardization):
1. Streaming parse_bigy_vcf (200k-line gVCF, REF-derived ALT=., and GRCh37/GRCh38 raw DNA)
   resolving all the way to C-Z5899 and G-P20 (isogg_name=G1a1).
2. Vectorized NumPy k-NN Y-STR predictor across 19,055 real SNP-confirmed FTDNA kits:
   - Runs in < 100 ms per query.
   - Predicts all 17/17 real held-out public FTDNA kits (A–T) accurately at #1.
   - Predicts rare small-n kits (C-SK997 / C-Z5895) at #1 with zero small-n bias.
   - All returned Y-DNA clade names follow FTDNA Macro-SNP format (e.g. C-Z5899, G-P20, C-SK997).
"""
import io
import json
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from dna_engine import (
    call_ydna_modern,
    get_modern_ytree_index,
    parse_bigy_vcf,
    parse_raw_dna_fileobj,
    search_deep_haplogroups,
)
from ystr_engine import get_ystr_knn_index, predict_haplogroup_from_strs

HELDOUT_PATH = ROOT.parent / "data" / "dna" / "ystr_heldout_public_tests.json"
MACRO_SNP_RE = re.compile(r"^[A-T]-[A-Za-z0-9_.]+$")


def test_bigy_and_grch37_macro_snp() -> None:
    yt = get_modern_ytree_index()
    snps = yt["snps"]
    by_name = yt["by_name"]

    header = [
        "##fileformat=VCFv4.2\n",
        "##reference=GRCh38\n",
        "##contig=<ID=chrY,length=57227415>\n",
        "#CHROM\tPOS\tID\tREF\tALT\tQUAL\tFILTER\tINFO\tFORMAT\tSAMPLE1\n",
    ]
    derived_lines: list[str] = []
    for sname in ["M130", "F3393", "F1370", "M356", "Z5899"]:
        idx = by_name[sname][0]
        name, clade, anc, der, pos19, pos38, rsid = snps[idx]
        derived_lines.append(
            f"chrY\t{pos38}\t{rsid or name}\t{anc}\t{der},<NON_REF>\t100\tPASS\t.\tGT:DP\t1/1:45\n"
        )

    def gvcf_stream():
        yield from header
        for i in range(1, 199_996):
            yield f"chrY\t{30_000_000 + i}\t.\tA\t<NON_REF>\t.\tPASS\tEND={30_000_000 + i}\tGT:DP\t0/0:32\n"
        yield from derived_lines

    t0 = time.perf_counter()
    parsed = parse_bigy_vcf(gvcf_stream(), "bigy_200k.vcf")
    elapsed = time.perf_counter() - t0
    assert elapsed < 1.5, f"Streaming 200k gVCF took too long: {elapsed:.3f}s"

    ydna = call_ydna_modern(
        parsed["y_entries"],
        build_hint=parsed["build_hint"],
        is_bigy=True,
        derived_alt_snps=parsed["derived_alt_snps"],
    )
    assert ydna["terminal_haplogroup"] == "C-Z5899"
    assert ydna["isogg_name"] == "C1b1a1a2"
    print(f"  [OK] Streamed 200k gVCF in {elapsed:.3f}s -> {ydna['terminal_haplogroup']} (ISOGG: {ydna['isogg_name']})")

    # GRCh37 raw DNA C-Z5899 with strand-flipped M356 C/G artifact
    c_lines = ["# 23andMe raw data\n", "# rsid\tchromosome\tposition\tgenotype\n"]
    for sname, use_der in [("M130", True), ("F3393", True), ("Z16480", True), ("M356", False), ("Z5899", True)]:
        row = snps[by_name[sname][0]]
        c_lines.append(f"{row[6] or sname}\tY\t{row[4]}\t{row[3] if use_der else row[2]}\n")
    res_c = parse_raw_dna_fileobj(io.BytesIO("".join(c_lines).encode("utf-8")), "raw_c_grch37.txt", sex="male")
    assert res_c["ydna"]["terminal_haplogroup"] == "C-Z5899"
    assert MACRO_SNP_RE.match(res_c["ydna"]["terminal_haplogroup"])
    print(f"  [OK] GRCh37 C-Z5899 raw DNA -> {res_c['ydna']['terminal_haplogroup']} (ISOGG: {res_c['ydna']['isogg_name']})")

    # GRCh37 raw DNA G-P20 (G1a1) with strand-flipped Z3552 A/T artifact
    g_lines = ["# 23andMe raw data\n", "# rsid\tchromosome\tposition\tgenotype\n"]
    for sname, use_der in [("M201", True), ("Z3308", True), ("CTS11562", True), ("Z3552", False), ("P20", True)]:
        row = snps[by_name[sname][0]]
        g_lines.append(f"{row[6] or sname}\tY\t{row[4]}\t{row[3] if use_der else row[2]}\n")
    res_g = parse_raw_dna_fileobj(io.BytesIO("".join(g_lines).encode("utf-8")), "raw_g_grch37.txt", sex="male")
    assert res_g["ydna"]["terminal_haplogroup"] == "G-P20", f"Expected G-P20, got {res_g['ydna']['terminal_haplogroup']}"
    assert res_g["ydna"]["isogg_name"] == "G1a1"
    assert MACRO_SNP_RE.match(res_g["ydna"]["terminal_haplogroup"])
    print(f"  [OK] GRCh37 G-P20 raw DNA -> {res_g['ydna']['terminal_haplogroup']} (ISOGG: {res_g['ydna']['isogg_name']})")

    # Deep haplogroup search returns Macro-SNP format + isogg_name
    for q, exp_isogg in [("G1a1", "G1a1"), ("C-Z5899", "C1b1a1a2"), ("R-Z93", "R1a1a1b2")]:
        sr = search_deep_haplogroups(q)
        top = sr["results"][0]
        assert MACRO_SNP_RE.match(top["id"]), f"Expected Macro-SNP id for {q}, got {top['id']}"
        assert top["isogg_name"] == exp_isogg
        print(f"  [OK] Deep search '{q}' -> id={top['id']} (ISOGG: {top['isogg_name']})")


def test_vectorized_knn_ystr_predictor() -> None:
    # Warm up cache once
    idx = get_ystr_knn_index()
    assert idx["total_kits"] >= 19000

    heldout = json.loads(HELDOUT_PATH.read_text(encoding="utf-8"))
    passed = 0
    max_ms = 0.0

    for expected_macro, kit in sorted(heldout.items()):
        t0 = time.perf_counter()
        res = predict_haplogroup_from_strs(kit["raw_str"])
        ms = (time.perf_counter() - t0) * 1000.0
        max_ms = max(max_ms, ms)

        top1 = res["top_predictions"][0]
        pred_macro = top1["macro_clade"]
        assert ms < 100.0, f"k-NN query took {ms:.1f} ms (>= 100 ms limit)"
        assert MACRO_SNP_RE.match(top1["clade"]) or len(top1["clade"]) == 1, (
            f"Expected FTDNA Macro-SNP format, got '{top1['clade']}'"
        )
        assert pred_macro == expected_macro, (
            f"Held-out kit {kit['kit']} ({kit['hg']}, expected {expected_macro}) "
            f"misclassified as {top1['clade']} (macro={pred_macro}, top3="
            f"{[(p['clade'], p['probability_pct'], p['closest_kit_gd']) for p in res['top_predictions']]})"
        )
        assert top1["migration_anchor"] is not None
        passed += 1
        print(
            f"  [OK] Kit {kit['kit']:<9} ({kit['hg']:<14}) -> #1 {top1['clade']:<12} "
            f"({top1['probability_pct']:5.1f}%, GD={top1['closest_kit_gd']:2d}, avg Δ={top1['avg_step_diff']:.3f}, {ms:4.1f}ms)"
        )

    print(f"  [OK] {passed}/{len(heldout)} REAL held-out FTDNA kits (A–T) predicted #1 (max latency: {max_ms:.1f}ms)")

    # Verify rare small-n C-SK997 (n=1 in corpus) & C-Z5895 (n=1) hit #1 effortlessly even with +2 cousin mutations!
    c_sk997_cousin = "13 24 16 10 13 16 11 13 13 12 11 29 18 8 9 11 11 25 15 19 23 13 14 16 17 10 11 19 21 15 15 19 19 32 33 12 10"
    res_c1b = predict_haplogroup_from_strs(c_sk997_cousin)
    top_c1b = res_c1b["top_predictions"][0]
    assert top_c1b["clade"] == "C-SK997", f"Expected C-SK997 at #1, got {top_c1b['clade']} ({res_c1b['top_predictions']})"
    assert top_c1b["closest_kit_gd"] == 2
    print(f"  [OK] Rare n=1 C-SK997 (+2 cousin mutations) -> #1 {top_c1b['clade']} ({top_c1b['probability_pct']}%, GD={top_c1b['closest_kit_gd']})")

    c_z5895_cousin = "13 24 15 10 14 15 11 13 12 13 11 30 19 8 9 11 11 18 14 20 25 15 15 16 16 10 11 21 21 14 15 19 19 33 32 13 9"
    res_z5895 = predict_haplogroup_from_strs(c_z5895_cousin)
    top_z5895 = res_z5895["top_predictions"][0]
    assert top_z5895["clade"] == "C-Z5895", f"Expected C-Z5895 at #1, got {top_z5895['clade']}"
    assert top_z5895["closest_kit_gd"] == 2
    print(f"  [OK] Rare n=1 C-Z5895 (+2 cousin mutations) -> #1 {top_z5895['clade']} ({top_z5895['probability_pct']}%, GD={top_z5895['closest_kit_gd']})")

    # Verify Out-of-Distribution / Distance Sanity Check
    ood_str = "16 27 18 13 18-21 13 18 15 15 16 34 21 11-12 13 13 28 18 24 35 18-19-20-21 14 14 23-25 19 19 22 22 41-44 15 14"
    res_ood = predict_haplogroup_from_strs(ood_str)
    assert res_ood["low_confidence"] is True
    assert res_ood["top_predictions"][0]["probability_pct"] < 85.0
    print(
        f"  [OK] OOD Sanity Check (GD={res_ood['top_predictions'][0]['closest_kit_gd']}, "
        f"avg Δ={res_ood['top_predictions'][0]['avg_step_diff']}) -> low_confidence=True, prob={res_ood['top_predictions'][0]['probability_pct']}%"
    )


if __name__ == "__main__":
    print("=== Phase 6E Test 1: Big Y VCF, GRCh37 Raw DNA & FTDNA Macro-SNP Naming ===")
    test_bigy_and_grch37_macro_snp()
    print("\n=== Phase 6E Test 2: Vectorized k-NN Y-STR Predictor (19,055 Real FTDNA Kits) ===")
    test_vectorized_knn_ystr_predictor()
    print("\nALL PHASE 6E k-NN & MACRO-SNP TESTS PASSED!")
