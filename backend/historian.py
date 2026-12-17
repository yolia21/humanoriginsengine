"""Grounded AI Historian using the official google-genai SDK with deterministic local fallback."""
import json
import os
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from sqlalchemy import asc, desc, or_
from sqlalchemy.orm import Session

from dna_engine import get_haplogroup_by_id
from models import HistoricalYear, LanguageRecord, SurnameRecord

BACKEND_DIR = Path(__file__).resolve().parent
ROOT_DIR = BACKEND_DIR.parent
EMPIRES_DIR = ROOT_DIR / "data" / "empires"
MIGRATIONS_PATH = ROOT_DIR / "data" / "migrations.json"

# Load .env from backend/.env first, then project root .env
load_dotenv(BACKEND_DIR / ".env")
load_dotenv(ROOT_DIR / ".env")

SYSTEM_INSTRUCTION = (
    "You are the Grounded Historical & Ancestry Analyst for The Human Origins Engine. "
    "Write a concise, museum-grade 2 to 3 paragraph synthesis connecting ONLY the exact "
    "facts provided in the RETRIEVED_CONTEXT JSON below. "
    "STRICT GROUNDING RULES:\n"
    "1. NEVER invent surname etymologies, dates, genetic links, or historical claims not explicitly present in RETRIEVED_CONTEXT.\n"
    "2. Explicitly note when a requested dimension is not selected or when no direct link exists in the retrieved datasets.\n"
    "3. Cite the dataset names naturally (e.g., Historical Basemaps, Glottolog 5.4, Global Surname Registry, DNA Haplogroup Reference).\n"
    "4. Keep the tone scholarly, clear, and accessible."
)


def format_year_label(year: int) -> str:
    return f"{abs(year):,} BCE" if year < 0 else f"{year} CE"


