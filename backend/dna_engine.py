"""Phase 5A–5C DNA Engine:
1. Universal Raw DNA Converter (23andMe, AncestryDNA, MyHeritage, FTDNA, LivingDNA; .txt/.csv/.tsv/.zip)
2. Modern Deep-Clade Y-DNA Engine (9,846 clades, 73,981 dual GRCh37/GRCh38 SNPs + 20,696 rsIDs,
   automatic genome build detection, triple-key matching, and CladeFinder-style phylogenetic path scoring,
   with 23andMe `yhaplo` retained as a secondary fallback)
3. Real mtDNA phylogenetic caller via PhyloTree 17 (5,435 clades, rCRS/RSRS + HaploGrep weights)
4. Full 1,872-Population Eurogenes Global25 (G25) NumPy Euclidean Distance Engine (1,003 Modern + 869 Ancient)
"""
from __future__ import annotations

import csv
import gzip
import io
import json
import logging
import re
import shutil
import tempfile
import threading
import xml.etree.ElementTree as ET
import zipfile
from collections import defaultdict
from pathlib import Path
from typing import Any

import numpy as np

from g25_coords import resolve_g25_coords

logging.getLogger("yhaplo").setLevel(logging.ERROR)

ROOT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT_DIR / "data"
DNA_DIR = DATA_DIR / "dna"
HAPLOGROUPS_PATH = DATA_DIR / "haplogroups.json"
G25_REFERENCE_PATH = DATA_DIR / "g25_reference.json"

MODERN_G25_TXT = DNA_DIR / "Global25_PCA_modern_pop_averages_scaled.txt"
ANCIENT_G25_TXT = DNA_DIR / "Global25_PCA_pop_averages_scaled.txt"
ANCIENT_ORIGINS_G25_TXT = DNA_DIR / "ancient_origins_g25.txt"
G25_HG_FARMER_JSON = DNA_DIR / "g25_hg_farmer.json"
G25_BRONZE_AGE_JSON = DNA_DIR / "g25_bronze_age.json"
G25_IRON_AGE_JSON = DNA_DIR / "g25_iron_age.json"

PERIODICAL_ERA_FILES: dict[str, tuple[Path, str]] = {
    "neolithic": (G25_HG_FARMER_JSON, "Neolithic (HG & Farmer)"),
    "bronze_age": (G25_BRONZE_AGE_JSON, "Bronze Age"),
    "iron_age": (G25_IRON_AGE_JSON, "Iron Age"),
}

YTREE_MODERN_GZ = DNA_DIR / "ytree_modern.json.gz"

PHYLOTREE_RSRS_XML = DNA_DIR / "phylotree17_rsrs.xml"
PHYLOTREE_WEIGHTS_RSRS = DNA_DIR / "phylotree17_weights_rsrs.txt"
RCRS_FASTA = DNA_DIR / "rCRS.fasta"
RSRS_FASTA = DNA_DIR / "RSRS.fasta"

_YHAPLO_LOCK = threading.Lock()
_G25_CACHE: dict[str, Any] | None = None
_ANCIENT_ORIGINS_CACHE: dict[str, dict[str, Any]] = {}
_PHYLOTREE_CACHE: dict[str, Any] | None = None
_YTREE_CACHE: dict[str, Any] | None = None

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
    "I",
    "II",
    "D",
    "DD",
    "DI",
    "ID",
}
NO_CALL_CHARS = {"-", "0", "N", "?", "."}
VALID_NUCLEOTIDES = {"A", "C", "G", "T"}
COMPLEMENT_BASE = {"A": "T", "T": "A", "C": "G", "G": "C"}
AMBIGUOUS_STRAND_PAIRS = {frozenset({"A", "T"}), frozenset({"C", "G"})}

BACKBONE_TRUNKS = {
    "A00",
    "A0-T",
    "A0",
    "A1",
    "A1a",
    "A1b",
    "BT",
    "CT",
    "DE",
    "CF",
    "F",
    "GHIJK",
    "HIJK",
    "IJK",
    "IJ",
    "K",
    "K2",
    "K2a",
    "K2b",
    "LT",
    "NO",
    "P",
    "P1",
}

Y_MACRO_FALLBACKS: dict[str, str] = {
    "A": "A",
    "B": "B",
    "C1B": "C1b",
    "C1A": "C1a",
    "C1": "C1",
    "C2": "C2",
    "C": "C",
    "D": "D",
    "E1B1B": "E1b1b",
    "E": "E",
    "G1A1": "G1a1",
    "G1A": "G1",
    "G1": "G1",
    "G2": "G2a",
    "G": "G",
    "H1": "H1",
    "H": "H",
    "I1": "I1",
    "I2": "I2",
    "I": "I2",
    "J1": "J1",
    "J2": "J2",
    "J": "J2",
    "L1": "L1",
    "L": "L",
    "T": "T",
    "N1": "N1",
    "N": "N",
    "O2": "O2",
    "O": "O",
    "Q1A": "Q1a",
    "Q": "Q",
    "R1A": "R1a",
    "R1B": "R1b",
    "R2": "R2",
    "R": "R1b",
}

MT_MACRO_FALLBACKS: dict[str, str] = {
    "L0": "L0",
    "L1": "L1",
    "L2": "L2",
    "L3": "L3",
    "L4": "L3",
    "L5": "L3",
    "L6": "L3",
    "M": "M",
    "C": "C",
    "D": "D",
    "E": "M",
    "G": "M",
    "Q": "M",
    "Z": "M",
    "N": "N",
    "A": "A",
    "I": "N",
    "S": "N",
    "W": "W",
    "X": "X",
    "Y": "N",
    "O": "N",
    "R": "R",
    "B": "B",
    "F": "F",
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
    clade_label: str | None,
    hap_type: str,
) -> tuple[str | None, dict[str, Any] | None]:
    """Map a YCC or PhyloTree clade (e.g. 'C1b1a1a2', 'G1a1', 'U5b2a1') to the
    most specific matching record in `/data/haplogroups.json` of the SAME `hap_type`.
    """
    if not clade_label:
        return None, None

    clean = clade_label.strip()
    if not clean or clean in (".", "mtMRCA") or clean.startswith("ROOT"):
        return None, None

    base_clade = (
        clean.split("-")[0].strip()
        if ("-" in clean and clean != "A0-T")
        else clean
    )
    upper_clade = base_clade.upper()

    typed_haps = [h for h in load_haplogroups() if h["type"] == hap_type]
    hap_by_id = {h["id"]: h for h in typed_haps}

    best_hap: dict[str, Any] | None = None
    for h in typed_haps:
        hid_upper = h["id"].upper()
        if upper_clade.startswith(hid_upper):
            if best_hap is None or len(hid_upper) > len(best_hap["id"]):
                best_hap = h

    if best_hap is not None:
        return best_hap["id"], best_hap

    fallback_table = Y_MACRO_FALLBACKS if hap_type == "Y-DNA" else MT_MACRO_FALLBACKS
    for prefix in sorted(fallback_table.keys(), key=len, reverse=True):
        if upper_clade.startswith(prefix):
            mapped_id = fallback_table[prefix]
            if mapped_id in hap_by_id:
                return mapped_id, hap_by_id[mapped_id]

    return base_clade[:4], None


# ============================================================================
# Full 1,872-Population Eurogenes Global25 (G25) Engine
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


def _project_onto_simplex(v: np.ndarray) -> np.ndarray:
    """Exact Euclidean projection onto the probability simplex {w >= 0, sum(w) = 1}."""
    u = np.sort(v)[::-1]
    cssv = np.cumsum(u) - 1.0
    ind = np.arange(1, len(v) + 1)
    cond = u - cssv / ind > 0
    rho = int(ind[cond][-1])
    theta = float(cssv[cond][-1]) / float(rho)
    return np.maximum(v - theta, 0.0)


def get_ancient_origins_index(era: str = "neolithic") -> dict[str, Any]:
    """Load and cache a periodical G25 reference matrix ('neolithic', 'bronze_age', or 'iron_age')."""
    norm_era = (era or "neolithic").strip().lower()
    if norm_era not in PERIODICAL_ERA_FILES:
        raise ValueError(
            f"Invalid admixture era '{era}'. Expected 'neolithic', 'bronze_age', or 'iron_age'."
        )
    if norm_era in _ANCIENT_ORIGINS_CACHE:
        return _ANCIENT_ORIGINS_CACHE[norm_era]

    json_path, era_label = PERIODICAL_ERA_FILES[norm_era]
    labels: list[str] = []
    group_keys: list[str] = []
    vectors: list[list[float]] = []
    group_meta: dict[str, dict[str, Any]] = {}

    if json_path.exists():
        payload = json.loads(json_path.read_text(encoding="utf-8"))
        for entry in payload.get("entries", []):
            vec = entry.get("coords")
            if not isinstance(vec, list) or len(vec) != 25:
                continue
            label = str(entry.get("id") or entry.get("label") or "").strip()
            gkey = str(entry.get("group_key") or label.split(":")[0]).strip()
            if not label or not gkey:
                continue
            labels.append(label)
            group_keys.append(gkey)
            vectors.append([float(x) for x in vec])
            if gkey not in group_meta:
                group_meta[gkey] = {
                    "group": entry.get("group") or gkey.replace("_", " "),
                    "category": entry.get("category") or era_label,
                    "lat": float(entry.get("lat", 0.0)),
                    "lon": float(entry.get("lon", 0.0)),
                    "color": entry.get("color") or "#d8b56c",
                }
    elif norm_era == "neolithic" and ANCIENT_ORIGINS_G25_TXT.exists():
        with ANCIENT_ORIGINS_G25_TXT.open("r", encoding="utf-8", newline="") as f:
            for row in csv.reader(f):
                if len(row) != 26:
                    continue
                label = row[0].strip()
                if not label:
                    continue
                try:
                    vec = [float(x) for x in row[1:]]
                except ValueError:
                    continue
                gkey = label.split(":")[0].strip()
                labels.append(label)
                group_keys.append(gkey)
                vectors.append(vec)
                if gkey not in group_meta:
                    group_meta[gkey] = {
                        "group": gkey.replace("_", " "),
                        "category": "Farmer" if "Farmer" in gkey else ("Pastoralist" if "Pastoralist" in gkey else "Hunter-Gatherer"),
                        "lat": 0.0,
                        "lon": 0.0,
                        "color": "#d8b56c",
                    }

    # A has shape (25, K) so A @ w reconstructs the 25-dim G25 vector
    A = (
        np.array(vectors, dtype=np.float64).T
        if vectors
        else np.empty((25, 0), dtype=np.float64)
    )
    gram = A.T @ A if A.shape[1] > 0 else np.empty((0, 0), dtype=np.float64)
    lipschitz = float(np.linalg.eigvalsh(gram)[-1]) if gram.size > 0 else 1.0
    if lipschitz <= 0:
        lipschitz = 1.0

    cached = {
        "era": norm_era,
        "era_label": era_label,
        "labels": labels,
        "group_keys": group_keys,
        "group_meta": group_meta,
        "A": A,
        "gram": gram,
        "step_size": 1.0 / lipschitz,
    }
    _ANCIENT_ORIGINS_CACHE[norm_era] = cached
    return cached


