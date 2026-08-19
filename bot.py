"""
ATHENA-X Trading Bot - Railway Version
"""
import time
import threading
import pandas as pd
import numpy as np
from datetime import datetime, timedelta, time as dt_time
from zoneinfo import ZoneInfo
import requests

try:
    from dhanhq import DhanContext, dhanhq
    DHAN_AVAILABLE = True
except Exception:
    DHAN_AVAILABLE = False

from config import *
from logger import log, AthenaLogger
from indicators import calculate_indicators
from ml_engine import ml_engine
from telegram import telegram
from orders import (
    select_best_option, calculate_trade_params, execute_trade,
    get_option_ltp, get_option_delta, get_option_oi, get_option_security_id,
    get_lot_size_for_instrument, parse_option_chain, get_option_chain_data
)

IST = ZoneInfo("Asia/Kolkata")

BOT_STATE = {
    "status": "INITIALIZING",
    "last_update": None,
    "current_price": 0,
    "direction": "NEUTRAL",
    "score": 0,
    "confidence": 0,
    "active_trade": None,
    "trades_today": 0,
    "realized_pnl_today": 0.0,
    "wins": 0,
    "losses": 0,
    "win_rate": 0,
    "trades": [],
    "sharpe_ratio": 0,
    "latest_signal": None,
    "is_running": False
}

# ====== HARDCODED TOKEN ======
MY_TOKEN = "eyJ0eXAiOiJKV1QiLCJhbGciOiJIUzUxMiJ9.eyJpc3MiOiJkaGFuIiwicGFydG5lcklkIjoiIiwiZXhwIjoxNzg3MTY0NzIzLCJpYXQiOjE3ODcwNzgzMjMsInRva2VuQ29uc3VtZXJUeXBlIjoiU0VMRiIsIndlYmhvb2tVcmwiOiIiLCJkaGFuQ2xpZW50SWQiOiIxMTAwMjIwMzgyIn0.3CfCFYTYDKqLkamQ0Pk4Z8H0M1HGDv-sdpmnqJe_kiHC9qoGL6ulMEv3akitaFaIv-n4FBhamO2zOq9yZ8DcyA"
MY_CLIENT_ID = "1100220382"
# =============================

