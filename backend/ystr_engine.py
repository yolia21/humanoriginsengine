"""Y-STR Haplogroup Predictor & FTDNA-Style Pairwise Genetic Distance Engine (Phase 6D)."""
from __future__ import annotations

import math
import re
from typing import Any

from dna_engine import get_haplogroup_by_id, resolve_macro_haplogroup

# Standard FTDNA Y-37 / Y-67 / Y-111 panel order (first 37 markers cover Y-12, Y-25, Y-37)
FTDNA_Y37_ORDER: list[str] = [
    # Y-12 (1..12)
    "DYS393", "DYS390", "DYS19", "DYS391", "DYS385a", "DYS385b",
    "DYS426", "DYS388", "DYS439", "DYS389I", "DYS392", "DYS389II",
    # Y-25 (13..25)
    "DYS458", "DYS459a", "DYS459b", "DYS455", "DYS454", "DYS447",
    "DYS437", "DYS448", "DYS449", "DYS464a", "DYS464b", "DYS464c", "DYS464d",
    # Y-37 (26..37)
    "DYS460", "Y-GATA-H4", "YCAIIa", "YCAIIb", "DYS456", "DYS607",
    "DYS576", "DYS570", "CDYa", "CDYb", "DYS442", "DYS438",
]

# Extended Y-67 markers (38..67) for pairwise GD comparison
FTDNA_Y67_EXTRA: list[str] = [
    "DYS531", "DYS578", "DYF395S1a", "DYF395S1b", "DYS590", "DYS537",
    "DYS641", "DYS472", "DYF406S1", "DYS511", "DYS425", "DYS413a", "DYS413b",
    "DYS557", "DYS594", "DYS436", "DYS490", "DYS534", "DYS450", "DYS444",
    "DYS481", "DYS520", "DYS446", "DYS617", "DYS568", "DYS487", "DYS572",
    "DYS640", "DYS492", "DYS565",
]

FTDNA_FULL_ORDER: list[str] = FTDNA_Y37_ORDER + FTDNA_Y67_EXTRA

# Multi-copy marker groups (FTDNA infinite-alleles / step-capped GD rules)
MULTICOPY_PREFIXES: dict[str, list[str]] = {
    "DYS385": ["DYS385a", "DYS385b"],
    "DYS459": ["DYS459a", "DYS459b"],
    "DYS464": ["DYS464a", "DYS464b", "DYS464c", "DYS464d"],
    "YCAII": ["YCAIIa", "YCAIIb"],
    "CDY": ["CDYa", "CDYb"],
    "DYF395S1": ["DYF395S1a", "DYF395S1b"],
    "DYS413": ["DYS413a", "DYS413b"],
}

MULTICOPY_MEMBER_SET: set[str] = {
    m for members in MULTICOPY_PREFIXES.values() for m in members
}

# Canonical marker alias map (normalized uppercase -> canonical name)
MARKER_ALIASES: dict[str, str] = {
    "DYS394": "DYS19",
    "GATAH4": "Y-GATA-H4",
    "YGATAH4": "Y-GATA-H4",
    "Y-GATA-H4": "Y-GATA-H4",
    "DYS389-1": "DYS389I",
    "DYS389-2": "DYS389II",
    "DYS3891": "DYS389I",
    "DYS3892": "DYS389II",
    "DYS389I": "DYS389I",
    "DYS389II": "DYS389II",
    "DYS385A": "DYS385a",
    "DYS385B": "DYS385b",
    "DYS459A": "DYS459a",
    "DYS459B": "DYS459b",
    "DYS464A": "DYS464a",
    "DYS464B": "DYS464b",
    "DYS464C": "DYS464c",
    "DYS464D": "DYS464d",
    "YCAIIA": "YCAIIa",
    "YCAIIB": "YCAIIb",
    "CDYA": "CDYa",
    "CDYB": "CDYb",
    "DYF395S1A": "DYF395S1a",
    "DYF395S1B": "DYF395S1b",
    "DYS413A": "DYS413a",
    "DYS413B": "DYS413b",
}
for _m in FTDNA_FULL_ORDER:
    MARKER_ALIASES[_m.upper().replace("_", "").replace("-", "")] = _m
    MARKER_ALIASES[_m.upper()] = _m

