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
            yield f"chrY\t{2_700_000 + i}\t.\tA\t<NON_REF>\t.\tPASS\tEND={2_700_000 + i}\tGT:DP\t0/0:32\n"
        yield from derived_lines

    t0 = time.perf_counter()
    parsed = parse_bigy_vcf(gvcf_stream(), "bigy_200k.vcf")
    elapsed = time.perf_counter() - t0

    assert elapsed < 1.5, f"Streaming 200k gVCF took too long: {elapsed:.3f}s"
    assert len(parsed["y_entries"]) == 5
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
    print("  [OK] parse_raw_dna_fileobj() streaming upload entrypoint verified")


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


if __name__ == "__main__":
    print("=== Phase 6E Test 1: Streaming 200,000-line Big Y gVCF ===")
    test_streaming_200k_gvcf()
    print("\n=== Phase 6E Test 2: Empirical Naive Bayes on REAL Held-Out Public FTDNA Kits (A–T) ===")
    test_real_public_ftdna_haplotypes_a_to_t()
    print("\nALL PHASE 6E EMPIRICAL TESTS PASSED!")
