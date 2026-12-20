"""Build data/dna/ystr_subclades.json from real empirical public FTDNA Y-STR haplotypes
(ypredictor/ypredictor.github.io MIT-licensed corpus, 19,072 SNP-confirmed kits across A-T).

Computes true empirical allele frequency distributions, means, modals, and standard deviations
for every Y-37 marker (using independent DYS389B = DYS389II - DYS389I).
"""
from __future__ import annotations

import gzip
import json
import math
import re
import urllib.request
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

CORPUS_URL = "https://raw.githubusercontent.com/ypredictor/ypredictor.github.io/main/corpus.gz"
ROOT_DIR = Path(__file__).resolve().parent.parent
OUT_PATH = ROOT_DIR / "data" / "dna" / "ystr_subclades.json"

# Positional FTDNA Y-37 token slots (31 space-separated tokens expand to 37 markers):
# Hyphenated multi-copy tokens map strictly to their own slots so extra copies (e.g. 8-8-8) never shift later markers!
FTDNA_Y37_TOKEN_SLOTS: list[list[str]] = [
    ["DYS393"],
    ["DYS390"],
    ["DYS19"],
    ["DYS391"],
    ["DYS385a", "DYS385b"],
    ["DYS426"],
    ["DYS388"],
    ["DYS439"],
    ["DYS389I"],
    ["DYS392"],
    ["DYS389II"],
    ["DYS458"],
    ["DYS459a", "DYS459b"],
    ["DYS455"],
    ["DYS454"],
    ["DYS447"],
    ["DYS437"],
    ["DYS448"],
    ["DYS449"],
    ["DYS464a", "DYS464b", "DYS464c", "DYS464d"],
    ["DYS460"],
    ["Y-GATA-H4"],
    ["YCAIIa", "YCAIIb"],
    ["DYS456"],
    ["DYS607"],
    ["DYS576"],
    ["DYS570"],
    ["CDYa", "CDYb"],
    ["DYS442"],
    ["DYS438"],
]

SCORING_MARKERS: list[str] = [
    "DYS393", "DYS390", "DYS19", "DYS391", "DYS385a", "DYS385b",
    "DYS426", "DYS388", "DYS439", "DYS389I", "DYS392", "DYS389B",
    "DYS458", "DYS459a", "DYS459b", "DYS455", "DYS454", "DYS447",
    "DYS437", "DYS448", "DYS449", "DYS464a", "DYS464b", "DYS464c", "DYS464d",
    "DYS460", "Y-GATA-H4", "YCAIIa", "YCAIIb", "DYS456", "DYS607",
    "DYS576", "DYS570", "CDYa", "CDYb", "DYS442", "DYS438",
]

# Floor sigma per marker based on empirical mutation rates (prevents zero-variance overfitting on small N)
MARKER_MIN_SIGMA: dict[str, float] = {
    "DYS426": 0.25, "DYS454": 0.28, "DYS455": 0.30, "DYS438": 0.32,
    "DYS392": 0.36, "DYS388": 0.38, "DYS437": 0.42, "DYS448": 0.45,
    "DYS391": 0.48, "DYS393": 0.50, "YCAIIa": 0.55, "YCAIIb": 0.55,
    "DYS389I": 0.55, "DYS459a": 0.55, "DYS459b": 0.55, "DYS19": 0.58,
    "DYS390": 0.60, "Y-GATA-H4": 0.62, "DYS389B": 0.65, "DYS447": 0.70,
    "DYS460": 0.70, "DYS442": 0.72, "DYS385a": 0.80, "DYS385b": 0.85,
    "DYS439": 0.85, "DYS456": 0.90, "DYS607": 0.90,
    "DYS464a": 0.95, "DYS464b": 0.95, "DYS464c": 0.95, "DYS464d": 0.95,
    "DYS458": 1.05, "DYS576": 1.25, "DYS570": 1.25, "DYS449": 1.30,
    "CDYa": 1.45, "CDYb": 1.45,
}