def compute_ancient_origins(
    coords: str | list[float] | np.ndarray,
    era: str = "neolithic",
) -> dict[str, Any]:
    """Solve simplex-constrained least-squares admixture (NNLS on the probability simplex):
    minimize ||A @ w - target||_2^2 subject to w >= 0, sum(w) == 1.
    """
    target = (
        coords.astype(np.float64)
        if isinstance(coords, np.ndarray)
        else parse_g25_vector(coords)
    )
    ao = get_ancient_origins_index(era)
    A: np.ndarray = ao["A"]
    gram: np.ndarray = ao["gram"]
    step: float = ao["step_size"]
    group_keys: list[str] = ao["group_keys"]
    group_meta: dict[str, dict[str, Any]] = ao["group_meta"]

    k = A.shape[1]
    if k == 0:
        return {
            "era": ao["era"],
            "era_label": ao["era_label"],
            "fit_distance": 0.0,
            "components": [],
            "category_totals": {},
        }

    b = A.T @ target
    w = np.full(k, 1.0 / k, dtype=np.float64)
    y = w.copy()
    t_fista = 1.0

    # Accelerated projected gradient (FISTA) with adaptive gradient restart
    for _ in range(1500):
        grad = gram @ y - b
        w_next = _project_onto_simplex(y - step * grad)
        if float(np.max(np.abs(w_next - w))) < 1e-10:
            w = w_next
            break
        # Adaptive restart when momentum opposes descent direction
        if float(np.dot(y - w_next, w_next - w)) > 0.0:
            t_fista = 1.0
            y = w_next.copy()
        else:
            t_next = 0.5 * (1.0 + np.sqrt(1.0 + 4.0 * t_fista * t_fista))
            y = w_next + ((t_fista - 1.0) / t_next) * (w_next - w)
            t_fista = t_next
        w = w_next

    fit_distance = float(np.linalg.norm(A @ w - target))

    # Aggregate weights & weighted (pc1, pc2) by parent group_key
    grouped: dict[str, float] = defaultdict(float)
    grouped_pc1: dict[str, float] = defaultdict(float)
    grouped_pc2: dict[str, float] = defaultdict(float)
    for col_idx, (gkey, weight) in enumerate(zip(group_keys, w)):
        fw = float(weight)
        grouped[gkey] += fw
        grouped_pc1[gkey] += fw * float(A[0, col_idx])
        grouped_pc2[gkey] += fw * float(A[1, col_idx])

    # Convert to percentages, drop < 0.4%, re-normalize remaining to sum to 100.0%
    kept = [(gkey, val * 100.0) for gkey, val in grouped.items() if val * 100.0 >= 0.4]
    kept.sort(key=lambda item: -item[1])

    if not kept:
        best_gkey, best_val = max(grouped.items(), key=lambda item: item[1])
        kept = [(best_gkey, best_val * 100.0)]

    total_kept = sum(pct for _, pct in kept)
    normalized = [(gkey, (pct / total_kept) * 100.0) for gkey, pct in kept]

    rounded_items = []
    for gkey, pct in normalized:
        meta = group_meta.get(gkey, {})
        gw = grouped.get(gkey, 0.0)
        pc1_val = round(grouped_pc1[gkey] / gw, 5) if gw > 0 else 0.0
        pc2_val = round(grouped_pc2[gkey] / gw, 5) if gw > 0 else 0.0
        rounded_items.append(
            {
                "name": meta.get("group") or gkey.replace("_", " "),
                "percentage": round(pct, 1),
                "group_key": gkey,
                "category": meta.get("category", "Hunter-Gatherer"),
                "lat": meta.get("lat", 0.0),
                "lon": meta.get("lon", 0.0),
                "color": meta.get("color", "#d8b56c"),
                "pc1": pc1_val,
                "pc2": pc2_val,
            }
        )

    # Reconcile 0.1% rounding residual on the largest component so sum == 100.0%
    residual = round(100.0 - sum(c["percentage"] for c in rounded_items), 1)
    if rounded_items and abs(residual) <= 0.5:
        rounded_items[0]["percentage"] = round(
            rounded_items[0]["percentage"] + residual, 1
        )

    cat_totals: dict[str, float] = defaultdict(float)
    for item in rounded_items:
        cat_totals[item["category"]] = round(
            cat_totals[item["category"]] + item["percentage"], 1
        )

    return {
        "era": ao["era"],
        "era_label": ao["era_label"],
        "fit_distance": round(fit_distance, 4),
        "components": rounded_items,
        "category_totals": dict(cat_totals),
    }


def compute_g25_distances(
    raw_input: str | list[float],
    top_n: int = 10,
    era_filter: str = "all",
    admixture_era: str = "neolithic",
) -> dict[str, Any]:
    norm_filter = (era_filter or "all").strip().lower()
    if norm_filter not in ("all", "modern", "ancient"):
        raise ValueError(
            f"Invalid G25 filter '{era_filter}'. Expected 'all', 'modern', or 'ancient'."
        )

    target_vec = parse_g25_vector(raw_input)
    ancient_origins = compute_ancient_origins(target_vec, era=admixture_era)
    idx = get_g25_index()

    populations: list[dict[str, Any]] = idx[norm_filter]
    matrix: np.ndarray = idx[f"{norm_filter}_matrix"]

    target_pc1 = round(float(target_vec[0]), 5)
    target_pc2 = round(float(target_vec[1]), 5)

    if len(populations) == 0:
        return {
            "filter": norm_filter,
            "total_references": 0,
            "total_modern": len(idx["modern"]),
            "total_ancient": len(idx["ancient"]),
            "target_pc1": target_pc1,
            "target_pc2": target_pc2,
            "matches": [],
            "ancient_origins": ancient_origins,
        }

    dists = np.linalg.norm(matrix - target_vec, axis=1)
    order = np.argsort(dists)[:top_n]

    top_matches: list[dict[str, Any]] = []
    for i in order:
        idx_i = int(i)
        pop = populations[idx_i]
        top_matches.append(
            {
                "name": pop["name"],
                "era": pop["era"],
                "region": pop["region"],
                "coords": pop["coords"],
                "longitude": pop["longitude"],
                "latitude": pop["latitude"],
                "distance": round(float(dists[idx_i]), 5),
                "pc1": round(float(matrix[idx_i, 0]), 5),
                "pc2": round(float(matrix[idx_i, 1]), 5),
            }
        )

    return {
        "filter": norm_filter,
        "total_references": len(populations),
        "total_modern": len(idx["modern"]),
        "total_ancient": len(idx["ancient"]),
        "target_pc1": target_pc1,
        "target_pc2": target_pc2,
        "matches": top_matches,
        "ancient_origins": ancient_origins,
    }


# ============================================================================
# Universal Raw DNA Converter (.txt, .csv, .tsv, .zip)
# ============================================================================


def _extract_dna_text(content_bytes: bytes, filename: str) -> tuple[str, str]:
    low_name = filename.lower()
    if low_name.endswith(".bam") or low_name.endswith(".cram"):
        raise ValueError(
            "BAM/CRAM alignment files are too large for web upload. "
            "Please upload your Big Y VCF (.vcf / .vcf.gz) or FTDNA CSV SNP export instead."
        )

    is_zip = low_name.endswith(".zip") or content_bytes[:4] == b"PK\x03\x04"
    if is_zip:
        try:
            with zipfile.ZipFile(io.BytesIO(content_bytes)) as zf:
                candidates = [
                    info
                    for info in zf.infolist()
                    if not info.is_dir()
                    and not info.filename.startswith("__MACOSX/")
                    and not Path(info.filename).name.startswith("._")
                    and Path(info.filename).suffix.lower()
                    in (".txt", ".csv", ".tsv", ".vcf", ".gz", "")
                ]
                if not candidates:
                    raise ValueError(
                        "ZIP archive does not contain a readable .txt, .csv, .tsv, or .vcf raw DNA file."
                    )
                chosen = max(candidates, key=lambda info: info.file_size)
                inner_bytes = zf.read(chosen.filename)
                inner_name = Path(chosen.filename).name
                if inner_name.lower().endswith(".gz") or inner_bytes[:2] == b"\x1f\x8b":
                    inner_bytes = gzip.decompress(inner_bytes)
                    if inner_name.lower().endswith(".gz"):
                        inner_name = inner_name[:-3]
                return inner_bytes.decode("utf-8-sig", errors="ignore"), inner_name
        except zipfile.BadZipFile as exc:
            raise ValueError("Uploaded .zip archive is corrupted or unreadable.") from exc

    is_gz = low_name.endswith(".gz") or content_bytes[:2] == b"\x1f\x8b"
    if is_gz:
        try:
            raw = gzip.decompress(content_bytes)
        except OSError as exc:
            raise ValueError("Uploaded .gz archive is corrupted or unreadable.") from exc
        inner_name = filename[:-3] if low_name.endswith(".gz") else filename
        return raw.decode("utf-8-sig", errors="ignore"), inner_name

    return content_bytes.decode("utf-8-sig", errors="ignore"), filename


