"""
Central configuration for the Airfare Price Index (airis) prototype.

Route passenger-share weights are replaced at seed time by the DGCA city-pair
traffic importer when a reference file is present. Booking-window consumer
weights remain illustrative until a documented booking-behaviour source exists.
"""

from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
REFERENCE_DIR = DATA_DIR / "reference"
DATA_DIR.mkdir(exist_ok=True)
REFERENCE_DIR.mkdir(parents=True, exist_ok=True)
ROBOTS_SNAPSHOT_DIR = REFERENCE_DIR / "robots"
ROBOTS_SNAPSHOT_DIR.mkdir(parents=True, exist_ok=True)
DB_PATH = DATA_DIR / "airis.db"
DB_URL = f"sqlite:///{DB_PATH}"

# Statistical-collection identity — not a browser spoof.
STAT_USER_AGENT = (
    "AIRIS-APX/1.0 (SIH26056 statistical collection for MoSPI; "
    "https://github.com/bootean/airis-airfare-price-index)"
)

DATA_MODES = (
    "REAL_LIVE",
    "REAL_HISTORICAL",
    "OFFICIAL",
    "CONTROLLED",
    "DEMO",
)

# Fallback basket if DGCA import is unavailable. Weights here are NOT claimed
# as official until route_basket_versions records a DGCA provenance row.
ROUTES = [
    # code, origin, dest, origin_city, dest_city, weight, base_fare, volatility
    ("DEL-BOM", "DEL", "BOM", "Delhi", "Mumbai", 0.118, 5900, 0.30),
    ("DEL-BLR", "DEL", "BLR", "Delhi", "Bengaluru", 0.101, 6400, 0.31),
    ("BOM-BLR", "BOM", "BLR", "Mumbai", "Bengaluru", 0.078, 4600, 0.28),
    ("DEL-CCU", "DEL", "CCU", "Delhi", "Kolkata", 0.062, 5600, 0.29),
    ("DEL-HYD", "DEL", "HYD", "Delhi", "Hyderabad", 0.058, 5700, 0.28),
    ("BOM-DEL", "BOM", "DEL", "Mumbai", "Delhi", 0.114, 5850, 0.30),
    ("DEL-MAA", "DEL", "MAA", "Delhi", "Chennai", 0.053, 6600, 0.30),
    ("BOM-CCU", "BOM", "CCU", "Mumbai", "Kolkata", 0.036, 6100, 0.32),
    ("BLR-MAA", "BLR", "MAA", "Bengaluru", "Chennai", 0.031, 2900, 0.24),
    ("DEL-GOI", "DEL", "GOI", "Delhi", "Goa", 0.034, 6800, 0.41),
    ("BOM-GOI", "BOM", "GOI", "Mumbai", "Goa", 0.029, 3400, 0.38),
    ("DEL-PNQ", "DEL", "PNQ", "Delhi", "Pune", 0.038, 5500, 0.29),
    ("BLR-HYD", "BLR", "HYD", "Bengaluru", "Hyderabad", 0.027, 3000, 0.26),
    ("DEL-AMD", "DEL", "AMD", "Delhi", "Ahmedabad", 0.033, 4700, 0.27),
    ("DEL-SXR", "DEL", "SXR", "Delhi", "Srinagar", 0.019, 6900, 0.46),
    ("DEL-IXC", "DEL", "IXC", "Delhi", "Chandigarh", 0.016, 4300, 0.25),
]

# SIH26056 windows: T+1, T+7, T+15, T+30, T+45.
# consumer_weight is illustrative booking-behaviour share.
BOOKING_WINDOWS = [
    # label, days_ahead, consumer_weight, surcharge vs W30
    ("W01", 1, 0.09, 1.95),
    ("W07", 7, 0.18, 1.38),
    ("W15", 15, 0.26, 1.12),
    ("W30", 30, 0.28, 1.00),
    ("W45", 45, 0.19, 0.94),
]

# Named in the problem statement. Policy flags live in the source registry.
SOURCES = [
    ("MMT", "MakeMyTrip", "OTA", 1.02),
    ("GOIBIBO", "Goibibo", "OTA", 1.01),
    ("YATRA", "Yatra", "OTA", 1.00),
    ("CLEARTRIP", "Cleartrip", "OTA", 0.99),
    ("EASEMYTRIP", "EaseMyTrip", "OTA", 0.98),
    ("IXIGO", "Ixigo", "OTA", 1.00),
    ("INDIGO", "IndiGo", "AIRLINE", 0.97),
    ("AIRINDIA", "Air India", "AIRLINE", 1.05),
    ("AIRINDIAEX", "Air India Express", "AIRLINE", 0.94),
    ("AKASA", "Akasa Air", "AIRLINE", 0.96),
    ("SPICEJET", "SpiceJet", "AIRLINE", 0.95),
]

CABIN = "ECONOMY"
CURRENCY = "INR"

INDEX_BASE = 100.0
BASE_PERIOD_DAYS = 30

MIN_VALID_FARE = 700.0
MAX_VALID_FARE = 90000.0
MAD_THRESHOLD = 3.5
SURGE_ZSCORE = 2.5
SURGE_WINDOW = 14

# Placeholder headline weight until Combined-sector official basket weight is ingested.
# MoSPI item weight in the sample Rural series is stored on official_reference_series,
# not here.
CPI_AIRFARE_WEIGHT_PCT = 0.15

SEED = 26056
MOSPI_CSV = REFERENCE_DIR / "mospi_airfare_cpi.csv"
DGCA_TRAFFIC_CSV = REFERENCE_DIR / "dgca_city_pair_passengers.csv"
DGCA_FARE_STATEMENTS_CSV = REFERENCE_DIR / "dgca_tmu_fare_statements.csv"
HISTORICAL_FARES_CSV = REFERENCE_DIR / "historical_daily_fares.csv"
SESSION_DIR = DATA_DIR / "sessions"
SESSION_DIR.mkdir(parents=True, exist_ok=True)
