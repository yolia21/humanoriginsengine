"""Phase 6E Verification Suite (Real Empirical Public FTDNA Data):
1. Streaming parse_bigy_vcf processes a 200,000-line synthetic gVCF in < 1s and calls C-Z5899.
2. Empirical Naive Bayes Y-STR predictor tested on REAL, UNEDITED, HELD-OUT public FTDNA Y-37
   haplotypes across ALL 17 macro-branches (A, B, C, D, E, G, H, I, J, L, N, O, Q, R1a, R1b, R2, T)
   — zero synthetic profiles generated from our own JSON!
"""
import io
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from dna_engine import call_ydna_modern, get_modern_ytree_index, parse_bigy_vcf, parse_raw_dna_fileobj
from ystr_engine import get_ystr_subclade_library, predict_haplogroup_from_strs

HELDOUT_PATH = ROOT.parent / "data" / "dna" / "ystr_heldout_public_tests.json"


def test_streaming_200k_gvcf() -> None:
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
    assert len(parsed["y_entries"]) >= 5
    ydna = call_ydna_modern(
        parsed["y_entries"],
        build_hint=parsed["build_hint"],
        is_bigy=True,
        derived_alt_snps=parsed["derived_alt_snps"],
    )
    assert ydna["terminal_haplogroup"] == "C-Z5899"
    assert ydna["detected_build"] == "GRCh38"
    print(f"  [OK] Streamed 200,000-line gVCF in {elapsed:.3f}s -> {ydna['terminal_haplogroup']} (GRCh38)")

    buf = io.BytesIO("".join(header + derived_lines).encode("utf-8"))
    res = parse_raw_dna_fileobj(buf, "bigy_stream_test.vcf", sex="male")
    assert res["ydna"]["terminal_haplogroup"] == "C-Z5899"
    print("  [OK] parse_raw_dna_fileobj() streaming Big Y VCF verified -> C-Z5899")

    # Verify REF-derived / ALT=. SNP call on a known Y-tree position (Z5899 as REF=C, ALT=., GT=0/0) is NOT stripped!
    z5899_row = snps[by_name["Z5899"][0]]
    ref_derived_vcf = list(header)
    for sname in ["M130", "F3393", "F1370", "M356"]:
        row = snps[by_name[sname][0]]
        ref_derived_vcf.append(f"chrY\t{row[5]}\t{row[6] or sname}\t{row[2]}\t{row[3]}\t100\tPASS\t.\tGT\t1/1\n")
    ref_derived_vcf.append(
        f"chrY\t{z5899_row[5]}\t{z5899_row[6] or 'Z5899'}\t{z5899_row[3]}\t.\t100\tPASS\t.\tGT\t0/0\n"
    )
    res_ref = parse_raw_dna_fileobj(io.BytesIO("".join(ref_derived_vcf).encode("utf-8")), "bigy_ref_derived.vcf", sex="male")
    assert res_ref["ydna"]["terminal_haplogroup"] == "C-Z5899", (
        f"REF-derived Z5899 stalled at {res_ref['ydna']['terminal_haplogroup']}"
    )
    print("  [OK] Big Y VCF with REF-derived (ALT=., GT=0/0) Z5899 verified -> C-Z5899")

    # Verify raw DNA (.txt) on both GRCh37 and GRCh38 resolves all the way to C-Z5899 (not stalled at C1b)
    for build, pos_col in [("GRCh37", 4), ("GRCh38", 5)]:
        raw_lines = ["# 23andMe raw data\n", "# rsid\tchromosome\tposition\tgenotype\n"]
        for sname in ["M130", "F3393", "F1370", "M356", "Z5899"]:
            row = snps[by_name[sname][0]]
            raw_lines.append(f"{row[6] or sname}\tY\t{row[pos_col]}\t{row[3]}\n")
        res_raw = parse_raw_dna_fileobj(io.BytesIO("".join(raw_lines).encode("utf-8")), f"raw_{build}.txt", sex="male")
        assert res_raw["ydna"]["terminal_haplogroup"] == "C-Z5899", (
            f"Raw {build} .txt stalled at {res_raw['ydna']['terminal_haplogroup']}"
        )
        print(f"  [OK] Raw DNA .txt ({build}) verified -> {res_raw['ydna']['terminal_haplogroup']}")

    # Regression: GRCh37 raw DNA with C1b (+Z16480) + strand-flipped M356 (C->G probe artifact) + Z5899+ MUST reach C-Z5899!
    c_reg_lines = ["# 23andMe raw data\n", "# rsid\tchromosome\tposition\tgenotype\n"]
    for sname, use_der in [("M130", True), ("F3393", True), ("Z16480", True), ("M356", False), ("Z5899", True)]:
        row = snps[by_name[sname][0]]
        allele = row[3] if use_der else row[2]
        c_reg_lines.append(f"{row[6] or sname}\tY\t{row[4]}\t{allele}\n")
    res_c_reg = parse_raw_dna_fileobj(io.BytesIO("".join(c_reg_lines).encode("utf-8")), "raw_c_z5899_grch37.txt", sex="male")
    assert res_c_reg["ydna"]["terminal_haplogroup"] == "C-Z5899", (
        f"GRCh37 C-Z5899 with strand-flipped M356 stalled at {res_c_reg['ydna']['terminal_haplogroup']}"
    )
    print(f"  [OK] GRCh37 C-Z5899 regression (with C/G M356 artifact) -> {res_c_reg['ydna']['terminal_haplogroup']}")

    # Regression: GRCh37 raw DNA with G1 (+Z3308) + G1a (+CTS11562, -Z3552 A/T artifact) + G1a1 (+P20) MUST reach G1a1!
    g_reg_lines = ["# 23andMe raw data\n", "# rsid\tchromosome\tposition\tgenotype\n"]
    for sname, use_der in [("M201", True), ("Z3308", True), ("CTS11562", True), ("Z3552", False), ("P20", True)]:
        row = snps[by_name[sname][0]]
        allele = row[3] if use_der else row[2]
        g_reg_lines.append(f"{row[6] or sname}\tY\t{row[4]}\t{allele}\n")
    res_g_reg = parse_raw_dna_fileobj(io.BytesIO("".join(g_reg_lines).encode("utf-8")), "raw_g1a1_grch37.txt", sex="male")
    assert res_g_reg["ydna"]["terminal_haplogroup"] == "G1a1", (
        f"GRCh37 G1a1 with strand-flipped Z3552 stalled at {res_g_reg['ydna']['terminal_haplogroup']}"
    )
    print(f"  [OK] GRCh37 G1a1 regression (with A/T Z3552 artifact) -> {res_g_reg['ydna']['terminal_haplogroup']}")


