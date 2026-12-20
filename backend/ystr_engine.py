"""Empirical Naive Bayes (Whit Athey-Style) Y-STR Haplogroup Predictor & Pairwise GD Engine.

Trained on 19,055 real SNP-confirmed public FTDNA haplotypes (data/dna/ystr_subclades.json)
covering all major Y-DNA macro-branches A through T.
"""
from __future__ import annotations

import json
import math
import re
from pathlib import Path
from typing import Any

from dna_engine import get_haplogroup_by_id, resolve_macro_haplogroup

ROOT_DIR = Path(__file__).resolve().parent.parent
YSTR_SUBCLADES_PATH = ROOT_DIR / "data" / "dna" / "ystr_subclades.json"

# Standard FTDNA Y-37 / Y-67 panel order
FTDNA_Y37_ORDER: list[str] = [
    "DYS393", "DYS390", "DYS19", "DYS391", "DYS385a", "DYS385b",
    "DYS426", "DYS388", "DYS439", "DYS389I", "DYS392", "DYS389II",
    "DYS458", "DYS459a", "DYS459b", "DYS455", "DYS454", "DYS447",
    "DYS437", "DYS448", "DYS449", "DYS464a", "DYS464b", "DYS464c", "DYS464d",
    "DYS460", "Y-GATA-H4", "YCAIIa", "YCAIIb", "DYS456", "DYS607",
    "DYS576", "DYS570", "CDYa", "CDYb", "DYS442", "DYS438",
]

# Positional FTDNA token slots (ensures multi-copy hyphenated tokens like 8-8-8 never shift later markers)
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

FTDNA_Y67_EXTRA: list[str] = [
    "DYS531", "DYS578", "DYF395S1a", "DYF395S1b", "DYS590", "DYS537",
    "DYS641", "DYS472", "DYF406S1", "DYS511", "DYS425", "DYS413a", "DYS413b",
    "DYS557", "DYS594", "DYS436", "DYS490", "DYS534", "DYS450", "DYS444",
    "DYS481", "DYS520", "DYS446", "DYS617", "DYS568", "DYS487", "DYS572",
    "DYS640", "DYS492", "DYS565",
]

FTDNA_Y67_EXTRA_SLOTS: list[list[str]] = [
    ["DYS531"], ["DYS578"], ["DYF395S1a", "DYF395S1b"], ["DYS590"], ["DYS537"],
    ["DYS641"], ["DYS472"], ["DYF406S1"], ["DYS511"], ["DYS425"], ["DYS413a", "DYS413b"],
    ["DYS557"], ["DYS594"], ["DYS436"], ["DYS490"], ["DYS534"], ["DYS450"], ["DYS444"],
    ["DYS481"], ["DYS520"], ["DYS446"], ["DYS617"], ["DYS568"], ["DYS487"], ["DYS572"],
    ["DYS640"], ["DYS492"], ["DYS565"],
]

FTDNA_FULL_ORDER: list[str] = FTDNA_Y37_ORDER + FTDNA_Y67_EXTRA
FTDNA_FULL_SLOTS: list[list[str]] = FTDNA_Y37_TOKEN_SLOTS + FTDNA_Y67_EXTRA_SLOTS

SCORING_MARKERS: list[str] = [
    m if m != "DYS389II" else "DYS389B" for m in FTDNA_Y37_ORDER
]

HALLMARK_MARKERS: set[str] = {
    "DYS426", "DYS392", "DYS388", "DYS438", "DYS454", "DYS455", "DYS437", "DYS448",
}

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
    "DYS389B": "DYS389B",
    "DYS389-B": "DYS389B",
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

_SUBCLADES_CACHE: dict[str, Any] | None = None


def get_ystr_subclade_library() -> dict[str, Any]:
    global _SUBCLADES_CACHE
    if _SUBCLADES_CACHE is None:
        _SUBCLADES_CACHE = json.loads(YSTR_SUBCLADES_PATH.read_text(encoding="utf-8"))
    return _SUBCLADES_CACHE


