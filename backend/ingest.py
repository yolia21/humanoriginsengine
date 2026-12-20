"""Ingest real empire GeoJSON index, global & curated surname origins + classified
US 2010 Census surnames (with `us_census_count` as secondary metadata),
and Glottolog CLDF into SQLite (origins.db).
"""
import csv
import json
import re
import time
import unicodedata
from pathlib import Path
from typing import Any

from sqlalchemy import text

from country_names import get_country_name
from database import Base, SessionLocal, engine
from models import HistoricalYear, LanguageRecord, SurnameRecord
from surname_classifier import SurnameOriginClassifier

ROOT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT_DIR / "data"
EMPIRES_DIR = DATA_DIR / "empires"
SURNAMES_CSV = DATA_DIR / "surnames" / "common-surnames-by-country.csv"
US_CENSUS_SURNAMES_CSV = DATA_DIR / "surnames" / "Names_2010Census.csv"
SOUTH_ASIAN_SURNAMES_CSV = DATA_DIR / "surnames" / "south_asian_surnames.csv"
LANGUAGES_CSV = DATA_DIR / "languages" / "languages.csv"
VALUES_CSV = DATA_DIR / "languages" / "values.csv"

YEAR_PATTERN = re.compile(r"^world_(bc)?(\d+)\.geojson$", re.IGNORECASE)
BATCH_SIZE = 10_000

# display_priority: higher sorts first in search results
PRIORITY_CURATED_ORIGIN = 3
PRIORITY_GLOBAL_REGISTRY = 2
PRIORITY_CLASSIFIED_ORIGIN = 1
PRIORITY_ORIGIN_UNKNOWN = 0


def normalize_search_text(text_val: str) -> str:
    """Fold diacritics and lowercase for accent-insensitive search."""
    decomposed = unicodedata.normalize("NFKD", text_val)
    stripped = "".join(ch for ch in decomposed if not unicodedata.combining(ch))
    return stripped.strip().lower()


def format_census_surname(raw_name: str) -> str:
    cleaned = raw_name.strip()
    if not cleaned:
        return cleaned
    return cleaned.title()


def parse_int(val: str | None) -> int | None:
    if val is None:
        return None
    cleaned = val.strip().replace(",", "")
    if not cleaned or cleaned.startswith("("):
        return None
    try:
        return int(float(cleaned))
    except ValueError:
        return None


def parse_float(val: str | None) -> float | None:
    if val is None:
        return None
    cleaned = val.strip().replace("%", "").replace(",", "")
    if not cleaned or cleaned.startswith("("):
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


def _empty_origin_fields() -> dict[str, Any]:
    return {
        "us_census_count": None,
        "origin_confidence": None,
        "origin_region": None,
        "origin_lng": None,
        "origin_lat": None,
        "linguistic_roots": None,
        "historical_context": None,
        "native_script": None,
        "evolution_notes": None,
    }