# Phylogenetic weights derived from inverse mutation rates (mu):
# Slower markers (DYS426, DYS392, DYS388, DYS438, DYS454, DYS455, DYS437) carry higher weight;
# Hypermutable markers (CDYa/b, DYS449, DYS576, DYS570) carry lower weight.
MARKER_WEIGHTS: dict[str, float] = {
    "DYS426": 3.2,
    "DYS392": 2.8,
    "DYS388": 2.8,
    "DYS438": 2.7,
    "DYS454": 2.4,
    "DYS455": 2.4,
    "DYS437": 2.2,
    "DYS448": 2.1,
    "DYS393": 1.9,
    "DYS390": 1.7,
    "DYS19": 1.7,
    "DYS391": 1.5,
    "DYS385a": 1.4,
    "DYS385b": 1.4,
    "DYS439": 1.1,
    "DYS389I": 1.5,
    "DYS389II": 1.2,
    "DYS458": 0.9,
    "DYS459a": 1.5,
    "DYS459b": 1.5,
    "DYS447": 1.4,
    "DYS449": 0.65,
    "DYS464a": 1.1,
    "DYS464b": 1.1,
    "DYS464c": 1.1,
    "DYS464d": 1.1,
    "DYS460": 1.3,
    "Y-GATA-H4": 1.5,
    "YCAIIa": 1.8,
    "YCAIIb": 1.8,
    "DYS456": 1.0,
    "DYS607": 1.1,
    "DYS576": 0.65,
    "DYS570": 0.65,
    "CDYa": 0.5,
    "CDYb": 0.5,
    "DYS442": 1.3,
}

