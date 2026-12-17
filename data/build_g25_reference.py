"""Build /data/g25_reference.json from real Eurogenes Global25 scaled spreadsheets."""
import csv
import json
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parent
DNA_DIR = DATA_DIR / "dna"
ANCIENT_CSV = DNA_DIR / "Global25_PCA_pop_averages_scaled.txt"
MODERN_CSV = DNA_DIR / "Global25_PCA_modern_pop_averages_scaled.txt"
OUT_JSON = DATA_DIR / "g25_reference.json"


def load_sheet(path: Path) -> dict[str, list[float]]:
    vectors: dict[str, list[float]] = {}
    with path.open("r", encoding="utf-8", errors="replace", newline="") as f:
        reader = csv.reader(f)
        next(reader, None)  # skip header
        for row in reader:
            if len(row) != 26:
                continue
            name = row[0].strip()
            if not name:
                continue
            try:
                vec = [round(float(x), 7) for x in row[1:]]
            except ValueError:
                continue
            vectors[name] = vec
    return vectors


# Curated 20 Ancient + 25 Modern = 45 real Eurogenes Global25 scaled populations
ANCIENT_SPECS = [
    ("Yamnaya_RUS_Samara", "Early Bronze Age (~3000 BCE)", "Pontic-Caspian Steppe", 53.2, 50.1),
    ("TUR_Barcin_N", "Neolithic (~6400 BCE)", "Western Anatolia", 40.2, 29.6),
    ("IRN_Ganj_Dareh_N", "Neolithic (~8000 BCE)", "Zagros / Western Iran", 34.4, 47.4),
    ("IRN_Shahr_I_Sokhta_BA2", "Indus Periphery BA (~2500 BCE)", "Indus / Sistan", 30.6, 61.3),
    ("RUS_Sintashta_MLBA", "Middle-Late Bronze Age (~1900 BCE)", "Southern Urals Steppe", 52.5, 60.2),
    ("Levant_Sidon_MBA", "Middle Bronze Age (~1700 BCE)", "Levant Coast", 33.6, 35.4),
    ("Levant_Natufian", "Epipaleolithic (~10,000 BCE)", "Southern Levant", 32.0, 35.2),
    ("LUX_Loschbour", "Western Hunter-Gatherer (~6100 BCE)", "Western Europe", 49.7, 6.2),
    ("GEO_CHG", "Caucasus Hunter-Gatherer (~7700 BCE)", "South Caucasus (Georgia)", 42.3, 43.3),
    ("TKM_Gonur1_BA", "BMAC Bronze Age (~2000 BCE)", "Oxus / Turkmenistan", 38.2, 62.0),
    ("GRC_Mycenaean", "Late Bronze Age (~1400 BCE)", "Aegean / Peloponnese", 37.7, 22.8),
    ("GRC_Minoan_Lassithi", "Bronze Age (~2000 BCE)", "Crete / Aegean", 35.2, 25.5),
    ("ITA_Rome_Imperial", "Classical Antiquity (~100 CE)", "Central Italy", 41.9, 12.5),
    ("Corded_Ware_Baltic", "Late Neolithic (~2600 BCE)", "Baltic / Northern Europe", 55.2, 23.9),
    ("Bell_Beaker_Bavaria", "Copper-Bronze Age (~2300 BCE)", "Central Europe", 48.8, 11.4),
    ("SWE_Viking_Age_Sigtuna", "Viking Age (~950 CE)", "Scandinavia", 59.6, 17.7),
    ("KAZ_Turk", "Medieval Steppe (~700 CE)", "Kazakh Steppe", 47.5, 74.0),
    ("MNG_Xiongnu_East_Asian", "Iron Age (~100 BCE)", "Mongolian Plateau", 47.4, 103.8),
    ("CHN_Yellow_River_LN", "Late Neolithic (~2200 BCE)", "North China (Yellow River)", 35.0, 113.5),
    ("MAR_Taforalt", "Iberomaurusian (~13,000 BCE)", "Northwest Africa (Morocco)", 34.8, -2.4),
]

