"""Shared source-adapter types."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime
from typing import List, Optional


@dataclass
class CollectionResult:
    health: str
    collection_status: str
    quotes: List["RawQuote"] = field(default_factory=list)
    http_status: Optional[int] = None
    detail: str = ""


@dataclass
class RawQuote:
    route_code: str
    collection_date: date
    departure_date: date
    booking_window: str
    days_ahead: int
    source_code: str
    source_kind: str
    fare: Optional[float] = None
    airline: Optional[str] = None
    flight_number: Optional[str] = None
    cabin: str = "ECONOMY"
    fare_type: Optional[str] = None
    base_fare: Optional[float] = None
    taxes: Optional[float] = None
    udf_fee: Optional[float] = None
    convenience_fee: Optional[float] = None
    other_fees: Optional[float] = None
    stops: int = 0
    depart_hour: Optional[int] = None
    availability: str = "AVAILABLE"
    collection_status: str = "OK"
    data_mode: str = "CONTROLLED"
    source_type: Optional[str] = None
    observed_at: Optional[datetime] = None
    meta: dict = field(default_factory=dict)