# Backward-compatible export
def _build_legacy_modals() -> list[dict[str, Any]]:
    lib = get_ystr_subclade_library()
    out: list[dict[str, Any]] = []
    for sub in lib["subclades"]:
        modal = sub["modal"]
        vals = []
        for m in FTDNA_Y37_ORDER:
            if m == "DYS389II":
                vals.append(modal.get("DYS389I", 13) + modal.get("DYS389B", 16))
            else:
                vals.append(modal.get(m, 0))
        out.append({"clade": sub["clade"], "anchor_id": sub["anchor_id"], "values": vals})
    return out


MODAL_HAPLOTYPES: list[dict[str, Any]] = _build_legacy_modals()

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


def _normalize_dys389(parsed: dict[str, float]) -> dict[str, float]:
    """Auto-detect DYS389II total (~26-34) vs DYS389B (~13-20) and ensure BOTH
    DYS389B (independent locus for Bayesian scoring) and DYS389II (for GD) are populated.
    """
    d1 = parsed.get("DYS389I")
    d2 = parsed.get("DYS389II")
    db = parsed.get("DYS389B")

    if d1 is not None:
        if d2 is not None and db is None:
            if d2 >= 22.0:
                parsed["DYS389B"] = round(d2 - d1, 2)
            else:
                parsed["DYS389B"] = d2
                parsed["DYS389II"] = round(d1 + d2, 2)
        elif db is not None and d2 is None:
            parsed["DYS389II"] = round(d1 + db, 2)
    return parsed


def parse_ystr_input(raw_text: str) -> dict[str, float]:
    """Parse FTDNA Y-STR strings in any of 3 formats:
    (a) Key-value pairs: 'DYS393=13, DYS390=24, DYS385=11-14'
    (b) Header + data row CSV/TSV paste
    (c) Positional FTDNA order (respecting exact multi-copy token slots so 8-8-8 never shifts markers)
    """
    text = (raw_text or "").strip()
    if not text:
        return {}

    parsed: dict[str, float] = {}

    # 1. Key-value format
    kv_matches = list(_KV_PAIR_RE.finditer(text))
    if len(kv_matches) >= 3:
        for m in kv_matches:
            raw_k, raw_v = m.group(1), m.group(2)
            vals = _expand_hyphenated_values(raw_v)
            if not vals:
                continue
            k_up = raw_k.upper().replace("-", "").replace("_", "")
            if k_up in MULTICOPY_PREFIXES and len(vals) >= 2:
                vals.sort()
                slots = MULTICOPY_PREFIXES[k_up]
                if len(slots) == 2:
                    parsed[slots[0]] = vals[0]
                    parsed[slots[1]] = vals[-1]
                else:
                    while len(vals) < len(slots):
                        vals.append(vals[-1])
                    for sub_name, sub_val in zip(slots, vals[: len(slots)]):
                        parsed[sub_name] = sub_val
                continue
            canon = _canonical_marker(raw_k)
            if canon:
                parsed[canon] = vals[0]
        if parsed:
            return _normalize_dys389(parsed)

    # 2. Header + Data row CSV/TSV paste
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    if len(lines) >= 2:
        sep = "\t" if "\t" in lines[0] else ("," if "," in lines[0] else None)
        if sep:
            hdr = [c.strip().strip('"').strip("'") for c in lines[0].split(sep)]
            row = [c.strip().strip('"').strip("'") for c in lines[1].split(sep)]
            matched_hdrs = sum(
                1
                for h in hdr
                if h.upper().replace("-", "").replace("_", "") in MULTICOPY_PREFIXES
                or _canonical_marker(h)
            )
            if matched_hdrs >= 3:
                for h, cell in zip(hdr, row):
                    vals = _expand_hyphenated_values(cell)
                    if not vals:
                        continue
                    h_up = h.upper().replace("-", "").replace("_", "")
                    if h_up in MULTICOPY_PREFIXES and len(vals) >= 2:
                        vals.sort()
                        slots = MULTICOPY_PREFIXES[h_up]
                        if len(slots) == 2:
                            parsed[slots[0]] = vals[0]
                            parsed[slots[1]] = vals[-1]
                        else:
                            while len(vals) < len(slots):
                                vals.append(vals[-1])
                            for sub_name, sub_val in zip(slots, vals[: len(slots)]):
                                parsed[sub_name] = sub_val
                    else:
                        canon = _canonical_marker(h)
                        if canon:
                            parsed[canon] = vals[0]
                if parsed:
                    return _normalize_dys389(parsed)

    # 3. Positional FTDNA order with exact multi-copy slot alignment
    raw_tokens = [
        t.strip().strip('"').strip("'")
        for t in re.split(r"[\s,;]+", text)
        if t.strip() and _NUM_OR_HYPHEN_RE.match(t.strip().strip('"').strip("'"))
    ]
    t_idx = 0
    for slot_names in FTDNA_FULL_SLOTS:
        if t_idx >= len(raw_tokens):
            break
        tok = raw_tokens[t_idx]
        if "-" in tok:
            vals = _expand_hyphenated_values(tok)
            t_idx += 1
            if not vals:
                continue
            vals.sort()
            if len(slot_names) == 2:
                parsed[slot_names[0]] = vals[0]
                parsed[slot_names[1]] = vals[-1]
            elif len(slot_names) == 4:
                while len(vals) < 4:
                    vals.append(vals[-1])
                for sname, v in zip(slot_names, vals[:4]):
                    parsed[sname] = v
            else:
                parsed[slot_names[0]] = vals[0]
        else:
            for sname in slot_names:
                if t_idx >= len(raw_tokens):
                    break
                vals = _expand_hyphenated_values(raw_tokens[t_idx])
                t_idx += 1
                if vals:
                    parsed[sname] = vals[0]

    return _normalize_dys389(parsed)


