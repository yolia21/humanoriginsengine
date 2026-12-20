"""SQLAlchemy ORM models for The Human Origins Engine (Phases 1 & 2)."""
from sqlalchemy import Boolean, Column, Float, Index, Integer, String, Text
from database import Base


class HistoricalYear(Base):
    __tablename__ = "historical_years"

    year = Column(Integer, primary_key=True, index=True)
    filename = Column(String, nullable=False, unique=True)
    feature_count = Column(Integer, nullable=False, default=0)
    named_empire_count = Column(Integer, nullable=False, default=0)


class SurnameRecord(Base):
    __tablename__ = "surnames"

    id = Column(Integer, primary_key=True, autoincrement=True)
    country_code = Column(String(8), nullable=False, index=True)
    country_name = Column(String(128), nullable=False)
    rank = Column(Integer, nullable=True)
    row_index = Column(Integer, nullable=True)
    name_group = Column(String(64), nullable=True)
    localized_name = Column(String(256), nullable=True)
    romanized_name = Column(String(256), nullable=True)
    search_key = Column(String(256), nullable=False, index=True)
    count = Column(Integer, nullable=True)
    percent = Column(Float, nullable=True)
    prop100k = Column(Float, nullable=True)
    pct_white = Column(Float, nullable=True)
    pct_black = Column(Float, nullable=True)
    pct_api = Column(Float, nullable=True)
    pct_aian = Column(Float, nullable=True)
    pct_2prace = Column(Float, nullable=True)
    pct_hispanic = Column(Float, nullable=True)
    us_census_count = Column(Integer, nullable=True)
    origin_confidence = Column(Float, nullable=True)
    # Phase 5D/5E: provenance + origin metadata
    source = Column(String(32), nullable=False, default="global_registry", index=True)
    display_priority = Column(Integer, nullable=False, default=1, index=True)
    origin_region = Column(String(256), nullable=True)
    origin_lng = Column(Float, nullable=True)
    origin_lat = Column(Float, nullable=True)
    linguistic_roots = Column(Text, nullable=True)
    historical_context = Column(Text, nullable=True)
    native_script = Column(String(256), nullable=True)
    evolution_notes = Column(Text, nullable=True)

    __table_args__ = (
        Index("ix_surnames_search_country", "search_key", "country_code"),
    )


class LanguageRecord(Base):
    __tablename__ = "languages"

    id = Column(String(32), primary_key=True)  # Glottocode
    name = Column(String(256), nullable=False)
    search_key = Column(String(256), nullable=False, index=True)
    level = Column(String(32), nullable=False, index=True)  # family, language, dialect
    family_id = Column(String(32), nullable=True, index=True)
    parent_id = Column(String(32), nullable=True, index=True)
    classification = Column(Text, nullable=True)  # slash-separated Glottocode path
    latitude = Column(Float, nullable=True)
    longitude = Column(Float, nullable=True)
    macroarea = Column(String(128), nullable=True)
    iso639p3 = Column(String(16), nullable=True, index=True)
    countries = Column(String(256), nullable=True)
    is_isolate = Column(Boolean, nullable=False, default=False)
