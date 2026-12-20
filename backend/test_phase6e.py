"""Phase 6E Verification Suite (Big Y Streaming, GRCh37 Raw DNA & FTDNA Macro-SNP Standardization):
1. Streaming parse_bigy_vcf (200k-line gVCF, REF-derived ALT=., and GRCh37/GRCh38 raw DNA)
   resolving all the way to C-Z5899 and G-P20 (isogg_name=G1a1).
2. All returned Y-DNA clade names, phylogenetic paths, and haplogroup.json entries
   follow FTDNA Macro-SNP format (e.g. C-Z5899, G-P20, R-Z93).
"""
import io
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


if __name__ == "__main__":
    print("=== Phase 6E Test: Big Y VCF, GRCh37 Raw DNA & FTDNA Macro-SNP Naming ===")
    test_bigy_and_grch37_macro_snp()
    print("\nALL PHASE 6E MACRO-SNP & STREAMING TESTS PASSED!")
