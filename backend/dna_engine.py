"""Phase 5A DNA Engine:
1. Universal Raw DNA Converter (23andMe, AncestryDNA, MyHeritage, FTDNA, LivingDNA; .txt/.csv/.tsv/.zip)
2. Real Y-DNA phylogenetic caller via 23andMe's `yhaplo`
3. Real mtDNA phylogenetic caller via PhyloTree 17 (5,435 clades, rCRS/RSRS + HaploGrep weights)
4. Full 1,872-Population Eurogenes Global25 (G25) NumPy Euclidean Distance Engine (1,003 Modern + 869 Ancient)
"""
from __future__ import annotations

import csv
import io
import json
import logging
import re
import shutil
import tempfile
import threading
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path
from typing import Any

import numpy as np

from g25_coords import resolve_g25_coords

# Silence verbose yhaplo INFO/WARNING stdout spam during API requests
logging.getLogger("yhaplo").setLevel(logging.ERROR)

ROOT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT_DIR / "data"
DNA_DIR = DATA_DIR / "dna"
HAPLOGROUPS_PATH = DATA_DIR / "haplogroups.json"
G25_REFERENCE_PATH = DATA_DIR / "g25_reference.json"

MODERN_G25_TXT = DNA_DIR / "Global25_PCA_modern_pop_averages_scaled.txt"
ANCIENT_G25_TXT = DNA_DIR / "Global25_PCA_pop_averages_scaled.txt"

PHYLOTREE_RSRS_XML = DNA_DIR / "phylotree17_rsrs.xml"
PHYLOTREE_WEIGHTS_RSRS = DNA_DIR / "phylotree17_weights_rsrs.txt"
RCRS_FASTA = DNA_DIR / "rCRS.fasta"
RSRS_FASTA = DNA_DIR / "RSRS.fasta"

_YHAPLO_LOCK = threading.Lock()
_G25_CACHE: dict[str, Any] | None = None
_PHYLOTREE_CACHE: dict[str, Any] | None = None

NO_CALL_VALUES = {
    "",
    "-",
    "--",
    "0",
    "00",
    "N",
    "NN",
    "NC",
    "NO CALL",
    "NOCALL",
    "?",
    "??",
    ".",
    "..",
    "---",
}
NO_CALL_CHARS = {"-", "0", "N", "?", "."}
VALID_Y_ALLELES = {"A", "C", "G", "T", "D", "I"}
VALID_MT_BASES = {"A", "C", "G", "T"}

Y_MACRO_FALLBACKS: dict[str, str] = {
    "C1B": "C1b",
    "C1A": "C1a",
    "C1": "C1",
    "C2": "C2",
    "C": "C1",
    "E": "E1b1b",
    "G": "G2a",
    "H": "H1",
    "I1": "I1",
    "I2": "I2",
    "I": "I2",
    "J1": "J1",
    "J2": "J2",
    "J": "J2",
    "L": "L1",
    "N": "N1",
    "O": "O2",
    "Q": "Q1a",
    "R1A": "R1a",
    "R1B": "R1b",
    "R2": "R2",
}

MT_MACRO_FALLBACKS: dict[str, str] = {
    "L0": "L3",
    "L1": "L3",
    "L2": "L3",
    "L3": "L3",
    "L4": "L3",
    "L5": "L3",
    "L6": "L3",
    "M": "M",
    "C": "M",
    "D": "M",
    "E": "M",
    "G": "M",
    "Q": "M",
    "Z": "M",
    "N": "N",
    "A": "N",
    "I": "N",
    "S": "N",
    "W": "W",
    "X": "N",
    "Y": "N",
    "O": "N",
    "R": "R",
    "B": "R",
    "F": "R",
    "P": "R",
    "HV": "HV",
    "R0": "HV",
    "V": "HV",
    "H": "H",
    "J": "J",
    "T": "T",
    "JT": "J",
    "U5": "U5",
    "K": "K",
    "U": "U",
}


def load_haplogroups() -> list[dict[str, Any]]:
    return json.loads(HAPLOGROUPS_PATH.read_text(encoding="utf-8"))


def get_haplogroup_by_id(hap_id: str) -> dict[str, Any] | None:
    target = hap_id.strip().lower()
    for h in load_haplogroups():
        if h["id"].lower() == target:
            return h
    return None


