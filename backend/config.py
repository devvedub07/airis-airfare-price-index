"""
Central configuration for the Airfare Price Index (airis) prototype.

Everything a statistician would want to tune lives here: the route basket,
the weights, the booking-window strata, and the index base period.
All weights below are ILLUSTRATIVE and modelled on publicly reported DGCA
domestic traffic patterns. In production they would be replaced by the
official DGCA monthly passenger-carried tables.
"""

from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
DATA_DIR.mkdir(exist_ok=True)
DB_PATH = DATA_DIR / "airis.db"
DB_URL = f"sqlite:///{DB_PATH}"

# --------------------------------------------------------------------------
# 1. THE ROUTE BASKET
# --------------------------------------------------------------------------
# 16 city pairs that together carry the large majority of Indian domestic
# scheduled traffic. `weight` = share of domestic passengers on that pair
# (normalised to sum to 1.0 inside the basket). This is the upper-level
# Laspeyres weight.
ROUTES = [
    # code,  origin, dest,  origin_city,   dest_city,     weight, base_fare, volatility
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

# --------------------------------------------------------------------------
# 2. BOOKING-WINDOW STRATA
# --------------------------------------------------------------------------
# Airfare is not one price - it is a price surface over "days before
# departure". We stratify, then weight strata by how Indian consumers
# actually book (share of tickets sold in each window).
# `surcharge` = typical multiplier vs. the 30-day reference fare.
BOOKING_WINDOWS = [
    # label, days_ahead, consumer_weight, surcharge
    ("W01", 1, 0.09, 1.95),
    ("W07", 7, 0.18, 1.38),
    ("W15", 15, 0.26, 1.12),
    ("W30", 30, 0.28, 1.00),
    ("W60", 60, 0.19, 0.92),
]

# --------------------------------------------------------------------------
# 3. DATA SOURCES
# --------------------------------------------------------------------------
# `kind`: OTA = online travel aggregator, AIRLINE = airline's own portal.
# `bias` models the systematic level difference between portals (convenience
# fees, cashback, exclusive fares). The index is immune to a constant bias
# because it works on price RELATIVES, not levels - a key design point.
SOURCES = [
    ("MMT", "MakeMyTrip", "OTA", 1.02),
    ("GOI_BIBO", "Goibibo", "OTA", 1.01),
    ("YATRA", "Yatra", "OTA", 1.00),
    ("CLEARTRIP", "Cleartrip", "OTA", 0.99),
    ("INDIGO", "IndiGo", "AIRLINE", 0.97),
    ("AIRINDIA", "Air India", "AIRLINE", 1.05),
    ("AKASA", "Akasa Air", "AIRLINE", 0.96),
    ("SPICEJET", "SpiceJet", "AIRLINE", 0.95),
]

CABIN = "ECONOMY"
CURRENCY = "INR"

# --------------------------------------------------------------------------
# 4. INDEX PARAMETERS
# --------------------------------------------------------------------------
INDEX_BASE = 100.0
# Base period: the first full month of collection. Index = 100 here.
BASE_PERIOD_DAYS = 30

# Plausibility filter - anything outside this band is a parsing error,
# not a fare.
MIN_VALID_FARE = 700.0
MAX_VALID_FARE = 90000.0

# Outlier rejection: modified z-score using Median Absolute Deviation.
MAD_THRESHOLD = 3.5

# Anomaly (fare-surge) detection on the daily route index.
SURGE_ZSCORE = 2.5
SURGE_WINDOW = 14

# Illustrative CPI weight of "air fare" within the all-India CPI basket.
# CPI (Base 2012=100) places air fare inside Transport & Communication.
# Configurable so MoSPI can plug in the official weight.
CPI_AIRFARE_WEIGHT_PCT = 0.15

SEED = 26056  # SIH problem statement number, for reproducible synthetic data