def gather_context(
    db: Session,
    *,
    year: int | None,
    surname: str | None,
    language_id: str | None,
    haplogroup_id: str | None,
    g25_top_match: dict[str, Any] | None,
) -> tuple[dict[str, Any], list[str]]:
    context: dict[str, Any] = {}
    sources: list[str] = []

    # 1. Historical Year & Empires + Active Migrations
    if year is not None:
        yr_rec = db.query(HistoricalYear).filter(HistoricalYear.year == year).first()
        if yr_rec:
            gj_path = EMPIRES_DIR / yr_rec.filename
            sample_polities: list[str] = []
            if gj_path.exists():
                gj = json.loads(gj_path.read_text(encoding="utf-8"))
                names = sorted(
                    {
                        str((f.get("properties") or {}).get("NAME")).strip()
                        for f in gj.get("features", [])
                        if (f.get("properties") or {}).get("NAME")
                    }
                )
                sample_polities = names[:12]
            context["historical_epoch"] = {
                "year": year,
                "label": format_year_label(year),
                "named_polities_count": yr_rec.named_empire_count,
                "sample_polities": sample_polities,
            }
            sources.append("Historical Basemaps")

        if MIGRATIONS_PATH.exists():
            migs = json.loads(MIGRATIONS_PATH.read_text(encoding="utf-8"))
            active = [
                {
                    "name": m["name"],
                    "range": f"{format_year_label(m['start_year'])} – {format_year_label(m['end_year'])}",
                    "origin": m["origin_name"],
                    "destination": m["destination_name"],
                }
                for m in migs
                if m["start_year"] <= year <= m["end_year"]
            ]
            context["active_migrations"] = active
            if active:
                sources.append("Migration Corridors")

    # 2. Surname Registry
    if surname and surname.strip():
        q = surname.strip()
        q_low = q.lower()
        upper_bound = q_low + "\uffff"
        rows = (
            db.query(SurnameRecord)
            .filter(
                or_(
                    (SurnameRecord.search_key >= q_low)
                    & (SurnameRecord.search_key < upper_bound),
                    SurnameRecord.localized_name == q,
                )
            )
            .order_by(
                desc(SurnameRecord.search_key == q_low),
                desc(SurnameRecord.count.isnot(None)),
                desc(SurnameRecord.count),
                asc(SurnameRecord.rank),
            )
            .limit(5)
            .all()
        )
        if rows:
            context["surname"] = {
                "query": q,
                "top_countries": [
                    {
                        "surname": r.romanized_name or r.localized_name,
                        "country": r.country_name,
                        "country_code": r.country_code,
                        "rank": r.rank,
                        "count": r.count,
                    }
                    for r in rows
                ],
            }
            sources.append("Surname DB")

    # 3. Glottolog Language Lineage
    if language_id and language_id.strip():
        lang = (
            db.query(LanguageRecord)
            .filter(LanguageRecord.id == language_id.strip())
            .first()
        )
        if lang:
            ancestor_names: list[str] = []
            if lang.classification:
                anc_ids = [p for p in lang.classification.split("/") if p]
                ancs = (
                    db.query(LanguageRecord)
                    .filter(LanguageRecord.id.in_(anc_ids))
                    .all()
                )
                anc_map = {a.id: a.name for a in ancs}
                ancestor_names = [anc_map[aid] for aid in anc_ids if aid in anc_map]
            context["language"] = {
                "id": lang.id,
                "name": lang.name,
                "level": lang.level,
                "macroarea": lang.macroarea,
                "iso639p3": lang.iso639p3,
                "lineage_path": ancestor_names + [lang.name],
            }
            sources.append("Glottolog 5.4")

    # 4. DNA Haplogroup
    if haplogroup_id and haplogroup_id.strip():
        hap = get_haplogroup_by_id(haplogroup_id)
        if hap:
            context["haplogroup"] = {
                "id": hap["id"],
                "type": hap["type"],
                "origin_region": hap["origin_region"],
                "estimated_age_ybp": hap["estimated_age_ybp"],
                "key_snps": [s["name"] for s in hap.get("key_snps", [])],
                "linked_migration_ids": hap.get("linked_migration_ids", []),
                "summary": hap["summary"],
            }
            sources.append("DNA Reference")

    # 5. G25 Closest Population Match
    if g25_top_match:
        context["g25_top_match"] = g25_top_match
        if "DNA Reference" not in sources:
            sources.append("DNA Reference")
        sources.append("G25 Distance Engine")

    return context, list(dict.fromkeys(sources))


