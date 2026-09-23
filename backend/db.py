"""SQLite persistence: observations, official series, source health, index runs."""

from datetime import datetime

from sqlalchemy import (
    Boolean, Column, Date, DateTime, Float, ForeignKey, Index, Integer,
    String, Text, create_engine,
)
from sqlalchemy.orm import declarative_base, sessionmaker

from .config import DB_URL
from .timeutil import utcnow

engine = create_engine(DB_URL, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
Base = declarative_base()


class Route(Base):
    __tablename__ = "routes"
    code = Column(String, primary_key=True)
    origin = Column(String, nullable=False)
    destination = Column(String, nullable=False)
    origin_city = Column(String, nullable=False)
    destination_city = Column(String, nullable=False)
    weight = Column(Float, nullable=False)
    passengers = Column(Integer)
    inclusion_reason = Column(Text)
    basket_version = Column(String)


class FareQuote(Base):
    """One observed price. Official MoSPI/DGCA aggregates never live here."""
    __tablename__ = "fare_quotes"
    id = Column(Integer, primary_key=True, autoincrement=True)
    observation_id = Column(String, index=True)
    observed_at = Column(DateTime)
    collection_date = Column(Date, nullable=False, index=True)
    route_code = Column(String, ForeignKey("routes.code"), nullable=False)
    departure_date = Column(Date, nullable=False)
    booking_window = Column(String, nullable=False)
    days_ahead = Column(Integer, nullable=False)
    source_code = Column(String, nullable=False)
    source_kind = Column(String, nullable=False)
    source_type = Column(String)
    airline = Column(String)
    flight_number = Column(String)
    cabin = Column(String, default="ECONOMY")
    fare_type = Column(String)
    fare = Column(Float)  # total; null when sold-out / unavailable
    base_fare = Column(Float)
    taxes = Column(Float)
    udf_fee = Column(Float)
    convenience_fee = Column(Float)
    other_fees = Column(Float)
    currency = Column(String, default="INR")
    stops = Column(Integer, default=0)
    depart_hour = Column(Integer)
    availability = Column(String, default="AVAILABLE")
    collection_status = Column(String, default="OK")
    quality_status = Column(String)
    quality_flags = Column(String)
    data_mode = Column(String, nullable=False, default="CONTROLLED", index=True)
    is_valid = Column(Boolean, default=True)
    reject_reason = Column(String)
    run_id = Column(Integer, index=True)


Index("ix_quote_cell", FareQuote.collection_date, FareQuote.route_code,
      FareQuote.booking_window)
Index("ix_quote_mode_date", FareQuote.data_mode, FareQuote.collection_date)


class IndexValue(Base):
    __tablename__ = "index_values"
    id = Column(Integer, primary_key=True, autoincrement=True)
    period = Column(Date, nullable=False, index=True)
    level = Column(String, nullable=False)
    key = Column(String, nullable=False, default="ALL")
    index_value = Column(Float, nullable=False)
    index_sa = Column(Float)
    mom_pct = Column(Float)
    yoy_pct = Column(Float)
    n_quotes = Column(Integer)
    coverage_pct = Column(Float)
    std_error = Column(Float)      # approximate sampling SE, index points
    data_mode = Column(String, nullable=False, default="CONTROLLED", index=True)
    run_id = Column(Integer)


class OfficialReferenceSeries(Base):
    """MoSPI/DGCA aggregates. Never mixed into fare_quotes."""
    __tablename__ = "official_reference_series"
    id = Column(Integer, primary_key=True, autoincrement=True)
    source = Column(String, nullable=False)
    dataset = Column(String, nullable=False)
    reference_period = Column(String, nullable=False)
    period_date = Column(Date)
    geography = Column(String)
    sector = Column(String)
    division = Column(String)
    group_name = Column(String)
    class_name = Column(String)
    subclass = Column(String)
    item = Column(String)
    official_code = Column(String)
    weight = Column(Float)
    index_value = Column(Float)
    inflation = Column(Float)
    extra = Column(Text)
    imported_at = Column(DateTime, default=utcnow)


class SourceRegistry(Base):
    __tablename__ = "source_registry"
    code = Column(String, primary_key=True)
    name = Column(String, nullable=False)
    kind = Column(String, nullable=False)
    source_type = Column(String)
    base_url = Column(String)
    robots_url = Column(String)
    policy_status = Column(String, default="REVIEW")
    policy_note = Column(Text)
    health = Column(String, default="DISABLED")
    # "configured" = a policy decision written into the registry;
    # "observed"   = the last thing a collector actually saw on the wire.
    health_basis = Column(String, default="configured")
    js_required = Column(Boolean, default=False)
    enabled = Column(Boolean, default=False)


class SourceHealthEvent(Base):
    __tablename__ = "source_health_events"
    id = Column(Integer, primary_key=True, autoincrement=True)
    source_code = Column(String, nullable=False, index=True)
    observed_at = Column(DateTime, default=utcnow)
    health = Column(String, nullable=False)
    collection_status = Column(String)
    http_status = Column(Integer)
    detail = Column(Text)
    run_id = Column(Integer)


class RouteBasketVersion(Base):
    __tablename__ = "route_basket_versions"
    id = Column(Integer, primary_key=True, autoincrement=True)
    version = Column(String, nullable=False)
    route_code = Column(String, nullable=False)
    traffic_period = Column(String, nullable=False)
    passengers = Column(Integer)
    share = Column(Float, nullable=False)
    inclusion_reason = Column(Text)
    source = Column(String, nullable=False)


class IndexRun(Base):
    __tablename__ = "index_runs"
    id = Column(Integer, primary_key=True, autoincrement=True)
    computed_at = Column(DateTime, default=utcnow)
    data_mode = Column(String, nullable=False)
    input_hash = Column(String)
    config_hash = Column(String)
    n_quotes = Column(Integer)
    note = Column(Text)


class ScrapeRun(Base):
    __tablename__ = "scrape_runs"
    id = Column(Integer, primary_key=True, autoincrement=True)
    started_at = Column(DateTime, default=utcnow)
    finished_at = Column(DateTime)
    mode = Column(String)
    data_mode = Column(String)
    targets = Column(Integer)
    collected = Column(Integer)
    rejected = Column(Integer)
    status = Column(String, default="running")
    note = Column(String)


def init_db():
    Base.metadata.create_all(engine)


def reset_db():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
