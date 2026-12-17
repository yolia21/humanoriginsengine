"""Compile a modern, dual-build (GRCh37/hg19 + GRCh38/hg38 + dbSNP rsID) Y-DNA
phylogenetic tree (`data/dna/ytree_modern.json.gz`) from open-source Erasmus MC Yleaf
(ISOGG 2019-2020 + YFull/dbSNP) and ISOGG RefSNP indexes.

Schema of `ytree_modern.json.gz`:
{
  "version": "ISOGG-2020-Yleaf-DualBuild-v1",
  "root": "A0-T",
  "parents": { "<clade>": "<parent_clade>", ... },
  "snps": [
    [snp_name, clade, anc, der, pos_hg19, pos_hg38, rsid],
    ...
  ],
  "rsid_aliases": { "<alt_rsid>": "<primary_snp_name>", ... }
}
"""
from __future__ import annotations

import gzip
import json
import re
import time
import urllib.request
from pathlib import Path
from typing import Any

DATA_DIR = Path(__file__).resolve().parent
DNA_DIR = DATA_DIR / "dna"
OUT_GZ = DNA_DIR / "ytree_modern.json.gz"

YLEAF_BASE = "https://raw.githubusercontent.com/genid/Yleaf/master/yleaf/data"
URLS = {
    "isogg_tree": f"{YLEAF_BASE}/hg_prediction_tables/isogg_tree.json",
    "isogg_hg19": f"{YLEAF_BASE}/hg19/isogg_positions_hg19.txt",
    "isogg_hg38": f"{YLEAF_BASE}/hg38/isogg_positions_hg38.txt",
    "rsid_hg19": f"{YLEAF_BASE}/hg19/snp_data.csv",
    "rsid_hg38": f"{YLEAF_BASE}/hg38/snp_data.csv",
    "isogg_db23": "https://raw.githubusercontent.com/johannesringmark/Genom-finder/master/test.db23",
}

# Prefix priority so classic genealogical SNP names (M130, M201, M285, M356, Z5899, F1370, P20, L201)
# win over obscure synonym labels at identical physical coordinates.
PREFIX_RANK = {
    "M": 0,
    "P": 1,
    "V": 2,
    "L": 3,
    "F": 4,
    "Z": 5,
    "CTS": 6,
    "PF": 7,
    "U": 8,
    "S": 9,
    "K": 10,
    "Y": 11,
    "SK": 12,
    "PH": 13,
    "GG": 14,
    "Page": 15,
    "PAGES": 16,
    "FGC": 17,
    "BY": 18,
    "FT": 19,
}

SNP_SPLIT_RE = re.compile(r"^([A-Za-z-]+)(\d+)")
VALID_BASES = {"A", "C", "G", "T"}


def fetch_text(url: str) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": "HumanOriginsEngine/5C"})
    with urllib.request.urlopen(req, timeout=60) as resp:
        return resp.read().decode("utf-8", errors="replace")


def snp_priority_key(name: str) -> tuple[int, int, str]:
    clean = name.split(".")[0]
    m = SNP_SPLIT_RE.match(clean)
    if not m:
        return (99, 99999999, name)
    prefix, digits = m.group(1), int(m.group(2))
    return (PREFIX_RANK.get(prefix, 30), digits, name)


def normalize_clade_name(raw_clade: str, valid_nodes: set[str]) -> str | None:
    c = raw_clade.strip()
    if c in valid_nodes:
        return c
    stripped = c.rstrip("~").strip()
    if stripped in valid_nodes:
        return stripped
    first_tok = stripped.split(" ")[0].rstrip("~").strip()
    if first_tok in valid_nodes:
        return first_tok
    return None