def resolve_macro_haplogroup(
    terminal_haplogroup: str | None,
    hap_type: str,
) -> tuple[str | None, dict[str, Any] | None]:
    """Map a terminal Y-DNA or mtDNA clade (e.g. 'C1b1a1a' or 'U5b2a1') to the
    most specific matching record in `/data/haplogroups.json` of the SAME `hap_type`.
    """
    if not terminal_haplogroup:
        return None, None

    clean = terminal_haplogroup.strip()
    if not clean or clean in (".", "mtMRCA"):
        return None, None

    # Handle representative-SNP labels like "C-F1370" if passed
    base_clade = clean.split("-")[0].strip() if "-" in clean else clean
    upper_clade = base_clade.upper()

    typed_haps = [h for h in load_haplogroups() if h["type"] == hap_type]
    hap_by_id = {h["id"]: h for h in typed_haps}

    # 1. Exact or longest case-insensitive prefix match within the same DNA type
    best_hap: dict[str, Any] | None = None
    for h in typed_haps:
        hid_upper = h["id"].upper()
        if upper_clade.startswith(hid_upper):
            if best_hap is None or len(hid_upper) > len(best_hap["id"]):
                best_hap = h

    if best_hap is not None:
        return best_hap["id"], best_hap

    # 2. Ancestral / sister-trunk fallback map so map plotting still works
    fallback_table = Y_MACRO_FALLBACKS if hap_type == "Y-DNA" else MT_MACRO_FALLBACKS
    for prefix in sorted(fallback_table.keys(), key=len, reverse=True):
        if upper_clade.startswith(prefix):
            mapped_id = fallback_table[prefix]
            if mapped_id in hap_by_id:
                return mapped_id, hap_by_id[mapped_id]

    return base_clade[:3], None


# ============================================================================
# STEP 3: Full 1,872-Population Eurogenes Global25 (G25) Engine
# ============================================================================


def _load_g25_sheet(path: Path, era: str) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    if not path.exists():
        return records

    with path.open("r", encoding="utf-8", errors="replace", newline="") as f:
        reader = csv.reader(f)
        for row in reader:
            if len(row) != 26:
                continue
            name = row[0].strip()
            if not name:
                continue
            try:
                vec = [float(x) for x in row[1:]]
            except ValueError:
                # Skip header row (",PC1,PC2,...")
                continue
            lng, lat, region = resolve_g25_coords(name, era)
            records.append(
                {
                    "name": name,
                    "era": era,
                    "region": region,
                    "coords": [lng, lat],
                    "longitude": lng,
                    "latitude": lat,
                    "vector": vec,
                }
            )
    return records


def get_g25_index() -> dict[str, Any]:
    """Load and cache all 1,003 modern + 869 ancient = 1,872 Global25 populations."""
    global _G25_CACHE
    if _G25_CACHE is not None:
        return _G25_CACHE

    modern_pops = _load_g25_sheet(MODERN_G25_TXT, "modern")
    ancient_pops = _load_g25_sheet(ANCIENT_G25_TXT, "ancient")
    all_pops = modern_pops + ancient_pops

    presets: list[dict[str, Any]] = []
    if G25_REFERENCE_PATH.exists():
        ref_json = json.loads(G25_REFERENCE_PATH.read_text(encoding="utf-8"))
        presets = ref_json.get("presets", [])

    _G25_CACHE = {
        "presets": presets,
        "modern": modern_pops,
        "modern_matrix": (
            np.array([p["vector"] for p in modern_pops], dtype=np.float64)
            if modern_pops
            else np.empty((0, 25), dtype=np.float64)
        ),
        "ancient": ancient_pops,
        "ancient_matrix": (
            np.array([p["vector"] for p in ancient_pops], dtype=np.float64)
            if ancient_pops
            else np.empty((0, 25), dtype=np.float64)
        ),
        "all": all_pops,
        "all_matrix": (
            np.array([p["vector"] for p in all_pops], dtype=np.float64)
            if all_pops
            else np.empty((0, 25), dtype=np.float64)
        ),
    }
    return _G25_CACHE


