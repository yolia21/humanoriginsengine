"""FastAPI backend for The Human Origins Engine (Phases 1, 2 & 3)."""
import json
import os
import unicodedata
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from fastapi import Depends, FastAPI, File, Form, HTTPException, Query, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from sqlalchemy import asc, case, desc, or_
from sqlalchemy.orm import Session

from database import get_db
from dna_engine import (
    compute_g25_distances,
    get_deep_haplogroup_detail,
    get_haplogroup_by_id,
    load_g25_reference,
    load_haplogroups,
    parse_raw_dna_stream,
    search_deep_haplogroups,
)
from historian import lookup_surname_with_ai, synthesize_origins_brief
from models import HistoricalYear, LanguageRecord, SurnameRecord
from ystr_engine import compare_ystr_profiles, predict_haplogroup_from_strs

ROOT_DIR = Path(__file__).resolve().parent.parent
EMPIRES_DIR = ROOT_DIR / "data" / "empires"
MIGRATIONS_PATH = ROOT_DIR / "data" / "migrations.json"

load_dotenv(Path(__file__).resolve().parent / ".env")
load_dotenv(ROOT_DIR / ".env")

raw_cors = os.getenv(
    "CORS_ORIGINS",
    "http://localhost:3000,http://127.0.0.1:3000",
)
ALLOWED_ORIGINS = [
    origin.strip() for origin in raw_cors.split(",") if origin.strip()
]

