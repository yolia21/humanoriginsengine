"""Download real open-source datasets for Phases 1 & 2 into /data."""
from pathlib import Path
import urllib.request
import sys

DATA_DIR = Path(__file__).resolve().parent
EMPIRES_DIR = DATA_DIR / "empires"
SURNAMES_DIR = DATA_DIR / "surnames"
LANGUAGES_DIR = DATA_DIR / "languages"
DNA_DIR = DATA_DIR / "dna"

PHYLOTREE_BASE_URL = (
    "https://raw.githubusercontent.com/trianglegrrl/eveHap/HEAD/evehap/data"
)
PHYLOTREE_FILES = [
    ("phylotree/tree-rcrs17.xml", "phylotree17_rcrs.xml"),
    ("phylotree/weights-rcrs17.txt", "phylotree17_weights.txt"),
    ("reference/rCRS.fasta", "rCRS.fasta"),
    ("phylotree/tree-rsrs.xml", "phylotree17_rsrs.xml"),
    ("phylotree/weights-rsrs.txt", "phylotree17_weights_rsrs.txt"),
    ("reference/RSRS.fasta", "RSRS.fasta"),
]

EMPIRE_FILES = [
    "world_bc3000.geojson",
    "world_bc2000.geojson",
    "world_bc1000.geojson",
    "world_bc500.geojson",
    "world_bc1.geojson",
    "world_100.geojson",
    "world_800.geojson",
    "world_1279.geojson",
    "world_1500.geojson",
    "world_1800.geojson",
    "world_2000.geojson",
]

EMPIRES_BASE_URL = (
    "https://raw.githubusercontent.com/aourednik/historical-basemaps/master/geojson"
)
SURNAMES_URL = (
    "https://raw.githubusercontent.com/sigpwned/popular-names-by-country-dataset/main/common-surnames-by-country.csv"
)
GLOTTOLOG_LANGUAGES_URL = (
    "https://raw.githubusercontent.com/glottolog/glottolog-cldf/master/cldf/languages.csv"
)
GLOTTOLOG_VALUES_URL = (
    "https://raw.githubusercontent.com/glottolog/glottolog-cldf/master/cldf/values.csv"
)


def download_file(url: str, dest: Path) -> None:
    if dest.exists() and dest.stat().st_size > 0:
        print(f"[skip] {dest.name} already exists ({dest.stat().st_size:,} bytes)")
        return
    print(f"[download] {url} -> {dest}")
    req = urllib.request.Request(url, headers={"User-Agent": "HumanOriginsEngine/2.0"})
    with urllib.request.urlopen(req, timeout=90) as resp:
        data = resp.read()
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(data)
    print(f"[ok] {dest.name} ({len(data):,} bytes)")


def main() -> int:
    EMPIRES_DIR.mkdir(parents=True, exist_ok=True)
    SURNAMES_DIR.mkdir(parents=True, exist_ok=True)
    LANGUAGES_DIR.mkdir(parents=True, exist_ok=True)

    for fname in EMPIRE_FILES:
        download_file(f"{EMPIRES_BASE_URL}/{fname}", EMPIRES_DIR / fname)

    download_file(SURNAMES_URL, SURNAMES_DIR / "common-surnames-by-country.csv")
    download_file(GLOTTOLOG_LANGUAGES_URL, LANGUAGES_DIR / "languages.csv")
    download_file(GLOTTOLOG_VALUES_URL, LANGUAGES_DIR / "values.csv")

    DNA_DIR.mkdir(parents=True, exist_ok=True)
    for remote_rel, local_name in PHYLOTREE_FILES:
        download_file(f"{PHYLOTREE_BASE_URL}/{remote_rel}", DNA_DIR / local_name)

    ytree_gz = DNA_DIR / "ytree_modern.json.gz"
    if not ytree_gz.exists() or ytree_gz.stat().st_size == 0:
        print("[build] Compiling data/dna/ytree_modern.json.gz...")
        import build_ytree_modern

        build_ytree_modern.main()
    else:
        print(f"[skip] {ytree_gz.name} already exists ({ytree_gz.stat().st_size:,} bytes)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