def load_g25_reference() -> dict[str, Any]:
    idx = get_g25_index()
    return {
        "presets": idx["presets"],
        "total_modern": len(idx["modern"]),
        "total_ancient": len(idx["ancient"]),
        "populations": idx["all"],
    }


def parse_g25_vector(raw_input: str | list[float]) -> np.ndarray:
    """Parse either a 25-float list or a comma/whitespace-separated G25 string."""
    if isinstance(raw_input, list):
        if len(raw_input) != 25:
            raise ValueError(f"Expected 25 G25 coordinates, got {len(raw_input)}.")
        return np.array([float(x) for x in raw_input], dtype=np.float64)

    text = raw_input.strip()
    if not text:
        raise ValueError("G25 coordinate input is empty.")

    first_line = next((ln.strip() for ln in text.splitlines() if ln.strip()), "")
    tokens = [t.strip() for t in re.split(r"[,\s]+", first_line) if t.strip()]

    floats: list[float] = []
    for tok in tokens:
        try:
            floats.append(float(tok))
        except ValueError:
            continue

    if len(floats) != 25:
        raise ValueError(
            f"Expected 25 numeric G25 coordinates, found {len(floats)}. "
            "Paste a standard 25-value Global25 row (optional label + 25 floats)."
        )

    return np.array(floats, dtype=np.float64)


def compute_g25_distances(
    raw_input: str | list[float],
    top_n: int = 10,
    era_filter: str = "all",
) -> dict[str, Any]:
    """Compute exact NumPy Euclidean distances against all 1,872 G25 populations
    (or filtered to 1,003 modern / 869 ancient).
    """
    norm_filter = (era_filter or "all").strip().lower()
    if norm_filter not in ("all", "modern", "ancient"):
        raise ValueError(
            f"Invalid G25 filter '{era_filter}'. Expected 'all', 'modern', or 'ancient'."
        )

    target_vec = parse_g25_vector(raw_input)
    idx = get_g25_index()

    populations: list[dict[str, Any]] = idx[norm_filter]
    matrix: np.ndarray = idx[f"{norm_filter}_matrix"]

    if len(populations) == 0:
        return {
            "filter": norm_filter,
            "total_references": 0,
            "total_modern": len(idx["modern"]),
            "total_ancient": len(idx["ancient"]),
            "matches": [],
        }

    # Exact Euclidean L2 norm across 25 PCA dimensions
    dists = np.linalg.norm(matrix - target_vec, axis=1)
    order = np.argsort(dists)[:top_n]

    top_matches: list[dict[str, Any]] = []
    for i in order:
        pop = populations[int(i)]
        top_matches.append(
            {
                "name": pop["name"],
                "era": pop["era"],  # "modern" | "ancient"
                "region": pop["region"],
                "coords": pop["coords"],  # [lng, lat]
                "longitude": pop["longitude"],
                "latitude": pop["latitude"],
                "distance": round(float(dists[int(i)]), 5),
            }
        )

    return {
        "filter": norm_filter,
        "total_references": len(populations),
        "total_modern": len(idx["modern"]),
        "total_ancient": len(idx["ancient"]),
        "matches": top_matches,
    }


# ============================================================================
# STEP 1: Universal Raw DNA Converter (.txt, .csv, .tsv, .zip)
# ============================================================================


def _extract_dna_text(content_bytes: bytes, filename: str) -> tuple[str, str]:
    """Extract UTF-8 genotype text from plain text or a `.zip` archive."""
    is_zip = filename.lower().endswith(".zip") or content_bytes[:4] == b"PK\x03\x04"
    if not is_zip:
        return content_bytes.decode("utf-8-sig", errors="ignore"), filename

    try:
        with zipfile.ZipFile(io.BytesIO(content_bytes)) as zf:
            candidates = [
                info
                for info in zf.infolist()
                if not info.is_dir()
                and not info.filename.startswith("__MACOSX/")
                and not Path(info.filename).name.startswith("._")
                and Path(info.filename).suffix.lower() in (".txt", ".csv", ".tsv", "")
            ]
            if not candidates:
                raise ValueError(
                    "ZIP archive does not contain a readable .txt, .csv, or .tsv raw DNA file."
                )
            chosen = max(candidates, key=lambda info: info.file_size)
            raw = zf.read(chosen.filename)
            return raw.decode("utf-8-sig", errors="ignore"), Path(chosen.filename).name
    except zipfile.BadZipFile as exc:
        raise ValueError("Uploaded .zip archive is corrupted or unreadable.") from exc


