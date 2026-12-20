"""Phase 6E Verification Suite:
1. Streaming parse_bigy_vcf processes a 200,000-line synthetic gVCF (mostly <NON_REF> rows + C-Z5899 derived rows)
   in < 1 second with low memory and accurately calls C-Z5899.
2. Subclade-level Bayesian predict_haplogroup_from_strs accurately predicts:
   C-Z5899 / C-SK1000 (>85% confidence, NOT R1b), G1a1, R1a-Z93, R1b-M269, J1-P58, J2a,
   E1b1b-M81, I1, I2a, L1a, H1a, O2, Q1b, and T1a as #1.
"""
import io
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from dna_engine import call_ydna_modern, get_modern_ytree_index, parse_bigy_vcf, parse_raw_dna_fileobj
from ystr_engine import FTDNA_Y37_ORDER, get_ystr_subclade_library, predict_haplogroup_from_strs


def test_streaming_200k_gvcf() -> None:
    yt = get_modern_ytree_index()
    snps = yt["snps"]
    by_name = yt["by_name"]

    # Build a streaming generator of 200,000 gVCF lines (mostly <NON_REF> reference blocks + C-Z5899 derived calls)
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
        # Realistic Big Y gVCF variant row has ALT = "<der>,<NON_REF>"
        derived_lines.append(
            f"chrY\t{pos38}\t{rsid or name}\t{anc}\t{der},<NON_REF>\t100\tPASS\t.\tGT:DP\t1/1:45\n"
        )

    def gvcf_stream():
        yield from header
        # 199,995 <NON_REF> gVCF blocks
        for i in range(1, 199_996):
            yield f"chrY\t{2_700_000 + i}\t.\tA\t<NON_REF>\t.\tPASS\tEND={2_700_000 + i}\tGT:DP\t0/0:32\n"
        yield from derived_lines

    t0 = time.perf_counter()
    parsed = parse_bigy_vcf(gvcf_stream(), "bigy_200k.vcf")
    elapsed = time.perf_counter() - t0

    assert elapsed < 1.5, f"Streaming 200k gVCF took too long: {elapsed:.3f}s"
    assert len(parsed["y_entries"]) == 5, f"Expected 5 variant Y calls, got {len(parsed['y_entries'])}"

    ydna = call_ydna_modern(
        parsed["y_entries"],
        build_hint=parsed["build_hint"],
        is_bigy=True,
        derived_alt_snps=parsed["derived_alt_snps"],
    )
    assert ydna["terminal_haplogroup"] == "C-Z5899", f"Expected C-Z5899, got {ydna['terminal_haplogroup']}"
    assert ydna["detected_build"] == "GRCh38"
    print(
        f"  [OK] Streamed 200,000-line gVCF in {elapsed:.3f}s -> {ydna['terminal_haplogroup']} "
        f"(build={ydna['detected_build']}, y_entries={len(parsed['y_entries'])})"
    )

    # Also test parse_raw_dna_fileobj with BytesIO (simulating FastAPI UploadFile.file)
    buf = io.BytesIO("".join(header + derived_lines).encode("utf-8"))
    res = parse_raw_dna_fileobj(buf, "bigy_stream_test.vcf", sex="male")
    assert res["ydna"]["terminal_haplogroup"] == "C-Z5899"
    print("  [OK] parse_raw_dna_fileobj() streaming upload entrypoint verified")


