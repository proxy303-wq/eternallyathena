"""
Configuration settings for Athena-X - Environment Variables Support
"""
import os
from datetime import time as dt_time

# ============================================================
# LOAD ENVIRONMENT VARIABLES
# ============================================================

# Dhan Credentials (from environment)
CLIENT_ID = os.environ.get('DHAN_CLIENT_ID', '{{DHAN_CLIENT_ID}}')
ACCESS_TOKEN ="eyJ0eXAiOiJKV1QiLCJhbGciOiJIUzUxMiJ9.eyJpc3MiOiJkaGFuIiwicGFydG5lcklkIjoiIiwiZXhwIjoxNzg3MTY0NzIzLCJpYXQiOjE3ODcwNzgzMjMsInRva2VuQ29uc3VtZXJUeXBlIjoiU0VMRiIsIndlYmhvb2tVcmwiOiIiLCJkaGFuQ2xpZW50SWQiOiIxMTAwMjIwMzgyIn0.3CfCFYTYDKqLkamQ0Pk4Z8H0M1HGDv-sdpmnqJe_kiHC9qoGL6ulMEv3akitaFaIv-n4FBhamO2zOq9yZ8DcyA"

# Telegram Credentials (from environment)
TELEGRAM_BOT_TOKEN = os.environ.get('TELEGRAM_BOT_TOKEN', '{{TELEGRAM_BOT_TOKEN}}')
TELEGRAM_CHAT_ID = os.environ.get('TELEGRAM_CHAT_ID', '{{TELEGRAM_CHAT_ID}}')

# Flask Secret
FLASK_SECRET_KEY = os.environ.get('FLASK_SECRET_KEY', 'dev-secret-key-change-in-production')

# ============================================================
# TRADING PARAMETERS
# ============================================================

LIVE_TRADING = False
FALLBACK_CAPITAL = 500000.0
TARGET_PCT = 0.0100
RISK_PCT = 0.0050
DAILY_LOSS_PCT = 0.0100
MONTHLY_LOSS_PCT = 0.0500
MAX_TRADES_PER_DAY = 3
MAX_POSITIONS = 1
MIN_WIN_RATE_REQUIRED = 60

# === WIN MAXIMIZER SETTINGS ===
MIN_SIGNAL_SCORE = 55
MIN_CONFIDENCE = 0.45
MIN_QUALITY_SCORE = 50
MIN_RISK_REWARD = 2.0

# 2. Volatility Filters
MAX_VOLATILITY = 2.5
MIN_VOLATILITY = 0.3

# 3. Time Filters
OPTIMAL_TRADE_TIMES = [
    (9, 30), (9, 45),
    (10, 0), (10, 15), (10, 30), (10, 45),
    (11, 0), (11, 15), (11, 30), (11, 45),
    (12, 0), (12, 15), (12, 30), (12, 45),
    (13, 0), (13, 15), (13, 30), (13, 45),
    (14, 0), (14, 15), (14, 30)
]

# 4. Volume Filter
MIN_VOLUME_RATIO = 0.8

# 5. Confirmation Bars
CONFIRMATION_BARS = 1

# === TRAILING STOP LOSS ===
TRAILING_STOP_ENABLED = True
TRAILING_STOP_ACTIVATION = 0.005
TRAILING_STOP_DISTANCE = 0.003
TRAILING_STOP_MIN_PROFIT = 0.002

# === NEW FEATURES FROM RESEARCH PAPERS ===
USE_ICHIMOKU = True
USE_SMA_CROSSOVER = True
TRACK_SHARPE_RATIO = True
RISK_FREE_RATE = 0.07

# Ichimoku Parameters
ICHIMOKU_CONVERSION = 9
ICHIMOKU_BASE = 26
ICHIMOKU_LAGGING = 52

# SMA Parameters
SMA_FAST = 20
SMA_SLOW = 50

# ============================================================
# INSTRUMENTS - CORRECT SECURITY IDs
# ============================================================

# Correct security IDs from instrument master
NIFTY_SECURITY_ID = "13"           # NIFTY 50
NIFTY_EXCHANGE_SEGMENT = "IDX_I"

BANKNIFTY_SECURITY_ID = "25"       # BANKNIFTY
BANKNIFTY_EXCHANGE_SEGMENT = "IDX_I"

FINNIFTY_SECURITY_ID = "27"        # FINNIFTY
FINNIFTY_EXCHANGE_SEGMENT = "IDX_I"

# Lot sizes
NIFTY_LOT_SIZE = 25
BANKNIFTY_LOT_SIZE = 15
FINNIFTY_LOT_SIZE = 40

INSTRUMENTS = {
    "NIFTY": {
        "security_id": NIFTY_SECURITY_ID,
        "lot_size": NIFTY_LOT_SIZE,
        "enabled": True,
        "name": "NIFTY",
        "exchange_segment": NIFTY_EXCHANGE_SEGMENT
    },
    "BANKNIFTY": {
        "security_id": BANKNIFTY_SECURITY_ID,
        "lot_size": BANKNIFTY_LOT_SIZE,
        "enabled": True,
        "name": "BANKNIFTY",
        "exchange_segment": BANKNIFTY_EXCHANGE_SEGMENT
    },
    "FINNIFTY": {
        "security_id": FINNIFTY_SECURITY_ID,
        "lot_size": FINNIFTY_LOT_SIZE,
        "enabled": False,
        "name": "FINNIFTY",
        "exchange_segment": FINNIFTY_EXCHANGE_SEGMENT
    }
}

# ============================================================
# TIME SETTINGS
# ============================================================

NO_TRADE_BEFORE = dt_time(9, 25)
NO_NEW_ENTRY_AFTER = dt_time(14, 45)
FORCE_EXIT_TIME = dt_time(15, 15)
LOOP_SECONDS = 60

# ============================================================
# SIGNAL SETTINGS
# ============================================================

MIN_DELTA = 0.35
MAX_DELTA = 0.70
HISTORY_DAYS = 5

# ============================================================
# EMA SETTINGS
# ============================================================

EMA_FAST = 20
EMA_SLOW = 50
EMA_LONG = 200
RSI_PERIOD = 14
ATR_PERIOD = 14

