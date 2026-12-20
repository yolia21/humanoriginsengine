"""Compile data/dna/ystr_corpus.json.gz from all 19,072 real SNP-confirmed public FTDNA haplotypes
(ypredictor/ypredictor.github.io, MIT License) for zero-bias vectorized NumPy k-NN prediction.

Normalizes every kit's subclade label into FTDNA Macro-SNP format (e.g. C-Z5895, C-SK997, G-Z3353,
R-Z93, R-Z2103, J-Z1842, E-L795, L-M357, T-L208, D-M174) and holds out 17 real public kits (A-T)
for out-of-sample testing.
"""
from __future__ import annotations

import gzip
import json
import re
import urllib.request
from pathlib import Path
from typing import Any

CORPUS_URL = "https://raw.githubusercontent.com/ypredictor/ypredictor.github.io/main/corpus.gz"
ROOT_DIR = Path(__file__).resolve().parent.parent
OUT_CORPUS_GZ = ROOT_DIR / "data" / "dna" / "ystr_corpus.json.gz"
HELDOUT_PATH = ROOT_DIR / "data" / "dna" / "ystr_heldout_public_tests.json"

# Positional FTDNA Y-37 token slots (30 space-separated tokens -> 37 markers)
FTDNA_Y37_TOKEN_SLOTS: list[list[str]] = [
    ["DYS393"], ["DYS390"], ["DYS19"], ["DYS391"],
    ["DYS385a", "DYS385b"],
    ["DYS426"], ["DYS388"], ["DYS439"], ["DYS389I"], ["DYS392"], ["DYS389II"],
    ["DYS458"],
    ["DYS459a", "DYS459b"],
    ["DYS455"], ["DYS454"], ["DYS447"], ["DYS437"], ["DYS448"], ["DYS449"],
    ["DYS464a", "DYS464b", "DYS464c", "DYS464d"],
    ["DYS460"], ["Y-GATA-H4"],
    ["YCAIIa", "YCAIIb"],
    ["DYS456"], ["DYS607"], ["DYS576"], ["DYS570"],
    ["CDYa", "CDYb"],
    ["DYS442"], ["DYS438"],
]

# 37 independent scoring markers (uses DYS389B = DYS389II - DYS389I instead of DYS389II)
SCORING_MARKERS: list[str] = [
    "DYS393", "DYS390", "DYS19", "DYS391", "DYS385a", "DYS385b",
    "DYS426", "DYS388", "DYS439", "DYS389I", "DYS392", "DYS389B",
    "DYS458", "DYS459a", "DYS459b", "DYS455", "DYS454", "DYS447",
    "DYS437", "DYS448", "DYS449", "DYS464a", "DYS464b", "DYS464c", "DYS464d",
    "DYS460", "Y-GATA-H4", "YCAIIa", "YCAIIb", "DYS456", "DYS607",
    "DYS576", "DYS570", "CDYa", "CDYb", "DYS442", "DYS438",
]

# Recognizable backbone / major subclade SNPs (deepest matched SNP in kit's path is preferred for clean k-NN voting)
RECOGNIZED_BACKBONE_SNPS: dict[str, list[str]] = {
    "A": ["PH856", "BY1807", "PF294", "M13", "L419"],
    "B": ["V83", "M152", "M150", "M236", "M60"],
    "C": ["SK997", "Z5899", "Z5895", "M356", "M208", "M38", "V222", "P39", "F1918", "F4006", "F3830", "M86", "CTS2657", "CTS10923", "M217", "M216"],
    "D": ["M174"],
    "E": ["M81", "V13", "V22", "V12", "M34", "M123", "L795", "M78", "M2", "V38", "M35", "P2"],
    "G": ["Z3353", "GG265", "BY1124", "CTS11562", "P20", "M285", "M342", "Z6554", "M406", "L140", "P303", "L30", "P15", "M201"],
    "H": ["M82", "M52", "Z19008", "M2867", "P96", "M69"],
    "I": ["Z63", "Z58", "DF29", "M253", "M26", "L621", "P37", "M223", "L596", "L460", "M170"],
    "J": ["L222", "FGC11", "P58", "Z1842", "CTS1460", "M267", "M92", "M67", "Z2227", "L26", "M410", "M241", "M205", "M12", "M172"],
    "L": ["M27", "M357", "M317", "M349", "L595", "M22", "M20"],
    "N": ["L550", "Z1936", "VL29", "B523", "M178", "Tat", "M46", "M231"],
    "O": ["M134", "M122", "M119", "M95", "M268", "M175"],
    "Q": ["M3", "L54", "M378", "L245", "Z780", "M346", "M25", "M242"],
    "R": ["L657", "Z93", "M458", "Z280", "Z282", "M198", "M420", "U106", "L21", "DF27", "U152", "P312", "Z2103", "L23", "M269", "V3714", "SK2153", "F1092", "M124"],
    "T": ["L208", "L131", "L446", "Y6055", "CTS6507", "M70", "M184"],
}