# Real SNP-defined subclade specifications:
# (display_name, macro, anchor_id, ytree_clade, path_match_fn_spec, upstream_lineage)
# Each rule matches real SNP-confirmed kits in corpus.gz!
CLADE_SPECS: list[dict[str, Any]] = [
    # --- A ---
    {"clade": "A1b1b2b (A-M13 / PH856)", "macro": "A", "anchor_id": "A", "ytree_clade": "A1b1b2b", "macro_req": "A", "any_snps": ["PH856"]},
    {"clade": "A1b1b2b (A-M13 / BY1807)", "macro": "A", "anchor_id": "A", "ytree_clade": "A1b1b2b", "macro_req": "A", "any_snps": ["BY1807"]},
    {"clade": "A1b1b2b (A-M13 Other)", "macro": "A", "anchor_id": "A", "ytree_clade": "A1b1b2b", "macro_req": "A", "any_snps": ["M13", "L419"], "exclude_snps": ["PH856", "BY1807"]},
    # --- B ---
    {"clade": "B2a (B-M150)", "macro": "B", "anchor_id": "B", "ytree_clade": "B2a", "macro_req": "B", "any_snps": ["M150", "M152"]},
    {"clade": "B (B-V83 / B2b)", "macro": "B", "anchor_id": "B", "ytree_clade": "B2b", "macro_req": "B", "any_snps": ["V83", "M236", "PF4284"], "exclude_snps": ["M150"]},
    # --- C (C1a2, C1b1a1, C1b2a, C2a, C2b) ---
    {"clade": "C1a2 (C-V222 / European Paleolithic)", "macro": "C", "anchor_id": "C1a", "ytree_clade": "C1a2", "macro_req": "C", "any_snps": ["V222"]},
    {"clade": "C1b1a1 (C-M356 / Z5895)", "macro": "C", "anchor_id": "C1b", "ytree_clade": "C1b1a1a", "macro_req": "C", "any_snps": ["Z5895", "SK997", "M356", "Z5899", "F1370"], "upstream_lineage": ["C", "C1", "C1b", "C1b1a1 (C-M356)", "C-Z5899"]},
    {"clade": "C1b2a (C-M38 / M208 Oceania)", "macro": "C", "anchor_id": "C1b", "ytree_clade": "C1b2a", "macro_req": "C", "any_snps": ["M38", "M208"]},
    {"clade": "C2a (C-F4006 / F1918 Steppe)", "macro": "C", "anchor_id": "C2", "ytree_clade": "C2a", "macro_req": "C", "any_snps": ["F4006", "F1918"]},
    {"clade": "C2a (C-F3830 / M86 Mongolia & Siberia)", "macro": "C", "anchor_id": "C2", "ytree_clade": "C2a", "macro_req": "C", "any_snps": ["F3830", "M86"]},
    {"clade": "C2a1a1 (C-P39 / North America)", "macro": "C", "anchor_id": "C2", "ytree_clade": "C2a1a1", "macro_req": "C", "any_snps": ["P39"]},
    {"clade": "C2b (C-CTS2657 / CTS10923 East Asia)", "macro": "C", "anchor_id": "C2", "ytree_clade": "C2b", "macro_req": "C", "any_snps": ["CTS2657", "CTS10923"]},
    {"clade": "C2 (C-M217 Other)", "macro": "C", "anchor_id": "C2", "ytree_clade": "C2", "macro_req": "C", "any_snps": ["M217"], "exclude_snps": ["F4006", "F1918", "F3830", "M86", "P39", "CTS2657", "CTS10923"]},
    # --- D ---
    {"clade": "D1a (D-M174)", "macro": "D", "anchor_id": "D", "ytree_clade": "D1a", "macro_req": "D", "any_snps": ["M174"]},
    # --- E ---
    {"clade": "E1b1a (E-M2 / V38)", "macro": "E", "anchor_id": "E", "ytree_clade": "E1b1a", "macro_req": "E", "any_snps": ["M2", "V38"]},
    {"clade": "E1b1b-M81 (Maghreb)", "macro": "E", "anchor_id": "E1b1b", "ytree_clade": "E1b1b1b1a", "macro_req": "E", "any_snps": ["M81"]},
    {"clade": "E1b1b-V13 (Balkans / Europe)", "macro": "E", "anchor_id": "E1b1b", "ytree_clade": "E1b1b1a1b1a", "macro_req": "E", "any_snps": ["V13"]},
    {"clade": "E1b1b-V22 (Mediterranean / Egypt)", "macro": "E", "anchor_id": "E1b1b", "ytree_clade": "E1b1b1a1b2", "macro_req": "E", "any_snps": ["V22"]},
    {"clade": "E1b1b-M123 / M34 (Levant)", "macro": "E", "anchor_id": "E1b1b", "ytree_clade": "E1b1b1b2a1", "macro_req": "E", "any_snps": ["M123", "M34"]},
    {"clade": "E1b1b-L795 (Caucasus / West Asia)", "macro": "E", "anchor_id": "E1b1b", "ytree_clade": "E1b1b1", "macro_req": "E", "any_snps": ["L795"]},
    {"clade": "E1b1b-M35 (Other)", "macro": "E", "anchor_id": "E1b1b", "ytree_clade": "E1b1b1", "macro_req": "E", "any_snps": ["M35"], "exclude_snps": ["M81", "V13", "V22", "M123", "M34", "L795"]},
    # --- G (G1 subclades + G2a subclades) ---
    {"clade": "G1a (G-Z3353 / Kazakh & Steppe)", "macro": "G", "anchor_id": "G1", "ytree_clade": "G1a", "macro_req": "G", "any_snps": ["Z3353"]},
    {"clade": "G1a (G-GG265 / BY1124 West Asia)", "macro": "G", "anchor_id": "G1", "ytree_clade": "G1a", "macro_req": "G", "any_snps": ["GG265"]},
    {"clade": "G1 (G-CTS11562 / M285 Other)", "macro": "G", "anchor_id": "G1", "ytree_clade": "G1", "macro_req": "G", "any_snps": ["G1", "CTS11562", "M285", "M342", "BY1124"], "exclude_snps": ["Z3353", "GG265"]},
    {"clade": "G2a1 (G-FGC7535 / Caucasus)", "macro": "G", "anchor_id": "G2a", "ytree_clade": "G2a1", "macro_req": "G", "any_snps": ["G2a1", "Z6554"]},
    {"clade": "G2a2b1 (G-M406 / Anatolia)", "macro": "G", "anchor_id": "G2a", "ytree_clade": "G2a2b1", "macro_req": "G", "any_snps": ["M406"]},
    {"clade": "G2a2b2a (G-P303 / L140 Europe)", "macro": "G", "anchor_id": "G2a", "ytree_clade": "G2a2b2a", "macro_req": "G", "any_snps": ["P303", "L140"]},
    {"clade": "G2a (G-P15 / L30 Other)", "macro": "G", "anchor_id": "G2a", "ytree_clade": "G2a", "macro_req": "G", "any_snps": ["P15", "L30"], "exclude_snps": ["G2a1", "Z6554", "M406", "P303", "L140"]},
    # --- H ---
    {"clade": "H1a1 (H-M82 / South Asia)", "macro": "H", "anchor_id": "H1", "ytree_clade": "H1a1", "macro_req": "H", "any_snps": ["M82"]},
    {"clade": "H1a (H-M52 / Z19008)", "macro": "H", "anchor_id": "H1", "ytree_clade": "H1a", "macro_req": "H", "any_snps": ["M52", "Z19008", "M69"], "exclude_snps": ["M82"]},
    {"clade": "H2 (H-P96 / M2867 Europe)", "macro": "H", "anchor_id": "H", "ytree_clade": "H2", "macro_req": "H", "any_snps": ["M2867", "P96"]},
    # --- I ---
    {"clade": "I1 (I-M253 / DF29 Nordic)", "macro": "I", "anchor_id": "I1", "ytree_clade": "I1", "macro_req": "I", "any_snps": ["M253", "DF29"]},
    {"clade": "I2a1 (I-P37 / Dinaric & Slavic)", "macro": "I", "anchor_id": "I2", "ytree_clade": "I2a1", "macro_req": "I", "any_snps": ["P37"]},
    {"clade": "I2a2a (I-M223 / West Europe)", "macro": "I", "anchor_id": "I2", "ytree_clade": "I2a2a", "macro_req": "I", "any_snps": ["M223"]},
    {"clade": "I2 (I-L596 / Other)", "macro": "I", "anchor_id": "I2", "ytree_clade": "I2", "macro_req": "I", "any_snps": ["L596", "L460"], "exclude_snps": ["P37", "M223"]},
    # --- J1 ---
    {"clade": "J1-Z1842 (Caucasus / Anatolia)", "macro": "J", "anchor_id": "J1", "ytree_clade": "J1a2a1a2", "macro_req": "J", "any_snps": ["Z1842"]},
    {"clade": "J1-P58 / FGC11 / L222 (Arabia & Levant)", "macro": "J", "anchor_id": "J1", "ytree_clade": "J1a2b", "macro_req": "J", "any_snps": ["P58", "FGC11", "L222", "ZS241", "YSC0000076"]},
    {"clade": "J1 (J-M267 Other)", "macro": "J", "anchor_id": "J1", "ytree_clade": "J1", "macro_req": "J", "any_snps": ["J1", "M267"], "exclude_snps": ["Z1842", "P58", "FGC11", "L222", "ZS241"]},
    # --- J2 ---
    {"clade": "J2a-M67 (Caucasus & Mediterranean)", "macro": "J", "anchor_id": "J2", "ytree_clade": "J2a1b", "macro_req": "J", "any_snps": ["M67"], "exclude_snps": ["M92"]},
    {"clade": "J2a-M92 (Aegean & Italy)", "macro": "J", "anchor_id": "J2", "ytree_clade": "J2a1b1", "macro_req": "J", "any_snps": ["M92"]},
    {"clade": "J2a-Z2227 / L26 (Fertile Crescent & Iran)", "macro": "J", "anchor_id": "J2", "ytree_clade": "J2a1", "macro_req": "J", "any_snps": ["Z2227", "L26"], "exclude_snps": ["M67", "M92"]},
    {"clade": "J2a (J-M410 Other)", "macro": "J", "anchor_id": "J2", "ytree_clade": "J2a", "macro_req": "J", "any_snps": ["M410"], "exclude_snps": ["M67", "M92", "Z2227", "L26"]},
    {"clade": "J2b2a (J-M241 / Balkans & South Asia)", "macro": "J", "anchor_id": "J2", "ytree_clade": "J2b2a", "macro_req": "J", "any_snps": ["M241"]},
    # --- L ---
    {"clade": "L1a1 (L-M27 / South India & Gujarat)", "macro": "L", "anchor_id": "L1", "ytree_clade": "L1a1", "macro_req": "L", "any_snps": ["M27"]},
    {"clade": "L1a2 (L-M357 / Indus & Punjab)", "macro": "L", "anchor_id": "L1", "ytree_clade": "L1a2", "macro_req": "L", "any_snps": ["M357"]},
    {"clade": "L1b (L-M317 / M349 Caucasus & West Asia)", "macro": "L", "anchor_id": "L", "ytree_clade": "L1b", "macro_req": "L", "any_snps": ["M317", "M349"]},
    {"clade": "L-L595 (Mediterranean / Basal L)", "macro": "L", "anchor_id": "L", "ytree_clade": "L", "macro_req": "L", "any_snps": ["L595"]},
    # --- N ---
    {"clade": "N1a1-L550 (Baltic / Scandinavian)", "macro": "N", "anchor_id": "N1", "ytree_clade": "N1a1a1a1a", "macro_req": "N", "any_snps": ["L550"]},
    {"clade": "N1a1 (N-Tat / M178 Uralic & Siberian)", "macro": "N", "anchor_id": "N1", "ytree_clade": "N1a1", "macro_req": "N", "any_snps": ["Tat", "M178"], "exclude_snps": ["L550"]},
    # --- O ---
    {"clade": "O1a (O-M119 / Austronesian)", "macro": "O", "anchor_id": "O", "ytree_clade": "O1a", "macro_req": "O", "any_snps": ["M119"]},
    {"clade": "O1b (O-M268 / M95 SE Asia)", "macro": "O", "anchor_id": "O", "ytree_clade": "O1b", "macro_req": "O", "any_snps": ["M268", "M95"]},
    {"clade": "O2a2b1 (O-M134 / Sino-Tibetan)", "macro": "O", "anchor_id": "O2", "ytree_clade": "O2a2b1", "macro_req": "O", "any_snps": ["M134"]},
    {"clade": "O2 (O-M122 / East Asia)", "macro": "O", "anchor_id": "O2", "ytree_clade": "O2", "macro_req": "O", "any_snps": ["M122"], "exclude_snps": ["M134"]},
    # --- Q ---
    {"clade": "Q1b1a1a (Q-M3 / Indigenous Americas)", "macro": "Q", "anchor_id": "Q", "ytree_clade": "Q1b1a1a", "macro_req": "Q", "any_snps": ["M3"]},
    {"clade": "Q1b1a (Q-L54 / Beringia & Siberia)", "macro": "Q", "anchor_id": "Q", "ytree_clade": "Q1b1a", "macro_req": "Q", "any_snps": ["L54"], "exclude_snps": ["M3"]},
    {"clade": "Q1b2 (Q-M378 / L245 West & South Asia)", "macro": "Q", "anchor_id": "Q", "ytree_clade": "Q1b2", "macro_req": "Q", "any_snps": ["M378", "L245"]},
    {"clade": "Q (Q-M346 Other)", "macro": "Q", "anchor_id": "Q", "ytree_clade": "Q1b", "macro_req": "Q", "any_snps": ["M346"], "exclude_snps": ["M3", "L54", "M378", "L245"]},
    # --- R1a ---
    {"clade": "R1a-Z93 (Indo-Iranian / South Asia)", "macro": "R1a", "anchor_id": "R1a", "ytree_clade": "R1a1a1b2", "macro_req": "R", "any_snps": ["Z93"]},
    {"clade": "R1a-M458 (Central Slavic)", "macro": "R1a", "anchor_id": "R1a", "ytree_clade": "R1a1a1b1a1", "macro_req": "R", "any_snps": ["M458"]},
    {"clade": "R1a-Z280 (Balto-Slavic)", "macro": "R1a", "anchor_id": "R1a", "ytree_clade": "R1a1a1b1a2", "macro_req": "R", "any_snps": ["Z280"]},
    {"clade": "R1a-Z282 (East/Central Europe Other)", "macro": "R1a", "anchor_id": "R1a", "ytree_clade": "R1a1a1b1", "macro_req": "R", "any_snps": ["Z282", "R1a", "M420", "M198", "M512"], "exclude_snps": ["Z93", "M458", "Z280"]},
    # --- R1b ---
    {"clade": "R1b-U106 (Germanic / North Sea)", "macro": "R1b", "anchor_id": "R1b", "ytree_clade": "R1b1a1b1a1a1", "macro_req": "R", "any_snps": ["U106"]},
    {"clade": "R1b-L21 (Atlantic Celtic / British Isles)", "macro": "R1b", "anchor_id": "R1b", "ytree_clade": "R1b1a1b1a1a2c", "macro_req": "R", "any_snps": ["L21"]},
    {"clade": "R1b-DF27 (Iberia / Gascony)", "macro": "R1b", "anchor_id": "R1b", "ytree_clade": "R1b1a1b1a1a2a", "macro_req": "R", "any_snps": ["DF27"]},
    {"clade": "R1b-U152 (Italo-Celtic / Alpine)", "macro": "R1b", "anchor_id": "R1b", "ytree_clade": "R1b1a1b1a1a2b", "macro_req": "R", "any_snps": ["U152"]},
    {"clade": "R1b-Z2103 (Yamnaya / Eastern R1b)", "macro": "R1b", "anchor_id": "R1b", "ytree_clade": "R1b1a1b1b", "macro_req": "R", "any_snps": ["Z2103"]},
    {"clade": "R1b-M269 / P312 (Western Europe Other)", "macro": "R1b", "anchor_id": "R1b", "ytree_clade": "R1b1a1b", "macro_req": "R", "any_snps": ["M269", "P312"], "exclude_snps": ["U106", "L21", "DF27", "U152", "Z2103"]},
    # --- R2 ---
    {"clade": "R2a (R-V3714 / SK2153 South Asia)", "macro": "R2", "anchor_id": "R2", "ytree_clade": "R2a", "macro_req": "R", "any_snps": ["V3714", "SK2153"]},
    {"clade": "R2a (R-M124 / F1092 Other)", "macro": "R2", "anchor_id": "R2", "ytree_clade": "R2a", "macro_req": "R", "any_snps": ["M124", "F1092"], "exclude_snps": ["V3714", "SK2153"]},
    # --- T ---
    {"clade": "T1a1a (T-L208 / Horn of Africa & Arabia)", "macro": "T", "anchor_id": "T", "ytree_clade": "T1a1a", "macro_req": "T", "any_snps": ["L208"]},
    {"clade": "T1a2 (T-L131 / Mediterranean & Europe)", "macro": "T", "anchor_id": "T", "ytree_clade": "T1a2", "macro_req": "T", "any_snps": ["L131"]},
    {"clade": "T1a1 (T-L446 / Y6055 West Asia)", "macro": "T", "anchor_id": "T", "ytree_clade": "T1a1", "macro_req": "T", "any_snps": ["L446", "Y6055"]},
    {"clade": "T1a (T-M70 Other)", "macro": "T", "anchor_id": "T", "ytree_clade": "T1a", "macro_req": "T", "any_snps": ["M70"], "exclude_snps": ["L208", "L131", "L446", "Y6055"]},
]