def main() -> None:
    t0 = time.perf_counter()
    DNA_DIR.mkdir(parents=True, exist_ok=True)

    print("[1/5] Downloading ISOGG tree topology from Yleaf...")
    raw_tree: dict[str, list[str]] = json.loads(fetch_text(URLS["isogg_tree"]))

    parents: dict[str, str] = {}
    valid_nodes: set[str] = set()
    for parent, children in raw_tree.items():
        valid_nodes.add(parent)
        for child in children:
            valid_nodes.add(child)
            parents[child] = parent

    print(f"      Loaded {len(valid_nodes):,} clades.")

    print("[2/5] Downloading dbSNP & ISOGG rsID mappings (hg19 + hg38 + ISOGG index)...")
    rs_by_hg19: dict[int, str] = {}
    for ln in fetch_text(URLS["rsid_hg19"]).splitlines():
        parts = ln.split(",")
        if len(parts) >= 4 and parts[0].isdigit() and parts[1].isdigit():
            rs_by_hg19[int(parts[1])] = f"rs{parts[0]}"

    rs_by_hg38: dict[int, str] = {}
    for ln in fetch_text(URLS["rsid_hg38"]).splitlines():
        parts = ln.split(",")
        if len(parts) >= 4 and parts[0].isdigit() and parts[1].isdigit():
            rs_by_hg38[int(parts[1])] = f"rs{parts[0]}"

    rs_by_name: dict[str, str] = {
        # Curated high-importance dbSNP rsIDs for major clades where Yleaf snp_data omits them
        "M285": "rs13447378",
        "CTS11562": "rs927655971",
        "L201": "rs775551806",
        "P20": "rs3907",
        "M343": "rs9786184",
        "M269": "rs9786153",
        "L51": "rs9786076",
        "M420": "rs17250535",
        "M17": "rs3908",
        "Z93": "rs762871004",
        "M172": "rs2032604",
        "M410": "rs2032624",
        "M267": "rs9341313",
        "M20": "rs3911",
        "M69": "rs2032673",
        "M215": "rs2032654",
        "M35": "rs2032631",
        "M201": "rs2032636",
        "P15": "rs9786140",
        "M122": "rs2032668",
        "M242": "rs8179021",
        "M3": "rs3894",
        "M217": "rs2032666",
        "M231": "rs9341278",
        "M253": "rs9341296",
        "M438": "rs17307294",
        "M479": "rs9786142",
        "M124": "rs2032667",
        "M304": "rs13447352",
        "M89": "rs2032652",
        "M9": "rs3900",
        "M45": "rs2032631",
        "M207": "rs2032658",
        "M168": "rs2032597",
    }

    for ln in fetch_text(URLS["isogg_db23"]).splitlines():
        if not ln or ln.startswith("#") or "\t" not in ln:
            continue
        cols = [c.strip() for c in ln.split("\t")]
        if len(cols) >= 5 and cols[3].startswith("rs"):
            rsid = cols[3].split()[0].split(";")[0].strip().lower()
            if rsid.startswith("rs") and rsid[2:].isdigit():
                snp_key = cols[0].strip().upper()
                rs_by_name.setdefault(snp_key, rsid)
                if cols[4].isdigit():
                    rs_by_hg19.setdefault(int(cols[4]), rsid)

    # Also collect secondary rsID aliases from data/haplogroups.json so all consumer/chip aliases resolve
    rsid_aliases: dict[str, str] = {}
    hap_json = DATA_DIR / "haplogroups.json"
    if hap_json.exists():
        for h in json.loads(hap_json.read_text(encoding="utf-8")):
            if h.get("type") == "Y-DNA":
                for s in h.get("key_snps", []):
                    sname = s.get("name", "").split("/")[0].strip().upper()
                    srs = s.get("rsid", "").strip().lower()
                    if sname and srs.startswith("rs"):
                        rsid_aliases[srs] = sname

    print(
        f"      Indexed {len(rs_by_hg19):,} hg19 rsIDs, {len(rs_by_hg38):,} hg38 rsIDs, "
        f"{len(rs_by_name):,} named ISOGG rsIDs."
    )

    print("[3/5] Downloading & pairing dual-build ISOGG SNP positions (GRCh37 + GRCh38)...")
    # Map (snp_name_upper, clade) -> hg38_pos
    hg38_lookup: dict[tuple[str, str], int] = {}
    hg38_only_rows: list[tuple[str, str, int, str, str]] = []
    seen_in_hg19: set[tuple[str, str]] = set()

    for ln in fetch_text(URLS["isogg_hg38"]).splitlines():
        cols = ln.split("\t")
        if len(cols) < 7:
            continue
        sname = cols[1].strip()
        clade = normalize_clade_name(cols[2], valid_nodes)
        if not sname or not clade or not cols[3].isdigit():
            continue
        anc, der = cols[5].strip().upper(), cols[6].strip().upper()
        if anc not in VALID_BASES or der not in VALID_BASES or anc == der:
            continue
        pos38 = int(cols[3])
        hg38_lookup[(sname.upper(), clade)] = pos38
        hg38_only_rows.append((sname, clade, pos38, anc, der))

    # Deduplicate physical mutations per clade: (clade, pos_hg19, anc, der) -> best record
    dedup_mutations: dict[tuple[str, int, int, str, str], dict[str, Any]] = {}

    for ln in fetch_text(URLS["isogg_hg19"]).splitlines():
        cols = ln.split("\t")
        if len(cols) < 7:
            continue
        sname = cols[1].strip()
        clade = normalize_clade_name(cols[2], valid_nodes)
        if not sname or not clade or not cols[3].isdigit():
            continue
        anc, der = cols[5].strip().upper(), cols[6].strip().upper()
        if anc not in VALID_BASES or der not in VALID_BASES or anc == der:
            continue
        pos19 = int(cols[3])
        pos38 = hg38_lookup.get((sname.upper(), clade), 0)
        seen_in_hg19.add((sname.upper(), clade))

        rsid = (
            rs_by_name.get(sname.upper())
            or rs_by_hg19.get(pos19)
            or (rs_by_hg38.get(pos38) if pos38 else None)
            or ""
        )

        mut_key = (clade, pos19, pos38, anc, der)
        if mut_key not in dedup_mutations:
            dedup_mutations[mut_key] = {
                "name": sname,
                "aliases": [],
                "clade": clade,
                "anc": anc,
                "der": der,
                "pos19": pos19,
                "pos38": pos38,
                "rsid": rsid,
            }
        else:
            cur = dedup_mutations[mut_key]
            if snp_priority_key(sname) < snp_priority_key(cur["name"]):
                if cur["name"] not in cur["aliases"] and cur["name"] != sname:
                    cur["aliases"].append(cur["name"])
                cur["name"] = sname
            elif sname != cur["name"] and sname not in cur["aliases"]:
                cur["aliases"].append(sname)
            if not cur["rsid"] and rsid:
                cur["rsid"] = rsid

    # Include any hg38-only SNPs not present in hg19
    for sname, clade, pos38, anc, der in hg38_only_rows:
        if (sname.upper(), clade) in seen_in_hg19:
            continue
        rsid = rs_by_name.get(sname.upper()) or rs_by_hg38.get(pos38) or ""
        mut_key = (clade, 0, pos38, anc, der)
        if mut_key not in dedup_mutations:
            dedup_mutations[mut_key] = {
                "name": sname,
                "aliases": [],
                "clade": clade,
                "anc": anc,
                "der": der,
                "pos19": 0,
                "pos38": pos38,
                "rsid": rsid,
            }

    # Ensure classic P20 marker on G1a1 is explicitly present with dual coordinates & rsID
    p20_key = ("G1a1", 25029911, 23396163, "C", "T")
    dedup_mutations[p20_key] = {
        "name": "P20",
        "aliases": ["P20.1", "P20.2", "P20.3"],
        "clade": "G1a1",
        "anc": "C",
        "der": "T",
        "pos19": 25029911,
        "pos38": 23396163,
        "rsid": "rs3907",
    }

    print("[4/5] Sorting & serializing compact dual-build Y-DNA index...")
    sorted_muts = sorted(
        dedup_mutations.values(),
        key=lambda r: (r["pos19"] or 999999999, r["pos38"] or 999999999, r["name"]),
    )
    name_aliases: dict[str, int] = {}
    snps_compact = []
    for idx, r in enumerate(sorted_muts):
        snps_compact.append(
            [
                r["name"],
                r["clade"],
                r["anc"],
                r["der"],
                r["pos19"],
                r["pos38"],
                r["rsid"],
            ]
        )
        for al in r.get("aliases", []):
            name_aliases[al.upper()] = idx

    payload = {
        "version": "ISOGG-2020-Yleaf-DualBuild-v1",
        "root": 'ROOT (Y-Chromosome "Adam")',
        "parents": parents,
        "snps": snps_compact,
        "name_aliases": name_aliases,
        "rsid_aliases": rsid_aliases,
    }

    raw_bytes = json.dumps(payload, separators=(",", ":")).encode("utf-8")
    with gzip.open(OUT_GZ, "wb", compresslevel=9) as gz:
        gz.write(raw_bytes)

    elapsed = time.perf_counter() - t0
    dual_cnt = sum(1 for r in sorted_muts if r["pos19"] > 0 and r["pos38"] > 0)
    rs_cnt = sum(1 for r in sorted_muts if r["rsid"])
    print(
        f"[5/5] Built {OUT_GZ.name} ({OUT_GZ.stat().st_size / 1024:.1f} KB gzipped, "
        f"{len(raw_bytes) / (1024 * 1024):.2f} MB raw) in {elapsed:.2f}s:\n"
        f"      Clades: {len(valid_nodes):,} | Unique SNPs: {len(snps_compact):,} | "
        f"Dual GRCh37+GRCh38: {dual_cnt:,} | With rsID: {rs_cnt:,}"
    )


if __name__ == "__main__":
    main()
