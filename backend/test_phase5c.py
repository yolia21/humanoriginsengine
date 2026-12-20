"""Phase 5C verification suite:
1. G1a1 Test (GRCh37, GRCh38, and rsID-only, with missing intermediate SNPs like M89) -> calls G1a1 (NEVER BT)
2. Deep C-Z5899 Test (M130+ -> F3393+ -> F1370+ -> M356+ -> Z5899+ on GRCh37 & GRCh38) -> calls C-Z5899
3. Noisy SNP Rejection Test (C1b + noisy J2 M172+ + ancestral J M304-) -> calls C1b (NEVER J2)
4. AncestryDNA 5-col TSV (chr 24/26) & Female Y-DNA Skip Tests
"""
from __future__ import annotations

from dna_engine import parse_raw_dna_stream


def test_g1a1_grch37_grch38_and_rsid_only() -> None:
    # 1A. GRCh37 coordinates with missing intermediate SNPs (M89, F1329, CTS11562 omitted)
    g1a1_hg19 = "\n".join(
        [
            "# 23andMe GRCh37 synthetic G1a1",
            "rsid\tchromosome\tposition\tgenotype",
            "i_unknown_1\tY\t15027529\tTT",  # M201 (G: G->T)
            "i_unknown_2\tY\t22741740\tC",   # M285 (G1: G->C)
            "i_unknown_3\tY\t25029911\tT",   # P20  (G1a1: C->T)
            "rs9786153\tY\t22739367\tT",     # M269 (R1b1a2: T ancestral)
        ]
    ).encode("utf-8")

    res19 = parse_raw_dna_stream(g1a1_hg19, "g1a1_hg19.txt", sex="male")
    y19 = res19["ydna"]
    assert y19 is not None
    assert y19["detected_build"] == "GRCh37", f"Expected GRCh37, got {y19['detected_build']}"
    assert y19["terminal_haplogroup"] == "G-P20", f"Expected G-P20 on GRCh37, got {y19}"
    assert y19["isogg_name"] == "G1a1"
    assert y19["macro_haplogroup"] == "G1a1"
    assert y19["terminal_snp"] == "P20"
    assert "G-P20" in y19["phylogenetic_path"]

    # 1B. GRCh38 coordinates (shifted ~2.1 Mb from GRCh37; yhaplo previously failed as BT here!)
    g1a1_hg38 = "\n".join(
        [
            "# LivingDNA / WGS GRCh38 synthetic G1a1",
            "rsid\tchromosome\tposition\tgenotype",
            "probe_g\tchrY\t12915617\tT",    # M201 hg38 (G: G->T)
            "probe_g1\tchrY\t20579854\tCC",  # M285 hg38 (G1: G->C)
            "probe_g1a1\tchrY\t23396163\tT", # P20  hg38 (G1a1: C->T)
            "probe_j\tchrY\t20587967\tA",    # M304 hg38 (J: A ancestral)
        ]
    ).encode("utf-8")

    res38 = parse_raw_dna_stream(g1a1_hg38, "g1a1_hg38.txt", sex="male")
    y38 = res38["ydna"]
    assert y38 is not None
    assert y38["detected_build"] == "GRCh38", f"Expected GRCh38, got {y38['detected_build']}"
    assert y38["terminal_haplogroup"] == "G-P20", f"Expected G-P20 on GRCh38, got {y38}"
    assert y38["isogg_name"] == "G1a1"
    assert y38["macro_haplogroup"] == "G1a1"

    # 1C. rsID-only matching (non-standard / dummy positions 10, 20, 30)
    g1a1_rsid = "\n".join(
        [
            "rsid,chromosome,position,result",
            '"rs2032636","Y","10","TT"',   # M201+ (G)
            '"rs13447378","Y","20","CC"',  # M285+ (G1)
            '"rs3907","Y","30","TT"',      # P20+  (G1a1)
            '"rs13447352","Y","40","AA"',  # M304- (J ancestral)
        ]
    ).encode("utf-8")

    res_rs = parse_raw_dna_stream(g1a1_rsid, "g1a1_rsid.csv", sex="male")
    y_rs = res_rs["ydna"]
    assert y_rs is not None
    assert y_rs["detected_build"] == "rsID-matched", f"Expected rsID-matched, got {y_rs['detected_build']}"
    assert y_rs["terminal_haplogroup"] == "G-P20", f"Expected G-P20 via rsID, got {y_rs}"
    assert y_rs["isogg_name"] == "G1a1"
    assert y_rs["y_snps_matched"] == 4
    print("[PASS] 1. G1a1 Test passed on GRCh37, GRCh38, AND rsID-only (with missing intermediate M89).")


