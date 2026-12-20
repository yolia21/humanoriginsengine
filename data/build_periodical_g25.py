"""Build curated, globally representative Bronze Age and Iron Age G25 reference panels
strictly from real scaled G25 samples bundled in the repository.

Outputs:
  - data/dna/g25_bronze_age.json
  - data/dna/g25_iron_age.json
  - frontend/public/data/g25_bronze_age.json
  - frontend/public/data/g25_iron_age.json
"""
import json
import shutil
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR / "backend"))

from dna_engine import load_g25_reference  # noqa: E402

DNA_DIR = ROOT_DIR / "data" / "dna"
PUBLIC_DATA_DIR = ROOT_DIR / "frontend" / "public" / "data"


BRONZE_AGE_SPEC = [
    {
        "group_key": "Western_Steppe_BA",
        "group": "Western Steppe (Yamnaya / Sintashta)",
        "region": "Pontic-Caspian & Ural Steppe",
        "lat": 49.5,
        "lon": 54.0,
        "color": "#818cf8",
        "samples": ["Yamnaya_RUS_Kalmykia", "RUS_Sintashta_MLBA"],
    },
    {
        "group_key": "Indus_Valley_Civilization",
        "group": "Indus Valley Civilization (IVC)",
        "region": "Indus Basin & Helmand",
        "lat": 27.3,
        "lon": 68.1,
        "color": "#10b981",
        "samples": ["IRN_Shahr_I_Sokhta_BA2"],
    },
    {
        "group_key": "BMAC_Central_Asia",
        "group": "BMAC (Oxus Civilization)",
        "region": "Bactria-Margiana (Turkmenistan / Uzbekistan)",
        "lat": 38.2,
        "lon": 62.0,
        "color": "#f59e0b",
        "samples": ["TKM_Gonur1_BA", "UZB_Sappali_Tepe_BA"],
    },
    {
        "group_key": "Anatolian_BA",
        "group": "Anatolian Bronze Age",
        "region": "Central & Western Anatolia",
        "lat": 39.0,
        "lon": 33.2,
        "color": "#38bdf8",
        "samples": ["TUR_Kaman-Kalehoyuk_MLBA", "TUR_Isparta_EBA", "TUR_Ovaoren_EBA"],
    },
    {
        "group_key": "Levantine_Canaanite_BA",
        "group": "Levantine / Canaanite BA",
        "region": "Levant (Sidon / Megiddo)",
        "lat": 33.1,
        "lon": 35.4,
        "color": "#fbbf24",
        "samples": ["Levant_Sidon_MBA", "Levant_Megiddo_MLBA", "Levant_Baqah_BA"],
    },
    {
        "group_key": "Iranian_Mesopotamian_BA",
        "group": "Iranian Plateau BA",
        "region": "Zagros & Iranian Plateau",
        "lat": 35.5,
        "lon": 48.5,
        "color": "#fb923c",
        "samples": ["IRN_Hajji_Firuz_BA", "IRN_Shahr_I_Sokhta_BA1"],
    },
    {
        "group_key": "European_Bell_Beaker_Unetice",
        "group": "European Bell Beaker / Unetice",
        "region": "Central & Western Europe",
        "lat": 49.5,
        "lon": 12.0,
        "color": "#60a5fa",
        "samples": ["Bell_Beaker_Bavaria", "Bell_Beaker_England", "CZE_Unetice_EBA"],
    },
    {
        "group_key": "European_Corded_Ware",
        "group": "European Corded Ware",
        "region": "Northern & Eastern Europe",
        "lat": 54.5,
        "lon": 21.0,
        "color": "#6366f1",
        "samples": ["Corded_Ware_Baltic", "Corded_Ware_CZE"],
    },
    {
        "group_key": "Aegean_Minoan_Mycenaean",
        "group": "Aegean (Minoan / Mycenaean)",
        "region": "Crete & Peloponnese",
        "lat": 36.8,
        "lon": 23.8,
        "color": "#e879f9",
        "samples": ["GRC_Minoan_Lassithi", "GRC_Mycenaean"],
    },
    {
        "group_key": "Yellow_River_East_Asian_BA",
        "group": "Yellow River / East Asian BA",
        "region": "Yellow River Basin (China)",
        "lat": 35.2,
        "lon": 113.5,
        "color": "#f43f5e",
        "samples": ["CHN_Yellow_River_LN", "CHN_Yellow_River_LBIA"],
    },
    {
        "group_key": "Southeast_Asian_BA",
        "group": "Southeast Asian BA",
        "region": "Mainland Southeast Asia",
        "lat": 18.5,
        "lon": 104.5,
        "color": "#14b8a6",
        "samples": ["VNM_BA", "LAO_BA"],
    },
    {
        "group_key": "Siberian_Baikal_BA",
        "group": "Siberian / Baikal BA",
        "region": "Lake Baikal & Siberia",
        "lat": 53.5,
        "lon": 107.5,
        "color": "#22d3ee",
        "samples": ["RUS_Baikal_BA", "RUS_Baikal_EBA"],
    },
    {
        "group_key": "North_African_Maghreb",
        "group": "North African / Maghreb",
        "region": "Maghreb & Canary Islands",
        "lat": 33.0,
        "lon": -6.0,
        "color": "#d97706",
        "samples": ["MAR_LN", "Canary_Islands_Guanche"],
    },
    {
        "group_key": "East_African_Pastoralist_BA",
        "group": "East African Pastoralist BA",
        "region": "Rift Valley (Kenya)",
        "lat": 0.5,
        "lon": 36.3,
        "color": "#a3e635",
        "samples": ["KEN_Early_Pastoral_N", "KEN_HyraxHill_2300BP"],
    },
    {
        "group_key": "Sub-Saharan_African",
        "group": "Sub-Saharan African",
        "region": "West, East & Southern Africa",
        "lat": 3.0,
        "lon": 16.0,
        "color": "#84cc16",
        "samples": ["Yoruba", "Bantu_Kenya", "ZAF_2000BP"],
    },
    {
        "group_key": "Amerindian_Ancient",
        "group": "Indigenous Americas",
        "region": "Andes & South America",
        "lat": -14.0,
        "lon": -71.0,
        "color": "#a855f7",
        "samples": ["PER_Cuncaicha_3300BP", "PER_LaGalgada_4100BP", "BRA_Laranjeiras_I_4300BP"],
    },
]