def normalize_chromosome(raw_chrom: str) -> str:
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
    """Drop no-calls (--, 00, NN, 0, I, D) and collapse haploid calls (AA -> A)."""
    g = raw_geno.strip().strip('"').strip("'").upper().replace(" ", "")
    if g in NO_CALL_VALUES or (g and all(ch in NO_CALL_CHARS for ch in g)):
        return None

    if is_haploid:
        if len(g) == 1:
            return g if g in VALID_NUCLEOTIDES else None
        if len(g) == 2:
            if g[0] == g[1]:
                return g[0] if g[0] in VALID_NUCLEOTIDES else None
            if g[0] in NO_CALL_CHARS and g[1] in VALID_NUCLEOTIDES:
                return g[1]
            if g[1] in NO_CALL_CHARS and g[0] in VALID_NUCLEOTIDES:
                return g[0]
            return None
        return None

    return g


def _looks_like_vcf(text: str, filename: str) -> bool:
    if filename.lower().endswith(".vcf"):
        return True
    for line in io.StringIO(text):
        s = line.strip()
        if not s:
            continue
        if s.startswith("##fileformat=VCF") or s.startswith("#CHROM\tPOS"):
            return True
        if not s.startswith("#"):
            return False
    return False


def parse_bigy_vcf(lines_or_text: Any, filename: str) -> dict[str, Any]:
    """Stream-parse Big Y / WGS VCF or gVCF (.vcf / .vcf.gz) line-by-line with minimal RAM.
    Fast-skips non-Y/MT rows and non-tree <NON_REF>/ALT=. gVCF blocks, while preserving
    ALL known Y-tree SNP positions (including REF-derived and ancestral 0/0 calls).
    """
    build_hint: str | None = None
    y_entries: list[tuple[str, int, str]] = []
    mt_rows: dict[int, tuple[str, str]] = {}
    derived_alt_snps: list[tuple[int, str, str]] = []
    total_valid = 0

    yt = get_modern_ytree_index()
    known_hg19: dict[int, list[int]] = yt["by_hg19"]
    known_hg38: dict[int, list[int]] = yt["by_hg38"]

    line_iter = io.StringIO(lines_or_text) if isinstance(lines_or_text, str) else lines_or_text
    valid_chrom_prefixes = {
        "Y", "CHRY", "24", "MT", "M", "CHRM", "CHRMT", "26",
    }

    for line in line_iter:
        if not line:
            continue
        c0 = line[0]
        if c0 == "#":
            if len(line) > 2 and line[1] == "#":
                low = line.lower()
                if "reference=" in low or "contig=" in low:
                    if "grch38" in low or "hg38" in low or "57227415" in low:
                        build_hint = "GRCh38"
                    elif "grch37" in low or "hg19" in low or "59373566" in low:
                        build_hint = "GRCh37"
            continue

        # Fast-path chromosome check before splitting the entire line
        tab1 = line.find("\t")
        if tab1 <= 0:
            continue
        raw_chrom_up = line[:tab1].strip().upper()
        if raw_chrom_up not in valid_chrom_prefixes:
            continue

        parts = line.rstrip("\r\n").split("\t")
        if len(parts) < 8:
            continue

        chrom = "Y" if raw_chrom_up in ("Y", "CHRY", "24") else "MT"

        try:
            pos = int(parts[1])
        except ValueError:
            continue
        if pos <= 0:
            continue

        # Fast-skip reference-only gVCF blocks UNLESS the position is a known Y-tree SNP
        # (preserves REF-derived and ancestral 0/0 calls while still skipping 99.9% of gVCF blocks in O(1))
        alt_field = parts[4].strip().upper()
        is_ref_only_alt = alt_field in (".", "", "<NON_REF>", "<*>")
        if is_ref_only_alt:
            if chrom != "Y" or (pos not in known_hg38 and pos not in known_hg19):
                continue

        filt = parts[6].strip().upper()
        if filt not in ("PASS", ".", ""):
            continue

        ref_raw = parts[3].strip().upper()
        if not ref_raw:
            continue

        # Parse sample genotype GT (default to derived ALT if 8-col sites-only VCF)
        gt_raw = "0" if is_ref_only_alt else "1"
        if len(parts) >= 10:
            fmt_str = parts[8]
            sample_str = parts[9]
            if fmt_str == "GT" or fmt_str.startswith("GT:"):
                colon = sample_str.find(":")
                gt_raw = sample_str[:colon] if colon != -1 else sample_str
            else:
                fmt_cols = fmt_str.split(":")
                sample_cols = sample_str.split(":")
                gt_idx = fmt_cols.index("GT") if "GT" in fmt_cols else 0
                if gt_idx >= len(sample_cols):
                    continue
                gt_raw = sample_cols[gt_idx]
            gt_raw = gt_raw.strip()

        if not gt_raw or gt_raw in (".", "./.", ".|."):
            continue

        called_base: str | None = None
        is_derived_alt = False
        alts = [a.strip() for a in alt_field.split(",")]
        ref_base = ref_raw[0] if ref_raw[0] in VALID_NUCLEOTIDES else ""

        if gt_raw in ("0", "0/0", "0|0"):
            if len(ref_raw) == 1 and ref_base:
                called_base = ref_base
        elif gt_raw in ("1", "1/1", "1|1"):
            alt_base = alts[0] if alts else ""
            if len(ref_raw) == 1 and len(alt_base) == 1 and alt_base in VALID_NUCLEOTIDES:
                called_base = alt_base
                is_derived_alt = True
            elif (
                len(ref_raw) == len(alt_base)
                and len(ref_raw) > 1
                and ref_raw[1:] == alt_base[1:]
                and alt_base[0] in VALID_NUCLEOTIDES
            ):
                called_base = alt_base[0]
                is_derived_alt = True
        else:
            alleles = re.split(r"[/|]", gt_raw)
            valid_alleles = [a for a in alleles if a not in ("", ".")]
            if not valid_alleles:
                continue
            if all(a == "0" for a in valid_alleles):
                if len(ref_raw) == 1 and ref_base:
                    called_base = ref_base
            elif all(a == valid_alleles[0] and a.isdigit() and int(a) >= 1 for a in valid_alleles):
                alt_idx = int(valid_alleles[0]) - 1
                if 0 <= alt_idx < len(alts):
                    alt_base = alts[alt_idx]
                    if len(ref_raw) == 1 and len(alt_base) == 1 and alt_base in VALID_NUCLEOTIDES:
                        called_base = alt_base
                        is_derived_alt = True
                    elif (
                        len(ref_raw) == len(alt_base)
                        and len(ref_raw) > 1
                        and ref_raw[1:] == alt_base[1:]
                        and alt_base[0] in VALID_NUCLEOTIDES
                    ):
                        called_base = alt_base[0]
                        is_derived_alt = True

        if called_base is None:
            continue

        raw_id = parts[2].strip()
        marker_id = raw_id if (raw_id and raw_id != ".") else f"chr{chrom}:{pos}"
        total_valid += 1

        if chrom == "Y":
            y_entries.append((marker_id, pos, called_base))
            if is_derived_alt and ref_base and called_base != ref_base:
                derived_alt_snps.append((pos, ref_base, called_base))
        elif chrom == "MT" and 1 <= pos <= 16569:
            mt_rows[pos] = (marker_id, called_base)

    return {
        "filename": filename,
        "resolved_filename": filename,
        "detected_format": "Big Y VCF",
        "total_snps_scanned": total_valid,
        "y_entries": y_entries,
        "mt_rows": mt_rows,
        "is_bigy": True,
        "build_hint": build_hint,
        "derived_alt_snps": derived_alt_snps,
    }


_SNP_SIGN_TOKEN_RE = re.compile(r"^([A-Za-z][A-Za-z0-9_.]{1,20})([+-])$")


