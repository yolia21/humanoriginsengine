"""Verification suite for Eurogenes K36 binary panel, EM solver, and K36->G25 projection."""
import gzip
import json
import math
import struct
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
PANEL_PATH = ROOT / "frontend" / "public" / "data" / "k36_panel.bin.gz"
META_PATH = ROOT / "frontend" / "public" / "data" / "k36_meta.json"


def load_panel():
    meta = json.loads(META_PATH.read_text(encoding="utf-8"))
    with gzip.open(PANEL_PATH, "rb") as gz:
        raw = gz.read()
    assert raw[:4] == b"K36B", f"Bad magic: {raw[:4]!r}"
    version, num_snps = struct.unpack("<II", raw[4:12])
    assert version == 1
    assert num_snps == meta["num_snps"] and num_snps > 150000

    rsid_off = 12
    alleles_off = rsid_off + num_snps * 4
    freqs_off = alleles_off + num_snps

    rsids = np.frombuffer(raw, dtype="<u4", count=num_snps, offset=rsid_off)
    # Confirm rsids are strictly sorted for O(log N) binary search
    assert bool(np.all(rsids[:-1] < rsids[1:])), "rsIDs are not strictly sorted!"

    freqs_u8 = np.frombuffer(raw, dtype=np.uint8, count=num_snps * 36, offset=freqs_off).reshape(num_snps, 36)
    freqs = freqs_u8.astype(np.float64) / 255.0
    freqs = np.clip(freqs, 1e-4, 1.0 - 1e-4)
    return meta, rsids, freqs


def run_em(freqs: np.ndarray, g_maj: np.ndarray, max_iter: int = 500, tol: float = 1e-5):
    m, k = freqs.shape
    q = np.full(k, 1.0 / k, dtype=np.float64)
    g_min = 2.0 - g_maj

    def em_step(cur: np.ndarray) -> np.ndarray:
        p_maj = np.clip(freqs @ cur, 1e-12, 1.0 - 1e-12)
        c_maj = g_maj / p_maj
        c_min = g_min / (1.0 - p_maj)
        grad = (freqs.T @ c_maj) + ((1.0 - freqs).T @ c_min)
        nxt = cur * grad / (2.0 * m)
        return nxt / nxt.sum()

    for it in range(1, max_iter + 1):
        q1 = em_step(q)
        q2 = em_step(q1)
        r = q1 - q
        v = (q2 - q1) - r
        r2 = float(np.dot(r, r))
        v2 = float(np.dot(v, v))
        if v2 > 1e-18 and r2 > 1e-18:
            alpha = max(-50.0, min(-1.0, -math.sqrt(r2 / v2)))
            q_prop = np.clip(q - 2.0 * alpha * r + (alpha * alpha) * v, 1e-12, None)
            q_prop /= q_prop.sum()
            q_next = em_step(q_prop)
        else:
            q_next = q2
        if float(np.max(np.abs(q_next - q))) < tol:
            return q_next, it
        q = q_next
    return q, max_iter


def main() -> None:
    meta, rsids, freqs = load_panel()
    comp_names = [c["name"] for c in meta["components"]]
    g25_mat = np.array(meta["g25_matrix"], dtype=np.float64)
    assert len(comp_names) == 36
    assert g25_mat.shape == (36, 25)

    # Sample 40,000 panel SNPs deterministically for fast synthetic testing
    rng = np.random.default_rng(42)
    sample_idx = rng.choice(freqs.shape[0], size=40_000, replace=False)
    f_sub = freqs[sample_idx]

    # 1. Pure component recovery tests (> 98% recovery)
    for target_name in ["South Asian", "Amerindian", "West African", "Basque"]:
        k_idx = comp_names.index(target_name)
        p_true = f_sub[:, k_idx]
        g_maj = rng.binomial(2, p_true).astype(np.float64)
        q, iters = run_em(f_sub, g_maj)
        assert abs(float(q.sum()) - 1.0) < 1e-6, f"Weights did not sum to 1: {q.sum()}"
        recovered_pct = float(q[k_idx] * 100.0)
        assert recovered_pct > 98.0, f"Pure {target_name} recovered only {recovered_pct:.2f}%"

        sim_g25 = q @ g25_mat
        assert sim_g25.shape == (25,)
        assert all(math.isfinite(float(v)) for v in sim_g25)
        print(
            f"  [OK] Pure {target_name:<14} -> {recovered_pct:6.2f}% ({iters:3d} iters) | "
            f"SimG25[:3]={[round(float(x), 4) for x in sim_g25[:3]]}"
        )

    # 2. 50/50 admixed synthetic test (Italian + South Asian)
    k_it = comp_names.index("Italian")
    k_sa = comp_names.index("South Asian")
    p_mix = 0.5 * f_sub[:, k_it] + 0.5 * f_sub[:, k_sa]
    g_mix = rng.binomial(2, p_mix).astype(np.float64)
    q_mix, iters = run_em(f_sub, g_mix)
    assert abs(float(q_mix.sum()) - 1.0) < 1e-6
    assert 43.0 <= q_mix[k_it] * 100.0 <= 57.0, f"Expected ~50% Italian, got {q_mix[k_it]*100:.2f}%"
    assert 43.0 <= q_mix[k_sa] * 100.0 <= 57.0, f"Expected ~50% South Asian, got {q_mix[k_sa]*100:.2f}%"
    print(
        f"  [OK] 50/50 Mix -> Italian {q_mix[k_it]*100:.2f}%, "
        f"South Asian {q_mix[k_sa]*100:.2f}% ({iters} iters)"
    )

    print("ALL EUROGENES K36 EM & SIMULATED G25 MATH TESTS PASSED!")


if __name__ == "__main__":
    main()