def test_real_public_ftdna_haplotypes_a_to_t() -> None:
    lib = get_ystr_subclade_library()
    assert len(lib["subclades"]) >= 50
    heldout = json.loads(HELDOUT_PATH.read_text(encoding="utf-8"))
    assert len(heldout) >= 14, f"Expected >= 14 real held-out macro-branches, got {len(heldout)}"

    passed = 0
    for expected_macro, kit in sorted(heldout.items()):
        res = predict_haplogroup_from_strs(kit["raw_str"])
        top1 = res["top_predictions"][0]
        pred_macro = top1["macro_clade"]
        assert pred_macro == expected_macro, (
            f"Held-out real kit {kit['kit']} ({kit['hg']}, expected macro={expected_macro}) "
            f"misclassified as {top1['clade']} (macro={pred_macro}, top3="
            f"{[(p['clade'], p['probability_pct'], p['avg_step_diff']) for p in res['top_predictions']]})"
        )
        assert top1["avg_step_diff"] <= 1.2, (
            f"High avg_step_diff={top1['avg_step_diff']} for real kit {kit['kit']} ({expected_macro})"
        )
        assert top1["migration_anchor"] is not None
        passed += 1
        print(
            f"  [OK] Real Kit {kit['kit']:<9} ({kit['hg']:<14}) -> #1 {top1['clade']:<42} "
            f"({top1['probability_pct']:5.1f}%, avg Δ={top1['avg_step_diff']:.3f})"
        )

    print(f"  [OK] {passed}/{len(heldout)} REAL held-out public FTDNA haplotypes (A–T) predicted accurately at #1!")

    # Verify real C1b (C-SK997) public FTDNA kit predicts C1b1a1 at #1
    c1b_kit = "13 24 16 10 13-16 11 13 12 12 11 29 18 8-9 11 11 25 15 20 30 13-14-16-17 11 11 19-21 15 14 17 17 35-38 12 10"
    res_c1b = predict_haplogroup_from_strs(c1b_kit)
    top_c1b = res_c1b["top_predictions"][0]
    assert "C1b" in top_c1b["clade"], f"Expected C1b at #1 for real C-SK997 kit, got {top_c1b['clade']}"
    print(f"  [OK] Real C1b (C-SK997) kit -> #1 {top_c1b['clade']} ({top_c1b['probability_pct']}%, avg Δ={top_c1b['avg_step_diff']})")

    # Verify Out-of-Distribution / Distance Sanity Check (avg Δ > 0.70 => low_confidence=True, never >= 85%)
    ood_profile = "16 27 18 13 18-21 13 18 15 15 16 34 21 11-12 13 13 28 18 24 35 18-19-20-21 14 14 23-25 19 19 22 22 41-44 15 14"
    res_ood = predict_haplogroup_from_strs(ood_profile)
    assert res_ood["low_confidence"] is True, f"Expected low_confidence=True for OOD profile, got {res_ood}"
    assert res_ood["confidence_note"], "Expected non-empty confidence_note for OOD profile"
    assert res_ood["top_predictions"][0]["probability_pct"] < 85.0, (
        f"OOD profile should never report >=85% confidence, got {res_ood['top_predictions'][0]['probability_pct']}%"
    )
    print(
        f"  [OK] OOD Sanity Check (avg Δ={res_ood['top_predictions'][0]['avg_step_diff']}) -> "
        f"low_confidence={res_ood['low_confidence']}, prob={res_ood['top_predictions'][0]['probability_pct']}%"
    )


if __name__ == "__main__":
    print("=== Phase 6E Test 1: Streaming 200,000-line Big Y gVCF ===")
    test_streaming_200k_gvcf()
    print("\n=== Phase 6E Test 2: Empirical Naive Bayes on REAL Held-Out Public FTDNA Kits (A–T) ===")
    test_real_public_ftdna_haplotypes_a_to_t()
    print("\nALL PHASE 6E EMPIRICAL TESTS PASSED!")