def normalize_chromosome(raw_chrom: str) -> str:
    """Normalize chromosome token: Y/chrY/24 -> Y, MT/M/chrMT/26 -> MT."""
    c = raw_chrom.strip().strip('"').strip("'").upper()
    if c.startswith("CHR"):
        c = c[3:]
    if c in ("Y", "24"):
        return "Y"
    if c in ("MT", "M", "MITO", "26"):
        return "MT"
    if c == "23":
        return "X"
    return c


def normalize_genotype(raw_geno: str, is_haploid: bool) -> str | None:
    """Drop no-calls (--, 00, NN, 0) and collapse haploid calls (AA -> A)."""
    g = raw_geno.strip().strip('"').strip("'").upper().replace(" ", "")
    if g in NO_CALL_VALUES or (g and all(ch in NO_CALL_CHARS for ch in g)):
        return None

    if is_haploid:
        if len(g) == 1:
            return g
        if len(g) == 2:
            if g[0] == g[1]:
                return g[0]
            # If one allele is a no-call char and the other is valid, keep valid
            if g[0] in NO_CALL_CHARS and g[1] not in NO_CALL_CHARS:
                return g[1]
            if g[1] in NO_CALL_CHARS and g[0] not in NO_CALL_CHARS:
                return g[0]
            # Heterozygous call on haploid Y/MT (paralogous probe artifact)
            return None
        return None

    return g


def convert_raw_dna_content(
    content_bytes: bytes,
    filename: str,
) -> dict[str, Any]:
    """Auto-detect and normalize 23andMe (4-col TSV), AncestryDNA (5-col TSV),
    and MyHeritage / FTDNA / LivingDNA (CSV/TSV, quoted or unquoted).
    """
    text, inner_name = _extract_dna_text(content_bytes, filename)

    detected_format: str | None = None
    total_valid_snps = 0
    # Store normalized haploid rows: pos -> (rsid, allele)
    y_rows: dict[int, tuple[str, str]] = {}
    mt_rows: dict[int, tuple[str, str]] = {}

    for line in io.StringIO(text):
        stripped = line.strip()
        if not stripped:
            continue

        if stripped.startswith("#"):
            low_comment = stripped.lower()
            if "ancestrydna" in low_comment:
                detected_format = "AncestryDNA"
            elif "23andme" in low_comment:
                detected_format = "23andMe"
            elif "myheritage" in low_comment:
                detected_format = "MyHeritage"
            elif "family tree dna" in low_comment or "ftdna" in low_comment:
                detected_format = "FTDNA"
            elif "living dna" in low_comment or "livingdna" in low_comment:
                detected_format = "LivingDNA"
            continue

        # Split by tab if tab-delimited, else comma, else whitespace
        if "\t" in stripped:
            sep_is_csv = False
            parts = [p.strip().strip('"').strip("'") for p in stripped.split("\t")]
        elif "," in stripped:
            sep_is_csv = True
            parts = [p.strip().strip('"').strip("'") for p in stripped.split(",")]
        else:
            sep_is_csv = False
            parts = [p.strip().strip('"').strip("'") for p in stripped.split()]

        if len(parts) < 4:
            continue

        col0_low = parts[0].lower()
        if col0_low in ("rsid", "snp", "name", "marker", "id"):
            if detected_format is None:
                if len(parts) >= 5 and "allele1" in parts[3].lower():
                    detected_format = "AncestryDNA"
                elif sep_is_csv and "result" in parts[3].lower():
                    detected_format = "MyHeritage / FTDNA"
                elif not sep_is_csv:
                    detected_format = "23andMe"
            continue

        try:
            pos = int(parts[2])
        except ValueError:
            continue

        if detected_format is None:
            if len(parts) >= 5 and not sep_is_csv:
                detected_format = "AncestryDNA (5-col TSV)"
            elif sep_is_csv:
                detected_format = "MyHeritage / FTDNA (CSV)"
            else:
                detected_format = "23andMe (4-col TSV)"

        chrom = normalize_chromosome(parts[1])
        is_haploid = chrom in ("Y", "MT")

        if len(parts) >= 5:
            raw_geno = f"{parts[3]}{parts[4]}"
        else:
            raw_geno = parts[3]

        geno = normalize_genotype(raw_geno, is_haploid=is_haploid)
        if geno is None:
            continue

        total_valid_snps += 1
        rsid = parts[0]

        if chrom == "Y" and pos > 0 and geno in VALID_Y_ALLELES:
            y_rows[pos] = (rsid, geno)
        elif chrom == "MT" and 1 <= pos <= 16569 and geno in VALID_MT_BASES:
            mt_rows[pos] = (rsid, geno)

    return {
        "filename": filename,
        "resolved_filename": inner_name,
        "detected_format": detected_format or "Standard Raw DNA",
        "total_snps_scanned": total_valid_snps,
        "y_rows": y_rows,
        "mt_rows": mt_rows,
    }