# Curated Y-37 modal haplotypes for 21 major Y-DNA clades
# Order matches FTDNA_Y37_ORDER (37 values each)
MODAL_HAPLOTYPES: list[dict[str, Any]] = [
    {
        "clade": "R1b",
        "anchor_id": "R1b",
        "values": [
            13, 24, 14, 11, 11, 14, 12, 12, 12, 13, 13, 29,
            17, 9, 10, 11, 11, 25, 15, 19, 29, 15, 15, 17, 17,
            11, 11, 19, 23, 16, 15, 18, 17, 36, 38, 12, 12,
        ],
    },
    {
        "clade": "R1a",
        "anchor_id": "R1a",
        "values": [
            13, 25, 16, 11, 11, 14, 12, 12, 10, 13, 11, 30,
            15, 9, 10, 11, 11, 23, 14, 20, 32, 12, 15, 15, 16,
            11, 12, 19, 23, 16, 16, 18, 18, 35, 39, 12, 11,
        ],
    },
    {
        "clade": "R2",
        "anchor_id": "R2",
        "values": [
            14, 22, 14, 10, 14, 17, 12, 12, 10, 13, 10, 29,
            17, 9, 9, 11, 11, 25, 14, 19, 29, 13, 14, 15, 16,
            10, 12, 19, 22, 15, 15, 17, 17, 36, 38, 12, 11,
        ],
    },
    {
        "clade": "J2a",
        "anchor_id": "J2",
        "values": [
            12, 23, 14, 10, 13, 16, 11, 15, 12, 13, 11, 29,
            17, 8, 9, 11, 11, 25, 15, 20, 29, 13, 15, 16, 17,
            11, 11, 19, 22, 15, 14, 18, 17, 35, 38, 12, 9,
        ],
    },
    {
        "clade": "J2b",
        "anchor_id": "J2",
        "values": [
            12, 24, 14, 10, 13, 17, 11, 15, 11, 13, 11, 29,
            16, 8, 9, 11, 11, 25, 16, 20, 29, 14, 14, 15, 16,
            10, 11, 19, 22, 15, 14, 17, 18, 35, 37, 12, 9,
        ],
    },
    {
        "clade": "J1",
        "anchor_id": "J1",
        "values": [
            12, 23, 14, 11, 13, 18, 11, 17, 11, 13, 11, 30,
            18, 8, 9, 11, 11, 26, 14, 20, 28, 12, 14, 15, 16,
            10, 11, 19, 22, 14, 14, 18, 18, 35, 38, 12, 10,
        ],
    },
    {
        "clade": "G2a",
        "anchor_id": "G2a",
        "values": [
            14, 22, 15, 10, 14, 15, 11, 12, 12, 13, 11, 29,
            17, 9, 9, 11, 11, 23, 16, 21, 29, 12, 14, 14, 15,
            11, 11, 20, 21, 15, 14, 16, 17, 34, 36, 12, 10,
        ],
    },
    {
        "clade": "G1",
        "anchor_id": "G1",
        "values": [
            14, 22, 15, 10, 13, 14, 11, 12, 12, 12, 11, 28,
            16, 9, 9, 11, 11, 23, 16, 22, 29, 13, 14, 15, 15,
            10, 11, 19, 21, 15, 15, 17, 17, 35, 36, 12, 10,
        ],
    },
    {
        "clade": "C1b (C-M356)",
        "anchor_id": "C1b",
        "values": [
            12, 22, 15, 10, 13, 18, 11, 13, 11, 13, 11, 29,
            17, 8, 9, 11, 11, 25, 14, 20, 29, 13, 15, 16, 17,
            10, 11, 19, 21, 15, 14, 17, 17, 35, 37, 12, 10,
        ],
    },
    {
        "clade": "C2",
        "anchor_id": "C2",
        "values": [
            13, 25, 16, 10, 12, 13, 11, 13, 10, 13, 11, 29,
            18, 8, 9, 11, 11, 25, 14, 22, 30, 12, 14, 15, 16,
            11, 11, 19, 21, 15, 15, 18, 18, 36, 38, 12, 10,
        ],
    },
    {
        "clade": "E1b1b",
        "anchor_id": "E1b1b",
        "values": [
            13, 24, 13, 10, 16, 18, 11, 12, 12, 13, 11, 30,
            16, 9, 9, 11, 11, 26, 14, 20, 31, 14, 15, 16, 17,
            10, 11, 19, 21, 16, 14, 17, 18, 34, 37, 12, 10,
        ],
    },
    {
        "clade": "E1b1a",
        "anchor_id": "E",
        "values": [
            15, 21, 15, 10, 16, 17, 11, 12, 12, 13, 11, 30,
            17, 9, 9, 11, 11, 24, 14, 21, 30, 15, 15, 16, 17,
            11, 12, 19, 21, 15, 13, 17, 18, 34, 37, 12, 11,
        ],
    },
    {
        "clade": "I1",
        "anchor_id": "I1",
        "values": [
            13, 22, 14, 10, 13, 14, 11, 14, 11, 12, 11, 28,
            15, 8, 9, 8, 11, 23, 16, 20, 28, 12, 14, 15, 16,
            10, 10, 19, 21, 14, 14, 18, 19, 34, 36, 12, 10,
        ],
    },
    {
        "clade": "I2",
        "anchor_id": "I2",
        "values": [
            13, 24, 16, 11, 14, 15, 11, 13, 13, 13, 11, 31,
            17, 8, 9, 11, 11, 25, 15, 20, 31, 14, 15, 16, 16,
            11, 11, 19, 21, 15, 14, 18, 18, 36, 37, 13, 10,
        ],
    },
    {
        "clade": "L",
        "anchor_id": "L",
        "values": [
            11, 22, 14, 10, 14, 15, 11, 12, 12, 12, 14, 28,
            17, 9, 10, 11, 11, 25, 14, 20, 29, 13, 14, 15, 16,
            10, 11, 19, 21, 15, 14, 17, 17, 35, 37, 12, 10,
        ],
    },
    {
        "clade": "H",
        "anchor_id": "H",
        "values": [
            12, 22, 15, 10, 15, 18, 11, 12, 11, 14, 11, 30,
            16, 9, 9, 11, 11, 24, 14, 19, 30, 14, 15, 16, 17,
            11, 11, 19, 22, 15, 15, 17, 18, 36, 38, 12, 9,
        ],
    },
    {
        "clade": "Q",
        "anchor_id": "Q",
        "values": [
            13, 24, 13, 10, 14, 17, 12, 12, 12, 13, 14, 30,
            17, 9, 9, 11, 11, 25, 14, 19, 29, 13, 14, 15, 16,
            10, 11, 19, 22, 15, 15, 17, 17, 36, 38, 12, 11,
        ],
    },
    {
        "clade": "O",
        "anchor_id": "O",
        "values": [
            12, 23, 15, 10, 13, 19, 11, 12, 12, 12, 13, 28,
            17, 9, 9, 11, 11, 25, 14, 19, 29, 13, 14, 15, 16,
            11, 11, 19, 21, 15, 15, 17, 18, 36, 38, 12, 10,
        ],
    },
    {
        "clade": "N",
        "anchor_id": "N",
        "values": [
            14, 23, 14, 11, 11, 13, 11, 12, 10, 14, 14, 30,
            17, 9, 9, 11, 11, 25, 14, 19, 28, 14, 14, 15, 15,
            10, 12, 19, 22, 14, 15, 17, 18, 36, 38, 12, 10,
        ],
    },
    {
        "clade": "T",
        "anchor_id": "T",
        "values": [
            13, 23, 14, 10, 13, 16, 11, 12, 11, 13, 12, 29,
            16, 9, 9, 11, 11, 25, 14, 20, 28, 13, 15, 15, 16,
            11, 11, 19, 21, 15, 15, 17, 18, 35, 37, 12, 9,
        ],
    },
    {
        "clade": "D",
        "anchor_id": "D",
        "values": [
            13, 25, 15, 10, 13, 19, 11, 12, 12, 14, 10, 30,
            17, 9, 9, 11, 11, 25, 14, 20, 29, 12, 14, 15, 16,
            11, 11, 19, 22, 15, 14, 17, 17, 35, 37, 12, 10,
        ],
    },
]