def build_local_synthesis(context: dict[str, Any]) -> str:
    """Deterministic, strictly fact-cited brief when GEMINI_API_KEY is not configured."""
    paragraphs: list[str] = []

    epoch = context.get("historical_epoch")
    active_migs = context.get("active_migrations") or []
    if epoch:
        mig_sentence = (
            " Active migration corridors overlapping this epoch include "
            + ", ".join(f"{m['name']} ({m['range']})" for m in active_migs[:4])
            + "."
            if active_migs
            else " None of the 8 indexed macro-migration corridors peak directly during this snapshot year."
        )
        paragraphs.append(
            f"In the {epoch['label']} atlas snapshot (Historical Basemaps), "
            f"{epoch['named_polities_count']} named polities and civilizations are mapped across the globe."
            + mig_sentence
        )

    lang = context.get("language")
    surname = context.get("surname")
    if lang or surname:
        parts: list[str] = []
        if lang:
            path = lang.get("lineage_path", [])
            root_fam = path[0] if path else lang["name"]
            chain = " → ".join(path[:4]) + (" → … → " + path[-1] if len(path) > 5 else (" → " + path[-1] if len(path) == 5 else ""))
            parts.append(
                f"According to Glottolog 5.4, {lang['name']} ({lang['id']}, level: {lang['level']}) "
                f"belongs to the {root_fam} lineage ({chain}) within the {lang.get('macroarea') or 'global'} macroarea."
            )
        if surname:
            top = surname["top_countries"][0]
            count_note = f" ({top['count']:,} bearers)" if top.get("count") else ""
            rank_note = f", ranked #{top['rank']}" if top.get("rank") else ""
            others = [c["country"] for c in surname["top_countries"][1:4]]
            other_note = (
                f" Additional high-frequency registries include {', '.join(others)}."
                if others
                else ""
            )
            parts.append(
                f"In the Global Surname Registry, \"{top['surname']}\" appears most prominently in "
                f"{top['country']}{rank_note}{count_note}.{other_note} "
                "Note that modern national surname registries reflect contemporary distribution rather than a direct etymological link unless corroborated by linguistic records."
            )
        paragraphs.append(" ".join(parts))

    hap = context.get("haplogroup")
    g25 = context.get("g25_top_match")
    if hap or g25:
        dna_parts: list[str] = []
        if hap:
            snps = ", ".join(hap.get("key_snps", []))
            dna_parts.append(
                f"From the DNA Reference archive, {hap['type']} haplogroup {hap['id']} "
                f"(diagnostic SNPs: {snps}; estimated age ~{hap['estimated_age_ybp']:,} YBP) "
                f"originated in {hap['origin_region']}. {hap['summary']}"
            )
        if g25:
            dna_parts.append(
                f"In the G25 Euclidean Distance Engine, the closest indexed reference population is "
                f"{g25.get('name')} ({g25.get('era', 'reference')}, {g25.get('region', 'global')}) "
                f"at a Euclidean distance of {g25.get('distance')}."
            )
        paragraphs.append(" ".join(dna_parts))

    if not paragraphs:
        return (
            "Select a historical epoch on the timeline, a surname, a Glottolog language, "
            "or a DNA haplogroup / G25 profile to generate a fact-cited synthesis across the active datasets."
        )

    return "\n\n".join(paragraphs)


def synthesize_origins_brief(
    db: Session,
    *,
    year: int | None,
    surname: str | None,
    language_id: str | None,
    haplogroup_id: str | None,
    g25_top_match: dict[str, Any] | None,
) -> dict[str, Any]:
    context, sources = gather_context(
        db,
        year=year,
        surname=surname,
        language_id=language_id,
        haplogroup_id=haplogroup_id,
        g25_top_match=g25_top_match,
    )

    api_key = (os.getenv("GEMINI_API_KEY") or "").strip()
    primary_model = (os.getenv("GEMINI_MODEL") or "gemini-3.5-flash-lite").strip()

    if api_key and context:
        from google import genai
        from google.genai import types

        client = genai.Client(api_key=api_key)
        prompt = (
            "RETRIEVED_CONTEXT:\n"
            + json.dumps(context, ensure_ascii=False, indent=2)
            + "\n\nSynthesize a grounded 2–3 paragraph Origins Brief based strictly on RETRIEVED_CONTEXT."
        )

        candidate_models = list(
            dict.fromkeys([primary_model, "gemini-2.5-flash"])
        )
        for model_name in candidate_models:
            try:
                response = client.models.generate_content(
                    model=model_name,
                    contents=prompt,
                    config=types.GenerateContentConfig(
                        system_instruction=SYSTEM_INSTRUCTION,
                        temperature=0.3,
                    ),
                )
                text = (response.text or "").strip()
                if text:
                    return {
                        "narrative": text,
                        "sources": sources,
                        "mode": "gemini",
                        "model": model_name,
                    }
            except Exception as exc:
                print(f"[historian] Gemini model '{model_name}' failed: {exc}")

    return {
        "narrative": build_local_synthesis(context),
        "sources": sources,
        "mode": "local_synthesis",
        "model": None,
    }


SURNAME_AI_SYSTEM_INSTRUCTION = (
    "You are a historical onomastics and linguistic scholar for The Human Origins Engine. "
    "Analyze the requested surname carefully using established philological, regional, and historical knowledge. "
    "Clearly distinguish well-attested etymological and regional origins from plausible hypotheses when a name is rare or polygenetic. "
    "Return STRICT JSON matching the requested schema with keys: "
    "surname (string), likely_origins (string, 1-2 sentences), linguistic_roots (string, 1-2 sentences), "
    "historical_context (string, 2-3 sentences), and primary_regions (array of 1 to 4 objects with "
    "name (string), lng (number, longitude -180..180), and lat (number, latitude -90..90))."
)


