"""Fetch and pack open-source Eurogenes K36 reference files + 36x25 scaled K36->G25 matrix
into browser-fast static assets:
  - frontend/public/data/k36_panel.bin.gz  (sorted uint32 rsIDs + packed alleles + uint8 freqs)
  - frontend/public/data/k36_meta.json     (36 component names, centroids, colors, 36x25 G25 matrix)
"""
import gzip
import json
import re
import struct
import urllib.request
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
OUT_DIR = ROOT_DIR / "frontend" / "public" / "data"
PANEL_OUT = OUT_DIR / "k36_panel.bin.gz"
META_OUT = OUT_DIR / "k36_meta.json"

K36_ALLELES_URL = (
    "https://raw.githubusercontent.com/stevenliuyi/admix/master/admix/data/K36.alleles"
)
K36_FREQS_URL = (
    "https://raw.githubusercontent.com/stevenliuyi/admix/master/admix/data/K36.36.F"
)
ALLEL_SIM_URL = "https://allelocator.ovh/simulatedg25.html"

BASE_CODE = {"A": 1, "C": 2, "G": 3, "T": 4}

# Canonical 36 Eurogenes K36 components in exact column order of K36.36.F & Allelocator matrix
K36_COMPONENTS: list[dict[str, object]] = [
    {"name": "Amerindian", "lat": 22.0, "lon": -102.0, "color": "#a855f7"},
    {"name": "Arabian", "lat": 23.5, "lon": 45.0, "color": "#f59e0b"},
    {"name": "Armenian", "lat": 40.2, "lon": 44.5, "color": "#ec4899"},
    {"name": "Basque", "lat": 43.2, "lon": -2.2, "color": "#38bdf8"},
    {"name": "Central African", "lat": 4.0, "lon": 18.5, "color": "#84cc16"},
    {"name": "Central Euro", "lat": 49.8, "lon": 15.5, "color": "#60a5fa"},
    {"name": "East African", "lat": -1.5, "lon": 36.8, "color": "#65a30d"},
    {"name": "East Asian", "lat": 36.5, "lon": 118.0, "color": "#f43f5e"},
    {"name": "East Balkan", "lat": 42.7, "lon": 25.5, "color": "#fb7185"},
    {"name": "East Central Asian", "lat": 46.5, "lon": 103.5, "color": "#fb923c"},
    {"name": "East Central Euro", "lat": 52.0, "lon": 21.0, "color": "#818cf8"},
    {"name": "East Med", "lat": 34.5, "lon": 33.5, "color": "#f97316"},
    {"name": "Eastern Euro", "lat": 55.8, "lon": 37.6, "color": "#6366f1"},
    {"name": "Fennoscandian", "lat": 62.5, "lon": 23.0, "color": "#22d3ee"},
    {"name": "French", "lat": 46.6, "lon": 2.4, "color": "#3b82f6"},
    {"name": "Iberian", "lat": 40.4, "lon": -3.7, "color": "#0ea5e9"},
    {"name": "Indo-Chinese", "lat": 16.0, "lon": 102.0, "color": "#14b8a6"},
    {"name": "Italian", "lat": 42.5, "lon": 12.6, "color": "#facc15"},
    {"name": "Malayan", "lat": 3.5, "lon": 102.0, "color": "#2dd4bf"},
    {"name": "Near Eastern", "lat": 33.5, "lon": 36.3, "color": "#eab308"},
    {"name": "North African", "lat": 31.8, "lon": -6.0, "color": "#d97706"},
    {"name": "North Atlantic", "lat": 53.5, "lon": -4.0, "color": "#0284c7"},
    {"name": "North Caucasian", "lat": 43.3, "lon": 44.5, "color": "#e879f9"},
    {"name": "North Sea", "lat": 54.5, "lon": 6.5, "color": "#7dd3fc"},
    {"name": "Northeast African", "lat": 9.0, "lon": 40.5, "color": "#a3e635"},
    {"name": "Oceanian", "lat": -6.0, "lon": 145.5, "color": "#34d399"},
    {"name": "Omotic", "lat": 6.2, "lon": 36.8, "color": "#4ade80"},
    {"name": "Pygmy", "lat": 1.5, "lon": 26.5, "color": "#22c55e"},
    {"name": "Siberian", "lat": 62.0, "lon": 105.0, "color": "#06b6d4"},
    {"name": "South Asian", "lat": 20.5, "lon": 78.5, "color": "#10b981"},
    {"name": "South Central Asian", "lat": 30.5, "lon": 66.5, "color": "#059669"},
    {"name": "South Chinese", "lat": 24.0, "lon": 113.5, "color": "#e11d48"},
    {"name": "Volga-Ural", "lat": 56.0, "lon": 53.0, "color": "#8b5cf6"},
    {"name": "West African", "lat": 7.5, "lon": 3.5, "color": "#16a34a"},
    {"name": "West Caucasian", "lat": 42.3, "lon": 42.7, "color": "#d946ef"},
    {"name": "West Med", "lat": 40.0, "lon": 9.0, "color": "#fbbf24"},
]