_KV_PAIR_RE = re.compile(
    r"([A-Za-z][A-Za-z0-9_-]{1,15})\s*[:=]\s*(\d+(?:\.\d+)?(?:-\d+(?:\.\d+)?)*)"
)
_NUM_OR_HYPHEN_RE = re.compile(r"^\d+(?:\.\d+)?(?:-\d+(?:\.\d+)?)*$")


def _canonical_marker(raw: str) -> str | None:
    key = raw.strip().upper().replace(" ", "")
    if key in MARKER_ALIASES:
        return MARKER_ALIASES[key]
    compact = key.replace("_", "").replace("-", "")
    return MARKER_ALIASES.get(compact)


def _expand_hyphenated_values(raw_val: str) -> list[float]:
    parts = raw_val.strip().split("-")
    out: list[float] = []
    for p in parts:
        try:
            v = float(p)
            if 1.0 <= v <= 60.0:
                out.append(v)
        except ValueError:
            continue
    return out


def parse_ystr_input(raw_text: str) -> dict[str, float]:
    """Parse FTDNA Y-STR strings in any of 3 formats:
    (a) Key-value pairs: 'DYS393=13, DYS390=24, DYS385=11-14'
    (b) Header + data row CSV/TSV paste
    (c) Positional FTDNA order: '13 24 14 11 11-14 12 12 12 13 13 29 ...'
    """
    text = (raw_text or "").strip()
    if not text:
        return {}

    parsed: dict[str, float] = {}

    # 1. Key-value format (e.g. DYS393=13 or DYS385: 11-14)
    kv_matches = list(_KV_PAIR_RE.finditer(text))
    if len(kv_matches) >= 3:
        for m in kv_matches:
            raw_k, raw_v = m.group(1), m.group(2)
            vals = _expand_hyphenated_values(raw_v)
            if not vals:
                continue
            k_up = raw_k.upper().replace("-", "").replace("_", "")
            if k_up in MULTICOPY_PREFIXES and len(vals) >= 2:
                for sub_name, sub_val in zip(MULTICOPY_PREFIXES[k_up], vals):
                    parsed[sub_name] = sub_val
                continue
            canon = _canonical_marker(raw_k)
            if canon:
                parsed[canon] = vals[0]
        if parsed:
            return parsed

    # 2. Header + Data row CSV/TSV paste
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    if len(lines) >= 2:
        sep = "\t" if "\t" in lines[0] else ("," if "," in lines[0] else None)
        if sep:
            hdr = [c.strip().strip('"').strip("'") for c in lines[0].split(sep)]
            row = [c.strip().strip('"').strip("'") for c in lines[1].split(sep)]
            matched_hdrs = 0
            for h in hdr:
                h_up = h.upper().replace("-", "").replace("_", "")
                if h_up in MULTICOPY_PREFIXES or _canonical_marker(h):
                    matched_hdrs += 1
            if matched_hdrs >= 3:
                for h, cell in zip(hdr, row):
                    vals = _expand_hyphenated_values(cell)
                    if not vals:
                        continue
                    h_up = h.upper().replace("-", "").replace("_", "")
                    if h_up in MULTICOPY_PREFIXES and len(vals) >= 2:
                        for sub_name, sub_val in zip(MULTICOPY_PREFIXES[h_up], vals):
                            parsed[sub_name] = sub_val
                    else:
                        canon = _canonical_marker(h)
                        if canon:
                            parsed[canon] = vals[0]
                if parsed:
                    return parsed

    # 3. Positional FTDNA order (handles hyphenated multi-copy like 11-14 or 15-15-17-17)
    raw_tokens = [t.strip().strip('"').strip("'") for t in re.split(r"[\s,;]+", text) if t.strip()]
    flat_values: list[float] = []
    for tok in raw_tokens:
        if _NUM_OR_HYPHEN_RE.match(tok):
            flat_values.extend(_expand_hyphenated_values(tok))

    for marker_name, val in zip(FTDNA_FULL_ORDER, flat_values):
        parsed[marker_name] = val

    return parsed