class AthenaBot:
    def __init__(self):
        self.dhan = None
        self.logger = None
        self.running = False
        self.thread = None
        self.last_run = None
        
        if DHAN_AVAILABLE:
            try:
                self.dhan = dhanhq(DhanContext(MY_CLIENT_ID, MY_TOKEN))
                log("Dhan connected")
            except Exception as e:
                log("Dhan connection failed: " + str(e))
        
        self.logger = AthenaLogger()
        
        self.STATE = {
            "trades_today": 0,
            "realized_pnl_today": 0.0,
            "realized_pnl_month": 0.0,
            "realized_pnl_year": 0.0,
            "wins": 0,
            "losses": 0,
            "active_trade": None,
            "date": None,
            "month_start": None,
            "year_start": None,
            "trade_history": [],
            "daily_returns": [],
            "sharpe_ratio": 0,
            "last_status_time": None
        }
        
        log("="*60)
        log("ATHENA-X BOT INITIALIZED")
        log("="*60)
    
    def is_trading_day(self):
        today = datetime.now(IST).weekday()
        return today in [0, 1, 2, 3, 4]
    
    def is_market_open(self):
        now = datetime.now(IST).time()
        return dt_time(9, 15) <= now <= dt_time(15, 30)
    
    def should_exit_market_hours(self):
        now = datetime.now(IST)
        if not self.is_trading_day():
            return True
        if now.time() > dt_time(15, 30):
            return True
        if now.time() < dt_time(9, 15):
            return True
        return False
    
    def get_capital(self):
        if not self.dhan:
            return FALLBACK_CAPITAL
        try:
            funds = self.dhan.get_fund_limits()
            if isinstance(funds, dict):
                data = funds.get('data', funds)
                balance = data.get('availabelBalance')
                if balance is not None:
                    return float(balance)
        except Exception:
            pass
        return FALLBACK_CAPITAL
    
    def get_instrument_data(self, instrument_config):
        if not self.dhan:
            return pd.DataFrame()
        
        end_date = datetime.now(IST).date()
        start_date = end_date - timedelta(days=HISTORY_DAYS)
        
        try:
            response = self.dhan.intraday_minute_data(
                security_id=instrument_config['security_id'],
                exchange_segment=instrument_config.get('exchange_segment', 'IDX_I'),
                instrument_type="INDEX",
                from_date=start_date.isoformat(),
                to_date=end_date.isoformat()
            )
            
            if not response or not isinstance(response, dict):
                return pd.DataFrame()
            
            data = response.get('data')
            if data is None:
                return pd.DataFrame()
            
            if isinstance(data, dict):
                all_lists = True
                for key in data.keys():
                    if not isinstance(data[key], list):
                        all_lists = False
                        break
                
                if all_lists:
                    first_key = list(data.keys())[0]
                    if len(data[first_key]) == 0:
                        return pd.DataFrame()
                    
                    df = pd.DataFrame(data)
                    for col in ["open", "high", "low", "close", "volume"]:
                        if col in df.columns:
                            df[col] = pd.to_numeric(df[col], errors="coerce")
                    
                    if 'timestamp' in df.columns:
                        try:
                            df['timestamp'] = pd.to_datetime(df['timestamp'], unit='s')
                            df.set_index('timestamp', inplace=True)
                        except Exception:
                            pass
                    
                    df = df.dropna(subset=["close"])
                    return df
                else:
                    return pd.DataFrame()
            
            elif isinstance(data, list):
                if len(data) == 0:
                    return pd.DataFrame()
                
                if isinstance(data[0], list):
                    columns = ['timestamp', 'open', 'high', 'low', 'close', 'volume']
                    df = pd.DataFrame(data, columns=columns)
                else:
                    df = pd.DataFrame(data)
                
                if not df.empty:
                    df.columns = [str(c).lower() for c in df.columns]
                    for col in ["open", "high", "low", "close", "volume"]:
                        if col in df.columns:
                            df[col] = pd.to_numeric(df[col], errors="coerce")
                    
                    if 'timestamp' in df.columns:
                        try:
                            df['timestamp'] = pd.to_datetime(df['timestamp'], unit='s')
                            df.set_index('timestamp', inplace=True)
                        except Exception:
                            pass
                    
                    df = df.dropna(subset=["close"])
                    return df
                
        except Exception as e:
            log("Data error: " + str(e))
        
        return pd.DataFrame()
    
    def calculate_quality_score(self, market, df):
        quality_score = 0
        direction = market['direction']
        price = market['price']
        ema20 = market['ema20']
        ema50 = market['ema50']
        ema200 = market['ema200']
        rsi_val = market['rsi']
        macd_hist = market['macd_hist']
        adx_val = market['adx']
        vwap_val = market['vwap']
        
        if (direction == "BULLISH" and ema20 > ema50 > ema200) or (direction == "BEARISH" and ema20 < ema50 < ema200):
            quality_score += 30
        elif (direction == "BULLISH" and ema20 > ema50) or (direction == "BEARISH" and ema20 < ema50):
            quality_score += 20
        
        if direction == "BULLISH" and 45 <= rsi_val <= 60:
            quality_score += 20
        elif direction == "BEARISH" and 40 <= rsi_val <= 55:
            quality_score += 20
        
        if (direction == "BULLISH" and macd_hist > 0) or (direction == "BEARISH" and macd_hist < 0):
            quality_score += 20
        
        if adx_val > 30:
            quality_score += 15
        elif adx_val > 25:
            quality_score += 10
        
        if (direction == "BULLISH" and price > vwap_val) or (direction == "BEARISH" and price < vwap_val):
            quality_score += 15
        
        return quality_score
    
    def analyze_market(self, df, instrument_name="NIFTY"):
        if df is None or df.empty or len(df) < 50:
            return None
        
        df = calculate_indicators(df)
        latest = df.iloc[-1]
        previous = df.iloc[-2]
        
        price = float(latest['close'])
        ema20 = float(latest['ema20'])
        ema50 = float(latest['ema50'])
        ema200 = float(latest['ema200'])
        rsi_val = float(latest['rsi'])
        macd = float(latest['macd'])
        macd_signal = float(latest['macd_signal'])
        macd_hist = float(latest['macd_hist'])
        bb_upper = float(latest['bb_upper'])
        bb_lower = float(latest['bb_lower'])
        bb_middle = float(latest['bb_middle'])
        adx_val = float(latest['adx'])
        atr_val = float(latest['atr'])
        vwap_val = float(latest['vwap'])
        resistance = float(latest['resistance'])
        support = float(latest['support'])
        
        bullish_score = 0
        bearish_score = 0
        
        if ema20 > ema50 and ema50 > ema200:
            bullish_score += 20
        elif ema20 > ema50:
            bullish_score += 12
        elif ema20 < ema50 and ema50 < ema200:
            bearish_score += 20
        elif ema20 < ema50:
            bearish_score += 12
        
        if macd > macd_signal and macd_hist > 0:
            bullish_score += 15
        elif macd > macd_signal:
            bullish_score += 8
        elif macd < macd_signal and macd_hist < 0:
            bearish_score += 15
        elif macd < macd_signal:
            bearish_score += 8
        
        if 45 <= rsi_val <= 65:
            bullish_score += 10
        elif 30 <= rsi_val < 45:
            bullish_score += 15
        elif 65 < rsi_val <= 75:
            bearish_score += 8
        elif rsi_val > 75:
            bearish_score += 15
        elif rsi_val < 30:
            bullish_score += 20
        
        if price <= bb_lower:
            bullish_score += 10
        elif price >= bb_upper:
            bearish_score += 10
        elif price > bb_middle:
            bullish_score += 5
        else:
            bearish_score += 5
        
        if price > vwap_val:
            bullish_score += 5
        else:
            bearish_score += 5
        
        if adx_val > 25:
            if bullish_score > bearish_score:
                bullish_score += 5
            else:
                bearish_score += 5
        
        if price <= support * 1.002:
            bullish_score += 5
        if price >= resistance * 0.998:
            bearish_score += 5
        
        if price > float(previous['close']):
            bullish_score += 5
        else:
            bearish_score += 5
        
        if bullish_score >= bearish_score:
            direction = "BULLISH"
            score = bullish_score
            if (bullish_score + bearish_score) > 0:
                confidence = bullish_score / (bullish_score + bearish_score)
            else:
                confidence = 0.5
        else:
            direction = "BEARISH"
            score = bearish_score
            if (bullish_score + bearish_score) > 0:
                confidence = bearish_score / (bullish_score + bearish_score)
            else:
                confidence = 0.5
        
        market_data = {
            'price': price,
            'direction': direction,
            'ema20': ema20,
            'ema50': ema50,
            'ema200': ema200,
            'rsi': rsi_val,
            'macd_hist': macd_hist,
            'adx': adx_val,
            'vwap': vwap_val
        }
        quality_score = self.calculate_quality_score(market_data, df)
        
        ml_features = {
            'rsi': rsi_val,
            'ema_cross': 1 if ema20 > ema50 else -1,
            'vwap_ratio': price / vwap_val if vwap_val > 0 else 1,
            'atr_percent': (atr_val / price * 100) if price > 0 else 1,
            'volume_ratio': 1,
            'macd': macd,
            'adx': adx_val,
        }
        
        BOT_STATE["current_price"] = price
        BOT_STATE["direction"] = direction
        BOT_STATE["score"] = score
        BOT_STATE["confidence"] = confidence
        BOT_STATE["last_update"] = datetime.now(IST).isoformat()
        
        return {
            'price': price,
            'direction': direction,
            'score': score,
            'bullish_score': bullish_score,
            'bearish_score': bearish_score,
            'confidence': confidence,
            'quality_score': quality_score,
            'rsi': rsi_val,
            'atr': atr_val,
            'vwap': vwap_val,
            'support': support,
            'resistance': resistance,
            'expected_move': atr_val * 1.25,
            'ema20': ema20,
            'ema50': ema50,
            'ema200': ema200,
            'macd': macd,
            'macd_hist': macd_hist,
            'adx': adx_val,
            'instrument': instrument_name,
            'ml_features': ml_features
        }
    
    def run(self):
        if self.running:
            return
        
        self.running = True
        BOT_STATE["is_running"] = True
        BOT_STATE["status"] = "RUNNING"
        
        log("ATHENA-X Bot Starting...")
        
        while self.running:
            try:
                self._run_cycle()
            except Exception as e:
                log("Error in cycle: " + str(e))
            
            if self.should_exit_market_hours():
                log("Market closed - pausing bot")
                BOT_STATE["status"] = "PAUSED"
                self.running = False
                break
            
            time.sleep(LOOP_SECONDS)
        
        BOT_STATE["is_running"] = False
        BOT_STATE["status"] = "STOPPED"
        log("ATHENA-X Bot Stopped")
    
    def _run_cycle(self):
        self._reset_state()
        
        if not self.is_market_open():
            return
        
        if self.STATE['active_trade'] is not None:
            self._monitor_trade()
            return
        
        capital = self.get_capital()
        if not self._check_limits(capital):
            return
        
        for instrument_name, instrument_config in INSTRUMENTS.items():
            if not instrument_config.get('enabled', False):
                continue
            
            df = self.get_instrument_data(instrument_config)
            if df.empty:
                continue
            
            market = self.analyze_market(df, instrument_name)
            if market is None:
                continue
            
            if market['score'] < MIN_SIGNAL_SCORE:
                continue
            
            if market['confidence'] < MIN_CONFIDENCE:
                continue
            
            if market['quality_score'] < MIN_QUALITY_SCORE:
                continue
            
            expiry = self._get_nearest_expiry(instrument_config['security_id'])
            if not expiry:
                log(f"No expiry found for {instrument_name}")
                continue
            
            chain = self._get_option_chain(instrument_config['security_id'], expiry)
            if not chain:
                log(f"No option chain for {instrument_name}")
                continue
            
            chain_df = self._parse_option_chain(chain)
            if chain_df.empty:
                log(f"Empty option chain for {instrument_name}")
                continue
            
            candidate = select_best_option(chain_df, market, instrument_name)
            if not candidate:
                log(f"No candidate found for {instrument_name}")
                continue
            
            trade = calculate_trade_params(candidate, capital, instrument_name)
            if not trade or trade['risk_reward'] < MIN_RISK_REWARD:
                log(f"Trade params failed for {instrument_name}")
                continue
            
            result = execute_trade(self.dhan, market, candidate, trade, self.logger, self.STATE, ml_engine)
            BOT_STATE["active_trade"] = self.STATE['active_trade']
            BOT_STATE["trades_today"] = self.STATE['trades_today']
            BOT_STATE["realized_pnl_today"] = self.STATE['realized_pnl_today']
            BOT_STATE["wins"] = self.STATE['wins']
            BOT_STATE["losses"] = self.STATE['losses']
            total_trades = self.STATE['wins'] + self.STATE['losses']
            BOT_STATE["win_rate"] = (self.STATE['wins'] / total_trades * 100) if total_trades > 0 else 0
            BOT_STATE["latest_signal"] = market
            
            break
    
    def _reset_state(self):
        current_date = datetime.now(IST).date()
        current_month = current_date.replace(day=1)
        current_year = current_date.replace(month=1, day=1)
        
        if self.STATE['date'] != current_date:
            self.STATE['date'] = current_date
            self.STATE['trades_today'] = 0
            self.STATE['realized_pnl_today'] = 0.0
            self.STATE['active_trade'] = None
            self.STATE['trade_history'] = []
        
        if self.STATE['month_start'] != current_month:
            self.STATE['month_start'] = current_month
            self.STATE['realized_pnl_month'] = 0.0
        
        if self.STATE['year_start'] != current_year:
            self.STATE['year_start'] = current_year
            self.STATE['realized_pnl_year'] = 0.0
    
    def _check_limits(self, capital):
        max_daily_loss = capital * DAILY_LOSS_PCT
        if self.STATE["realized_pnl_today"] <= -max_daily_loss:
            return False
        max_monthly_loss = capital * MONTHLY_LOSS_PCT
        if self.STATE["realized_pnl_month"] <= -max_monthly_loss:
            return False
        return True
    
    def _monitor_trade(self):
        active = self.STATE['active_trade']
        if active is None:
            return
        
        instrument_name = active.get('instrument', 'NIFTY')
        instrument_config = INSTRUMENTS.get(instrument_name)
        if not instrument_config:
            return
        
        df = self.get_instrument_data(instrument_config)
        if df.empty:
            return
        
        current_price = float(df.iloc[-1]['close'])
        entry = active['entry']
        target = active['target']
        stop = active['stop']
        direction = active['direction']
        current_time = datetime.now(IST)
        
        if direction == 'BULLISH' and current_price >= target:
            self._close_trade(target, 'TARGET', current_time)
            return
        elif direction == 'BEARISH' and current_price <= target:
            self._close_trade(target, 'TARGET', current_time)
            return
        
        if direction == 'BULLISH' and current_price <= stop:
            self._close_trade(stop, 'STOP_LOSS', current_time)
            return
        elif direction == 'BEARISH' and current_price >= stop:
            self._close_trade(stop, 'STOP_LOSS', current_time)
            return
    
    def _close_trade(self, exit_price, exit_reason, current_time):
        active = self.STATE['active_trade']
        if active is None:
            return
        
        entry = active['entry']
        quantity = active['quantity']
        
        if active['direction'] == 'BULLISH':
            pnl = (exit_price - entry) * quantity
        else:
            pnl = (entry - exit_price) * quantity
        
        self.STATE['realized_pnl_today'] += pnl
        self.STATE['realized_pnl_month'] += pnl
        self.STATE['realized_pnl_year'] += pnl
        
        if pnl > 0:
            self.STATE['wins'] += 1
            log(f"✅ WIN: +{pnl:.2f}")
        else:
            self.STATE['losses'] += 1
            log(f"❌ LOSS: {pnl:.2f}")
        
        BOT_STATE["active_trade"] = None
        BOT_STATE["trades_today"] = self.STATE['trades_today']
        BOT_STATE["realized_pnl_today"] = self.STATE['realized_pnl_today']
        BOT_STATE["wins"] = self.STATE['wins']
        BOT_STATE["losses"] = self.STATE['losses']
        total_trades = self.STATE['wins'] + self.STATE['losses']
        BOT_STATE["win_rate"] = (self.STATE['wins'] / total_trades * 100) if total_trades > 0 else 0
        
        self.STATE['trade_history'].append({
            'timestamp': current_time.isoformat(),
            'pnl': pnl,
            'win': pnl > 0,
            'exit_reason': exit_reason,
            'instrument': active.get('instrument', 'NIFTY'),
            'option_type': active.get('option_type', 'CE'),
            'strike': active.get('strike', 0),
            'entry': entry,
            'exit': exit_price,
            'quantity': quantity
        })
        
        self.STATE['active_trade'] = None
    
    def _get_nearest_expiry(self, security_id=NIFTY_SECURITY_ID):
        try:
            url = "https://api.dhan.co/v2/optionchain/expirylist"
            headers = {
                "access-token": MY_TOKEN,
                "client-id": MY_CLIENT_ID,
                "Content-Type": "application/json"
            }
            payload = {
                "UnderlyingScrip": int(security_id),
                "UnderlyingSeg": "IDX_I"
            }
            response = requests.post(url, headers=headers, json=payload, timeout=10)
            if response.status_code == 200:
                data = response.json()
                expiries = data.get('data', [])
                if expiries:
                    return expiries[0]
            else:
                log(f"Expiry API error: {response.status_code} - {response.text}")
        except Exception as e:
            log(f"Error getting expiry: {str(e)}")
        return None
    
    def _get_option_chain(self, security_id, expiry):
        try:
            url = "https://api.dhan.co/v2/optionchain"
            headers = {
                "access-token": MY_TOKEN,
                "client-id": MY_CLIENT_ID,
                "Content-Type": "application/json"
            }
            payload = {
                "UnderlyingScrip": int(security_id),
                "Expiry": expiry,
                "UnderlyingSeg": "IDX_I"
            }
            response = requests.post(url, headers=headers, json=payload, timeout=10)
            if response.status_code == 200:
                return response.json()
            else:
                log(f"Option chain API error: {response.status_code} - {response.text}")
        except Exception as e:
            log(f"Error fetching option chain: {str(e)}")
        return None
    
    def _parse_option_chain(self, response):
        if response is None:
            return pd.DataFrame()
        
        data = response.get('data', {})
        chain = data.get('oc', {})
        
        if not chain:
            return pd.DataFrame()
        
        rows = []
        for strike_key, item in chain.items():
            if not isinstance(item, dict):
                continue
            try:
                strike = float(strike_key)
            except Exception:
                continue
            
            ce = item.get('ce', {})
            pe = item.get('pe', {})
            
            rows.append({
                'strike': strike,
                'ce': ce,
                'pe': pe,
                'ce_ltp': ce.get('last_price', 0),
                'pe_ltp': pe.get('last_price', 0),
                'ce_oi': ce.get('oi', 0),
                'pe_oi': pe.get('oi', 0),
                'ce_iv': ce.get('implied_volatility', 0),
                'pe_iv': pe.get('implied_volatility', 0),
                'ce_delta': ce.get('greeks', {}).get('delta', 0),
                'pe_delta': pe.get('greeks', {}).get('delta', 0),
                'ce_theta': ce.get('greeks', {}).get('theta', 0),
                'pe_theta': pe.get('greeks', {}).get('theta', 0),
                'ce_gamma': ce.get('greeks', {}).get('gamma', 0),
                'pe_gamma': pe.get('greeks', {}).get('gamma', 0),
                'ce_vega': ce.get('greeks', {}).get('vega', 0),
                'pe_vega': pe.get('greeks', {}).get('vega', 0),
                'ce_security_id': ce.get('security_id', ''),
                'pe_security_id': pe.get('security_id', ''),
            })
        
        return pd.DataFrame(rows)
    
    def stop(self):
        self.running = False
        BOT_STATE["is_running"] = False
        BOT_STATE["status"] = "STOPPED"

bot = AthenaBot()

def start_bot():
    import threading
    thread = threading.Thread(target=bot.run)
    thread.daemon = True
    thread.start()
    return thread

def get_bot_state():
    return {
        "status": BOT_STATE["status"],
        "last_update": BOT_STATE["last_update"],
        "current_price": BOT_STATE["current_price"],
        "direction": BOT_STATE["direction"],
        "score": BOT_STATE["score"],
        "confidence": BOT_STATE["confidence"],
        "active_trade": BOT_STATE["active_trade"],
        "trades_today": BOT_STATE["trades_today"],
        "realized_pnl_today": BOT_STATE["realized_pnl_today"],
        "wins": BOT_STATE["wins"],
        "losses": BOT_STATE["losses"],
        "win_rate": BOT_STATE["win_rate"],
        "sharpe_ratio": BOT_STATE["sharpe_ratio"],
        "latest_signal": BOT_STATE["latest_signal"],
        "is_running": BOT_STATE["is_running"]
    }