def predict_haplogroup_from_strs(str_input: str) -> dict[str, Any]:
    """True Empirical Naive Bayes (Whit Athey-style) Y-STR subclade predictor.
    Scores observed repeat counts directly against real empirical allele frequency tables
    compiled from 19,055 SNP-confirmed public FTDNA haplotypes across all A–T branches.
    """
    obs = parse_ystr_input(str_input)
    physical_count = sum(1 for k in obs if k != "DYS389B")
    if physical_count < 6:
        raise ValueError(
            f"Parsed only {physical_count} Y-STR markers. Please paste at least 6–12 FTDNA Y-STR values "
            "(e.g. Y-12, Y-25, Y-37, Y-67, or Y-111)."
        )

    lib = get_ystr_subclade_library()
    min_sigmas: dict[str, float] = lib["marker_min_sigma"]
    subclades: list[dict[str, Any]] = lib["subclades"]

    active_markers = [m for m in SCORING_MARKERS if m in obs]
    if not active_markers:
        raise ValueError("None of the parsed markers matched the Y-37 reference panel.")

    scored: list[dict[str, Any]] = []
    for sub in subclades:
        freqs_map: dict[str, dict[str, float]] = sub["freqs"]
        mean_map: dict[str, float] = sub["mean"]
        std_map: dict[str, float] = sub["std"]
        modal_map: dict[str, int] = sub["modal"]
        n_samples = max(int(sub.get("sample_size", 10)), 1)

        # Empirical Dirichlet/Laplace shrinkage weight: trusts large-N empirical frequencies
        # while smoothly falling back to empirical stepwise Laplace decay for unseen alleles
        eps = min(0.35, 1.8 / (n_samples + 4.0))

        log_like = 0.0
        raw_step_sum = 0.0
        matched = 0
        hallmark_matches = 0
        hallmark_total = 0

        for m in active_markers:
            if m not in mean_map:
                continue
            x = obs[m]
            x_key = str(int(round(x)))
            emp_freq = freqs_map.get(m, {}).get(x_key, 0.0)
            mu = mean_map[m]
            sigma = max(std_map.get(m, 0.8), min_sigmas.get(m, 0.3))

            diff_mean = min(abs(x - mu), 6.0)
            stepwise_p = (1.0 / (2.0 * sigma)) * math.exp(-diff_mean / sigma)
            # Combine real empirical allele frequency + empirical stepwise Laplace tail
            prob = (1.0 - eps) * emp_freq + eps * stepwise_p
            prob = max(prob, 1e-6)
            log_like += math.log(prob)

            modal_val = modal_map.get(m, round(mu))
            diff_modal = abs(x - modal_val)
            raw_step_sum += diff_modal
            matched += 1

            if m in HALLMARK_MARKERS:
                hallmark_total += 1
                if diff_modal < 0.25 or emp_freq >= 0.15:
                    hallmark_matches += 1

        if matched == 0:
            continue

        avg_step = raw_step_sum / matched
        scored.append(
            {
                "clade": sub["clade"],
                "macro": sub["macro"],
                "anchor_id": sub["anchor_id"],
                "ytree_clade": sub["ytree_clade"],
                "upstream_lineage": sub.get("upstream_lineage"),
                "sample_size": n_samples,
                "log_like": log_like,
                "matched_markers": matched,
                "avg_step_diff": round(avg_step, 3),
                "hallmark_matches": f"{hallmark_matches}/{hallmark_total}",
            }
        )

    if not scored:
        raise ValueError("Unable to score Y-STR profile against reference library.")

    # Sort by raw log-likelihood first to inspect best-fit distance (Out-of-Distribution sanity check)
    scored.sort(key=lambda x: (-x["log_like"], x["avg_step_diff"]))
    best_avg_step = scored[0]["avg_step_diff"]
    low_confidence = best_avg_step > 0.70

    # Out-of-Distribution temperature dampening: never hallucinate 90%+ confidence when avg_step_diff > 0.70
    if low_confidence:
        temperature = 1.0 + (best_avg_step - 0.65) * 6.0
    else:
        temperature = 1.0

    max_ll = scored[0]["log_like"]
    exps = [math.exp(max(-60.0, (s["log_like"] - max_ll) / temperature)) for s in scored]
    denom = sum(exps) or 1.0

    for s, e in zip(scored, exps):
        prob_pct = (e / denom) * 100.0
        # Apply soft confidence ceiling when avg_step_diff > 0.70 so poor matches stay realistic
        if low_confidence and s is scored[0]:
            max_cap = max(35.0, 82.0 - (best_avg_step - 0.70) * 90.0)
            prob_pct = min(prob_pct, max_cap)
        s["probability_pct"] = round(prob_pct, 1)

    scored.sort(key=lambda x: (-x["probability_pct"], -x["log_like"], x["avg_step_diff"]))
    top3 = scored[:3]

    confidence_note = (
        f"Low confidence (avg Δ = {best_avg_step:.2f} > 0.70): this haplotype's exact subclade may be "
        "rare or unrepresented in the reference panel. SNP testing (Big Y or raw DNA) is recommended."
        if low_confidence
        else None
    )

    predictions: list[dict[str, Any]] = []
    for item in top3:
        anchor = get_haplogroup_by_id(item["anchor_id"])
        if anchor is None:
            _, anchor = resolve_macro_haplogroup(item["anchor_id"], "Y-DNA")
        predictions.append(
            {
                "clade": item["clade"],
                "macro_clade": item["macro"],
                "ytree_clade": item["ytree_clade"],
                "upstream_lineage": item.get("upstream_lineage"),
                "sample_size": item["sample_size"],
                "probability_pct": item["probability_pct"],
                "matched_markers": item["matched_markers"],
                "avg_step_diff": item["avg_step_diff"],
                "hallmark_matches": item["hallmark_matches"],
                "migration_anchor": anchor,
            }
        )

    return {
        "markers_parsed": physical_count,
        "subclades_evaluated": len(subclades),
        "low_confidence": low_confidence,
        "confidence_note": confidence_note,
        "top_predictions": predictions,
        "disclaimer": (
            "Empirical Naive Bayes prediction trained on 19,055 SNP-confirmed public FTDNA haplotypes; "
            "SNP testing (Big Y or raw DNA) is required to confirm deep terminal branches."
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
    for m in a:
        if m in b and m not in overlap and m != "DYS389B":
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