def fetch_text(url: str) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read().decode("utf-8", errors="replace")


def fetch_k36_to_g25_matrix() -> list[list[float]]:
    html = fetch_text(ALLEL_SIM_URL)
    m = re.search(r"'Eurogenes K36'\s*:\s*'([^']+)'", html)
    if not m:
        raise RuntimeError("Could not locate Eurogenes K36 matrix in Allelocator source.")
    raw = m.group(1)
    lines = [ln.strip() for ln in raw.replace("\\n", "\n").splitlines() if ln.strip()]
    if len(lines) != 36:
        raise RuntimeError(f"Expected 36 rows in K36->G25 matrix, got {len(lines)}")
    matrix: list[list[float]] = []
    for i, ln in enumerate(lines):
        vals = [float(x) for x in ln.split(",")]
        if len(vals) != 25:
            raise RuntimeError(f"Row {i} has {len(vals)} columns (expected 25)")
        # Allelocator stores per-percentage weights (0..100); multiply by 100.0 for unit-simplex weights (0..1)
        matrix.append([round(v * 100.0, 7) for v in vals])
    return matrix


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    print("1. Fetching 36x25 scaled K36->G25 matrix...")
    g25_matrix = fetch_k36_to_g25_matrix()
    assert len(g25_matrix) == len(K36_COMPONENTS) == 36

    print("2. Fetching Eurogenes K36.alleles and K36.36.F...")
    alleles_lines = fetch_text(K36_ALLELES_URL).splitlines()
    freq_lines = fetch_text(K36_FREQS_URL).splitlines()
    if len(alleles_lines) != len(freq_lines):
        raise RuntimeError(
            f"Line count mismatch: K36.alleles={len(alleles_lines)}, K36.36.F={len(freq_lines)}"
        )

    rows: list[tuple[int, int, bytes]] = []
    skipped = 0
    for a_ln, f_ln in zip(alleles_lines, freq_lines):
        a_parts = a_ln.strip().split()
        if len(a_parts) < 3:
            skipped += 1
            continue
        rs_str, minor_a, major_a = a_parts[0], a_parts[1].upper(), a_parts[2].upper()
        if not rs_str.startswith("rs") or not rs_str[2:].isdigit():
            skipped += 1
            continue
        c_min = BASE_CODE.get(minor_a)
        c_maj = BASE_CODE.get(major_a)
        if not c_min or not c_maj:
            skipped += 1
            continue

        f_parts = f_ln.strip().split()
        if len(f_parts) != 36:
            skipped += 1
            continue

        rs_num = int(rs_str[2:])
        if rs_num > 0xFFFFFFFF:
            skipped += 1
            continue

        allele_byte = (c_min << 4) | c_maj
        q_bytes = bytearray(36)
        for j, fv in enumerate(f_parts):
            p = float(fv)
            q = int(round(p * 255.0))
            if q < 0:
                q = 0
            elif q > 255:
                q = 255
            q_bytes[j] = q
        rows.append((rs_num, allele_byte, bytes(q_bytes)))

    # Sort by numeric rsID so the browser Web Worker can binary-search Uint32Array directly
    rows.sort(key=lambda r: r[0])

    # Deduplicate any repeated rsIDs (keep first)
    deduped: list[tuple[int, int, bytes]] = []
    last_rs = -1
    for r in rows:
        if r[0] != last_rs:
            deduped.append(r)
            last_rs = r[0]

    num_snps = len(deduped)
    print(f"3. Packing {num_snps:,} sorted SNPs (skipped {skipped}) into {PANEL_OUT}...")

    buf = bytearray()
    buf.extend(b"K36B")
    buf.extend(struct.pack("<II", 1, num_snps))
    for rs_num, _, _ in deduped:
        buf.extend(struct.pack("<I", rs_num))
    for _, allele_byte, _ in deduped:
        buf.append(allele_byte)
    for _, _, q_bytes in deduped:
        buf.extend(q_bytes)

    with gzip.open(PANEL_OUT, "wb", compresslevel=9) as gz:
        gz.write(buf)

    meta_payload = {
        "version": 1,
        "num_snps": num_snps,
        "components": K36_COMPONENTS,
        "g25_matrix": g25_matrix,
    }
    META_OUT.write_text(json.dumps(meta_payload, indent=2), encoding="utf-8")

    gz_mb = PANEL_OUT.stat().st_size / (1024 * 1024)
    raw_mb = len(buf) / (1024 * 1024)
    print(f"Done! Panel SNPs: {num_snps:,}")
    print(f"  Uncompressed: {raw_mb:.2f} MB | Gzipped: {gz_mb:.2f} MB ({PANEL_OUT})")
    print(f"  Meta JSON: {META_OUT.stat().st_size:,} bytes | 36 components <-> 36x25 scaled G25 matrix verified.")


if __name__ == "__main__":
    main()