MODERN_SPECS = [
    ("Punjabi_Lahore", "Modern Reference", "Punjab (Pakistan)", 31.5, 74.3),
    ("Gujarati", "Modern Reference", "Western India (Gujarat)", 22.3, 72.6),
    ("Bengali_Bangladesh", "Modern Reference", "Bengal (Bangladesh)", 23.8, 90.4),
    ("Pashtun_Afghanistan", "Modern Reference", "Hindu Kush / Afghanistan", 34.5, 69.2),
    ("Iranian_Central", "Modern Reference", "Central Iran", 32.6, 51.7),
    ("Iranian_Persian_Shiraz", "Modern Reference", "Southern Iran (Fars)", 29.6, 52.5),
    ("Turkish_Antalya", "Modern Reference", "Anatolia (Turkey)", 36.9, 30.7),
    ("Armenian_Ararat", "Modern Reference", "South Caucasus (Armenia)", 40.2, 44.5),
    ("Lebanese_Christian", "Modern Reference", "Levant (Lebanon)", 33.9, 35.5),
    ("Syrian", "Modern Reference", "Levant (Syria)", 33.5, 36.3),
    ("Saudi", "Modern Reference", "Arabian Peninsula", 24.7, 46.7),
    ("BedouinB", "Modern Reference", "Arabian Desert", 27.0, 41.0),
    ("EgyptianA", "Modern Reference", "Lower Nile (Egypt)", 30.0, 31.2),
    ("Moroccan", "Modern Reference", "Maghreb (Morocco)", 31.8, -7.1),
    ("Ethiopian_Amhara", "Modern Reference", "Horn of Africa (Ethiopia)", 11.6, 37.4),
    ("Yoruba", "Modern Reference", "West Africa (Nigeria)", 7.4, 3.9),
    ("Bantu_Kenya", "Modern Reference", "East Africa (Kenya)", -1.3, 36.8),
    ("English", "Modern Reference", "British Isles (England)", 52.4, -1.5),
    ("French_Paris", "Modern Reference", "Western Europe (France)", 48.9, 2.3),
    ("Spanish_Castilla_Y_Leon", "Modern Reference", "Iberia (Spain)", 41.6, -4.7),
    ("Italian_Tuscany", "Modern Reference", "Italian Peninsula", 43.8, 11.2),
    ("Greek_Thessaly", "Modern Reference", "Balkans / Aegean (Greece)", 39.6, 22.4),
    ("Polish", "Modern Reference", "Central-Eastern Europe", 52.2, 21.0),
    ("Swedish", "Modern Reference", "Scandinavia (Sweden)", 59.3, 18.1),
    ("Russian_Belgorod", "Modern Reference", "Eastern Europe (Russia)", 50.6, 36.6),
    ("Kazakh", "Modern Reference", "Central Asian Steppe", 48.0, 67.0),
    ("Uzbek", "Modern Reference", "Transoxiana (Uzbekistan)", 41.3, 69.3),
    ("Mongolian", "Modern Reference", "Mongolian Steppe", 47.9, 106.9),
    ("Han_Shanghai", "Modern Reference", "East China", 31.2, 121.5),
    ("Japanese", "Modern Reference", "Japanese Archipelago", 35.7, 139.7),
    ("Korean", "Modern Reference", "Korean Peninsula", 37.6, 127.0),
    ("Kinh_Vietnam", "Modern Reference", "Mainland Southeast Asia", 21.0, 105.8),
]

# 3 One-click sample presets sourced from REAL Eurogenes Global25 modern rows
# (using distinct real populations not identical to the reference rows so distances are realistic ~0.01-0.06)
PRESET_SPECS = [
    (
        "preset-south-asian",
        "South Asian / Indo-Iranian (Punjabi Muslim Ref)",
        "Real Eurogenes Global25 scaled vector: Punjabi_Muslim_India.",
        "Punjabi_Muslim_India",
    ),
    (
        "preset-mediterranean-levant",
        "Eastern Mediterranean & Anatolian (Turkish Aydin Ref)",
        "Real Eurogenes Global25 scaled vector: Turkish_Aydin.",
        "Turkish_Aydin",
    ),
    (
        "preset-northern-european",
        "Northern European (English Cornwall Ref)",
        "Real Eurogenes Global25 scaled vector: English_Cornwall.",
        "English_Cornwall",
    ),
]


def main() -> None:
    ancient = load_sheet(ANCIENT_CSV)
    modern = load_sheet(MODERN_CSV)

    populations = []
    missing = []

    for name, era, region, lat, lng in ANCIENT_SPECS:
        vec = ancient.get(name)
        if vec is None:
            missing.append(f"ancient:{name}")
            continue
        populations.append(
            {
                "name": name,
                "era": era,
                "region": region,
                "latitude": lat,
                "longitude": lng,
                "vector": vec,
            }
        )

    for name, era, region, lat, lng in MODERN_SPECS:
        vec = modern.get(name)
        if vec is None:
            missing.append(f"modern:{name}")
            continue
        populations.append(
            {
                "name": name,
                "era": era,
                "region": region,
                "latitude": lat,
                "longitude": lng,
                "vector": vec,
            }
        )

    presets = []
    for pid, label, desc, source_key in PRESET_SPECS:
        vec = modern.get(source_key)
        if vec is None:
            missing.append(f"preset:{source_key}")
            continue
        presets.append(
            {
                "id": pid,
                "label": label,
                "description": desc,
                "source_population": source_key,
                "vector": vec,
            }
        )

    if missing:
        raise RuntimeError(f"Missing population keys in G25 sheets: {missing}")

    payload = {
        "source": "Eurogenes Global25 (G25) Scaled Population Averages",
        "presets": presets,
        "populations": populations,
    }
    OUT_JSON.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(
        f"Built {OUT_JSON.name} with {len(populations)} real scaled G25 populations "
        f"({len(ANCIENT_SPECS)} ancient + {len(MODERN_SPECS)} modern) and {len(presets)} real presets."
    )


if __name__ == "__main__":
    main()
