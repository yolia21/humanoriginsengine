"""Phase 6D Verification Suite (Big Y & FTDNA CSV):
1. Synthetic Big Y .vcf AND .vcf.gz (GRCh38) accurately call C-Z5899 with is_bigy=True and novel_variants_count >= 1.
2. Synthetic FTDNA CSV SNP list (M201+, M285+, P20+) calls G-P20 (ISOGG G1a1).
3. Uploading a .bam file returns HTTP 400 with the clear Big Y guidance message.
"""
import gzip
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from fastapi.testclient import TestClient

from dna_engine import get_modern_ytree_index
from main import app


def _build_synthetic_bigy_vcf_grch38() -> str:
    yt = get_modern_ytree_index()
    snps = yt["snps"]
    by_name = yt["by_name"]

    lines = [
        "##fileformat=VCFv4.2",
        "##reference=GRCh38",
        "##contig=<ID=chrY,length=57227415>",
        '##FORMAT=<ID=GT,Number=1,Type=String,Description="Genotype">',
        "#CHROM\tPOS\tID\tREF\tALT\tQUAL\tFILTER\tINFO\tFORMAT\tSAMPLE1",
    ]
    # Include C-Z5899 lineage SNPs on GRCh38 coordinates
    for sname in ["M130", "F3393", "F1370", "M356", "Z5899"]:
        idx = by_name[sname][0]
        name, clade, anc, der, pos19, pos38, rsid = snps[idx]
        assert pos38 > 0, f"Expected GRCh38 pos for {sname}"
        lines.append(
            f"chrY\t{pos38}\t{rsid or name}\t{anc}\t{der}\t100\tPASS\t.\tGT\t1/1"
        )

    # Add 2 private/novel derived ALT variants not in ytree_modern.json.gz
    by_hg38 = yt["by_hg38"]
    novel_positions = []
    p = 14_123_456
    while len(novel_positions) < 2:
        if p not in by_hg38:
            novel_positions.append(p)
        p += 17
    lines.append(f"chrY\t{novel_positions[0]}\t.\tA\tG\t100\tPASS\t.\tGT\t1/1")
    lines.append(f"chrY\t{novel_positions[1]}\t.\tC\tT\t100\tPASS\t.\tGT\t1")
    return "\n".join(lines) + "\n"


def test_bigy_vcf_and_ftdna_csv_and_bam_guard() -> None:
    client = TestClient(app)
    vcf_text = _build_synthetic_bigy_vcf_grch38()

    # 1a. Plain .vcf upload
    r_vcf = client.post(
        "/api/dna/upload",
        data={"sex": "male"},
        files={"file": ("bigy_sample.vcf", vcf_text.encode("utf-8"), "text/plain")},
    )
    assert r_vcf.status_code == 200, f".vcf upload failed: {r_vcf.text}"
    d_vcf = r_vcf.json()
    ydna = d_vcf["ydna"]
    assert ydna["terminal_haplogroup"] == "C-Z5899", f"Expected C-Z5899, got {ydna['terminal_haplogroup']}"
    assert ydna["detected_build"] == "GRCh38", f"Expected GRCh38, got {ydna['detected_build']}"
    assert ydna["is_bigy"] is True, f"Expected is_bigy=True, got {ydna.get('is_bigy')}"
    assert ydna["novel_variants_count"] >= 2, f"Expected >=2 novel variants, got {ydna.get('novel_variants_count')}"
    print(
        f"  [OK] Big Y .vcf (GRCh38) -> {ydna['terminal_haplogroup']} | "
        f"is_bigy={ydna['is_bigy']} | novel_variants={ydna['novel_variants_count']} ({ydna['novel_variants_sample']})"
    )

    # 1b. Gzipped .vcf.gz upload
    vcf_gz = gzip.compress(vcf_text.encode("utf-8"))
    r_gz = client.post(
        "/api/dna/upload",
        data={"sex": "male"},
        files={"file": ("bigy_sample.vcf.gz", vcf_gz, "application/gzip")},
    )
    assert r_gz.status_code == 200, f".vcf.gz upload failed: {r_gz.text}"
    ydna_gz = r_gz.json()["ydna"]
    assert ydna_gz["terminal_haplogroup"] == "C-Z5899"
    assert ydna_gz["is_bigy"] is True
    assert ydna_gz["novel_variants_count"] >= 2
    print(
        f"  [OK] Big Y .vcf.gz (GRCh38) -> {ydna_gz['terminal_haplogroup']} | "
        f"novel_variants={ydna_gz['novel_variants_count']}"
    )

    # 2. FTDNA CSV SNP list (M201+, M285+, P20+) -> G1a1
    ftdna_csv = "M201+, M285+, P20+\n"
    r_csv = client.post(
        "/api/dna/upload",
        data={"sex": "male"},
        files={"file": ("ftdna_snps.csv", ftdna_csv.encode("utf-8"), "text/csv")},
    )
    assert r_csv.status_code == 200, f"FTDNA CSV upload failed: {r_csv.text}"
    ydna_csv = r_csv.json()["ydna"]
    assert ydna_csv["ycc_clade"] == "G1a1" or "G1a1" in (ydna_csv["terminal_haplogroup"] or ""), (
        f"Expected G1a1, got {ydna_csv}"
    )
    print(
        f"  [OK] FTDNA SNP CSV (M201+, M285+, P20+) -> {ydna_csv['terminal_haplogroup']} (ycc={ydna_csv['ycc_clade']})"
    )

    # 3. .bam file guardrail -> HTTP 400
    r_bam = client.post(
        "/api/dna/upload",
        data={"sex": "male"},
        files={"file": ("sample_bigy.bam", b"FAKEBAMDATA", "application/octet-stream")},
    )
    assert r_bam.status_code == 400, f"Expected HTTP 400 for .bam, got {r_bam.status_code}"
    assert "BAM/CRAM" in r_bam.json().get("detail", ""), f"Unexpected .bam message: {r_bam.json()}"
    print(f"  [OK] .bam guardrail -> HTTP 400: {r_bam.json()['detail']}")


if __name__ == "__main__":
    print("=== Phase 6D Test: Big Y (.vcf, .vcf.gz, FTDNA CSV) & .bam Guardrail ===")
    test_bigy_vcf_and_ftdna_csv_and_bam_guard()
    print("\nALL PHASE 6D TESTS PASSED!")