def _try_parse_ftdna_snp_csv(text: str, filename: str) -> dict[str, Any] | None:
    """Detect and parse FTDNA Big Y CSV SNP exports OR simple SNP+/SNP- lists."""
    lines = [ln.strip() for ln in io.StringIO(text) if ln.strip() and not ln.strip().startswith("#")]
    if not lines:
        return None

    # Pattern A: FTDNA Big Y CSV with header containing Name/SNP + Call/Derived/Result
    first_sep = "\t" if "\t" in lines[0] else ","
    header_cols = [c.strip().strip('"').strip("'").lower() for c in lines[0].split(first_sep)]
    has_ftdna_header = (
        len(header_cols) >= 2
        and any(c in ("name", "snp", "snp name", "marker") for c in header_cols)
        and any(c in ("call", "derived", "ancestral", "result", "value", "status") for c in header_cols)
        and not any(c in ("chromosome", "chr", "allele1") for c in header_cols)
    )

    yt = get_modern_ytree_index()
    snps_table: list[list[Any]] = yt["snps"]
    by_name: dict[str, list[int]] = yt["by_name"]

    y_entries: list[tuple[str, int, str]] = []
    is_bigy = False

    def _emit_named_snp(snp_name: str, is_positive: bool, explicit_pos: int = 0, explicit_base: str | None = None) -> bool:
        up = snp_name.strip().upper()
        if explicit_base and explicit_base in VALID_NUCLEOTIDES:
            y_entries.append((snp_name.strip(), max(explicit_pos, 0), explicit_base))
            return True
        idxs = by_name.get(up)
        if not idxs:
            return False
        row = snps_table[idxs[0]]
        _sname, _clade, anc, der, pos19, pos38, _rsid = row
        chosen_base = der if is_positive else anc
        chosen_pos = explicit_pos if explicit_pos > 0 else (pos38 if pos38 > 0 else pos19)
        y_entries.append((snp_name.strip(), max(chosen_pos, 0), chosen_base))
        return True

    if has_ftdna_header:
        is_bigy = True
        name_i = next((i for i, c in enumerate(header_cols) if c in ("name", "snp", "snp name", "marker")), 0)
        pos_i = next((i for i, c in enumerate(header_cols) if "pos" in c or "build" in c), -1)
        der_i = next((i for i, c in enumerate(header_cols) if c == "derived"), -1)
        anc_i = next((i for i, c in enumerate(header_cols) if c == "ancestral"), -1)
        call_i = next((i for i, c in enumerate(header_cols) if c in ("call", "result", "value", "status")), -1)

        for ln in lines[1:]:
            cols = [c.strip().strip('"').strip("'") for c in ln.split(first_sep)]
            if name_i >= len(cols):
                continue
            raw_snp = cols[name_i]
            if not raw_snp:
                continue

            # Handle SNP+ / SNP- inside Name column
            m_tok = _SNP_SIGN_TOKEN_RE.match(raw_snp)
            if m_tok:
                _emit_named_snp(m_tok.group(1), m_tok.group(2) == "+")
                continue

            pos_val = 0
            if pos_i >= 0 and pos_i < len(cols):
                try:
                    pos_val = int(cols[pos_i].replace(",", ""))
                except ValueError:
                    pos_val = 0

            call_val = cols[call_i].strip().upper() if (call_i >= 0 and call_i < len(cols)) else ""
            der_val = cols[der_i].strip().upper() if (der_i >= 0 and der_i < len(cols)) else ""
            anc_val = cols[anc_i].strip().upper() if (anc_i >= 0 and anc_i < len(cols)) else ""

            if call_val in ("+", "POSITIVE", "DERIVED", "DER", "YES", "TRUE", "1"):
                base = der_val if der_val in VALID_NUCLEOTIDES else None
                _emit_named_snp(raw_snp, True, explicit_pos=pos_val, explicit_base=base)
            elif call_val in ("-", "NEGATIVE", "ANCESTRAL", "ANC", "NO", "FALSE", "0"):
                base = anc_val if anc_val in VALID_NUCLEOTIDES else None
                _emit_named_snp(raw_snp, False, explicit_pos=pos_val, explicit_base=base)
            elif call_val in VALID_NUCLEOTIDES:
                y_entries.append((raw_snp, max(pos_val, 0), call_val))

        return {
            "filename": filename,
            "resolved_filename": filename,
            "detected_format": "FTDNA Big Y CSV",
            "total_snps_scanned": len(y_entries),
            "y_entries": y_entries,
            "mt_rows": {},
            "is_bigy": is_bigy,
            "build_hint": None,
            "derived_alt_snps": [],
        }

    # Pattern B: Plain SNP+ / SNP- list (e.g. "M201+, M285+, P20+" or one per line)
    tokens = [
        t.strip().strip('"').strip("'")
        for ln in lines[:5000]
        for t in re.split(r"[\s,;]+", ln)
        if t.strip()
    ]
    signed_matches = [_SNP_SIGN_TOKEN_RE.match(t) for t in tokens[:200]]
    signed_count = sum(1 for m in signed_matches if m is not None)
    if signed_count >= 1 and signed_count >= max(1, int(len(tokens[:200]) * 0.5)):
        for t in tokens:
            m = _SNP_SIGN_TOKEN_RE.match(t)
            if m:
                _emit_named_snp(m.group(1), m.group(2) == "+")
        return {
            "filename": filename,
            "resolved_filename": filename,
            "detected_format": "FTDNA SNP List",
            "total_snps_scanned": len(y_entries),
            "y_entries": y_entries,
            "mt_rows": {},
            "is_bigy": True,
            "build_hint": None,
            "derived_alt_snps": [],
        }

    return None


def convert_raw_dna_content(
    content_bytes: bytes,
    filename: str,
) -> dict[str, Any]:
    text, inner_name = _extract_dna_text(content_bytes, filename)

    # 1. Big Y / WGS VCF (.vcf / .vcf.gz)
    if _looks_like_vcf(text, inner_name):
        parsed_vcf = parse_bigy_vcf(text, inner_name)
        parsed_vcf["filename"] = filename
        return parsed_vcf

    # 2. FTDNA Big Y CSV / SNP+ list
    parsed_ftdna = _try_parse_ftdna_snp_csv(text, inner_name)
    if parsed_ftdna is not None:
        parsed_ftdna["filename"] = filename
        return parsed_ftdna

    detected_format: str | None = None
    total_valid_snps = 0
    # Preserve all Y rows in list order so rsID-only rows with pos=0 or duplicate dummy pos never collide
    y_entries: list[tuple[str, int, str]] = []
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
            pos = 0

        if detected_format is None:
            if len(parts) >= 5 and not sep_is_csv:
                detected_format = "AncestryDNA (5-col TSV)"
            elif sep_is_csv:
                detected_format = "MyHeritage / FTDNA (CSV)"
            else:
                detected_format = "23andMe (4-col TSV)"

        chrom = normalize_chromosome(parts[1])
        is_haploid = chrom in ("Y", "MT")

        raw_geno = f"{parts[3]}{parts[4]}" if len(parts) >= 5 else parts[3]
        geno = normalize_genotype(raw_geno, is_haploid=is_haploid)
        if geno is None:
            continue

        total_valid_snps += 1
        marker_id = parts[0].strip()

        if chrom == "Y" and geno in VALID_NUCLEOTIDES:
            y_entries.append((marker_id, max(pos, 0), geno))
        elif chrom == "MT" and 1 <= pos <= 16569 and geno in VALID_NUCLEOTIDES:
            mt_rows[pos] = (marker_id, geno)

    return {
        "filename": filename,
        "resolved_filename": inner_name,
        "detected_format": detected_format or "Standard Raw DNA",
        "total_snps_scanned": total_valid_snps,
        "y_entries": y_entries,
        "mt_rows": mt_rows,
    }


# ============================================================================
# PHASE 5C: Modern Dual-Build (GRCh37 + GRCh38 + rsID) Y-DNA Phylogenetic Engine
# ============================================================================


def get_modern_ytree_index() -> dict[str, Any]:
    """Load and index the 9,846-clade, 73,981-SNP dual-build Y-DNA tree (`ytree_modern.json.gz`)."""
    global _YTREE_CACHE
    if _YTREE_CACHE is not None:
        return _YTREE_CACHE

    if not YTREE_MODERN_GZ.exists():
        import sys

        sys.path.insert(0, str(DATA_DIR))
        import build_ytree_modern

        build_ytree_modern.main()

    with gzip.open(YTREE_MODERN_GZ, "rt", encoding="utf-8") as gz:
        raw = json.load(gz)

    root_name: str = raw["root"]
    parents: dict[str, str] = raw["parents"]
    snps: list[list[Any]] = raw["snps"]
    name_aliases: dict[str, int] = raw.get("name_aliases", {})
    rsid_aliases: dict[str, str] = raw.get("rsid_aliases", {})

    # Precompute root-to-clade ancestor paths (excluding synthetic ROOT wrapper)
    children_of: dict[str, list[str]] = defaultdict(list)
    all_clades: set[str] = set(parents.keys()) | set(parents.values())
    for child, par in parents.items():
        children_of[par].append(child)

    ancestor_paths: dict[str, list[str]] = {}
    for clade in all_clades:
        if clade == root_name:
            continue
        chain: list[str] = []
        cur: str | None = clade
        visited: set[str] = set()
        while cur and cur != root_name and cur not in visited:
            visited.add(cur)
            chain.append(cur)
            cur = parents.get(cur)
        chain.reverse()
        ancestor_paths[clade] = chain

    # Build fast lookup maps: pos_hg19, pos_hg38, rsid (lowercase), snp_name (uppercase)
    by_hg19: dict[int, list[int]] = defaultdict(list)
    by_hg38: dict[int, list[int]] = defaultdict(list)
    by_rsid: dict[str, list[int]] = defaultdict(list)
    by_name: dict[str, list[int]] = defaultdict(list)
    clade_snps: dict[str, list[str]] = defaultdict(list)
    clades_upper: dict[str, str] = {}

    for clade in all_clades:
        if clade != root_name:
            clades_upper[clade.upper()] = clade

    for idx, row in enumerate(snps):
        sname, _clade, _anc, _der, pos19, pos38, rsid = row
        if pos19 > 0:
            by_hg19[pos19].append(idx)
        if pos38 > 0:
            by_hg38[pos38].append(idx)
        if rsid:
            by_rsid[rsid.lower()].append(idx)
        by_name[sname.upper()].append(idx)
        clade_snps[_clade].append(sname)

    for alias_up, idx in name_aliases.items():
        if idx not in by_name[alias_up]:
            by_name[alias_up].append(idx)
        if 0 <= idx < len(snps):
            target_clade = snps[idx][1]
            if alias_up not in clade_snps[target_clade]:
                clade_snps[target_clade].append(alias_up)

    for alias_rs, target_sname_up in rsid_aliases.items():
        if alias_rs.lower() not in by_rsid and target_sname_up in by_name:
            by_rsid[alias_rs.lower()].extend(by_name[target_sname_up])

    _YTREE_CACHE = {
        "root": root_name,
        "parents": parents,
        "children_of": dict(children_of),
        "ancestor_paths": ancestor_paths,
        "snps": snps,
        "by_hg19": dict(by_hg19),
        "by_hg38": dict(by_hg38),
        "by_rsid": dict(by_rsid),
        "by_name": dict(by_name),
        "clade_snps": dict(clade_snps),
        "clades_upper": clades_upper,
    }
    return _YTREE_CACHE


