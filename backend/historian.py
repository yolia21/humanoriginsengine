"""Grounded AI Historian using the official google-genai SDK with deterministic local fallback."""
import json
import math
import os
from collections import defaultdict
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
    "2. Explicitly distinguish contemporary census residence (e.g., 'United States (2010 Census Residence)') from historical or ethnic surname origins—NEVER call a US Census residence entry an 'American' origin.\n"
    "3. When referencing historical polities, highlight the largest major empires listed in `major_polities`.\n"
    "4. Vary your opening sentence naturally to fit the selected era, region, and active evidence; NEVER use a repetitive boilerplate opening like 'During the historical epoch of X, represented by Y named polities...'.\n"
    "5. Cite dataset names naturally (Historical Basemaps, Glottolog 5.4, Global Surname Registry, DNA Reference) and keep the tone scholarly, vivid, and concise."
)

_NON_STATE_KEYWORDS = (
    "hunter-gatherer",
    "hunter gatherer",
    "hunters",
    "farmers",
    "pastoralist",
    "pastoral nomads",
    "peoples",
    "cultures",
    "tribes",
    "siberians",
    "touareg",
    "khoisan",
    "thule",
    "tupis",
    "tungus",
    "austronesians",
)
_POLITY_AREA_CACHE: dict[str, list[str]] = {}


def _ring_area_spherical(ring: list[Any]) -> float:
    if len(ring) < 3:
        return 0.0
    mean_lat = sum(pt[1] for pt in ring) / len(ring)
    cos_lat = max(0.05, math.cos(math.radians(mean_lat)))
    area = 0.0
    n = len(ring)
    for i in range(n):
        x1, y1 = ring[i][0], ring[i][1]
        x2, y2 = ring[(i + 1) % n][0], ring[(i + 1) % n][1]
        if abs(x2 - x1) > 180:
            continue
        area += x1 * y2 - x2 * y1
    return abs(area) * 0.5 * cos_lat


def _geometry_area(geom: dict[str, Any] | None) -> float:
    if not geom:
        return 0.0
    gtype = geom.get("type")
    coords = geom.get("coordinates") or []
    if gtype == "Polygon" and coords:
        return _ring_area_spherical(coords[0])
    if gtype == "MultiPolygon":
        return sum(_ring_area_spherical(poly[0]) for poly in coords if poly)
    return 0.0


