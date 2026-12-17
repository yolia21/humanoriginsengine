"""DNA Correlation engine: Haplogroups, NumPy G25 Euclidean distance, and local raw DNA parser."""
import io
import json
import re
from pathlib import Path
from typing import Any

import numpy as np

ROOT_DIR = Path(__file__).resolve().parent.parent
HAPLOGROUPS_PATH = ROOT_DIR / "data" / "haplogroups.json"
G25_REFERENCE_PATH = ROOT_DIR / "data" / "g25_reference.json"


def load_haplogroups() -> list[dict[str, Any]]:
    return json.loads(HAPLOGROUPS_PATH.read_text(encoding="utf-8"))


def get_haplogroup_by_id(hap_id: str) -> dict[str, Any] | None:
    target = hap_id.strip().lower()
    for h in load_haplogroups():
        if h["id"].lower() == target:
            return h
    return None


def load_g25_reference() -> dict[str, Any]:
    return json.loads(G25_REFERENCE_PATH.read_text(encoding="utf-8"))


def parse_g25_vector(raw_input: str | list[float]) -> np.ndarray:
    """Parse either a 25-float list or a comma/whitespace-separated G25 string."""
    if isinstance(raw_input, list):
        if len(raw_input) != 25:
            raise ValueError(f"Expected 25 G25 coordinates, got {len(raw_input)}.")
        return np.array([float(x) for x in raw_input], dtype=np.float64)

    text = raw_input.strip()
    if not text:
        raise ValueError("G25 coordinate input is empty.")

    # Use the first non-empty line if multiple lines are pasted
    first_line = next((ln.strip() for ln in text.splitlines() if ln.strip()), "")
    tokens = [t.strip() for t in re.split(r"[,\s]+", first_line) if t.strip()]

    floats: list[float] = []
    for tok in tokens:
        try:
            floats.append(float(tok))
        except ValueError:
            # Skip leading sample label like "Sample_Name,0.068,..."
            continue

    if len(floats) != 25:
        raise ValueError(
            f"Expected 25 numeric G25 coordinates, found {len(floats)}. "
            "Paste a standard 25-value Global25 row (optional label + 25 floats)."
        )

    return np.array(floats, dtype=np.float64)


def compute_g25_distances(
    raw_input: str | list[float], top_n: int = 10
) -> dict[str, Any]:
    target_vec = parse_g25_vector(raw_input)
    ref_data = load_g25_reference()
    populations = ref_data.get("populations", [])

    scored: list[dict[str, Any]] = []
    for pop in populations:
        pop_vec = np.array(pop["vector"], dtype=np.float64)
        dist = float(np.linalg.norm(target_vec - pop_vec))
        scored.append(
            {
                "name": pop["name"],
                "era": pop["era"],
                "region": pop["region"],
                "latitude": pop["latitude"],
                "longitude": pop["longitude"],
                "distance": round(dist, 5),
            }
        )

    scored.sort(key=lambda r: r["distance"])
    top_matches = scored[:top_n]

    return {
        "total_references": len(populations),
        "matches": top_matches,
    }


def parse_raw_dna_stream(content_bytes: bytes, filename: str) -> dict[str, Any]:
    """
    Parse a consumer raw DNA file (23andMe / AncestryDNA .txt or .csv) locally
    and match Y-chromosome / mtDNA SNPs against haplogroups.json key_snps.
    """
    haplogroups = load_haplogroups()

    # Build lookup maps keyed by rsid (lowercase)
    snp_lookup: dict[str, list[tuple[dict[str, Any], dict[str, str]]]] = {}
    for hap in haplogroups:
        for snp in hap.get("key_snps", []):
            rsid = snp.get("rsid", "").strip().lower()
            if rsid:
                snp_lookup.setdefault(rsid, []).append((hap, snp))

    text_stream = io.StringIO(content_bytes.decode("utf-8", errors="ignore"))
    total_snps_scanned = 0
    y_snps_seen = 0
    mt_snps_seen = 0

    hits: dict[str, list[dict[str, str]]] = {}

    for line in text_stream:
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        lower_line = stripped.lower()
        if lower_line.startswith("rsid") or lower_line.startswith('"rsid"'):
            continue

        # Support tab-separated (23andMe / AncestryDNA .txt) and comma-separated (.csv)
        parts = [p.strip().strip('"') for p in re.split(r"[\t,]+", stripped)]
        if len(parts) < 4:
            continue

        rsid = parts[0].lower()
        chrom = parts[1].upper()
        # 23andMe: rsid, chrom, pos, genotype; AncestryDNA: rsid, chrom, pos, allele1, allele2
        genotype = (
            (parts[3] + parts[4]).upper()
            if len(parts) >= 5 and len(parts[3]) == 1 and len(parts[4]) == 1
            else parts[3].upper()
        )
        if not genotype or genotype in ("--", "00", "NC"):
            continue

        total_snps_scanned += 1
        if chrom in ("Y", "24", "CHRY"):
            y_snps_seen += 1
        elif chrom in ("MT", "M", "26", "CHRMT"):
            mt_snps_seen += 1

        if rsid in snp_lookup:
            for hap, snp in snp_lookup[rsid]:
                derived = snp.get("derived", "").upper()
                if derived and derived in genotype:
                    hits.setdefault(hap["id"], []).append(
                        {
                            "snp": snp["name"],
                            "rsid": snp["rsid"],
                            "observed_genotype": genotype,
                        }
                    )

    # Pick best Y-DNA and best mtDNA match
    hap_by_id = {h["id"]: h for h in haplogroups}
    y_matches = [
        (hid, matched)
        for hid, matched in hits.items()
        if hap_by_id[hid]["type"] == "Y-DNA"
    ]
    mt_matches = [
        (hid, matched)
        for hid, matched in hits.items()
        if hap_by_id[hid]["type"] == "mtDNA"
    ]

    y_matches.sort(key=lambda item: len(item[1]), reverse=True)
    mt_matches.sort(key=lambda item: len(item[1]), reverse=True)

    primary_hap = None
    primary_snps: list[dict[str, str]] = []
    if y_matches:
        primary_hap = hap_by_id[y_matches[0][0]]
        primary_snps = y_matches[0][1]
    elif mt_matches:
        primary_hap = hap_by_id[mt_matches[0][0]]
        primary_snps = mt_matches[0][1]

    secondary_mt = (
        {
            "haplogroup": hap_by_id[mt_matches[0][0]],
            "matched_snps": mt_matches[0][1],
        }
        if y_matches and mt_matches
        else None
    )

    return {
        "filename": filename,
        "total_snps_scanned": total_snps_scanned,
        "y_snps_seen": y_snps_seen,
        "mt_snps_seen": mt_snps_seen,
        "predicted_haplogroup": primary_hap,
        "matched_snps": primary_snps,
        "secondary_mtdna": secondary_mt,
        "disclaimer": (
            "Approximate consumer-chip estimate computed locally from diagnostic Y/mtDNA SNPs. "
            "Consumer genotyping arrays cover a limited subset of phylogenetic SNPs; full sequencing "
            "(e.g., Big Y or full mtDNA) is required for definitive subclade assignment."
        ),
    }