def test_deep_c_z5899() -> None:
    # M130+ (C) -> F3393+ (C1) -> F1370+ (C1b) -> M356+ (C1b1a1a) -> Z5899+ (C1b1a1a2 = C-Z5899)
    # Test on GRCh38 coordinates!
    c_z5899_hg38 = "\n".join(
        [
            "# Modern deep clade C-Z5899 test (GRCh38)",
            "rsid\tchromosome\tposition\tgenotype",
            "rs35284970\tY\t2866813\tT",     # M130+ (C: C->T)
            "rs372944764\tY\t20862088\tA",   # F3393+ (C1: C->A)
            "rs372852318\tY\t8775324\tC",    # F1370+ (C1b: G->C)
            "rs758698187\tY\t3020162\tG",    # M356+ (C1b1a1a: C->G)
            "rs778532199\tY\t2984599\tC",    # Z5899+ (C1b1a1a2: T->C)
        ]
    ).encode("utf-8")

    res = parse_raw_dna_stream(c_z5899_hg38, "deep_c_z5899.txt", sex="male")
    ydna = res["ydna"]
    assert ydna is not None
    assert ydna["detected_build"] == "GRCh38"
    assert ydna["terminal_haplogroup"] == "C-Z5899", f"Expected C-Z5899, got {ydna}"
    assert ydna["terminal_snp"] == "Z5899"
    assert ydna["macro_haplogroup"] == "C1b"
    assert ydna["phylogenetic_path"][-1] == "C-Z5899"
    assert len(ydna["positive_snps"]) == 5
    print(f"[PASS] 2. Deep C-Z5899 Test passed: path={' -> '.join(ydna['phylogenetic_path'])}")


def test_noisy_snp_rejection() -> None:
    # C1b sample (M130+, F3393+, F1370+) + 1 noisy J2 SNP (M172+ at 14969634 hg19: T->G)
    # BUT tested NEGATIVE (ancestral A) for parent J (M304 at 22749853: A->C)
    noisy_c1b = "\n".join(
        [
            "rsid\tchromosome\tposition\tgenotype",
            "rs35284970\tY\t2734854\tT",     # M130+ (C)
            "rs372944764\tY\t23023974\tA",   # F3393+ (C1)
            "rs372852318\tY\t8643365\tC",    # F1370+ (C1b)
            "rs13447352\tY\t22749853\tA",    # M304- (J ancestral A, rules out J!)
            "rs2032604\tY\t14969634\tG",     # Noisy M172+ (J2: T->G)
        ]
    ).encode("utf-8")

    res = parse_raw_dna_stream(noisy_c1b, "noisy_c1b.txt", sex="male")
    ydna = res["ydna"]
    assert ydna is not None
    assert ydna["terminal_haplogroup"] == "C-F1370", f"Expected C-F1370 (C1b) despite noisy J2 SNP, got {ydna}"
    assert ydna["isogg_name"] == "C1b"
    assert ydna["macro_haplogroup"] == "C1b"
    neg_names = {s["snp"] for s in ydna["negative_snps"]}
    assert "M304" in neg_names
    print("[PASS] 3. Noisy SNP Rejection Test passed: M304- blocked noisy J2 SNP; called C1b cleanly.")


def test_ancestrydna_5col_and_female_skip() -> None:
    ancestry_5col = "\n".join(
        [
            "#AncestryDNA raw data",
            "rsid\tchromosome\tposition\tallele1\tallele2",
            "rs2032636\t24\t15027529\tT\tT",  # M201+ (G)
            "rs13447378\t24\t22741740\tC\tC", # M285+ (G1)
            "rs3907\t24\t25029911\tT\tT",     # P20+  (G1a1)
            "rs_nocall\t24\t100000\t0\t0",
            "rs_u_11467\t26\t11467\tG\tG",
            "rs_u_12308\t26\t12308\tG\tG",
            "rs_u_12372\t26\t12372\tA\tA",
            "rs_u5_16192\t26\t16192\tT\tT",
            "rs3937033\t26\t16270\tT\tT",
        ]
    ).encode("utf-8")

    res_male = parse_raw_dna_stream(ancestry_5col, "ancestry_male.txt", sex="male")
    assert res_male["ydna"] is not None
    assert res_male["ydna"]["terminal_haplogroup"] == "G-P20"
    assert res_male["ydna"]["isogg_name"] == "G1a1"
    assert res_male["mtdna"]["terminal_haplogroup"] == "U5"

    res_female = parse_raw_dna_stream(ancestry_5col, "ancestry_female.txt", sex="female")
    assert res_female["ydna"] is None, "Female must skip Y-DNA completely"
    assert res_female["mtdna"]["terminal_haplogroup"] == "U5"
    print("[PASS] 4. AncestryDNA 5-column (chr 24/26) & Female Y-DNA skip tests passed.")


if __name__ == "__main__":
    test_g1a1_grch37_grch38_and_rsid_only()
    test_deep_c_z5899()
    test_noisy_snp_rejection()
    test_ancestrydna_5col_and_female_skip()
    print("ALL PHASE 5C UNIT TESTS PASSED.")