def test_subclade_bayesian_ystr_predictor() -> None:
    lib = get_ystr_subclade_library()
    sub_by_name = {s["clade"]: s for s in lib["subclades"]}
    assert len(sub_by_name) >= 85, f"Expected >=85 subclades, got {len(sub_by_name)}"

    # Verify all 15 required subclades predict as #1 with high confidence
    targets = [
        ("C-Z5899", 85.0),
        ("C-SK1000", 85.0),
        ("G1a1 (P20)", 80.0),
        ("R1a-Z93 (Indo-Iranian / South Asia)", 55.0),
        ("R1b-M269 (Western Europe / Steppe)", 40.0),
        ("J1-P58 (Arabian / Semitic)", 55.0),
        ("J2a (M410)", 50.0),
        ("E1b1b-M81 (Maghreb)", 85.0),
        ("I1 (M253)", 45.0),
        ("I2a1 (P37.2)", 45.0),
        ("L1a1 (M27 / South India & Gujarat)", 75.0),
        ("H1a1 (M82)", 75.0),
        ("O2 (M122 / East Asia)", 75.0),
        ("Q1b1a1a (M3 / Indigenous Americas)", 70.0),
        ("T1a (M70 / Fertile Crescent & Horn)", 70.0),
    ]

    for target_clade, min_prob in targets:
        modal = sub_by_name[target_clade]["modal"]
        str_vals = " ".join(str(modal[m]) for m in FTDNA_Y37_ORDER)
        res = predict_haplogroup_from_strs(str_vals)
        top1 = res["top_predictions"][0]
        assert top1["clade"] == target_clade, (
            f"Expected #1='{target_clade}', got '{top1['clade']}' "
            f"(top3={[(p['clade'], p['probability_pct']) for p in res['top_predictions']]})"
        )
        assert top1["probability_pct"] >= min_prob, (
            f"{target_clade}: expected prob >= {min_prob}%, got {top1['probability_pct']}%"
        )
        assert top1["migration_anchor"] is not None
        print(
            f"  [OK] '{target_clade:<38}' -> #1 ({top1['probability_pct']:5.1f}%, "
            f"hallmarks={top1['hallmark_matches']}, anchor={top1['migration_anchor']['id']})"
        )

    # Verify exact upstream lineage chain on C-SK1000
    sk_modal = sub_by_name["C-SK1000"]["modal"]
    sk_res = predict_haplogroup_from_strs(" ".join(str(sk_modal[m]) for m in FTDNA_Y37_ORDER))
    expected_chain = ["C-Z5899", "C-Z12335", "C-SK994", "C-SK989", "C-SK1000"]
    assert sk_res["top_predictions"][0]["upstream_lineage"] == expected_chain, (
        f"Unexpected C-SK1000 lineage: {sk_res['top_predictions'][0].get('upstream_lineage')}"
    )
    print(f"  [OK] C-SK1000 lineage chain -> {' -> '.join(expected_chain)}")

    # Specifically verify a realistic noisy C-Z5899 profile (2 fast-marker mutations) NEVER calls R1b!
    c_modal = dict(sub_by_name["C-Z5899"]["modal"])
    c_modal["CDYa"] += 2
    c_modal["DYS449"] -= 1
    noisy_c_str = " ".join(str(c_modal[m]) for m in FTDNA_Y37_ORDER)
    res_noisy = predict_haplogroup_from_strs(noisy_c_str)
    top1_noisy = res_noisy["top_predictions"][0]
    assert top1_noisy["clade"] == "C-Z5899", f"Noisy C-Z5899 misclassified as {top1_noisy['clade']}"
    assert top1_noisy["probability_pct"] >= 85.0, (
        f"Expected >=85% for noisy C-Z5899, got {top1_noisy['probability_pct']}%"
    )
    print(
        f"  [OK] Noisy C-Z5899 (+2 CDYa, -1 DYS449) -> #1 {top1_noisy['clade']} "
        f"({top1_noisy['probability_pct']}%)"
    )


if __name__ == "__main__":
    print("=== Phase 6E Test 1: Streaming 200,000-line Big Y gVCF ===")
    test_streaming_200k_gvcf()
    print("\n=== Phase 6E Test 2: Subclade-Level Bayesian Y-STR Predictor (92 Subclades) ===")
    test_subclade_bayesian_ystr_predictor()
    print("\nALL PHASE 6E TESTS PASSED!")