def _polarize_allele(observed: str, anc: str, der: str) -> str:
    """Return 'POSITIVE', 'NEGATIVE', or 'AMBIGUOUS' with strand-flip awareness
    for non-ambiguous (non-A/T, non-C/G) transversion/transition pairs.
    """
    if observed == der:
        return "POSITIVE"
    if observed == anc:
        return "NEGATIVE"

    if frozenset({anc, der}) not in AMBIGUOUS_STRAND_PAIRS:
        if observed == COMPLEMENT_BASE.get(der):
            return "POSITIVE"
        if observed == COMPLEMENT_BASE.get(anc):
            return "NEGATIVE"

    return "AMBIGUOUS"


def _format_terminal_clade_name(ycc_clade: str, terminal_snp: str | None) -> str:
    """Standardize Y-DNA display names to FTDNA Macro-SNP format (e.g., 'C-Z5899', 'G-P20',
    'G-M285', 'R-Z93', 'J-P58', 'D-M174'), preserving basal trunks (A0-T, BT, CT, CF, F, etc.).
    """
    if ycc_clade in BACKBONE_TRUNKS or not terminal_snp or not ycc_clade:
        return ycc_clade
    trunk = ycc_clade[0]
    return f"{trunk}-{terminal_snp}"


def _format_ydna_macro_snp(
    clade: str,
    clade_snps: dict[str, list[str]],
    preferred_snp: str | None = None,
) -> str:
    """Format a Y-DNA clade in FTDNA Macro-SNP format (e.g. 'C-Z5899', 'G-P20', 'R-Z93'),
    preserving basal phylogenetic trunks (A0-T, BT, CT, CF, F, etc.).
    """
    if not clade or clade in BACKBONE_TRUNKS or not clade[0].isalpha():
        return clade
    if preferred_snp:
        return f"{clade[0]}-{preferred_snp}"
    snps = clade_snps.get(clade, [])
    if snps:
        return f"{clade[0]}-{snps[0]}"
    return clade


def _build_phylogenetic_breadcrumb(
    ancestor_chain: list[str],
    own_pos: dict[str, list[dict[str, Any]]],
    terminal_display: str,
    clade_snps: dict[str, list[str]] | None = None,
) -> list[str]:
    """Construct an ordered FTDNA Macro-SNP phylogenetic path from root to terminal clade."""
    path_labels: list[str] = []
    last_idx = len(ancestor_chain) - 1
    snps_map = clade_snps or {}

    for idx, clade in enumerate(ancestor_chain):
        if idx == last_idx:
            path_labels.append(terminal_display)
            continue

        pos_snps = own_pos.get(clade, [])
        is_structural = clade in BACKBONE_TRUNKS or len(clade) <= 3
        if not is_structural and not pos_snps:
            continue

        rep_snp = pos_snps[0]["snp"] if pos_snps else None
        lbl = _format_ydna_macro_snp(clade, snps_map, preferred_snp=rep_snp)
        if not path_labels or path_labels[-1] != lbl:
            path_labels.append(lbl)

    return path_labels


def _call_ydna_yhaplo_fallback(y_entries: list[tuple[str, int, str]]) -> dict[str, Any] | None:
    """Secondary fallback to 23andMe `yhaplo` if the primary modern tree finds 0 positive calls."""
    pos_map = {pos: (mid, geno) for mid, pos, geno in y_entries if pos > 0}
    if not pos_map:
        return None

    try:
        from yhaplo.api.command_line_args import get_command_line_arg_defaults
        from yhaplo.config import Config
        from yhaplo.sample import TextSample
    except ImportError:
        return None

    sorted_positions = sorted(pos_map.keys())
    header_line = "IND\t" + "\t".join(str(p) for p in sorted_positions)
    geno_line = "SAMPLE\t" + "\t".join(pos_map[p][1] for p in sorted_positions)

    tmp_dir = tempfile.mkdtemp(prefix="yhaplo_")
    try:
        genos_fp = Path(tmp_dir) / "upload.genos.txt"
        genos_fp.write_text(f"{header_line}\n{geno_line}\n", encoding="utf-8")

        with _YHAPLO_LOCK:
            args = get_command_line_arg_defaults()
            args.data_fp = str(genos_fp)
            args.write_der_snps = True
            args.write_anc_snps = True
            cfg = Config(command_line_args=args, suppress_output=False, out_dir=tmp_dir)
            TextSample.call_haplogroups(cfg)

            if not TextSample.sample_list:
                return None
            sample = TextSample.sample_list[0]
            terminal_hg = sample.haplogroup
            hg_snp = sample.hg_snp_obs or sample.hg_snp
            der_list = list(sample.der_snp_list)
            anc_list = list(sample.anc_snp_list)
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)

    if terminal_hg in ("A", "BT") and len(der_list) == 0:
        return None

    pos_snps = [
        {
            "snp": s.label_cleaned,
            "haplogroup": s.node.haplogroup,
            "position": s.position,
            "ancestral": s.ancestral,
            "derived": s.derived,
            "observed": pos_map.get(s.position, ("", s.derived))[1],
            "rsid": pos_map.get(s.position, ("", ""))[0],
        }
        for s in der_list
    ]
    neg_snps = [
        {
            "snp": s.label_cleaned,
            "haplogroup": s.node.haplogroup,
            "position": s.position,
            "ancestral": s.ancestral,
            "derived": s.derived,
            "observed": pos_map.get(s.position, ("", s.ancestral))[1],
            "rsid": pos_map.get(s.position, ("", ""))[0],
        }
        for s in anc_list[:24]
    ]
    macro_id, macro_rec = resolve_macro_haplogroup(terminal_hg, "Y-DNA")
    term_snp = pos_snps[-1]["snp"] if pos_snps else None

    return {
        "status": "called",
        "engine": "yhaplo_fallback",
        "y_snps_seen": len(y_entries),
        "y_snps_in_file": len(y_entries),
        "y_snps_matched": len(der_list) + len(anc_list),
        "detected_build": "GRCh37",
        "terminal_haplogroup": terminal_hg,
        "terminal_snp": term_snp,
        "ycc_clade": terminal_hg,
        "hg_snp": hg_snp,
        "macro_haplogroup": macro_id,
        "haplogroup_record": macro_rec,
        "phylogenetic_path": [terminal_hg],
        "positive_snps": pos_snps,
        "negative_snps": neg_snps,
        "negative_snps_total": len(anc_list),
        "derived_snps": pos_snps,
        "ancestral_snps": neg_snps,
        "ancestral_snps_total": len(anc_list),
        "message": f"Assigned Y-DNA {terminal_hg} ({hg_snp}) via yhaplo fallback.",
    }