# Map macro+SNP -> Globetrekker anchor_id in data/haplogroups.json
def resolve_anchor_id(macro: str, snps: set[str]) -> str:
    if macro == "R":
        if snps & {"Z93", "Z282", "M458", "Z280", "M420", "M198", "M512", "R1A"}:
            return "R1a"
        if snps & {"M124", "P267", "V3714", "SK2153", "F1092", "R2"}:
            return "R2"
        return "R1b"
    if macro == "C":
        if snps & {"SK997", "Z5899", "Z5895", "M356", "F1370", "M38", "M208"}:
            return "C1b"
        if snps & {"V222", "V20", "M8"}:
            return "C1a"
        return "C2"
    if macro == "G":
        if snps & {"P20", "Z3043"}:
            return "G1a1"
        if snps & {"G1", "CTS11562", "BY1124", "Z3353", "GG265", "M285", "M342"}:
            return "G1"
        return "G2a"
    if macro == "J":
        if snps & {"J1", "M267", "P58", "Z1842", "FGC11", "L222", "CTS1460"}:
            return "J1"
        return "J2"
    if macro == "E":
        if snps & {"M2", "V38"}:
            return "E"
        return "E1b1b"
    if macro == "I":
        if snps & {"M253", "DF29", "Z58", "Z63"}:
            return "I1"
        return "I2"
    if macro == "L":
        if snps & {"M27", "M357", "M22"}:
            return "L1"
        return "L"
    if macro == "H":
        if snps & {"M69", "M82", "M52"}:
            return "H1"
        return "H"
    if macro == "N":
        return "N1"
    if macro == "O":
        if snps & {"M122", "M134"}:
            return "O2"
        return "O"
    return macro


def normalize_to_macro_snp(macro: str, raw_hg: str, path_str: str) -> str:
    """Format kit clade cleanly in FTDNA Macro-SNP format (e.g. C-SK997, R-Z93, G-Z3353, J-Z1842)."""
    path_toks = [t.strip() for t in path_str.split("->") if t.strip()]
    path_up = {t.upper(): t for t in path_toks}

    # Check recognized backbone SNPs in priority order (deepest first)
    for snp in RECOGNIZED_BACKBONE_SNPS.get(macro, []):
        if snp.upper() in path_up:
            return f"{macro}-{snp}"

    # Otherwise extract terminal SNP from raw_hg (e.g. 'R1a->FTH72123' -> 'R-FTH72123')
    if "->" in raw_hg:
        term = raw_hg.split("->")[-1].strip()
    elif "-" in raw_hg:
        term = raw_hg.split("-", 1)[1].strip()
    else:
        term = raw_hg.strip()

    if term and term.upper() != macro:
        return f"{macro}-{term}"
    return macro


def parse_ftdna_positional_y37(raw_str: str) -> list[int]:
    """Parse FTDNA space-separated Y-37 string into a 37-element int vector (0 = missing)."""
    tokens = [t.strip() for t in re.split(r"[\s,;]+", raw_str.strip()) if t.strip()]
    parsed: dict[str, int] = {}
    t_idx = 0
    for slot_names in FTDNA_Y37_TOKEN_SLOTS:
        if t_idx >= len(tokens):
            break
        tok = tokens[t_idx]
        if "-" in tok:
            parts = []
            for p in tok.split("-"):
                try:
                    v = int(round(float(p)))
                    if 1 <= v <= 60:
                        parts.append(v)
                except ValueError:
                    pass
            t_idx += 1
            if not parts:
                continue
            parts.sort()
            if len(slot_names) == 2:
                parsed[slot_names[0]] = parts[0]
                parsed[slot_names[1]] = parts[-1]
            elif len(slot_names) == 4:
                while len(parts) < 4:
                    parts.append(parts[-1])
                for sname, val in zip(slot_names, parts[:4]):
                    parsed[sname] = val
            else:
                parsed[slot_names[0]] = parts[0]
        else:
            for sname in slot_names:
                if t_idx >= len(tokens):
                    break
                try:
                    v = int(round(float(tokens[t_idx])))
                    if 1 <= v <= 60:
                        parsed[sname] = v
                except ValueError:
                    pass
                t_idx += 1

    if "DYS389I" in parsed and "DYS389II" in parsed:
        if parsed["DYS389II"] >= 22:
            parsed["DYS389B"] = parsed["DYS389II"] - parsed["DYS389I"]
        else:
            parsed["DYS389B"] = parsed["DYS389II"]

    return [parsed.get(m, 0) for m in SCORING_MARKERS]