def rank_major_polities(gj_path: Path, top_k: int = 8) -> list[str]:
    """Rank named empires/polities in a GeoJSON snapshot from largest to smallest
    spherical geographic footprint (never alphabetically).
    """
    cache_key = str(gj_path)
    if cache_key in _POLITY_AREA_CACHE:
        return _POLITY_AREA_CACHE[cache_key][:top_k]

    gj = json.loads(gj_path.read_text(encoding="utf-8"))
    state_areas: dict[str, float] = defaultdict(float)
    all_areas: dict[str, float] = defaultdict(float)

    for feat in gj.get("features", []):
        props = feat.get("properties") or {}
        name = str(props.get("NAME") or "").strip()
        if not name:
            continue
        area = _geometry_area(feat.get("geometry"))
        all_areas[name] += area
        low = name.lower()
        if not any(kw in low for kw in _NON_STATE_KEYWORDS):
            state_areas[name] += area

    ranked = [
        nm for nm, _ in sorted(state_areas.items(), key=lambda item: (-item[1], item[0]))
    ]
    if len(ranked) < top_k:
        for nm, _ in sorted(all_areas.items(), key=lambda item: (-item[1], item[0])):
            if nm not in ranked:
                ranked.append(nm)

    _POLITY_AREA_CACHE[cache_key] = ranked[:16]
    return _POLITY_AREA_CACHE[cache_key][:top_k]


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
            major_polities: list[str] = []
            if gj_path.exists():
                major_polities = rank_major_polities(gj_path, top_k=8)
            context["historical_epoch"] = {
                "year": year,
                "label": format_year_label(year),
                "named_polities_count": yr_rec.named_empire_count,
                "major_polities": major_polities,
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
                desc(SurnameRecord.display_priority),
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
                "top_records": [
                    {
                        "surname": r.romanized_name or r.localized_name,
                        "country": r.country_name,
                        "country_code": r.country_code,
                        "source": r.source,
                        "is_residence_only": r.source == "us_census",
                        "origin_region": r.origin_region,
                        "linguistic_roots": r.linguistic_roots,
                        "historical_context": r.historical_context,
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
        majors = epoch.get("major_polities") or []
        top_empires_str = (
            ", ".join(majors[:4]) + (f", and {majors[4]}" if len(majors) > 4 else "")
            if majors
            else "regional polities across Afro-Eurasia and the Americas"
        )
        mig_sentence = (
            " Overlapping macro-migration corridors during this period include "
            + ", ".join(f"{m['name']} ({m['range']})" for m in active_migs[:4])
            + "."
            if active_migs
            else " None of the 8 indexed macro-migration corridors peak directly in this snapshot year."
        )
        yr_val = epoch["year"]
        if yr_val < 0:
            opener = (
                f"Across the ancient world of {epoch['label']}, territorial power centered on "
                f"{top_empires_str} among {epoch['named_polities_count']} mapped polities (Historical Basemaps)."
            )
        elif yr_val < 1000:
            opener = (
                f"By {epoch['label']}, the largest mapped geopolitical powers spanned "
                f"{top_empires_str}, anchoring a landscape of {epoch['named_polities_count']} polities (Historical Basemaps)."
            )
        elif yr_val < 1600:
            opener = (
                f"In {epoch['label']}, Eurasian and global political geography was dominated by "
                f"{top_empires_str}, alongside {epoch['named_polities_count'] - min(len(majors), 5)} smaller states (Historical Basemaps)."
            )
        else:
            opener = (
                f"Entering {epoch['label']}, transcontinental imperial domains—led in geographic extent by "
                f"{top_empires_str}—framed {epoch['named_polities_count']} indexed polities (Historical Basemaps)."
            )
        paragraphs.append(opener + mig_sentence)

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
            recs = surname["top_records"]
            top = recs[0]
            if top.get("source") == "curated_origin" and top.get("origin_region"):
                root_clause = (
                    f" Linguistic roots: {top['linguistic_roots']}."
                    if top.get("linguistic_roots")
                    else ""
                )
                hist_clause = (
                    f" {top['historical_context']}"
                    if top.get("historical_context")
                    else ""
                )
                parts.append(
                    f"In the Surname DB, \"{top['surname']}\" has documented regional roots in "
                    f"{top['origin_region']}, {top['country']}.{root_clause}{hist_clause}"
                )
            elif top.get("is_residence_only"):
                count_note = f" ({top['count']:,} bearers)" if top.get("count") else ""
                rank_note = f", ranked #{top['rank']:,}" if top.get("rank") else ""
                parts.append(
                    f"In the {top['country']} dataset, \"{top['surname']}\" is recorded{rank_note}{count_note}. "
                    "This reflects contemporary US residence distribution rather than historical or ethnic surname origin."
                )
            else:
                count_note = f" ({top['count']:,} bearers)" if top.get("count") else ""
                rank_note = f", ranked #{top['rank']}" if top.get("rank") else ""
                others = [c["country"] for c in recs[1:4] if not c.get("is_residence_only")]
                other_note = (
                    f" Additional high-frequency registries include {', '.join(others)}."
                    if others
                    else ""
                )
                parts.append(
                    f"In the Global Surname Registry, \"{top['surname']}\" appears prominently in "
                    f"{top['country']}{rank_note}{count_note}.{other_note}"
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
    "Accurately resolve well-known global, South Asian, Middle Eastern, European, African, and East Asian surnames. "
    "HONESTY RULE: If a surname is genuinely obscure, invented, or unverified in historical onomastics, you MUST "
    "explicitly state 'Origin Unknown' in likely_origins, set native_script to null and script_name to null, and "
    "NEVER hallucinate a fake etymology or fabricated tribal/regional origin. "
    "Return STRICT JSON matching the requested schema with keys: "
    "surname (string), "
    "native_script (string or null: how the surname is written in its primary ethnic/linguistic script(s), e.g., "
    "'김 (金)' for Kim, 'محمد' for Muhammad, 'Παπαδόπουλος' for Papadopoulos, 'पटेल / પટેલ' for Patel; "
    "set to null if the surname is natively Latin-script or genuinely unknown), "
    "script_name (string or null: name of the script(s), e.g., 'Hangul / Hanja', 'Arabic', 'Greek', 'Arabic / Gujarati', "
    "or null when native_script is null), "
    "likely_origins (string, 1-2 sentences, or 'Origin Unknown' if unverified), "
    "linguistic_roots (string, 1-2 sentences), "
    "evolution (string, concise 2-3 sentence timeline of the surname's etymological root, patronymic/toponymic/occupational "
    "formation, and historical dispersal), "
    "historical_context (string, 2-3 sentences), and "
    "primary_regions (array of 1 to 4 objects with name (string), lng (number, -180..180), and lat (number, -90..90); "
    "may be empty [] if Origin Unknown)."
)


def lookup_surname_with_ai(raw_surname: str) -> dict[str, Any]:
    """Infer surname origins, native script, etymological evolution, and primary geographic coordinates via Gemini."""
    clean_name = raw_surname.strip()
    display_name = clean_name.title() if clean_name.isupper() or clean_name.islower() else clean_name

    api_key = (os.getenv("GEMINI_API_KEY") or "").strip()
    primary_model = (os.getenv("GEMINI_MODEL") or "gemini-3.5-flash-lite").strip()

    if api_key:
        from google import genai
        from google.genai import types

        client = genai.Client(api_key=api_key)
        prompt = (
            f"Analyze the surname '{display_name}' and return STRICT JSON with fields: "
            "surname, native_script, script_name, likely_origins, linguistic_roots, "
            "evolution, historical_context, and primary_regions ([{name, lng, lat}])."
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
                        temperature=0.2,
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

                likely_origins_val = str(
                    parsed.get("likely_origins")
                    or (
                        f"Regional family name associated with {', '.join(r['name'] for r in regions_out)}."
                        if regions_out
                        else "Origin Unknown"
                    )
                ).strip()

                raw_script = parsed.get("native_script")
                native_script_val = (
                    str(raw_script).strip()
                    if isinstance(raw_script, str) and raw_script.strip() and raw_script.strip().lower() != "null"
                    else None
                )
                raw_script_name = parsed.get("script_name")
                script_name_val = (
                    str(raw_script_name).strip()
                    if native_script_val
                    and isinstance(raw_script_name, str)
                    and raw_script_name.strip()
                    and raw_script_name.strip().lower() != "null"
                    else None
                )

                # Enforce Honesty Rule consistency if Gemini returned Origin Unknown
                if likely_origins_val.lower().startswith("origin unknown"):
                    native_script_val = None
                    script_name_val = None

                evolution_val = str(
                    parsed.get("evolution")
                    or parsed.get("historical_context")
                    or f"Etymological evolution for '{display_name}' is not conclusively attested in indexed onomastic records."
                ).strip()

                historical_ctx_val = str(
                    parsed.get("historical_context")
                    or evolution_val
                ).strip()

                return {
                    "surname": str(parsed.get("surname") or display_name),
                    "native_script": native_script_val,
                    "script_name": script_name_val,
                    "likely_origins": likely_origins_val,
                    "linguistic_roots": str(
                        parsed.get("linguistic_roots")
                        or "Morphological structure points to regional patronymic, toponymic, or occupational naming traditions."
                    ),
                    "evolution": evolution_val,
                    "historical_context": historical_ctx_val,
                    "primary_regions": regions_out[:4],
                }
            except Exception as exc:
                print(f"[historian] Surname AI lookup failed on '{model_name}': {exc}")

    # Deterministic fallback when GEMINI_API_KEY is not set
    return {
        "surname": display_name,
        "native_script": None,
        "script_name": None,
        "likely_origins": "Origin Unknown — live AI philological analysis unavailable.",
        "linguistic_roots": (
            "Configure GEMINI_API_KEY in backend/.env to enable live philological and morphological root inference."
        ),
        "evolution": (
            "Surnames absent from indexed national registries often reflect localized toponyms, "
            "regional transliteration variants, or smaller historical clan lineages."
        ),
        "historical_context": (
            "Surnames below national census frequency cutoffs typically reflect micro-regional toponyms, "
            "recent transliteration variants, or small historical clan lineages."
        ),
        "primary_regions": [],
    }
