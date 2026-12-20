"""Compile data/dna/ystr_corpus.json.gz by merging two MIT-licensed global SNP-confirmed Y-STR sources:
1. ypredictor/ypredictor.github.io/corpus.gz (19,050 public FTDNA Y-37+ kits)
2. Shuhua-Group/Y-LineageTracker/LineageTracker/Data/Y_STR_precidtion_panel.csv
   (11,695 peer-reviewed global academic kits across A-T, including C-M356, F, G1, H, L, R2, D, O, M, S)

Deduplicates exact (clade, haplotype) pairs, keeps only SNP-confirmed clades, standardizes all
labels to FTDNA Macro-SNP format (e.g. C-M356, C-SK997, G-M285, H-M82, L-M27, R-M124), and
excludes the 17 held-out real public FTDNA test kits for out-of-sample evaluation.
"""
from __future__ import annotations

import csv
import gzip
import io
import json
import re
import urllib.request
from collections import Counter
from pathlib import Path
from typing import Any

YPREDICTOR_URL = "https://raw.githubusercontent.com/ypredictor/ypredictor.github.io/main/corpus.gz"
LINEAGETRACKER_URL = (
    "https://raw.githubusercontent.com/Shuhua-Group/Y-LineageTracker/master/"
    "LineageTracker/Data/Y_STR_precidtion_panel.csv"
)

ROOT_DIR = Path(__file__).resolve().parent.parent
OUT_CORPUS_GZ = ROOT_DIR / "data" / "dna" / "ystr_corpus.json.gz"
HELDOUT_PATH = ROOT_DIR / "data" / "dna" / "ystr_heldout_public_tests.json"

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

SCORING_MARKERS: list[str] = [
    "DYS393", "DYS390", "DYS19", "DYS391", "DYS385a", "DYS385b",
    "DYS426", "DYS388", "DYS439", "DYS389I", "DYS392", "DYS389B",
    "DYS458", "DYS459a", "DYS459b", "DYS455", "DYS454", "DYS447",
    "DYS437", "DYS448", "DYS449", "DYS464a", "DYS464b", "DYS464c", "DYS464d",
    "DYS460", "Y-GATA-H4", "YCAIIa", "YCAIIb", "DYS456", "DYS607",
    "DYS576", "DYS570", "CDYa", "CDYb", "DYS442", "DYS438",
]

RECOGNIZED_BACKBONE_SNPS: dict[str, list[str]] = {
    "A": ["PH856", "BY1807", "PF294", "M13", "L419", "M31", "M14"],
    "B": ["V83", "M152", "M150", "M112", "M236", "M60"],
    "C": ["SK997", "Z5899", "Z5895", "M356", "M208", "M38", "V222", "M8", "P39", "F1918", "F4006", "F3830", "M86", "CTS2657", "CTS10923", "M217", "M216", "M130"],
    "D": ["M15", "M55", "M174"],
    "E": ["M81", "V13", "V22", "V12", "M34", "M123", "L795", "M78", "M2", "V38", "M35", "P2", "M96"],
    "F": ["M89"],
    "G": ["Z3353", "GG265", "BY1124", "CTS11562", "P20", "M285", "M342", "Z6554", "M406", "L140", "P303", "L30", "P15", "M201"],
    "H": ["M82", "M52", "Z19008", "M2867", "P96", "M69"],
    "I": ["Z63", "Z58", "DF29", "M253", "M26", "L621", "P37", "M223", "L596", "L460", "M170"],
    "J": ["L222", "FGC11", "P58", "Z1842", "CTS1460", "M267", "M92", "M67", "Z2227", "L26", "M410", "M241", "M205", "M12", "M172"],
    "L": ["M27", "M357", "M317", "M349", "L595", "M22", "M20"],
    "M": ["P256", "M4"],
    "N": ["L550", "Z1936", "VL29", "B523", "M178", "Tat", "M46", "M231"],
    "O": ["M134", "M122", "M119", "M95", "M268", "P31", "M175"],
    "Q": ["M3", "L54", "M378", "L245", "Z780", "M346", "M25", "M242"],
    "R": ["L657", "Z93", "M458", "Z280", "Z282", "M198", "M420", "U106", "L21", "DF27", "U152", "P312", "Z2103", "L23", "M269", "V3714", "SK2153", "F1092", "M124"],
    "S": ["B254", "M230"],
    "T": ["L208", "L131", "L446", "Y6055", "CTS6507", "M70", "M184"],
}

# Fallback canonical SNP per macro when academic row lacks explicit SNP
DEFAULT_MACRO_SNP: dict[str, str] = {
    "A": "M13", "B": "M60", "C": "M130", "D": "M174", "E": "M96",
    "F": "M89", "G": "M201", "H": "M69", "I": "M170", "J": "M304",
    "L": "M20", "M": "P256", "N": "M231", "O": "M175", "Q": "M242",
    "R": "M207", "S": "B254", "T": "M70",
}