IRON_AGE_SPEC = [
    {
        "group_key": "Indo-Aryan_Gandhara_IA",
        "group": "Indo-Aryan / Gandhara (Swat IA)",
        "region": "Swat Valley & Gandhara",
        "lat": 34.7,
        "lon": 72.3,
        "color": "#10b981",
        "samples": ["PAK_Aligrama_IA", "PAK_Barikot_IA", "PAK_Arkotkila_IA"],
    },
    {
        "group_key": "Iranian_Median_Persian_IA",
        "group": "Iranian / Median-Persian IA",
        "region": "Northwestern Iran (Hasanlu)",
        "lat": 37.0,
        "lon": 45.5,
        "color": "#f59e0b",
        "samples": ["IRN_Hasanlu_IA"],
    },
    {
        "group_key": "Scythian_Saka_Sarmatian_IA",
        "group": "Scythian / Saka / Sarmatian",
        "region": "Eurasian Steppe",
        "lat": 48.0,
        "lon": 62.0,
        "color": "#818cf8",
        "samples": ["Saka_Kazakh_steppe", "Sarmatian_RUS_Pokrovka", "Scythian_MDA"],
    },
    {
        "group_key": "Anatolian_IA",
        "group": "Anatolian / Phrygian-era IA",
        "region": "Central & Southern Anatolia",
        "lat": 38.6,
        "lon": 33.8,
        "color": "#38bdf8",
        "samples": ["TUR_Alalakh_MLBA", "TUR_Kaman-Kalehoyuk_MLBA"],
    },
    {
        "group_key": "Levantine_Phoenician_IA",
        "group": "Levantine / Phoenician IA",
        "region": "Coastal Levant (Ashkelon / Megiddo)",
        "lat": 32.1,
        "lon": 34.9,
        "color": "#fbbf24",
        "samples": ["Levant_Ashkelon_IA1", "Levant_Ashkelon_IA2", "Levant_Megiddo_IA"],
    },
    {
        "group_key": "Arabian_Peninsula_IA",
        "group": "Arabian Peninsula",
        "region": "Arabian Peninsula",
        "lat": 23.5,
        "lon": 45.0,
        "color": "#fb923c",
        "samples": ["BedouinB", "Saudi", "Yemenite_Al_Jawf"],
    },
    {
        "group_key": "Italic_Roman_IA",
        "group": "Italic / Roman-Era IA",
        "region": "Central Italy (Latium / Etruria)",
        "lat": 42.1,
        "lon": 12.5,
        "color": "#e879f9",
        "samples": ["ITA_Rome_Latini_IA", "ITA_Etruscan", "ITA_Ardea_Latini_IA"],
    },
    {
        "group_key": "Celtic_Gaul_Hallstatt_IA",
        "group": "Celtic / Hallstatt / Britain IA",
        "region": "Western & Central Europe",
        "lat": 48.5,
        "lon": 5.0,
        "color": "#60a5fa",
        "samples": ["CZE_Hallstatt_Bylany", "England_IA", "Iberia_East_IA"],
    },
    {
        "group_key": "Germanic_Nordic_IA",
        "group": "Germanic / Nordic IA",
        "region": "Scandinavia & Jutland",
        "lat": 57.5,
        "lon": 12.5,
        "color": "#22d3ee",
        "samples": ["SWE_IA", "VK2020_DNK_Jutland_IA"],
    },
    {
        "group_key": "Balto-Slavic_IA",
        "group": "Balto-Slavic / Baltic IA",
        "region": "Eastern Baltic",
        "lat": 57.0,
        "lon": 24.5,
        "color": "#6366f1",
        "samples": ["Baltic_EST_IA", "Baltic_LTU_BA"],
    },
    {
        "group_key": "Greek_Hellenistic_IA",
        "group": "Greek / Hellenistic",
        "region": "Aegean & Eastern Mediterranean",
        "lat": 37.5,
        "lon": 23.7,
        "color": "#ec4899",
        "samples": ["GRC_Mycenaean", "EGY_Hellenistic"],
    },
    {
        "group_key": "East_Asian_IA",
        "group": "East Asian / Han-Era IA",
        "region": "Yellow River & Northeast Asia",
        "lat": 36.0,
        "lon": 114.0,
        "color": "#f43f5e",
        "samples": ["CHN_Upper_Yellow_River_IA", "CHN_Yellow_River_LBIA", "CHN_Amur_River_Xianbei_IA"],
    },
    {
        "group_key": "Southeast_Asian_IA",
        "group": "Southeast Asian IA",
        "region": "Mainland Southeast Asia",
        "lat": 16.5,
        "lon": 102.5,
        "color": "#14b8a6",
        "samples": ["THA_IA", "VNM_BA_Dong_Son_Culture"],
    },
    {
        "group_key": "North_African_Berber_IA",
        "group": "North African / Berber IA",
        "region": "Maghreb & Nile Delta",
        "lat": 31.5,
        "lon": -5.5,
        "color": "#d97706",
        "samples": ["Canary_Islands_Guanche", "Berber_MAR_TIZ", "EGY_Late_Period"],
    },
    {
        "group_key": "Sub-Saharan_African",
        "group": "Sub-Saharan African",
        "region": "Sub-Saharan Africa",
        "lat": 2.5,
        "lon": 18.0,
        "color": "#84cc16",
        "samples": ["KEN_IA_Deloraine", "Yoruba", "Bantu_Kenya"],
    },
    {
        "group_key": "Amerindian_Ancient",
        "group": "Indigenous Americas",
        "region": "Mesoamerica & Andes",
        "lat": 5.0,
        "lon": -85.0,
        "color": "#a855f7",
        "samples": ["PER_Cuncaicha_3300BP", "MEX_Pericues"],
    },
]


