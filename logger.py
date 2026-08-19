"""
Logging utilities for Athena-X
"""
from datetime import datetime
from zoneinfo import ZoneInfo

IST = ZoneInfo("Asia/Kolkata")

def log(message):
    now = datetime.now(IST).strftime("%Y-%m-%d %H:%M:%S")
    print("[ATHENA " + now + "] " + message, flush=True)

class AthenaLogger:
    def __init__(self):
        self.trades = []
    
    def log_trade(self, trade_data):
        self.trades.append(trade_data)
        log("TRADE LOGGED: " + str(trade_data.get('symbol')) + " " + 
            str(trade_data.get('option_type')) + " " + str(trade_data.get('strike')))