def call_ydna_modern(
    y_entries: list[tuple[str, int, str]],
    *,
    build_hint: str | None = None,
    is_bigy: bool = False,
    derived_alt_snps: list[tuple[int, str, str]] | None = None,
) -> dict[str, Any]:
    """CladeFinder / Yleaf-style dual-build Y-DNA phylogenetic caller."""
    y_total = len(y_entries)
    if y_total == 0:
        return {
            "status": "no_markers",
            "engine": "modern_ytree",
            "is_bigy": is_bigy,
            "novel_variants_count": 0,
            "novel_variants_sample": [],
            "y_snps_seen": 0,
            "y_snps_in_file": 0,
            "y_snps_matched": 0,
            "detected_build": build_hint or "unknown",
            "terminal_haplogroup": None,
            "terminal_snp": None,
            "ycc_clade": None,
            "hg_snp": None,
            "macro_haplogroup": None,
            "haplogroup_record": None,
            "phylogenetic_path": [],
            "positive_snps": [],
            "negative_snps": [],
            "negative_snps_total": 0,
            "derived_snps": [],
            "ancestral_snps": [],
            "ancestral_snps_total": 0,
            "message": "0 Y-chromosome markers found in this raw file.",
        }

    idx = get_modern_ytree_index()
    snps: list[list[Any]] = idx["snps"]
    by_hg19: dict[int, list[int]] = idx["by_hg19"]
    by_hg38: dict[int, list[int]] = idx["by_hg38"]
    by_rsid: dict[str, list[int]] = idx["by_rsid"]
    by_name: dict[str, list[int]] = idx["by_name"]
    ancestor_paths: dict[str, list[str]] = idx["ancestor_paths"]
    children_of: dict[str, list[str]] = idx["children_of"]

    # 1. Automatic Genome Build Detection (GRCh37 vs. GRCh38 vs. rsID-matched)
    hg19_hits = sum(1 for _, pos, _ in y_entries if pos > 0 and pos in by_hg19)
    hg38_hits = sum(1 for _, pos, _ in y_entries if pos > 0 and pos in by_hg38)

    if hg38_hits > hg19_hits and hg38_hits > 0:
        detected_build = "GRCh38"
        primary_pos_map = by_hg38
    elif hg19_hits > hg38_hits and hg19_hits > 0:
        detected_build = "GRCh37"
        primary_pos_map = by_hg19
    elif hg38_hits > 0 and build_hint == "GRCh38":
        detected_build = "GRCh38"
        primary_pos_map = by_hg38
    elif hg19_hits > 0:
        detected_build = "GRCh37"
        primary_pos_map = by_hg19
    elif build_hint == "GRCh38":
        detected_build = "GRCh38"
        primary_pos_map = by_hg38
    elif build_hint == "GRCh37":
        detected_build = "GRCh37"
        primary_pos_map = by_hg19
    else:
        detected_build = "rsID-matched"
        primary_pos_map = {}

    # 2. Triple-Key Matching (Detected build position -> rsID fallback -> SNP name fallback)
    # Deduplicate observations per (clade, snp_name)
    own_pos: dict[str, list[dict[str, Any]]] = defaultdict(list)
    own_neg: dict[str, list[dict[str, Any]]] = defaultdict(list)
    seen_clade_snp: set[tuple[str, str]] = set()
    y_rows_matched = 0

    for marker_id, pos, obs_base in y_entries:
        m_low = marker_id.lower()
        m_up = marker_id.upper()

        candidate_idxs: list[int] = []
        if pos > 0 and pos in primary_pos_map:
            candidate_idxs.extend(primary_pos_map[pos])
        if m_low in by_rsid:
            for r_idx in by_rsid[m_low]:
                if r_idx not in candidate_idxs:
                    candidate_idxs.append(r_idx)
        if not candidate_idxs and m_up in by_name:
            candidate_idxs.extend(by_name[m_up])

        if not candidate_idxs:
            continue

        matched_any_polarized = False
        for s_idx in candidate_idxs:
            sname, clade, anc, der, pos19, pos38, tree_rsid = snps[s_idx]
            if (clade, sname) in seen_clade_snp:
                matched_any_polarized = True
                continue

            polarity = _polarize_allele(obs_base, anc, der)
            if polarity == "AMBIGUOUS":
                continue

            matched_any_polarized = True
            seen_clade_snp.add((clade, sname))
            report_pos = (
                pos
                if pos > 0
                else (pos38 if detected_build == "GRCh38" and pos38 > 0 else pos19)
            )
            snp_rec = {
                "snp": sname,
                "haplogroup": clade,
                "position": report_pos,
                "ancestral": anc,
                "derived": der,
                "observed": obs_base,
                "rsid": marker_id if m_low.startswith("rs") else tree_rsid,
                "is_strand_ambiguous": frozenset({anc, der}) in AMBIGUOUS_STRAND_PAIRS,
            }
            if polarity == "POSITIVE":
                own_pos[clade].append(snp_rec)
            else:
                own_neg[clade].append(snp_rec)

        if matched_any_polarized:
            y_rows_matched += 1

    # 3. CladeFinder-Style Phylogenetic Scoring across all candidate clades with `clade_pos >= 1`
    best_clade: str | None = None
    best_score_tuple: tuple[float, int, int] = (-1e9, -1, -1)

    # Precompute downstream positive counts for tie-breaking / confidence
    downstream_pos_count: dict[str, int] = defaultdict(int)
    for c_with_pos, plist in own_pos.items():
        anc_chain = ancestor_paths.get(c_with_pos, [])
        for strict_anc in anc_chain[:-1]:
            downstream_pos_count[strict_anc] += len(plist)

    for clade, clade_pos_list in own_pos.items():
        if not clade_pos_list:
            continue
        anc_chain = ancestor_paths.get(clade)
        if not anc_chain:
            continue

        path_pos = 0
        non_ambig_neg_penalty = 0.0
        ambig_neg_penalty = 0.0
        contradicted_ancestors = 0

        for anc_idx, anc in enumerate(anc_chain):
            a_pos = len(own_pos.get(anc, []))
            a_neg_list = own_neg.get(anc, [])
            a_non_ambig_neg = sum(
                1 for s in a_neg_list if not s.get("is_strand_ambiguous", False)
            )
            a_ambig_neg = len(a_neg_list) - a_non_ambig_neg

            path_pos += a_pos
            # Strand-ambiguous A/T and C/G probes (e.g. M356 C->G, Z3552 T->A) can appear
            # inverted on consumer microarrays; penalize them lightly so they never block
            # confirmed deep descent from C1b -> C-Z5899 or G1 -> G1a/G1a1.
            ambig_neg_penalty += a_ambig_neg * 0.75

            if a_pos >= 1:
                # Clade itself has positive confirmation: cap single-probe noise penalty
                non_ambig_neg_penalty += min(a_non_ambig_neg, 1) * 1.5 + max(0, a_non_ambig_neg - 1) * 4.0
            else:
                non_ambig_neg_penalty += a_non_ambig_neg * 4.0
                # Contradicted strict ancestor veto:
                # - Major macro-trunks (depth <= 8, e.g. J, R, G, C, E, I) veto on >=1 non-ambiguous negative
                # - Deep intermediate nodes (depth > 8) require >=2 non-ambiguous negatives to veto,
                #   preventing a single microarray artifact from stalling descent at C1b or G1.
                if anc != clade:
                    if (anc_idx <= 7 and a_non_ambig_neg >= 1) or a_non_ambig_neg >= 2:
                        contradicted_ancestors += 1

        depth = len(anc_chain)
        clade_pos = len(clade_pos_list)
        down_pos = downstream_pos_count.get(clade, 0)

        score = (
            (path_pos * 4.5)
            - non_ambig_neg_penalty
            - ambig_neg_penalty
            - (contradicted_ancestors * 14.0)
            + (depth * 0.40)
            + (clade_pos * 0.75)
            + (min(down_pos, 3) * 0.1)
        )

        # Require net positive phylogenetic support
        if score <= 0:
            continue

        candidate_key = (round(score, 4), depth, clade_pos)
        if candidate_key > best_score_tuple:
            best_score_tuple = candidate_key
            best_clade = clade

    # Secondary fallback to yhaplo if modern tree matched 0 positive clades
    if best_clade is None:
        fallback = _call_ydna_yhaplo_fallback(y_entries)
        if fallback is not None:
            return fallback

        all_neg = [s for nlist in own_neg.values() for s in nlist]
        return {
            "status": "unassigned",
            "engine": "modern_ytree",
            "y_snps_seen": y_total,
            "y_snps_in_file": y_total,
            "y_snps_matched": y_rows_matched,
            "detected_build": detected_build,
            "terminal_haplogroup": None,
            "terminal_snp": None,
            "ycc_clade": None,
            "hg_snp": None,
            "macro_haplogroup": None,
            "haplogroup_record": None,
            "phylogenetic_path": [],
            "positive_snps": [],
            "negative_snps": all_neg[:24],
            "negative_snps_total": len(all_neg),
            "derived_snps": [],
            "ancestral_snps": all_neg[:24],
            "ancestral_snps_total": len(all_neg),
            "message": (
                f"Parsed {y_total} Y-chromosome markers ({y_rows_matched} matched {detected_build} tree), "
                "but 0 derived phylogenetic clades passed validation."
            ),
        }

    winning_chain = ancestor_paths[best_clade]
    terminal_pos_snps = own_pos[best_clade]
    terminal_snp = terminal_pos_snps[0]["snp"] if terminal_pos_snps else None
    terminal_display = _format_terminal_clade_name(best_clade, terminal_snp)
    trunk_letter = (
        best_clade[0]
        if best_clade not in BACKBONE_TRUNKS and best_clade
        else best_clade
    )
    hg_snp_label = f"{trunk_letter}-{terminal_snp}" if terminal_snp else terminal_display

    # Collect positive SNPs along the winning root-to-terminal lineage
    positive_snps: list[dict[str, Any]] = []
    for anc in winning_chain:
        positive_snps.extend(own_pos.get(anc, []))

    # Collect informative negative SNPs:
    # 1) Direct child branches below `best_clade` (explains why call didn't go deeper)
    # 2) Major ruled-out sibling/macro branches (e.g., J-M304-, R1b-M269-, E-M96-, I-M170-)
    direct_children = set(children_of.get(best_clade, []))
    winning_set = set(winning_chain)

    child_negatives: list[dict[str, Any]] = []
    sibling_negatives: list[dict[str, Any]] = []
    total_negatives = 0

    for n_clade, n_list in own_neg.items():
        total_negatives += len(n_list)
        if n_clade in direct_children or n_clade.startswith(best_clade):
            child_negatives.extend(n_list)
        elif n_clade not in winning_set:
            sibling_negatives.extend(n_list)

    # Sort sibling negatives so major short macro-clades (J, R1b, E, I1, G2a) appear first
    sibling_negatives.sort(key=lambda s: (len(s["haplogroup"]), s["snp"]))
    negative_snps = (child_negatives + sibling_negatives)[:30]

    breadcrumb = _build_phylogenetic_breadcrumb(
        winning_chain, own_pos, terminal_display, clade_snps=idx["clade_snps"]
    )
    macro_id, macro_record = resolve_macro_haplogroup(best_clade, "Y-DNA")

    # Private / Novel Variant Detection for Big Y VCF uploads
    novel_variants: list[str] = []
    if is_bigy and derived_alt_snps:
        known_pos_map = by_hg38 if detected_build == "GRCh38" else by_hg19
        seen_novel: set[int] = set()
        for n_pos, n_ref, n_alt in derived_alt_snps:
            if n_pos not in known_pos_map and n_pos not in seen_novel:
                seen_novel.add(n_pos)
                novel_variants.append(f"chrY:{n_pos} {n_ref}->{n_alt}")

    return {
        "status": "called",
        "engine": "modern_ytree",
        "is_bigy": is_bigy,
        "novel_variants_count": len(novel_variants),
        "novel_variants_sample": novel_variants[:25],
        "y_snps_seen": y_total,
        "y_snps_in_file": y_total,
        "y_snps_matched": y_rows_matched,
        "detected_build": detected_build,
        "terminal_haplogroup": terminal_display,
        "terminal_snp": terminal_snp,
        "ycc_clade": best_clade,
        "isogg_name": best_clade,
        "hg_snp": hg_snp_label,
        "macro_haplogroup": macro_id,
        "haplogroup_record": macro_record,
        "phylogenetic_path": breadcrumb,
        "positive_snps": positive_snps,
        "negative_snps": negative_snps,
        "negative_snps_total": total_negatives,
        # Backward-compatible aliases
        "derived_snps": positive_snps,
        "ancestral_snps": negative_snps,
        "ancestral_snps_total": total_negatives,
        "message": (
            f"Assigned Y-DNA {terminal_display} ({hg_snp_label}) on {detected_build} "
            f"({len(positive_snps)} positive lineage SNPs across {y_rows_matched} matched markers)."
        ),
    }