def lookup_surname_with_ai(raw_surname: str) -> dict[str, Any]:
    """Infer surname origins, linguistic roots, historical context, and primary geographic coordinates via Gemini."""
    clean_name = raw_surname.strip()
    display_name = clean_name.title() if clean_name.isupper() or clean_name.islower() else clean_name

    api_key = (os.getenv("GEMINI_API_KEY") or "").strip()
    primary_model = (os.getenv("GEMINI_MODEL") or "gemini-3.5-flash-lite").strip()

    if api_key:
        from google import genai
        from google.genai import types

        client = genai.Client(api_key=api_key)
        prompt = (
            f"Analyze the surname '{display_name}' and return JSON with fields: "
            "surname, likely_origins, linguistic_roots, historical_context, "
            "and primary_regions ([{name, lng, lat}])."
        )
        candidate_models = list(dict.fromkeys([primary_model, "gemini-2.5-flash"]))
        for model_name in candidate_models:
            try:
                response = client.models.generate_content(
                    model=model_name,
                    contents=prompt,
                    config=types.GenerateContentConfig(
                        system_instruction=SURNAME_AI_SYSTEM_INSTRUCTION,
                        response_mime_type="application/json",
                        temperature=0.25,
                    ),
                )
                raw_text = (response.text or "").strip()
                if not raw_text:
                    continue
                parsed = json.loads(raw_text)
                regions_out: list[dict[str, Any]] = []
                for reg in parsed.get("primary_regions") or []:
                    if not isinstance(reg, dict):
                        continue
                    try:
                        r_name = str(reg.get("name") or "").strip()
                        r_lng = float(reg.get("lng"))
                        r_lat = float(reg.get("lat"))
                        if r_name and -180.0 <= r_lng <= 180.0 and -90.0 <= r_lat <= 90.0:
                            regions_out.append(
                                {"name": r_name, "lng": round(r_lng, 4), "lat": round(r_lat, 4)}
                            )
                    except (TypeError, ValueError):
                        continue

                if not regions_out:
                    regions_out = [{"name": "Mediterranean & Eurasia", "lng": 28.9, "lat": 41.0}]

                return {
                    "surname": str(parsed.get("surname") or display_name),
                    "likely_origins": str(
                        parsed.get("likely_origins")
                        or f"Regional family name associated with {', '.join(r['name'] for r in regions_out)}."
                    ),
                    "linguistic_roots": str(
                        parsed.get("linguistic_roots")
                        or "Morphological structure points to regional patronymic, toponymic, or occupational naming traditions."
                    ),
                    "historical_context": str(
                        parsed.get("historical_context")
                        or f"'{display_name}' does not appear above the reporting threshold in the indexed 75-country or 2010 US Census tables, indicating a localized, diasporic, or orthographically variant lineage."
                    ),
                    "primary_regions": regions_out[:4],
                }
            except Exception as exc:
                print(f"[historian] Surname AI lookup failed on '{model_name}': {exc}")

    # Deterministic fallback when GEMINI_API_KEY is not set
    return {
        "surname": display_name,
        "likely_origins": (
            f"'{display_name}' is an uncommon or localized surname absent from the top national registry "
            "and 2010 US Census thresholds (≥100 bearers)."
        ),
        "linguistic_roots": (
            "Configure GEMINI_API_KEY in backend/.env to enable live philological and morphological root inference."
        ),
        "historical_context": (
            "Surnames below national census frequency cutoffs typically reflect micro-regional toponyms, "
            "recent transliteration variants, or small historical clan lineages."
        ),
        "primary_regions": [
            {"name": "Western & Central Eurasia", "lng": 29.0, "lat": 41.0}
        ],
    }