def load_classified_surnames() -> tuple[list[dict[str, Any]], dict[str, int]]:
    """Load curated origins + non-US global registries + classify all 162k US Census surnames
    by actual ethnic/geographic origin (storing US Census counts strictly as `us_census_count`).
    """
    dedup_map: dict[tuple[str, str], dict[str, Any]] = {}
    # Exact-match lookup: norm_key -> primary non-US origin record
    exact_origin_by_key: dict[str, dict[str, Any]] = {}
    training_pairs: list[tuple[str, str]] = []

    stats = {
        "curated_origin": 0,
        "global_registry": 0,
        "census_cross_matched": 0,
        "census_classified": 0,
        "census_unknown": 0,
    }

    # 1. Curated South Asian / Gujarati origins (highest priority)
    if SOUTH_ASIAN_SURNAMES_CSV.exists():
        with SOUTH_ASIAN_SURNAMES_CSV.open("r", encoding="utf-8-sig", newline="") as f:
            for row in csv.DictReader(f):
                name = (row.get("surname") or "").strip()
                cc = (row.get("country_code") or "").strip().upper()
                if not name or not cc:
                    continue
                norm_key = normalize_search_text(name)
                rec = {
                    "country_code": cc,
                    "country_name": (row.get("country_name") or get_country_name(cc)).strip(),
                    "rank": None,
                    "row_index": None,
                    "name_group": (row.get("name_group") or "").strip() or None,
                    "localized_name": None,
                    "romanized_name": name,
                    "search_key": norm_key,
                    "count": None,
                    "percent": None,
                    "prop100k": None,
                    "pct_white": None,
                    "pct_black": None,
                    "pct_api": None,
                    "pct_aian": None,
                    "pct_2prace": None,
                    "pct_hispanic": None,
                    "us_census_count": None,
                    "origin_confidence": 1.0,
                    "source": "curated_origin",
                    "display_priority": PRIORITY_CURATED_ORIGIN,
                    "origin_region": (row.get("origin_region") or "").strip() or None,
                    "origin_lng": parse_float(row.get("origin_lng")),
                    "origin_lat": parse_float(row.get("origin_lat")),
                    "linguistic_roots": (row.get("linguistic_roots") or "").strip() or None,
                    "historical_context": (row.get("historical_context") or "").strip() or None,
                    "native_script": (row.get("native_script") or "").strip() or None,
                    "evolution_notes": (row.get("evolution_notes") or "").strip() or None,
                }
                dedup_map[(f"ORIGIN:{cc}", norm_key)] = rec
                exact_origin_by_key[norm_key] = rec
                training_pairs.append((norm_key, cc))
                stats["curated_origin"] += 1

    # 2. Global national surname registries (74 non-US countries; skip US so US is never an origin)
    with SURNAMES_CSV.open("r", encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            country_code = (row.get("Country") or "").strip().upper()
            if not country_code or country_code == "US":
                continue
            localized = (row.get("Localized Name") or "").strip() or None
            romanized = (row.get("Romanized Name") or "").strip() or None
            if not localized and not romanized:
                continue

            primary_norm = normalize_search_text(romanized or localized or "")
            if not primary_norm:
                continue

            search_parts = []
            if romanized:
                search_parts.append(normalize_search_text(romanized))
            if localized:
                search_parts.append(normalize_search_text(localized))
            search_key = " ".join(dict.fromkeys(p for p in search_parts if p))

            key = (country_code, primary_norm)
            if key in dedup_map:
                continue

            rec = {
                "country_code": country_code,
                "country_name": get_country_name(country_code),
                "rank": parse_int(row.get("Rank")),
                "row_index": parse_int(row.get("Index")),
                "name_group": (row.get("Name Group") or "").strip() or None,
                "localized_name": localized,
                "romanized_name": romanized,
                "search_key": search_key,
                "count": parse_int(row.get("Count")),
                "percent": parse_float(row.get("Percent")),
                "prop100k": None,
                "pct_white": None,
                "pct_black": None,
                "pct_api": None,
                "pct_aian": None,
                "pct_2prace": None,
                "pct_hispanic": None,
                "source": "global_registry",
                "display_priority": PRIORITY_GLOBAL_REGISTRY,
                **_empty_origin_fields(),
            }
            rec["origin_confidence"] = 1.0
            dedup_map[key] = rec
            training_pairs.append((primary_norm, country_code))
            stats["global_registry"] += 1

            # Track best global origin record for exact cross-matching (prefer lower rank / higher count)
            prev = exact_origin_by_key.get(primary_norm)
            if prev is None:
                exact_origin_by_key[primary_norm] = rec
            elif prev["source"] != "curated_origin":
                prev_rank = prev["rank"] if prev["rank"] is not None else 999999
                cur_rank = rec["rank"] if rec["rank"] is not None else 999999
                if cur_rank < prev_rank:
                    exact_origin_by_key[primary_norm] = rec

    # 3. Train fast Character 2-5 Gram + Demographic-Prior Classifier
    classifier = SurnameOriginClassifier(alpha=0.35)
    classifier.fit(training_pairs)

    # 4. Ingest & Classify all 162k US 2010 Census surnames by actual ethnic/geographic origin
    if US_CENSUS_SURNAMES_CSV.exists():
        with US_CENSUS_SURNAMES_CSV.open(
            "r", encoding="utf-8-sig", errors="replace", newline=""
        ) as f:
            for row in csv.DictReader(f):
                raw_name = (row.get("name") or "").strip()
                if not raw_name or raw_name.upper() == "ALL OTHER NAMES":
                    continue

                norm_key = normalize_search_text(raw_name)
                if not norm_key:
                    continue

                rank_val = parse_int(row.get("rank"))
                count_val = parse_int(row.get("count"))
                prop100k_val = parse_float(row.get("prop100k"))
                percent_val = (
                    round(prop100k_val / 1000.0, 4)
                    if prop100k_val is not None
                    else None
                )
                pct_white = parse_float(row.get("pctwhite"))
                pct_black = parse_float(row.get("pctblack"))
                pct_api = parse_float(row.get("pctapi"))
                pct_aian = parse_float(row.get("pctaian"))
                pct_2prace = parse_float(row.get("pct2prace"))
                pct_hispanic = parse_float(row.get("pcthispanic"))

                # Step 2.1: Exact global origin cross-match first!
                existing_origin = exact_origin_by_key.get(norm_key)
                if existing_origin is not None:
                    existing_origin["us_census_count"] = count_val
                    if existing_origin["count"] is None:
                        existing_origin["count"] = count_val
                    existing_origin["prop100k"] = prop100k_val
                    existing_origin["pct_white"] = pct_white
                    existing_origin["pct_black"] = pct_black
                    existing_origin["pct_api"] = pct_api
                    existing_origin["pct_aian"] = pct_aian
                    existing_origin["pct_2prace"] = pct_2prace
                    existing_origin["pct_hispanic"] = pct_hispanic
                    stats["census_cross_matched"] += 1
                    continue

                # Step 2.2: Predict actual ethnic/geographic origin via n-gram + demographic priors
                pred_cc, pred_origin, pred_conf = classifier.predict(
                    norm_key,
                    pct_white=pct_white,
                    pct_black=pct_black,
                    pct_api=pct_api,
                    pct_aian=pct_aian,
                    pct_hispanic=pct_hispanic,
                    confidence_threshold=0.35,
                )

                is_unknown = pred_cc == "XX"
                if is_unknown:
                    stats["census_unknown"] += 1
                else:
                    stats["census_classified"] += 1

                dedup_key = (pred_cc, norm_key)
                if dedup_key in dedup_map:
                    continue

                display_name = format_census_surname(raw_name)
                dedup_map[dedup_key] = {
                    "country_code": pred_cc,
                    "country_name": pred_origin,
                    "rank": rank_val,
                    "row_index": rank_val,
                    "name_group": "Origin Unknown" if is_unknown else "Classified Origin",
                    "localized_name": None,
                    "romanized_name": display_name,
                    "search_key": norm_key,
                    "count": count_val,
                    "percent": percent_val,
                    "prop100k": prop100k_val,
                    "pct_white": pct_white,
                    "pct_black": pct_black,
                    "pct_api": pct_api,
                    "pct_aian": pct_aian,
                    "pct_2prace": pct_2prace,
                    "pct_hispanic": pct_hispanic,
                    "us_census_count": count_val,
                    "origin_confidence": pred_conf,
                    "source": "origin_unknown" if is_unknown else "classified_origin",
                    "display_priority": (
                        PRIORITY_ORIGIN_UNKNOWN
                        if is_unknown
                        else PRIORITY_CLASSIFIED_ORIGIN
                    ),
                    "origin_region": None,
                    "origin_lng": None,
                    "origin_lat": None,
                    "linguistic_roots": None,
                    "historical_context": None,
                    "native_script": None,
                    "evolution_notes": None,
                }

    return list(dedup_map.values()), stats


def ingest() -> None:
    t0 = time.perf_counter()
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
        db.execute(text("PRAGMA synchronous = OFF"))
        db.execute(text("PRAGMA journal_mode = MEMORY"))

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
        db.flush()

        # 2. Load & classify all global + curated + US Census surnames by actual origin
        surname_rows, s_stats = load_classified_surnames()
        surname_insert = SurnameRecord.__table__.insert()
        for start in range(0, len(surname_rows), BATCH_SIZE):
            db.execute(surname_insert, surname_rows[start : start + BATCH_SIZE])

        # 3. Load real Glottolog 5.4 CLDF languages + classification paths
        classifications = load_classifications()
        language_rows: list[dict[str, Any]] = []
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

                language_rows.append(
                    {
                        "id": glottocode,
                        "name": name,
                        "search_key": normalize_search_text(name),
                        "level": level,
                        "family_id": family_id,
                        "parent_id": parent_id,
                        "classification": classification,
                        "latitude": parse_float(row.get("Latitude")),
                        "longitude": parse_float(row.get("Longitude")),
                        "macroarea": (row.get("Macroarea") or "").strip() or None,
                        "iso639p3": iso_code,
                        "countries": (row.get("Countries") or "").strip() or None,
                        "is_isolate": (row.get("Is_Isolate") or "").strip().lower() == "true",
                    }
                )

        lang_insert = LanguageRecord.__table__.insert()
        for start in range(0, len(language_rows), BATCH_SIZE):
            db.execute(lang_insert, language_rows[start : start + BATCH_SIZE])

        db.commit()
        elapsed = time.perf_counter() - t0

        print(f"Indexed {len(year_records)} historical years: {[r.year for r in year_records]}")
        print(
            f"Ingested {len(surname_rows):,} origin-classified surname records into origins.db: "
            f"{s_stats}"
        )
        print(
            f"Ingested {len(language_rows):,} Glottolog languages/families "
            f"({len(classifications):,} classification paths) into origins.db in {elapsed:.2f}s"
        )
    finally:
        db.close()


if __name__ == "__main__":
    ingest()