# ============================================================================
# STEP 2A: Real Y-DNA Caller (`yhaplo`)
# ============================================================================


def call_ydna_yhaplo(y_rows: dict[int, tuple[str, str]]) -> dict[str, Any]:
    """Run 23andMe's `yhaplo` on normalized GRCh37 Y-chromosome genotypes via a
    temporary `.genos.txt` file deleted immediately after calling.
    """
    y_count = len(y_rows)
    if y_count == 0:
        return {
            "status": "no_markers",
            "y_snps_seen": 0,
            "terminal_haplogroup": None,
            "hg_snp": None,
            "macro_haplogroup": None,
            "haplogroup_record": None,
            "derived_snps": [],
            "ancestral_snps": [],
            "ancestral_snps_total": 0,
            "message": "0 Y-chromosome markers found in this raw file.",
        }

    from yhaplo.api.command_line_args import get_command_line_arg_defaults
    from yhaplo.config import Config
    from yhaplo.sample import TextSample

    sorted_positions = sorted(y_rows.keys())
    header_line = "IND\t" + "\t".join(str(p) for p in sorted_positions)
    geno_line = "SAMPLE\t" + "\t".join(y_rows[p][1] for p in sorted_positions)

    tmp_dir = tempfile.mkdtemp(prefix="yhaplo_")
    try:
        genos_fp = Path(tmp_dir) / "upload.genos.txt"
        genos_fp.write_text(f"{header_line}\n{geno_line}\n", encoding="utf-8")

        with _YHAPLO_LOCK:
            args = get_command_line_arg_defaults()
            args.data_fp = str(genos_fp)
            args.write_der_snps = True
            args.write_anc_snps = True
            cfg = Config(
                command_line_args=args,
                suppress_output=False,
                out_dir=tmp_dir,
            )
            TextSample.call_haplogroups(cfg)

            if not TextSample.sample_list:
                return {
                    "status": "unassigned",
                    "y_snps_seen": y_count,
                    "terminal_haplogroup": None,
                    "hg_snp": None,
                    "macro_haplogroup": None,
                    "haplogroup_record": None,
                    "derived_snps": [],
                    "ancestral_snps": [],
                    "ancestral_snps_total": 0,
                    "message": "yhaplo could not assign a Y-DNA haplogroup from the available markers.",
                }

            sample = TextSample.sample_list[0]
            terminal_hg = sample.haplogroup
            hg_snp = sample.hg_snp_obs or sample.hg_snp
            der_list = list(sample.der_snp_list)
            anc_list = list(sample.anc_snp_list)
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)

    # If yhaplo fell back to root 'A' with 0 derived SNPs, no diagnostic derived Y alleles were present
    if terminal_hg == "A" and len(der_list) == 0:
        return {
            "status": "unassigned",
            "y_snps_seen": y_count,
            "terminal_haplogroup": None,
            "hg_snp": None,
            "macro_haplogroup": None,
            "haplogroup_record": None,
            "derived_snps": [],
            "ancestral_snps": [
                {
                    "snp": s.label_cleaned,
                    "haplogroup": s.node.haplogroup,
                    "position": s.position,
                    "ancestral": s.ancestral,
                    "derived": s.derived,
                    "observed": y_rows.get(s.position, ("", s.ancestral))[1],
                    "rsid": y_rows.get(s.position, ("", ""))[0],
                }
                for s in anc_list[:20]
            ],
            "ancestral_snps_total": len(anc_list),
            "message": (
                f"Scanned {y_count} Y-chromosome markers, but 0 derived ISOGG alleles were observed."
            ),
        }

    derived_snps = [
        {
            "snp": s.label_cleaned,
            "haplogroup": s.node.haplogroup,
            "position": s.position,
            "ancestral": s.ancestral,
            "derived": s.derived,
            "observed": y_rows.get(s.position, ("", s.derived))[1],
            "rsid": y_rows.get(s.position, ("", ""))[0],
        }
        for s in der_list
    ]

    ancestral_snps = [
        {
            "snp": s.label_cleaned,
            "haplogroup": s.node.haplogroup,
            "position": s.position,
            "ancestral": s.ancestral,
            "derived": s.derived,
            "observed": y_rows.get(s.position, ("", s.ancestral))[1],
            "rsid": y_rows.get(s.position, ("", ""))[0],
        }
        for s in anc_list[:24]
    ]

    macro_id, macro_record = resolve_macro_haplogroup(terminal_hg, "Y-DNA")

    return {
        "status": "called",
        "y_snps_seen": y_count,
        "terminal_haplogroup": terminal_hg,
        "hg_snp": hg_snp,
        "macro_haplogroup": macro_id,
        "haplogroup_record": macro_record,
        "derived_snps": derived_snps,
        "ancestral_snps": ancestral_snps,
        "ancestral_snps_total": len(anc_list),
        "message": f"Assigned Y-DNA {terminal_hg} ({hg_snp}) via yhaplo ({len(derived_snps)} derived SNPs on path).",
    }