# ============================================================================
# Real mtDNA Caller (PhyloTree 17 rCRS / RSRS)
# ============================================================================


def _read_fasta_sequence(path: Path) -> str:
    return "".join(
        ln.strip().upper()
        for ln in path.read_text(encoding="utf-8").splitlines()
        if ln.strip() and not ln.startswith(">")
    )


def get_phylotree17_index() -> dict[str, Any]:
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
    by_name_upper: dict[str, dict[str, Any]] = {}

    def walk(
        elem: ET.Element,
        inherited_expected: dict[int, tuple[str, str]],
        depth: int,
        parent_name: str | None,
        path_prefix: list[str],
    ) -> None:
        name = elem.attrib.get("name", "").strip()
        cur_expected = dict(inherited_expected)
        own_snps: list[tuple[int, str]] = []
        own_snp_labels: list[str] = []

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
                    own_snp_labels.append(f"{pos}{base}")
                    cur_expected[pos] = (base, name or "mtMRCA")

        cur_path = path_prefix + ([name] if name and name != "mtMRCA" else [])
        child_elems = elem.findall("haplogroup")
        child_names = [
            c.attrib.get("name", "").strip()
            for c in child_elems
            if c.attrib.get("name", "").strip()
        ]

        if name and name != "mtMRCA":
            lineage_muts: list[tuple[int, str, str, float]] = []
            own_pos_set = {pos for pos, _ in own_snps}
            for pos, (base, origin_clade) in cur_expected.items():
                if base != rsrs_seq[pos - 1] or pos in own_pos_set:
                    w = weights.get(f"{pos}{base}", 10.0)
                    lineage_muts.append((pos, base, origin_clade, w))

            node_entry = {
                "name": name,
                "depth": depth,
                "parent": parent_name,
                "children": child_names,
                "path": cur_path,
                "own_snps": own_snps,
                "own_snp_labels": own_snp_labels,
                "expected_map": cur_expected,
                "lineage_muts": lineage_muts,
            }
            clades.append(node_entry)
            by_name_upper[name.upper()] = node_entry

        next_parent = name if name and name != "mtMRCA" else parent_name
        for child in child_elems:
            walk(child, cur_expected, depth + 1, next_parent, cur_path)

    tree = ET.parse(PHYLOTREE_RSRS_XML)
    for top in tree.getroot().findall("haplogroup"):
        walk(top, {}, 0, None, [])

    _PHYLOTREE_CACHE = {
        "rcrs": rcrs_seq,
        "rsrs": rsrs_seq,
        "weights": weights,
        "clades": clades,
        "by_name_upper": by_name_upper,
    }
    return _PHYLOTREE_CACHE


def call_mtdna_phylotree17(mt_rows: dict[int, tuple[str, str]]) -> dict[str, Any]:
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

    rcrs_diffs: list[str] = []
    for pos in sorted(obs.keys()):
        base = obs[pos]
        if base != rcrs_seq[pos - 1]:
            rcrs_diffs.append(f"{pos}{base}")

    sample_derived: dict[int, tuple[str, float]] = {}
    for pos, base in obs.items():
        rsrs_base = rsrs_seq[pos - 1]
        if rsrs_base in VALID_NUCLEOTIDES and base != rsrs_base:
            sample_derived[pos] = (base, weights.get(f"{pos}{base}", 10.0))

    total_sample_derived_weight = sum(w for _, w in sample_derived.values())

    best_clade: dict[str, Any] | None = None
    best_key: tuple[float, float, float, int] = (-1.0, -1.0, -1e9, 0)
    best_kulczynski = 0.0
    best_matched_muts: list[tuple[int, str, str, float]] = []

    for clade in clades:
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
            "message": (
                f"Scanned {mt_count} mitochondrial (MT) markers ({len(rcrs_diffs)} rCRS differences), "
                "but no diagnostic PhyloTree 17 clade-defining SNPs were matched."
            ),
        }

    terminal_hg = best_clade["name"]
    macro_id, macro_record = resolve_macro_haplogroup(terminal_hg, "mtDNA")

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


def _finalize_dna_analysis(converted: dict[str, Any], filename: str, norm_sex: str) -> dict[str, Any]:
    y_entries: list[tuple[str, int, str]] = converted["y_entries"]
    mt_rows: dict[int, tuple[str, str]] = converted["mt_rows"]

    ydna_result: dict[str, Any] | None = None
    if norm_sex == "male":
        ydna_result = call_ydna_modern(
            y_entries,
            build_hint=converted.get("build_hint"),
            is_bigy=bool(converted.get("is_bigy", False)),
            derived_alt_snps=converted.get("derived_alt_snps"),
        )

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
        "y_snps_seen": len(y_entries),
        "mt_snps_seen": len(mt_rows),
        "ydna": ydna_result,
        "mtdna": mtdna_result,
        "predicted_haplogroup": primary_hap,
        "disclaimer": (
            "100% local phylogenetic analysis using the dual-build GRCh37/GRCh38 ISOGG/Yleaf Y-DNA tree "
            "(9,846 clades, 73,981 SNPs) and PhyloTree Build 17 (5,435 mtDNA clades vs. rCRS/RSRS). "
            "Consumer microarray chips type a subset of phylogenetic sites; WGS / Big Y-700 resolves private terminal branches."
        ),
    }


def parse_raw_dna_stream(
    content_bytes: bytes,
    filename: str,
    sex: str = "male",
) -> dict[str, Any]:
    norm_sex = (sex or "").strip().lower()
    if norm_sex not in ("male", "female"):
        raise ValueError("Biological sex must be 'male' or 'female'.")

    converted = convert_raw_dna_content(content_bytes, filename)
    return _finalize_dna_analysis(converted, filename, norm_sex)


def parse_raw_dna_fileobj(
    fileobj: Any,
    filename: str,
    sex: str = "male",
) -> dict[str, Any]:
    """Memory-safe streaming upload entrypoint: streams Big Y .vcf/.vcf.gz line-by-line
    without ever loading the full file into RAM; delegates compact chip files to convert_raw_dna_content.
    """
    norm_sex = (sex or "").strip().lower()
    if norm_sex not in ("male", "female"):
        raise ValueError("Biological sex must be 'male' or 'female'.")

    low_name = filename.lower()
    if low_name.endswith(".bam") or low_name.endswith(".cram"):
        raise ValueError(
            "BAM/CRAM alignment files are too large for web upload. "
            "Please upload your Big Y VCF (.vcf / .vcf.gz) or FTDNA CSV SNP export instead."
        )

    # Peek first 2 bytes to detect gzip magic without consuming stream
    fileobj.seek(0)
    magic = fileobj.read(2)
    fileobj.seek(0)
    if not magic:
        raise ValueError("Uploaded file is empty.")

    is_gz = low_name.endswith(".gz") or magic == b"\x1f\x8b"
    is_vcf_name = low_name.endswith(".vcf") or low_name.endswith(".vcf.gz")

    if is_vcf_name:
        inner_name = filename[:-3] if low_name.endswith(".gz") else filename
        if is_gz:
            try:
                with gzip.GzipFile(fileobj=fileobj, mode="rb") as gz:
                    text_stream = io.TextIOWrapper(gz, encoding="utf-8", errors="ignore")
                    converted = parse_bigy_vcf(text_stream, inner_name)
            except OSError as exc:
                raise ValueError("Uploaded .vcf.gz archive is corrupted or unreadable.") from exc
        else:
            text_stream = io.TextIOWrapper(fileobj, encoding="utf-8", errors="ignore")
            try:
                converted = parse_bigy_vcf(text_stream, inner_name)
            finally:
                text_stream.detach()
        converted["filename"] = filename
        return _finalize_dna_analysis(converted, filename, norm_sex)

    # Non-VCF uploads (.txt, .csv, .tsv, .zip) are compact consumer chip files
    content_bytes = fileobj.read()
    if not content_bytes:
        raise ValueError("Uploaded file is empty.")
    converted = convert_raw_dna_content(content_bytes, filename)
    return _finalize_dna_analysis(converted, filename, norm_sex)


# ---------------------------------------------------------------------------
# Phase 6C: Deep Haplogroup Search (All 9,846 Y-DNA + 5,435 mtDNA Clades)
# ---------------------------------------------------------------------------


