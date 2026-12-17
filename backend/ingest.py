"""Ingest real empire GeoJSON index, surname CSV, and Glottolog CLDF into SQLite (origins.db)."""
import csv
import json
import re
import unicodedata
from pathlib import Path

from database import Base, SessionLocal, engine
from models import HistoricalYear, LanguageRecord, SurnameRecord
from country_names import get_country_name

ROOT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT_DIR / "data"
EMPIRES_DIR = DATA_DIR / "empires"
SURNAMES_CSV = DATA_DIR / "surnames" / "common-surnames-by-country.csv"
LANGUAGES_CSV = DATA_DIR / "languages" / "languages.csv"
VALUES_CSV = DATA_DIR / "languages" / "values.csv"

YEAR_PATTERN = re.compile(r"^world_(bc)?(\d+)\.geojson$", re.IGNORECASE)


def normalize_search_text(text: str) -> str:
    """Fold diacritics and lowercase for accent-insensitive search."""
    decomposed = unicodedata.normalize("NFKD", text)
    stripped = "".join(ch for ch in decomposed if not unicodedata.combining(ch))
    return stripped.strip().lower()


def parse_int(val: str | None) -> int | None:
    if val is None:
        return None
    cleaned = val.strip().replace(",", "")
    if not cleaned:
        return None
    try:
        return int(float(cleaned))
    except ValueError:
        return None


def parse_float(val: str | None) -> float | None:
    if val is None:
        return None
    cleaned = val.strip().replace("%", "").replace(",", "")
    if not cleaned:
        return None
    try:
        return float(cleaned)
    except ValueError:
        return None


def parse_year_from_filename(filename: str) -> int | None:
    match = YEAR_PATTERN.match(filename)
    if not match:
        return None
    is_bc = bool(match.group(1))
    year_num = int(match.group(2))
    return -year_num if is_bc else year_num


def load_classifications() -> dict[str, str]:
    """Read Glottolog classification paths from values.csv if present."""
    classifications: dict[str, str] = {}
    if not VALUES_CSV.exists():
        return classifications
    with VALUES_CSV.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            if row.get("Parameter_ID") == "classification":
                lang_id = (row.get("Language_ID") or "").strip()
                val = (row.get("Value") or "").strip()
                if lang_id and val:
                    classifications[lang_id] = val
    return classifications


def ingest() -> None:
    if not SURNAMES_CSV.exists():
        raise FileNotFoundError(f"Missing surnames dataset: {SURNAMES_CSV}")
    if not EMPIRES_DIR.exists():
        raise FileNotFoundError(f"Missing empires directory: {EMPIRES_DIR}")
    if not LANGUAGES_CSV.exists():
        raise FileNotFoundError(f"Missing Glottolog dataset: {LANGUAGES_CSV}")

    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)

    db = SessionLocal()
    try:
        # 1. Index historical empire GeoJSON files
        year_records: list[HistoricalYear] = []
        for geojson_file in sorted(EMPIRES_DIR.glob("*.geojson")):
            year = parse_year_from_filename(geojson_file.name)
            if year is None:
                continue
            data = json.loads(geojson_file.read_text(encoding="utf-8"))
            features = data.get("features", [])
            named_empires = {
                (f.get("properties") or {}).get("NAME")
                for f in features
                if (f.get("properties") or {}).get("NAME")
            }
            year_records.append(
                HistoricalYear(
                    year=year,
                    filename=geojson_file.name,
                    feature_count=len(features),
                    named_empire_count=len(named_empires),
                )
            )

        year_records.sort(key=lambda r: r.year)
        db.add_all(year_records)

        # 2. Load real surname CSV (UTF-8 with BOM)
        surname_records: list[SurnameRecord] = []
        with SURNAMES_CSV.open("r", encoding="utf-8-sig", newline="") as f:
            reader = csv.DictReader(f)
            for row in reader:
                country_code = (row.get("Country") or "").strip().upper()
                localized = (row.get("Localized Name") or "").strip() or None
                romanized = (row.get("Romanized Name") or "").strip() or None
                if not country_code or (not localized and not romanized):
                    continue

                search_parts = []
                if romanized:
                    search_parts.append(normalize_search_text(romanized))
                if localized:
                    search_parts.append(normalize_search_text(localized))
                search_key = " ".join(dict.fromkeys(search_parts))

                surname_records.append(
                    SurnameRecord(
                        country_code=country_code,
                        country_name=get_country_name(country_code),
                        rank=parse_int(row.get("Rank")),
                        row_index=parse_int(row.get("Index")),
                        name_group=(row.get("Name Group") or "").strip() or None,
                        localized_name=localized,
                        romanized_name=romanized,
                        search_key=search_key,
                        count=parse_int(row.get("Count")),
                        percent=parse_float(row.get("Percent")),
                    )
                )

        db.bulk_save_objects(surname_records)

        # 3. Load real Glottolog 5.4 CLDF languages + classification paths
        classifications = load_classifications()
        language_records: list[LanguageRecord] = []
        with LANGUAGES_CSV.open("r", encoding="utf-8-sig", newline="") as f:
            reader = csv.DictReader(f)
            for row in reader:
                glottocode = (row.get("Glottocode") or row.get("ID") or "").strip()
                name = (row.get("Name") or "").strip()
                if not glottocode or not name:
                    continue

                level = (row.get("Level") or "language").strip().lower()
                family_id = (row.get("Family_ID") or "").strip() or None
                lang_id = (row.get("Language_ID") or "").strip() or None
                classification = classifications.get(glottocode)

                parent_id: str | None = None
                if classification:
                    parts = [p for p in classification.split("/") if p]
                    if parts:
                        parent_id = parts[-1]
                        if not family_id:
                            family_id = parts[0]
                elif lang_id:
                    parent_id = lang_id
                elif family_id:
                    parent_id = family_id

                iso_code = (
                    row.get("ISO639P3code") or row.get("Closest_ISO369P3code") or ""
                ).strip() or None

                language_records.append(
                    LanguageRecord(
                        id=glottocode,
                        name=name,
                        search_key=normalize_search_text(name),
                        level=level,
                        family_id=family_id,
                        parent_id=parent_id,
                        classification=classification,
                        latitude=parse_float(row.get("Latitude")),
                        longitude=parse_float(row.get("Longitude")),
                        macroarea=(row.get("Macroarea") or "").strip() or None,
                        iso639p3=iso_code,
                        countries=(row.get("Countries") or "").strip() or None,
                        is_isolate=(row.get("Is_Isolate") or "").strip().lower() == "true",
                    )
                )

        db.bulk_save_objects(language_records)
        db.commit()

        print(f"Indexed {len(year_records)} historical years: {[r.year for r in year_records]}")
        print(f"Ingested {len(surname_records)} surname records into origins.db")
        print(
            f"Ingested {len(language_records)} Glottolog languages/families "
            f"({len(classifications)} classification paths) into origins.db"
        )
    finally:
        db.close()


if __name__ == "__main__":
    ingest()