def main() -> None:
    print(f"[download] Fetching {CORPUS_URL}...")
    req = urllib.request.Request(CORPUS_URL, headers={"User-Agent": "HumanOriginsEngine/6E-kNN"})
    raw_gz = urllib.request.urlopen(req, timeout=45).read()
    rows = json.loads(gzip.decompress(raw_gz).decode("utf-8"))["corpus"]
    print(f"[ok] Loaded {len(rows):,} real public FTDNA haplotypes")

    # Load existing 17 held-out kit IDs so we exclude them from the k-NN index (honest out-of-sample test)
    heldout_kits: set[str] = set()
    if HELDOUT_PATH.exists():
        held = json.loads(HELDOUT_PATH.read_text(encoding="utf-8"))
        heldout_kits = {v["kit"] for v in held.values() if v.get("kit")}
        print(f"[split] Excluding {len(heldout_kits)} held-out real test kits from k-NN corpus")

    # Build compact table with interned clade labels to minimize gzipped size
    clade_list: list[str] = []
    clade_to_id: dict[str, int] = {}
    anchor_list: list[str] = []
    anchor_to_id: dict[str, int] = {}
    macro_list: list[str] = []
    macro_to_id: dict[str, int] = {}

    # Packed arrays: [clade_idx, macro_idx, anchor_idx, ...37 marker ints]
    records: list[list[int]] = []

    for r in rows:
        kit_id = r[0]
        if kit_id in heldout_kits:
            continue
        raw_hg = (r[3] or "").strip()
        path_str = (r[4] or "").strip()
        str_raw = (r[2] or "").strip()
        if not raw_hg or not str_raw:
            continue

        macro = raw_hg[0].upper()
        if macro not in RECOGNIZED_BACKBONE_SNPS:
            continue

        vec = parse_ftdna_positional_y37(str_raw)
        if sum(1 for v in vec if v > 0) < 12:
            continue

        snps_in_path = {t.strip().upper() for t in path_str.split("->") if t.strip()}
        snps_in_path.add(raw_hg.split("-")[-1].split(">")[-1].strip().upper())

        macro_snp = normalize_to_macro_snp(macro, raw_hg, path_str)
        # Skip un-subtyped basal R-M207 / R kits lacking R1a, R1b, or R2 confirmation
        if macro == "R" and macro_snp in ("R", "R-M207"):
            continue
        anchor_id = resolve_anchor_id(macro, snps_in_path)

        # Refine macro_group for R1a / R1b / R2 reporting
        macro_group = anchor_id if macro == "R" else macro

        if macro_snp not in clade_to_id:
            clade_to_id[macro_snp] = len(clade_list)
            clade_list.append(macro_snp)
        if anchor_id not in anchor_to_id:
            anchor_to_id[anchor_id] = len(anchor_list)
            anchor_list.append(anchor_id)
        if macro_group not in macro_to_id:
            macro_to_id[macro_group] = len(macro_list)
            macro_list.append(macro_group)

        records.append([clade_to_id[macro_snp], macro_to_id[macro_group], anchor_to_id[anchor_id]] + vec)

    payload = {
        "version": "phase6e-knn-corpus-v1",
        "source": "ypredictor/ypredictor.github.io (MIT License, SNP-confirmed public FTDNA kits)",
        "markers": SCORING_MARKERS,
        "clades": clade_list,
        "macros": macro_list,
        "anchors": anchor_list,
        "records": records,
    }

    OUT_CORPUS_GZ.parent.mkdir(parents=True, exist_ok=True)
    with gzip.open(OUT_CORPUS_GZ, "wt", encoding="utf-8", compresslevel=9) as gz:
        json.dump(payload, gz, separators=(",", ":"), ensure_ascii=False)

    print(
        f"[ok] Wrote {len(records):,} kits across {len(clade_list)} FTDNA Macro-SNP clades "
        f"({OUT_CORPUS_GZ.stat().st_size:,} bytes) to {OUT_CORPUS_GZ}"
    )


if __name__ == "__main__":
    main()