app = FastAPI(
    title="The Human Origins Engine API",
    version="4.0.0",
    description=(
        "Historical empire boundaries, global surname intelligence, Glottolog language roots, "
        "human migration corridors, real Eurogenes G25 DNA correlation, and Grounded AI Historian."
    ),
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class G25Request(BaseModel):
    coordinates: str | list[float]
    filter: str = "all"
    top_n: int = 10


class AnalyzeRequest(BaseModel):
    year: int | None = None
    surname: str | None = None
    language_id: str | None = None
    haplogroup_id: str | None = None
    g25_top_match: dict[str, Any] | None = None


class YStrPredictRequest(BaseModel):
    str_input: str


class YStrCompareRequest(BaseModel):
    profile_a: str
    profile_b: str


def normalize_query(q: str) -> str:
    decomposed = unicodedata.normalize("NFKD", q)
    stripped = "".join(ch for ch in decomposed if not unicodedata.combining(ch))
    return stripped.strip().lower()


def serialize_language(rec: LanguageRecord) -> dict[str, Any]:
    return {
        "id": rec.id,
        "name": rec.name,
        "level": rec.level,
        "family_id": rec.family_id,
        "parent_id": rec.parent_id,
        "macroarea": rec.macroarea,
        "iso639p3": rec.iso639p3,
        "latitude": rec.latitude,
        "longitude": rec.longitude,
        "is_isolate": rec.is_isolate,
    }


@app.get("/api/health")
def health_check() -> dict[str, str]:
    return {"status": "ok"}


# --- Phase 1 Endpoints ---


@app.get("/api/years", response_model=list[int])
def get_years(db: Session = Depends(get_db)) -> list[int]:
    rows = db.query(HistoricalYear).order_by(asc(HistoricalYear.year)).all()
    return [row.year for row in rows]


@app.get("/api/empires")
def get_empires(
    year: int = Query(..., description="Historical year (negative for BCE, e.g. -500)"),
    db: Session = Depends(get_db),
) -> JSONResponse:
    record = db.query(HistoricalYear).filter(HistoricalYear.year == year).first()
    if record is None:
        raise HTTPException(
            status_code=404,
            detail=f"No historical empire dataset indexed for year {year}.",
        )

    geojson_path = EMPIRES_DIR / record.filename
    if not geojson_path.exists():
        raise HTTPException(
            status_code=404,
            detail=f"GeoJSON file missing on disk: {record.filename}",
        )

    data = json.loads(geojson_path.read_text(encoding="utf-8"))
    return JSONResponse(content=data)


def _serialize_surname(r: SurnameRecord) -> dict[str, Any]:
    return {
        "id": r.id,
        "surname": r.romanized_name or r.localized_name,
        "romanized_name": r.romanized_name,
        "localized_name": r.localized_name,
        "country_code": r.country_code,
        "country_name": r.country_name,
        "rank": r.rank,
        "count": r.count,
        "percent": r.percent,
        "prop100k": r.prop100k,
        "pct_white": r.pct_white,
        "pct_black": r.pct_black,
        "pct_api": r.pct_api,
        "pct_aian": r.pct_aian,
        "pct_2prace": r.pct_2prace,
        "pct_hispanic": r.pct_hispanic,
        "us_census_count": r.us_census_count,
        "origin_confidence": r.origin_confidence,
        "name_group": r.name_group,
        "source": r.source,
        "display_priority": r.display_priority,
        "origin_region": r.origin_region,
        "origin_lng": r.origin_lng,
        "origin_lat": r.origin_lat,
        "custom_lng": r.origin_lng,
        "custom_lat": r.origin_lat,
        "linguistic_roots": r.linguistic_roots,
        "historical_context": r.historical_context,
        "native_script": r.native_script,
        "evolution_notes": r.evolution_notes,
    }


@app.get("/api/surnames/search")
def search_surnames(
    q: str = Query(..., min_length=1, description="Surname search query"),
    limit: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    norm = normalize_query(q)
    raw_q = q.strip()
    if not norm and not raw_q:
        return {"query": q, "total": 0, "results": []}

    # Fast B-tree index range scan for exact + prefix matches on `search_key`
    upper_bound = f"{norm}\uffff"
    prefix_filters = []
    if norm:
        prefix_filters.append(
            (SurnameRecord.search_key >= norm)
            & (SurnameRecord.search_key < upper_bound)
        )
    if raw_q:
        prefix_filters.append(SurnameRecord.localized_name == raw_q)

    matches: list[SurnameRecord] = (
        db.query(SurnameRecord)
        .filter(or_(*prefix_filters))
        .order_by(
            desc(
                or_(
                    SurnameRecord.search_key == norm,
                    SurnameRecord.search_key.like(f"{norm} %"),
                )
            ),
            desc(SurnameRecord.display_priority),
            asc(SurnameRecord.rank.is_(None)),
            asc(SurnameRecord.rank),
            desc(SurnameRecord.percent.isnot(None)),
            desc(SurnameRecord.percent),
            desc(SurnameRecord.count.isnot(None)),
            desc(SurnameRecord.count),
        )
        .limit(limit)
        .all()
    )

    # Supplement with substring matches if fewer than `limit` prefix matches exist
    if len(matches) < limit and len(norm) >= 3:
        seen_ids = {m.id for m in matches}
        remaining = limit - len(matches)
        like_pattern = f"%{norm}%"
        sub_matches = (
            db.query(SurnameRecord)
            .filter(
                or_(
                    SurnameRecord.search_key.like(like_pattern),
                    SurnameRecord.localized_name.ilike(f"%{raw_q}%"),
                )
            )
            .order_by(
                desc(SurnameRecord.display_priority),
                desc(SurnameRecord.count.isnot(None)),
                desc(SurnameRecord.count),
                asc(SurnameRecord.rank),
            )
            .limit(limit)
            .all()
        )
        for sm in sub_matches:
            if sm.id not in seen_ids:
                matches.append(sm)
                seen_ids.add(sm.id)
                if len(matches) >= limit:
                    break

    results = [_serialize_surname(r) for r in matches]

    return {
        "query": raw_q,
        "total": len(results),
        "results": results,
    }


@app.get("/api/surnames/ai-lookup")
def ai_lookup_surname(
    q: str = Query(..., min_length=1, max_length=120, description="Surname to analyze with Gemini AI"),
) -> dict[str, Any]:
    cleaned = q.strip()
    if not cleaned:
        raise HTTPException(status_code=400, detail="Surname query cannot be empty.")
    return lookup_surname_with_ai(cleaned)


# --- Phase 2 Endpoints ---


@app.get("/api/languages/search")
def search_languages(
    q: str = Query(..., min_length=1, description="Language or family name, Glottocode, or ISO 639-3"),
    limit: int = Query(30, ge=1, le=100),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    norm = normalize_query(q)
    if not norm:
        return {"query": q, "total": 0, "results": []}

    like_pattern = f"%{norm}%"
    prefix_pattern = f"{norm}%"

    level_rank = case(
        (LanguageRecord.level == "language", 0),
        (LanguageRecord.level == "family", 1),
        else_=2,
    )

    matches = (
        db.query(LanguageRecord)
        .filter(
            or_(
                LanguageRecord.search_key.like(like_pattern),
                LanguageRecord.id.ilike(norm),
                LanguageRecord.iso639p3.ilike(norm),
            )
        )
        .order_by(
            desc(LanguageRecord.search_key == norm),
            desc(LanguageRecord.id == norm),
            desc(LanguageRecord.iso639p3 == norm),
            desc(LanguageRecord.search_key.like(prefix_pattern)),
            asc(level_rank),
            desc(LanguageRecord.latitude.isnot(None)),
            asc(LanguageRecord.name),
        )
        .limit(limit)
        .all()
    )

    family_ids = {m.family_id for m in matches if m.family_id}
    family_map: dict[str, str] = {}
    if family_ids:
        fams = (
            db.query(LanguageRecord.id, LanguageRecord.name)
            .filter(LanguageRecord.id.in_(family_ids))
            .all()
        )
        family_map = {fid: fname for fid, fname in fams}

    results = []
    for m in matches:
        item = serialize_language(m)
        item["family_name"] = family_map.get(m.family_id) if m.family_id else None
        results.append(item)

    return {
        "query": q.strip(),
        "total": len(results),
        "results": results,
    }


@app.get("/api/languages/tree")
def get_language_tree(
    id: str = Query(..., min_length=4, description="Glottocode (e.g. urdu1245)"),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    target = db.query(LanguageRecord).filter(LanguageRecord.id == id.strip()).first()
    if target is None:
        raise HTTPException(status_code=404, detail=f"Glottocode '{id}' not found.")

    ancestor_ids: list[str] = []
    if target.classification:
        ancestor_ids = [p for p in target.classification.split("/") if p]
    elif target.parent_id and target.parent_id != target.id:
        ancestor_ids = [target.parent_id]

    ancestor_map: dict[str, LanguageRecord] = {}
    if ancestor_ids:
        ancestors = (
            db.query(LanguageRecord)
            .filter(LanguageRecord.id.in_(ancestor_ids))
            .all()
        )
        ancestor_map = {a.id: a for a in ancestors}

    ordered_ancestors = [
        ancestor_map[aid] for aid in ancestor_ids if aid in ancestor_map
    ]

    level_order = case(
        (LanguageRecord.level == "family", 0),
        (LanguageRecord.level == "language", 1),
        else_=2,
    )
    children = (
        db.query(LanguageRecord)
        .filter(LanguageRecord.parent_id == target.id)
        .order_by(asc(level_order), desc(LanguageRecord.latitude.isnot(None)), asc(LanguageRecord.name))
        .limit(16)
        .all()
    )

    siblings: list[LanguageRecord] = []
    if target.parent_id:
        siblings = (
            db.query(LanguageRecord)
            .filter(
                LanguageRecord.parent_id == target.parent_id,
                LanguageRecord.id != target.id,
            )
            .order_by(asc(level_order), desc(LanguageRecord.latitude.isnot(None)), asc(LanguageRecord.name))
            .limit(8)
            .all()
        )

    def make_node(
        rec: LanguageRecord,
        *,
        is_target: bool = False,
        on_path: bool = False,
        node_children: list[dict[str, Any]] | None = None,
    ) -> dict[str, Any]:
        node = serialize_language(rec)
        node["is_target"] = is_target
        node["on_path"] = on_path
        node["children"] = node_children or []
        return node

    target_node = make_node(
        target,
        is_target=True,
        on_path=True,
        node_children=[make_node(c) for c in children],
    )

    current_subtree = target_node
    for idx in range(len(ordered_ancestors) - 1, -1, -1):
        anc = ordered_ancestors[idx]
        branch_children = [current_subtree]
        if idx == len(ordered_ancestors) - 1 and siblings:
            branch_children.extend(make_node(s) for s in siblings)
        current_subtree = make_node(
            anc,
            is_target=False,
            on_path=True,
            node_children=branch_children,
        )

    geo_nodes: list[dict[str, Any]] = []
    geo_edges: list[dict[str, Any]] = []

    def walk_geo(
        node: dict[str, Any],
        last_geo_ancestor: dict[str, Any] | None,
    ) -> None:
        has_geo = node["latitude"] is not None and node["longitude"] is not None
        next_geo_ancestor = last_geo_ancestor
        if has_geo:
            geo_nodes.append(
                {
                    "id": node["id"],
                    "name": node["name"],
                    "level": node["level"],
                    "latitude": node["latitude"],
                    "longitude": node["longitude"],
                    "is_target": node["is_target"],
                    "on_path": node["on_path"],
                }
            )
            if last_geo_ancestor is not None:
                geo_edges.append(
                    {
                        "from_id": last_geo_ancestor["id"],
                        "to_id": node["id"],
                        "from": [
                            last_geo_ancestor["longitude"],
                            last_geo_ancestor["latitude"],
                        ],
                        "to": [node["longitude"], node["latitude"]],
                        "on_path": bool(node["on_path"]),
                    }
                )
            next_geo_ancestor = node

        for child in node.get("children", []):
            walk_geo(child, next_geo_ancestor)

    walk_geo(current_subtree, None)

    return {
        "target": serialize_language(target),
        "lineage_path": [serialize_language(a) for a in ordered_ancestors]
        + [serialize_language(target)],
        "tree": current_subtree,
        "geo_nodes": geo_nodes,
        "geo_edges": geo_edges,
    }


@app.get("/api/migrations")
def get_migrations(
    year: int | None = Query(None, description="Selected timeline year to flag active migration waves"),
) -> dict[str, Any]:
    if not MIGRATIONS_PATH.exists():
        raise HTTPException(status_code=404, detail="migrations.json not found.")

    raw_migrations = json.loads(MIGRATIONS_PATH.read_text(encoding="utf-8"))
    enriched = []
    active_count = 0
    for m in raw_migrations:
        is_active = (
            year is not None and m["start_year"] <= year <= m["end_year"]
        )
        if is_active:
            active_count += 1
        enriched.append({**m, "is_active": is_active})

    return {
        "year": year,
        "total": len(enriched),
        "active_count": active_count,
        "migrations": enriched,
    }


# --- Phase 3 Endpoints: DNA Correlation & Grounded AI Historian ---


@app.get("/api/haplogroups/search")
@app.get("/api/dna/haplogroups/search")
def search_haplogroups_endpoint(
    q: str = Query(..., min_length=1, max_length=64, description="Clade name, Macro-SNP (e.g. C-Z5899), or SNP (e.g. Z5899, P20, M30)"),
    type: str | None = Query(None, description="Optional filter: Y-DNA, mtDNA, or ALL"),
    limit: int = Query(20, ge=1, le=50),
) -> dict[str, Any]:
    return search_deep_haplogroups(q, hap_type=type, limit=limit)


@app.get("/api/haplogroups/{clade_id}")
def get_deep_haplogroup_endpoint(
    clade_id: str,
    type: str | None = Query(None, description="Optional filter: Y-DNA or mtDNA"),
) -> dict[str, Any]:
    detail = get_deep_haplogroup_detail(clade_id, hap_type=type)
    if detail is None:
        raise HTTPException(
            status_code=404, detail=f"Haplogroup clade '{clade_id}' not found."
        )
    return detail


@app.get("/api/dna/haplogroups")
def list_haplogroups() -> dict[str, Any]:
    haps = load_haplogroups()
    return {"total": len(haps), "haplogroups": haps}


@app.get("/api/dna/haplogroups/{haplogroup_id}")
def get_haplogroup(haplogroup_id: str) -> dict[str, Any]:
    hap = get_haplogroup_by_id(haplogroup_id)
    if hap is not None:
        return hap
    detail = get_deep_haplogroup_detail(haplogroup_id)
    if detail is None:
        raise HTTPException(
            status_code=404, detail=f"Haplogroup '{haplogroup_id}' not found."
        )
    return detail


@app.get("/api/dna/g25/presets")
def get_g25_presets() -> dict[str, Any]:
    ref = load_g25_reference()
    return {
        "presets": ref.get("presets", []),
        "reference_count": len(ref.get("populations", [])),
        "total_modern": ref.get("total_modern", 0),
        "total_ancient": ref.get("total_ancient", 0),
    }


@app.post("/api/dna/g25")
def run_g25_distance(payload: G25Request) -> dict[str, Any]:
    try:
        return compute_g25_distances(
            payload.coordinates,
            top_n=min(max(payload.top_n, 1), 50),
            era_filter=payload.filter,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/dna/upload")
async def upload_raw_dna(
    file: UploadFile = File(...),
    sex: str = Form(...),
) -> dict[str, Any]:
    if not file.filename:
        raise HTTPException(status_code=400, detail="Missing uploaded filename.")
    content = await file.read()
    if not content:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")
    try:
        return parse_raw_dna_stream(content, file.filename, sex=sex)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/dna/ystr/predict")
def ystr_predict(payload: YStrPredictRequest) -> dict[str, Any]:
    try:
        return predict_haplogroup_from_strs(payload.str_input)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/dna/ystr/compare")
def ystr_compare(payload: YStrCompareRequest) -> dict[str, Any]:
    try:
        return compare_ystr_profiles(payload.profile_a, payload.profile_b)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/analyze")
def analyze_origins(
    payload: AnalyzeRequest,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    return synthesize_origins_brief(
        db,
        year=payload.year,
        surname=payload.surname,
        language_id=payload.language_id,
        haplogroup_id=payload.haplogroup_id,
        g25_top_match=payload.g25_top_match,
    )