# ============================================================================
# STEP 2B: Real mtDNA Caller (PhyloTree 17 rCRS / RSRS)
# ============================================================================


def _read_fasta_sequence(path: Path) -> str:
    return "".join(
        ln.strip().upper()
        for ln in path.read_text(encoding="utf-8").splitlines()
        if ln.strip() and not ln.startswith(">")
    )


def get_phylotree17_index() -> dict[str, Any]:
    """Load and cache all 5,435 clades of PhyloTree Build 17 with rCRS/RSRS references
    and HaploGrep mutation weights.
    """
    global _PHYLOTREE_CACHE
    if _PHYLOTREE_CACHE is not None:
        return _PHYLOTREE_CACHE

    rcrs_seq = _read_fasta_sequence(RCRS_FASTA)
    rsrs_seq = _read_fasta_sequence(RSRS_FASTA)

    weights: dict[str, float] = {}
    if PHYLOTREE_WEIGHTS_RSRS.exists():
        for ln in PHYLOTREE_WEIGHTS_RSRS.read_text(encoding="utf-8").splitlines():
            parts = ln.strip().split("\t")
            if len(parts) >= 2 and parts[0]:
                try:
                    weights[parts[0].upper()] = float(parts[1])
                except ValueError:
                    continue

    poly_pattern = re.compile(r"^(\d+)([ACGTacgt])(!*)$")
    clades: list[dict[str, Any]] = []

    def walk(
        elem: ET.Element,
        inherited_expected: dict[int, tuple[str, str]],
        depth: int,
    ) -> None:
        name = elem.attrib.get("name", "").strip()
        cur_expected = dict(inherited_expected)
        own_snps: list[tuple[int, str]] = []

        details = elem.find("details")
        if details is not None:
            for p in details.findall("poly"):
                if not p.text:
                    continue
                tok = p.text.strip()
                m = poly_pattern.match(tok)
                if not m:
                    continue
                pos = int(m.group(1))
                base = m.group(2).upper()
                if 1 <= pos <= len(rsrs_seq):
                    own_snps.append((pos, base))
                    cur_expected[pos] = (base, name or "mtMRCA")

        if name and name != "mtMRCA":
            # Build list of evolutionary derived mutations (differing from RSRS) + own back-mutations
            lineage_muts: list[tuple[int, str, str, float]] = []
            own_pos_set = {pos for pos, _ in own_snps}
            for pos, (base, origin_clade) in cur_expected.items():
                if base != rsrs_seq[pos - 1] or pos in own_pos_set:
                    w = weights.get(f"{pos}{base}", 10.0)
                    lineage_muts.append((pos, base, origin_clade, w))

            clades.append(
                {
                    "name": name,
                    "depth": depth,
                    "own_snps": own_snps,
                    "expected_map": cur_expected,
                    "lineage_muts": lineage_muts,
                }
            )

        for child in elem.findall("haplogroup"):
            walk(child, cur_expected, depth + 1)

    tree = ET.parse(PHYLOTREE_RSRS_XML)
    for top in tree.getroot().findall("haplogroup"):
        walk(top, {}, 0)

    _PHYLOTREE_CACHE = {
        "rcrs": rcrs_seq,
        "rsrs": rsrs_seq,
        "weights": weights,
        "clades": clades,
    }
    return _PHYLOTREE_CACHE