def _serialize_ydna_clade(
    yt: dict[str, Any],
    clade: str,
    *,
    matched_snp: str | None = None,
    display_id_override: str | None = None,
) -> dict[str, Any]:
    parents = yt["parents"]
    children_of = yt["children_of"]
    ancestor_paths = yt["ancestor_paths"]
    clade_snps = yt["clade_snps"]
    root_name = yt["root"]

    raw_parent = parents.get(clade)
    parent_clade = (
        None
        if (not raw_parent or raw_parent == root_name)
        else _format_ydna_macro_snp(raw_parent, clade_snps)
    )
    children = [
        _format_ydna_macro_snp(c, clade_snps)
        for c in sorted(children_of.get(clade, []))[:10]
    ]
    def_snps = clade_snps.get(clade, [])[:12]
    if matched_snp and matched_snp.upper() not in {s.upper() for s in def_snps}:
        def_snps = [matched_snp] + def_snps[:11]

    # Format primary display ID in FTDNA Macro-SNP format (e.g. 'C-Z5899', 'G-P20', 'R-Z93')
    if display_id_override:
        display_id = display_id_override
    else:
        display_id = _format_ydna_macro_snp(clade, clade_snps, preferred_snp=matched_snp)

    raw_path = list(ancestor_paths.get(clade, [clade]))
    path = [
        display_id
        if i == len(raw_path) - 1
        else _format_ydna_macro_snp(anc, clade_snps)
        for i, anc in enumerate(raw_path)
    ]
    _macro, anchor = resolve_macro_haplogroup(clade, "Y-DNA")
    if anchor is None:
        anchor = get_haplogroup_by_id("A")

    return {
        "id": display_id,
        "clade_name": display_id,
        "isogg_name": clade,
        "type": "Y-DNA",
        "matched_snp": matched_snp,
        "parent_clade": parent_clade,
        "child_clades": children,
        "defining_snps": def_snps,
        "phylogenetic_path": path,
        "migration_anchor": anchor,
    }


def _serialize_mtdna_clade(
    node: dict[str, Any],
    *,
    matched_snp: str | None = None,
) -> dict[str, Any]:
    clade = node["name"]
    _macro, anchor = resolve_macro_haplogroup(clade, "mtDNA")
    if anchor is None:
        anchor = get_haplogroup_by_id("L3")
    return {
        "id": clade,
        "clade_name": clade,
        "type": "mtDNA",
        "matched_snp": matched_snp,
        "parent_clade": node.get("parent"),
        "child_clades": list(node.get("children", []))[:10],
        "defining_snps": list(node.get("own_snp_labels", []))[:12],
        "phylogenetic_path": list(node.get("path", [clade])),
        "migration_anchor": anchor,
    }


def search_deep_haplogroups(
    query: str,
    *,
    hap_type: str | None = None,
    limit: int = 20,
) -> dict[str, Any]:
    """Search across all 9,846 Y-DNA clades (73,981 SNPs) and 5,435 mtDNA clades."""
    raw_q = query.strip()
    if not raw_q:
        return {"query": "", "total": 0, "results": []}

    q_up = raw_q.upper()
    norm_type = (hap_type or "ALL").strip().upper()
    include_y = norm_type in ("ALL", "Y-DNA", "Y", "YDNA")
    include_mt = norm_type in ("ALL", "MTDNA", "MT", "MT-DNA")

    # (priority, sort_len, dedup_key, payload)
    ranked: list[tuple[int, int, str, dict[str, Any]]] = []
    seen: set[tuple[str, str]] = set()

    def add_candidate(
        priority: int,
        htype: str,
        clade_name: str,
        payload: dict[str, Any],
    ) -> None:
        key = (htype, clade_name)
        if key in seen:
            return
        seen.add(key)
        ranked.append((priority, len(clade_name), clade_name, payload))

    if include_y:
        yt = get_modern_ytree_index()
        clades_upper: dict[str, str] = yt["clades_upper"]
        by_name: dict[str, list[int]] = yt["by_name"]
        snps: list[list[Any]] = yt["snps"]

        # 1. Exact Y-DNA clade name match (e.g. G1a1, C1b1a1a, R1a)
        if q_up in clades_upper:
            c_exact = clades_upper[q_up]
            add_candidate(0, "Y-DNA", c_exact, _serialize_ydna_clade(yt, c_exact))

        # 2. Macro-SNP format (e.g. C-Z5899, G-P20, R-Z93, R1a-Z93)
        if "-" in q_up:
            macro_part, snp_part = q_up.split("-", 1)
            if macro_part and snp_part and snp_part in by_name:
                for idx in by_name[snp_part]:
                    sname, clade = snps[idx][0], snps[idx][1]
                    if clade.upper().startswith(macro_part):
                        disp_snp = snp_part if snp_part != sname.upper() else sname
                        add_candidate(
                            0,
                            "Y-DNA",
                            clade,
                            _serialize_ydna_clade(
                                yt,
                                clade,
                                matched_snp=disp_snp,
                                display_id_override=f"{clade[0]}-{disp_snp}",
                            ),
                        )

        # 3. Exact raw SNP match (e.g. Z5899, M356, M285, P20, CTS11562, Z93)
        if q_up in by_name:
            for idx in by_name[q_up]:
                sname, clade = snps[idx][0], snps[idx][1]
                disp_snp = q_up if q_up != sname.upper() else sname
                add_candidate(
                    1,
                    "Y-DNA",
                    clade,
                    _serialize_ydna_clade(
                        yt,
                        clade,
                        matched_snp=disp_snp,
                        display_id_override=(
                            f"{clade[0]}-{disp_snp}"
                            if clade not in BACKBONE_TRUNKS and clade and clade[0].isalpha()
                            else clade
                        ),
                    ),
                )

        # 4. Prefix Y-DNA clade matches
        prefix_y: list[str] = []
        for cup, cname in clades_upper.items():
            if cup.startswith(q_up) and cup != q_up:
                prefix_y.append(cname)
        prefix_y.sort(key=lambda c: (len(c), c))
        for cname in prefix_y[:limit]:
            add_candidate(2, "Y-DNA", cname, _serialize_ydna_clade(yt, cname))

        # 5. Prefix Y-DNA SNP matches (for queries >= 2 chars, including Macro-SNP prefix)
        snp_prefix = q_up.split("-", 1)[1] if "-" in q_up else q_up
        macro_filter = q_up.split("-", 1)[0] if "-" in q_up else ""
        if len(snp_prefix) >= 2 and len(ranked) < limit * 2:
            matched_snp_names = [
                sn for sn in by_name.keys() if sn.startswith(snp_prefix) and sn != snp_prefix
            ]
            matched_snp_names.sort(key=lambda s: (len(s), s))
            for sn in matched_snp_names[: limit * 2]:
                for idx in by_name[sn]:
                    sname, clade = snps[idx][0], snps[idx][1]
                    if macro_filter and not clade.upper().startswith(macro_filter):
                        continue
                    disp_snp = sn if sn != sname.upper() else sname
                    add_candidate(
                        3,
                        "Y-DNA",
                        clade,
                        _serialize_ydna_clade(
                            yt,
                            clade,
                            matched_snp=disp_snp,
                            display_id_override=(
                                f"{clade[0]}-{disp_snp}"
                                if clade not in BACKBONE_TRUNKS and clade and clade[0].isalpha()
                                else clade
                            ),
                        ),
                    )
                    if len(ranked) >= limit * 3:
                        break
                if len(ranked) >= limit * 3:
                    break

    if include_mt:
        pt = get_phylotree17_index()
        mt_by_upper: dict[str, dict[str, Any]] = pt["by_name_upper"]

        # 1. Exact mtDNA clade match (e.g. M30, U5b2, H1a)
        if q_up in mt_by_upper:
            node = mt_by_upper[q_up]
            add_candidate(0, "mtDNA", node["name"], _serialize_mtdna_clade(node))

        # 2. Prefix mtDNA clade matches
        prefix_mt: list[dict[str, Any]] = []
        for mup, node in mt_by_upper.items():
            if mup.startswith(q_up) and mup != q_up:
                prefix_mt.append(node)
        prefix_mt.sort(key=lambda n: (len(n["name"]), n["name"]))
        for node in prefix_mt[:limit]:
            add_candidate(2, "mtDNA", node["name"], _serialize_mtdna_clade(node))

        # 3. mtDNA mutation match (e.g. 16223T, 195A) if query starts with digit
        if q_up[0].isdigit() and len(q_up) >= 3:
            for node in pt["clades"]:
                if any(lbl.upper() == q_up for lbl in node.get("own_snp_labels", [])):
                    add_candidate(
                        1,
                        "mtDNA",
                        node["name"],
                        _serialize_mtdna_clade(node, matched_snp=q_up),
                    )
                    if len(ranked) >= limit * 3:
                        break

    ranked.sort(key=lambda item: (item[0], item[1], item[2]))
    results = [item[3] for item in ranked[:limit]]
    return {
        "query": raw_q,
        "total": len(results),
        "results": results,
    }


def get_deep_haplogroup_detail(
    clade_id: str,
    *,
    hap_type: str | None = None,
) -> dict[str, Any] | None:
    """Resolve a single deep Y-DNA or mtDNA clade by ID, Macro-SNP, or SNP name."""
    res = search_deep_haplogroups(clade_id, hap_type=hap_type, limit=5)
    if not res["results"]:
        return None
    q_up = clade_id.strip().upper()
    for item in res["results"]:
        if item["id"].upper() == q_up or item["clade_name"].upper() == q_up:
            return item
    return res["results"][0]