def predict_haplogroup_from_strs(str_input: str) -> dict[str, Any]:
    """Predict top 3 Y-DNA clades from Y-STR repeat counts using weighted stepwise mutation scoring."""
    obs = parse_ystr_input(str_input)
    if len(obs) < 6:
        raise ValueError(
            f"Parsed only {len(obs)} Y-STR markers. Please paste at least 6–12 FTDNA Y-STR values "
            "(e.g. Y-12, Y-25, Y-37, Y-67, or Y-111)."
        )

    scored: list[dict[str, Any]] = []
    for ref in MODAL_HAPLOTYPES:
        ref_map = dict(zip(FTDNA_Y37_ORDER, ref["values"]))
        weighted_dist = 0.0
        raw_step_sum = 0.0
        matched = 0

        for marker, obs_val in obs.items():
            if marker not in ref_map:
                continue
            diff = abs(obs_val - ref_map[marker])
            # Cap extreme single-marker outliers so one rare jump doesn't dominate
            capped_diff = min(diff, 6.0)
            w = MARKER_WEIGHTS.get(marker, 1.0)
            weighted_dist += w * capped_diff
            raw_step_sum += diff
            matched += 1

        if matched == 0:
            continue

        # Normalize by matched marker weight so Y-12 and Y-37 have comparable temperature scales
        log_like = -weighted_dist * (12.0 / max(matched, 1))
        avg_step = raw_step_sum / matched
        scored.append(
            {
                "clade": ref["clade"],
                "anchor_id": ref["anchor_id"],
                "log_like": log_like,
                "matched_markers": matched,
                "avg_step_diff": round(avg_step, 3),
            }
        )

    if not scored:
        raise ValueError("None of the parsed markers matched the Y-37 reference panel.")

    # Calibrated softmax probabilities
    max_ll = max(s["log_like"] for s in scored)
    temperature = 0.55
    exps = [math.exp((s["log_like"] - max_ll) / temperature) for s in scored]
    denom = sum(exps) or 1.0

    for s, e in zip(scored, exps):
        s["probability_pct"] = round((e / denom) * 100.0, 1)

    scored.sort(key=lambda x: (-x["probability_pct"], x["avg_step_diff"]))
    top3 = scored[:3]

    predictions: list[dict[str, Any]] = []
    for item in top3:
        anchor = get_haplogroup_by_id(item["anchor_id"])
        if anchor is None:
            _, anchor = resolve_macro_haplogroup(item["anchor_id"], "Y-DNA")
        predictions.append(
            {
                "clade": item["clade"],
                "probability_pct": item["probability_pct"],
                "matched_markers": item["matched_markers"],
                "avg_step_diff": item["avg_step_diff"],
                "migration_anchor": anchor,
            }
        )

    return {
        "markers_parsed": len(obs),
        "top_predictions": predictions,
        "disclaimer": (
            "Y-STRs predict major clades statistically; SNP testing (Big Y or raw DNA) "
            "is required to confirm deep terminal subclades."
        ),
    }