def build_panel(spec: list[dict], pop_by_name: dict[str, list[float]], era_label: str) -> dict:
    entries = []
    for grp in spec:
        for sname in grp["samples"]:
            if sname not in pop_by_name:
                raise KeyError(f"Sample '{sname}' not found in bundled G25 dataset!")
            coords = pop_by_name[sname]
            assert len(coords) == 25, f"Expected 25 dims for {sname}, got {len(coords)}"
            entries.append(
                {
                    "id": f"{grp['group_key']}:{sname}",
                    "label": sname,
                    "group": grp["group"],
                    "group_key": grp["group_key"],
                    "category": era_label,
                    "region": grp["region"],
                    "lat": grp["lat"],
                    "lon": grp["lon"],
                    "color": grp["color"],
                    "coords": [round(float(x), 7) for x in coords],
                }
            )
    return {"version": 1, "era": era_label, "entries": entries}


def main() -> None:
    ref = load_g25_reference()
    pop_by_name: dict[str, list[float]] = {}
    for p in ref["populations"]:
        # Prefer ancient if duplicate name exists
        if p["name"] not in pop_by_name or p["era"] == "ancient":
            pop_by_name[p["name"]] = p["vector"]

    ba_panel = build_panel(BRONZE_AGE_SPEC, pop_by_name, "Bronze Age")
    ia_panel = build_panel(IRON_AGE_SPEC, pop_by_name, "Iron Age")

    DNA_DIR.mkdir(parents=True, exist_ok=True)
    PUBLIC_DATA_DIR.mkdir(parents=True, exist_ok=True)

    ba_path = DNA_DIR / "g25_bronze_age.json"
    ia_path = DNA_DIR / "g25_iron_age.json"
    ba_path.write_text(json.dumps(ba_panel, indent=2), encoding="utf-8")
    ia_path.write_text(json.dumps(ia_panel, indent=2), encoding="utf-8")

    shutil.copy2(ba_path, PUBLIC_DATA_DIR / "g25_bronze_age.json")
    shutil.copy2(ia_path, PUBLIC_DATA_DIR / "g25_iron_age.json")

    print(
        f"Built Bronze Age panel: {len(ba_panel['entries'])} real samples across {len(BRONZE_AGE_SPEC)} pools -> {ba_path}"
    )
    print(
        f"Built Iron Age panel:   {len(ia_panel['entries'])} real samples across {len(IRON_AGE_SPEC)} pools -> {ia_path}"
    )


if __name__ == "__main__":
    main()