def resolve_anchor_id(macro: str, snps: set[str], isogg_hg: str = "") -> str:
    hg_up = isogg_hg.upper()
    if macro == "R":
        if hg_up.startswith("R1A") or (snps & {"Z93", "Z282", "M458", "Z280", "M420", "M198", "M512", "R1A"}):
            return "R1a"
        if hg_up.startswith("R2") or (snps & {"M124", "P267", "V3714", "SK2153", "F1092", "R2"}):
            return "R2"
        return "R1b"
    if macro == "C":
        if hg_up.startswith("C1B") or (snps & {"SK997", "Z5899", "Z5895", "M356", "F1370", "M38", "M208"}):
            return "C1b"
        if hg_up.startswith("C1A") or (snps & {"V222", "V20", "M8"}):
            return "C1a"
        return "C2"
    if macro == "G":
        if hg_up.startswith("G1A1") or (snps & {"P20", "Z3043"}):
            return "G1a1"
        if hg_up.startswith("G1") or (snps & {"G1", "CTS11562", "BY1124", "Z3353", "GG265", "M285", "M342"}):
            return "G1"
        return "G2a"
    if macro == "J":
        if hg_up.startswith("J1") or (snps & {"J1", "M267", "P58", "Z1842", "FGC11", "L222", "CTS1460"}):
            return "J1"
        return "J2"
    if macro == "E":
        if hg_up.startswith("E1B1A") or (snps & {"M2", "V38"}):
            return "E"
        return "E1b1b"
    if macro == "I":
        if hg_up.startswith("I1") or (snps & {"M253", "DF29", "Z58", "Z63"}):
            return "I1"
        return "I2"
    if macro == "L":
        if hg_up.startswith("L1A") or (snps & {"M27", "M357", "M22"}):
            return "L1"
        return "L"
    if macro == "H":
        if hg_up.startswith("H1") or (snps & {"M69", "M82", "M52"}):
            return "H1"
        return "H"
    if macro == "N":
        return "N1"
    if macro == "O":
        if hg_up.startswith("O2") or (snps & {"M122", "M134"}):
            return "O2"
        return "O"
    if macro in ("M", "S", "F"):
        return "C1b" if macro in ("M", "S") else "G"
    return macro


def bucket_for_report(macro: str, anchor_id: str, isogg_hg: str = "") -> str:
    if macro == "C":
        return anchor_id  # C1a, C1b, C2
    if macro == "G":
        return "G1" if anchor_id in ("G1", "G1a1") else "G2"
    if macro == "J":
        return anchor_id  # J1, J2
    if macro == "R":
        return anchor_id  # R1a, R1b, R2
    return macro


def normalize_to_macro_snp(macro: str, raw_hg: str, path_str: str) -> str:
    path_toks = [t.strip() for t in path_str.split("->") if t.strip()]
    path_up = {t.upper(): t for t in path_toks}

    for snp in RECOGNIZED_BACKBONE_SNPS.get(macro, []):
        if snp.upper() in path_up:
            return f"{macro}-{snp}"

    if "->" in raw_hg:
        term = raw_hg.split("->")[-1].strip()
    elif "-" in raw_hg:
        term = raw_hg.split("-", 1)[1].strip()
    else:
        term = raw_hg.strip()

    if term and term.upper() != macro:
        return f"{macro}-{term}"
    return f"{macro}-{DEFAULT_MACRO_SNP.get(macro, 'M1')}"


def parse_ftdna_positional_y37(raw_str: str) -> list[int]:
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


def parse_lineagetracker_row(row: dict[str, str]) -> list[int]:
    parsed: dict[str, int] = {}
    col_map = {
        "DYS19": "DYS19", "DYS385a": "DYS385a", "DYS385b": "DYS385b",
        "DYS389I": "DYS389I", "DYS389II": "DYS389II", "DYS390": "DYS390",
        "DYS391": "DYS391", "DYS392": "DYS392", "DYS393": "DYS393",
        "DYS437": "DYS437", "DYS438": "DYS438", "DYS439": "DYS439",
        "DYS448": "DYS448", "DYS456": "DYS456", "DYS458": "DYS458",
        "YGATAH4": "Y-GATA-H4", "DYS570": "DYS570", "DYS576": "DYS576",
    }
    for src_c, dst_m in col_map.items():
        val_s = (row.get(src_c) or "").strip()
        if not val_s:
            continue
        try:
            v = int(round(float(val_s)))
            if 1 <= v <= 60:
                parsed[dst_m] = v
        except ValueError:
            continue

    if "DYS385a" in parsed and "DYS385b" in parsed and parsed["DYS385a"] > parsed["DYS385b"]:
        parsed["DYS385a"], parsed["DYS385b"] = parsed["DYS385b"], parsed["DYS385a"]

    if "DYS389I" in parsed and "DYS389II" in parsed:
        if parsed["DYS389II"] >= 22:
            parsed["DYS389B"] = parsed["DYS389II"] - parsed["DYS389I"]
        else:
            parsed["DYS389B"] = parsed["DYS389II"]

    return [parsed.get(m, 0) for m in SCORING_MARKERS]