def call_mtdna_phylotree17(mt_rows: dict[int, tuple[str, str]]) -> dict[str, Any]:
    """Score normalized MT markers against all 5,435 clades in PhyloTree Build 17.
    ALWAYS returns an explicit `mtdna` result dictionary.
    """
    mt_count = len(mt_rows)
    if mt_count == 0:
        return {
            "status": "no_markers",
            "mt_snps_seen": 0,
            "terminal_haplogroup": None,
            "macro_haplogroup": None,
            "haplogroup_record": None,
            "confidence": None,
            "derived_snps": [],
            "rcrs_differences": [],
            "message": "0 mitochondrial (MT) markers found in this raw file",
        }

    pt = get_phylotree17_index()
    rcrs_seq: str = pt["rcrs"]
    rsrs_seq: str = pt["rsrs"]
    weights: dict[str, float] = pt["weights"]
    clades: list[dict[str, Any]] = pt["clades"]

    obs: dict[int, str] = {pos: allele for pos, (_, allele) in mt_rows.items()}

    # 1. Compute observed differences from rCRS (NC_012920)
    rcrs_diffs: list[str] = []
    for pos in sorted(obs.keys()):
        base = obs[pos]
        if base != rcrs_seq[pos - 1]:
            rcrs_diffs.append(f"{pos}{base}")

    # 2. Sample's observed non-RSRS derived alleles + weights
    sample_derived: dict[int, tuple[str, float]] = {}
    for pos, base in obs.items():
        rsrs_base = rsrs_seq[pos - 1]
        if rsrs_base in VALID_MT_BASES and base != rsrs_base:
            sample_derived[pos] = (base, weights.get(f"{pos}{base}", 10.0))

    total_sample_derived_weight = sum(w for _, w in sample_derived.values())

    best_clade: dict[str, Any] | None = None
    best_key: tuple[float, float, float, int] = (-1.0, -1.0, -1e9, 0)
    best_kulczynski = 0.0
    best_matched_muts: list[tuple[int, str, str, float]] = []

    for clade in clades:
        # Require at least one defining mutation on the terminal branch itself to be
        # typed and observed in `obs` so microarray chips never over-call untyped leaves.
        own_snps: list[tuple[int, str]] = clade["own_snps"]
        if not own_snps or not any(obs.get(pos) == base for pos, base in own_snps):
            continue

        w_found = 0.0
        w_expected = 0.0
        matched_muts: list[tuple[int, str, str, float]] = []
        explained_positions: set[int] = set()

        for pos, exp_base, origin_clade, w in clade["lineage_muts"]:
            if pos not in obs:
                continue
            w_expected += w
            if obs[pos] == exp_base:
                w_found += w
                matched_muts.append((pos, exp_base, origin_clade, w))
                explained_positions.add(pos)

        if w_found <= 0.0 or w_expected <= 0.0:
            continue

        # Weight of sample derived alleles NOT explained by this clade
        w_extra = sum(
            w
            for pos, (_, w) in sample_derived.items()
            if pos not in explained_positions
        )
        w_sample = w_found + w_extra

        precision = w_found / w_expected
        recall = w_found / w_sample if w_sample > 0 else 1.0
        kulczynski = 0.5 * (precision + recall)
        w_missing = w_expected - w_found

        score_key = (
            round(kulczynski, 6),
            round(w_found, 4),
            -round(w_missing, 4),
            -clade["depth"],
        )
        if score_key > best_key:
            best_key = score_key
            best_clade = clade
            best_kulczynski = kulczynski
            best_matched_muts = matched_muts

    if best_clade is None:
        # Fallback if markers were present but none matched any PhyloTree branch SNP
        msg = (
            f"Scanned {mt_count} mitochondrial (MT) markers ({len(rcrs_diffs)} rCRS differences), "
            "but no diagnostic PhyloTree 17 clade-defining SNPs were matched."
        )
        return {
            "status": "unassigned",
            "mt_snps_seen": mt_count,
            "terminal_haplogroup": None,
            "macro_haplogroup": None,
            "haplogroup_record": None,
            "confidence": (
                round(0.0, 4) if total_sample_derived_weight == 0 else None
            ),
            "derived_snps": [],
            "rcrs_differences": rcrs_diffs[:40],
            "message": msg,
        }

    terminal_hg = best_clade["name"]
    macro_id, macro_record = resolve_macro_haplogroup(terminal_hg, "mtDNA")

    # Sort matched SNPs putting deeper/clade-defining mutations first
    best_matched_muts.sort(key=lambda item: (-item[3], item[0]))
    derived_snps = [
        {
            "snp": f"{pos}{base}",
            "clade": origin_clade,
            "position": pos,
            "rcrs_ref": rcrs_seq[pos - 1],
            "observed": base,
            "rsid": mt_rows.get(pos, ("", ""))[0],
        }
        for pos, base, origin_clade, _ in best_matched_muts[:30]
    ]

    return {
        "status": "called",
        "mt_snps_seen": mt_count,
        "terminal_haplogroup": terminal_hg,
        "macro_haplogroup": macro_id,
        "haplogroup_record": macro_record,
        "confidence": round(best_kulczynski, 4),
        "derived_snps": derived_snps,
        "derived_snps_total": len(best_matched_muts),
        "rcrs_differences": rcrs_diffs[:40],
        "rcrs_differences_total": len(rcrs_diffs),
        "message": (
            f"Assigned mtDNA {terminal_hg} via PhyloTree 17 "
            f"({len(best_matched_muts)} matched lineage SNPs, {len(rcrs_diffs)} rCRS differences)."
        ),
    }