def parse_ftdna_positional_y37(raw_str: str) -> dict[str, int]:
    """Parse FTDNA space-separated Y-37 string respecting exact multi-copy token slots."""
    tokens = [t.strip() for t in re.split(r"[\s,;]+", raw_str.strip()) if t.strip()]
    parsed: dict[str, int] = {}
    t_idx = 0
    for slot_names in FTDNA_Y37_TOKEN_SLOTS:
        if t_idx >= len(tokens):
            break
        tok = tokens[t_idx]
        if "-" in tok:
            # Hyphenated multi-copy token (e.g. "11-14" or "8-8-8" or "15-15-17-17")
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
                # Pad or trim to 4 sorted copies
                while len(parts) < 4:
                    parts.append(parts[-1])
                for sname, val in zip(slot_names, parts[:4]):
                    parsed[sname] = val
            else:
                parsed[slot_names[0]] = parts[0]
        else:
            # Space-separated individual values for each slot in slot_names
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
            parsed["DYS389II"] = parsed["DYS389I"] + parsed["DYS389B"]
    return parsed


def main() -> None:
    print(f"[download] Fetching {CORPUS_URL}...")
    req = urllib.request.Request(CORPUS_URL, headers={"User-Agent": "HumanOriginsEngine/6E"})
    raw_gz = urllib.request.urlopen(req, timeout=45).read()
    rows = json.loads(gzip.decompress(raw_gz).decode("utf-8"))["corpus"]
    print(f"[ok] Loaded {len(rows):,} real public FTDNA haplotypes")

    # Pre-parse all rows with >= 12 valid markers
    parsed_rows: list[dict[str, Any]] = []
    for r in rows:
        hg = (r[3] or "").strip()
        path = (r[4] or "").strip()
        str_raw = (r[2] or "").strip()
        if not hg or not str_raw:
            continue
        macro = hg[0].upper()
        snps_in_path = {t.strip().upper() for t in path.split("->") if t.strip()}
        snps_in_path.add(hg.split("-")[-1].split(">")[-1].strip().upper())
        vals = parse_ftdna_positional_y37(str_raw)
        if len(vals) < 12:
            continue
        parsed_rows.append({
            "kit": r[0],
            "hg": hg,
            "path": path,
            "macro": macro,
            "snps": snps_in_path,
            "raw_str": str_raw,
            "vals": vals,
        })

    # Hold out 1 real unedited haplotype per macro-branch (deterministic index) for out-of-sample testing
    held_out_kits: set[str] = set()
    held_out_samples: dict[str, dict[str, Any]] = {}
    for row in parsed_rows:
        m = row["macro"]
        # Require full Y-37 (37 markers) for held-out test cases
        if len(row["vals"]) < 36:
            continue
        key = m
        if m == "R":
            if "R1A" in row["snps"] or "Z93" in row["snps"] or "Z282" in row["snps"]:
                key = "R1a"
            elif "M269" in row["snps"] or "R1B" in row["snps"]:
                key = "R1b"
            elif "M124" in row["snps"]:
                key = "R2"
            else:
                continue
        if key not in held_out_samples and row["kit"] not in held_out_kits:
            # Skip C1b tiny-N rows from holdout so C1b training keeps them; prefer main B2a-M150 branch for B
            if key == "C" and ("Z5895" in row["snps"] or "SK997" in row["snps"]):
                continue
            if key == "B" and "M150" not in row["snps"]:
                continue
            held_out_kits.add(row["kit"])
            held_out_samples[key] = {
                "kit": row["kit"],
                "hg": row["hg"],
                "path": row["path"],
                "macro": key,
                "raw_str": row["raw_str"],
            }

    train_rows = [r for r in parsed_rows if r["kit"] not in held_out_kits]
    print(f"[split] Train kits: {len(train_rows):,} | Held-out real test kits: {len(held_out_samples)}")

    compiled_subclades: list[dict[str, Any]] = []
    for spec in CLADE_SPECS:
        m_req = spec["macro_req"]
        any_snps = {s.upper() for s in spec.get("any_snps", [])}
        exc_snps = {s.upper() for s in spec.get("exclude_snps", [])}

        matched = []
        for r in train_rows:
            if r["macro"] != m_req:
                continue
            if any_snps and not (r["snps"] & any_snps):
                continue
            if exc_snps and (r["snps"] & exc_snps):
                continue
            matched.append(r)

        if not matched:
            print(f"  [warn] 0 matched kits for {spec['clade']} — skipping")
            continue

        # Compute empirical allele frequencies, mean, std, and modal per marker
        marker_freqs: dict[str, dict[str, float]] = {}
        marker_mean: dict[str, float] = {}
        marker_std: dict[str, float] = {}
        marker_modal: dict[str, int] = {}

        for m in SCORING_MARKERS:
            obs_list = [r["vals"][m] for r in matched if m in r["vals"]]
            if not obs_list:
                continue
            n_obs = len(obs_list)
            counts = Counter(obs_list)
            marker_freqs[m] = {
                str(k): round(v / n_obs, 4)
                for k, v in sorted(counts.items(), key=lambda kv: -kv[1])[:8]
            }
            mean_v = sum(obs_list) / n_obs
            var_v = sum((x - mean_v) ** 2 for x in obs_list) / max(n_obs - 1, 1)
            std_v = max(math.sqrt(var_v), MARKER_MIN_SIGMA.get(m, 0.75))
            marker_mean[m] = round(mean_v, 3)
            marker_std[m] = round(std_v, 3)
            marker_modal[m] = counts.most_common(1)[0][0]

        entry_obj: dict[str, Any] = {
            "clade": spec["clade"],
            "macro": spec["macro"],
            "anchor_id": spec["anchor_id"],
            "ytree_clade": spec["ytree_clade"],
            "sample_size": len(matched),
            "modal": marker_modal,
            "mean": marker_mean,
            "std": marker_std,
            "freqs": marker_freqs,
        }
        if spec.get("upstream_lineage"):
            entry_obj["upstream_lineage"] = spec["upstream_lineage"]
        compiled_subclades.append(entry_obj)

    payload = {
        "version": "phase6e-empirical-ftdna-v1",
        "source": "ypredictor/ypredictor.github.io (MIT License, 19,072 SNP-confirmed public FTDNA haplotypes)",
        "scoring_markers": SCORING_MARKERS,
        "marker_min_sigma": MARKER_MIN_SIGMA,
        "subclades": compiled_subclades,
    }
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_PATH.write_text(json.dumps(payload, separators=(",", ":"), ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"[ok] Wrote {len(compiled_subclades)} empirical subclades ({OUT_PATH.stat().st_size:,} bytes) to {OUT_PATH}")
    print("\nIncluded C* clades:")
    for c in compiled_subclades:
        if c["macro"] == "C":
            print(f"  - {c['clade']} (n={c['sample_size']})")
    print("Included G* clades:")
    for c in compiled_subclades:
        if c["macro"] == "G":
            print(f"  - {c['clade']} (n={c['sample_size']})")

    # Save held-out real test cases to a tiny reference JSON for test_phase6e.py
    test_out = ROOT_DIR / "data" / "dna" / "ystr_heldout_public_tests.json"
    test_out.write_text(json.dumps(held_out_samples, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"[ok] Saved {len(held_out_samples)} real held-out public FTDNA test kits to {test_out}:")
    for k, v in sorted(held_out_samples.items()):
        print(f"  {k:<4} | {v['kit']:<10} | {v['hg']:<16} | {v['path'][:55]}")


if __name__ == "__main__":
    main()
