"""SQLite persistence layer. Four tables mirror the four stages of the
pipeline: what we scraped, what survived cleaning, what the index says,
and an audit trail of every collection run."""

from datetime import datetime

from sqlalchemy import (
    Boolean, Column, Date, DateTime, Float, ForeignKey, Index, Integer,
    String, create_engine,
)
from sqlalchemy.orm import declarative_base, sessionmaker

from .config import DB_URL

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
    weight = Column(Float, nullable=False)   # passenger-share weight


class FareQuote(Base):
    """One observed price. This is the raw statistical unit."""
    __tablename__ = "fare_quotes"
    id = Column(Integer, primary_key=True, autoincrement=True)
    collection_date = Column(Date, nullable=False, index=True)
    route_code = Column(String, ForeignKey("routes.code"), nullable=False)
    departure_date = Column(Date, nullable=False)
    booking_window = Column(String, nullable=False)   # W01 / W07 / ...
    days_ahead = Column(Integer, nullable=False)
    source_code = Column(String, nullable=False)
    source_kind = Column(String, nullable=False)      # OTA | AIRLINE
    airline = Column(String)
    fare = Column(Float, nullable=False)              # all-inclusive INR
    base_fare = Column(Float)
    taxes = Column(Float)
    stops = Column(Integer, default=0)
    depart_hour = Column(Integer)
    is_valid = Column(Boolean, default=True)          # survived cleaning
    reject_reason = Column(String)
    run_id = Column(Integer, index=True)


Index("ix_quote_cell", FareQuote.collection_date, FareQuote.route_code,
      FareQuote.booking_window)


class IndexValue(Base):
    """A computed index point. level = NATIONAL | ROUTE | WINDOW."""
    __tablename__ = "index_values"
    id = Column(Integer, primary_key=True, autoincrement=True)
    period = Column(Date, nullable=False, index=True)
    level = Column(String, nullable=False)
    key = Column(String, nullable=False, default="ALL")
    index_value = Column(Float, nullable=False)
    index_sa = Column(Float)          # seasonally adjusted
    mom_pct = Column(Float)
    yoy_pct = Column(Float)
    n_quotes = Column(Integer)
    coverage_pct = Column(Float)


class ScrapeRun(Base):
    """Audit trail - essential for an official statistic."""
    __tablename__ = "scrape_runs"
    id = Column(Integer, primary_key=True, autoincrement=True)
    started_at = Column(DateTime, default=datetime.utcnow)
    finished_at = Column(DateTime)
    mode = Column(String)             # synthetic | live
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