def main() -> None:
    heldout_kits: set[str] = set()
    if HELDOUT_PATH.exists():
        held = json.loads(HELDOUT_PATH.read_text(encoding="utf-8"))
        heldout_kits = {v["kit"] for v in held.values() if v.get("kit")}

    clade_list: list[str] = []
    clade_to_id: dict[str, int] = {}
    anchor_list: list[str] = []
    anchor_to_id: dict[str, int] = {}
    macro_list: list[str] = []
    macro_to_id: dict[str, int] = {}

    records: list[list[int]] = []
    seen_dedup: set[tuple[str, tuple[int, ...]]] = set()

    before_counts: Counter[str] = Counter()
    after_counts: Counter[str] = Counter()

    def add_record(macro_snp: str, macro_group: str, anchor_id: str, vec: list[int], bucket: str, is_before: bool) -> None:
        dedup_key = (macro_snp, tuple(vec))
        if dedup_key in seen_dedup:
            return
        seen_dedup.add(dedup_key)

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
        if is_before:
            before_counts[bucket] += 1
        after_counts[bucket] += 1

    # --- Source 1: ypredictor/corpus.gz (Public FTDNA Y-37+ kits) ---
    print(f"[download] Fetching {YPREDICTOR_URL}...")
    req1 = urllib.request.Request(YPREDICTOR_URL, headers={"User-Agent": "HumanOriginsEngine/6E-Global"})
    rows1 = json.loads(gzip.decompress(urllib.request.urlopen(req1, timeout=45).read()).decode("utf-8"))["corpus"]
    for r in rows1:
        if r[0] in heldout_kits:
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
        if macro == "R" and macro_snp in ("R", "R-M207"):
            continue
        anchor_id = resolve_anchor_id(macro, snps_in_path)
        macro_group = anchor_id if macro == "R" else macro
        add_record(macro_snp, macro_group, anchor_id, vec, bucket_for_report(macro, anchor_id), is_before=True)

    # --- Source 2: Shuhua-Group/Y-LineageTracker (Global Peer-Reviewed SNP-Confirmed Kits) ---
    print(f"[download] Fetching {LINEAGETRACKER_URL}...")
    req2 = urllib.request.Request(LINEAGETRACKER_URL, headers={"User-Agent": "HumanOriginsEngine/6E-Global"})
    t2 = urllib.request.urlopen(req2, timeout=45).read().decode("utf-8", errors="ignore")
    added_lt = 0
    for row in csv.DictReader(io.StringIO(t2)):
        isogg_hg = (row.get("Haplogroup") or "").strip()
        raw_snp = (row.get("SNP") or "").strip()
        if not isogg_hg or not raw_snp or raw_snp == "-":
            continue
        macro = isogg_hg[0].upper()
        if macro not in RECOGNIZED_BACKBONE_SNPS:
            continue
        vec = parse_lineagetracker_row(row)
        # Keep academic kits with >= 8 valid markers (captures C1b1a1 M356, F-M89, H-M82, L-M27, R2a-M124, etc.)
        if sum(1 for v in vec if v > 0) < 8:
            continue

        # Clean SNP token (some rows list e.g. "M356" or "M174/Page30" -> take primary SNP)
        primary_snp = re.split(r"[/,;(\s]+", raw_snp)[0].strip()
        if not primary_snp or primary_snp == "-":
            continue
        macro_snp = f"{macro}-{primary_snp}"
        if macro == "R" and macro_snp in ("R", "R-M207", "R-M173"):
            continue
        snps_set = {primary_snp.upper(), isogg_hg.upper()}
        anchor_id = resolve_anchor_id(macro, snps_set, isogg_hg=isogg_hg)
        macro_group = anchor_id if macro == "R" else macro
        prev_len = len(records)
        add_record(macro_snp, macro_group, anchor_id, vec, bucket_for_report(macro, anchor_id, isogg_hg), is_before=False)
        if len(records) > prev_len:
            added_lt += 1

    payload = {
        "version": "phase6e-global-knn-v2",
        "sources": [
            "ypredictor/ypredictor.github.io (MIT License, FTDNA Y-37+ kits)",
            "Shuhua-Group/Y-LineageTracker (MIT License, global academic SNP-confirmed Y-STR panel)",
        ],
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
        f"\n[ok] Merged global corpus: {len(records):,} deduplicated SNP-confirmed kits "
        f"(+{added_lt:,} from Y-LineageTracker) across {len(clade_list)} Macro-SNP clades "
        f"({OUT_CORPUS_GZ.stat().st_size:,} bytes)\n"
    )
    print(f"{'Branch':<8} | {'Before (FTDNA)':>14} | {'After (Global)':>14} | {'Gain':>8}")
    print("-" * 54)
    all_buckets = [
        "A", "B", "C1a", "C1b", "C2", "D", "E", "F", "G1", "G2",
        "H", "I", "J1", "J2", "L", "M", "N", "O", "Q", "R1a", "R1b", "R2", "S", "T",
    ]
    for b in all_buckets:
        b_cnt = before_counts[b]
        a_cnt = after_counts[b]
        print(f"{b:<8} | {b_cnt:14,d} | {a_cnt:14,d} | {a_cnt - b_cnt:+8,d}")


if __name__ == "__main__":
    main()