def _classify_gd_relatedness(gd: int, compared: int) -> str:
    if compared == 0:
        return "Insufficient overlapping markers."
    ratio = gd / compared
    if gd == 0:
        return "Exact match (GD = 0) — likely very close paternal relatives or identical haplotype."
    if compared >= 60:
        if gd <= 4:
            return "Tightly related paternal lineage (likely common ancestor within ~5–12 generations)."
        if gd <= 7:
            return "Moderately related paternal lineage (shared ancestor likely within historical era)."
        return "Distantly related or divergent branches."
    if compared >= 30:
        if gd <= 2:
            return "Very closely related paternal lineage (likely common ancestor within ~4–10 generations)."
        if gd <= 4:
            return "Related paternal lineage (shared genealogical or medieval ancestor)."
        return "Distantly related or separate subclades."
    if ratio <= 0.08:
        return "Close match on a smaller panel (Y-12/Y-25); test Y-37+ or Big Y to refine TMRCA."
    if ratio <= 0.18:
        return "Possible distant paternal relationship."
    return "Unlikely to share a recent paternal ancestor."


def compare_ystr_profiles(profile_a: str, profile_b: str) -> dict[str, Any]:
    """Compute FTDNA-style pairwise Y-STR Genetic Distance (GD) with multi-copy step capping."""
    a = parse_ystr_input(profile_a)
    b = parse_ystr_input(profile_b)
    if not a or not b:
        raise ValueError("Both Profile A and Profile B must contain valid Y-STR marker values.")

    overlap = [m for m in FTDNA_FULL_ORDER if m in a and m in b]
    # Include any extra custom markers present in both
    for m in a:
        if m in b and m not in overlap:
            overlap.append(m)

    if not overlap:
        raise ValueError("No overlapping Y-STR markers found between Profile A and Profile B.")

    gd = 0
    differing: list[dict[str, Any]] = []

    for m in overlap:
        va, vb = a[m], b[m]
        raw_diff = abs(va - vb)
        if raw_diff < 1e-6:
            continue
        # FTDNA infinite-alleles / multi-copy rule: multi-copy loci cap at 1 step per locus change
        step_cost = 1 if m in MULTICOPY_MEMBER_SET else int(round(raw_diff))
        step_cost = max(step_cost, 1)
        gd += step_cost
        differing.append(
            {
                "marker": m,
                "profile_a": int(va) if va.is_integer() else va,
                "profile_b": int(vb) if vb.is_integer() else vb,
                "step_diff": step_cost,
            }
        )

    n = len(overlap)
    if n >= 100:
        panel_label = "Y-111"
    elif n >= 60:
        panel_label = "Y-67"
    elif n >= 35:
        panel_label = "Y-37"
    elif n >= 23:
        panel_label = "Y-25"
    else:
        panel_label = f"Y-{n}"

    return {
        "genetic_distance": gd,
        "compared_markers": n,
        "panel_label": panel_label,
        "relatedness_summary": _classify_gd_relatedness(gd, n),
        "differing_markers": differing,
    }