# ============================================================================
# Unified Raw DNA Upload Entrypoint
# ============================================================================


def parse_raw_dna_stream(
    content_bytes: bytes,
    filename: str,
    sex: str = "male",
) -> dict[str, Any]:
    """Normalize any consumer raw DNA file and run real `yhaplo` (when `sex == 'male'`)
    plus real PhyloTree 17 mtDNA calling.
    """
    norm_sex = (sex or "").strip().lower()
    if norm_sex not in ("male", "female"):
        raise ValueError("Biological sex must be 'male' or 'female'.")

    converted = convert_raw_dna_content(content_bytes, filename)
    y_rows: dict[int, tuple[str, str]] = converted["y_rows"]
    mt_rows: dict[int, tuple[str, str]] = converted["mt_rows"]

    ydna_result: dict[str, Any] | None = None
    if norm_sex == "male":
        ydna_result = call_ydna_yhaplo(y_rows)

    mtdna_result = call_mtdna_phylotree17(mt_rows)

    primary_hap: dict[str, Any] | None = None
    if ydna_result and ydna_result.get("haplogroup_record"):
        primary_hap = ydna_result["haplogroup_record"]
    elif mtdna_result.get("haplogroup_record"):
        primary_hap = mtdna_result["haplogroup_record"]

    return {
        "filename": filename,
        "resolved_filename": converted["resolved_filename"],
        "detected_format": converted["detected_format"],
        "sex": norm_sex,
        "total_snps_scanned": converted["total_snps_scanned"],
        "y_snps_seen": len(y_rows),
        "mt_snps_seen": len(mt_rows),
        "ydna": ydna_result,
        "mtdna": mtdna_result,
        "predicted_haplogroup": primary_hap,
        "disclaimer": (
            "100% local phylogenetic analysis using 23andMe yhaplo (ISOGG Y-DNA tree) and "
            "PhyloTree Build 17 (5,435 mtDNA clades vs. rCRS/RSRS). Consumer microarray chips "
            "type a subset of phylogenetic sites; high-coverage sequencing (Big Y-700 / full mtDNA) "
            "resolves private terminal branches."
        ),
    }
