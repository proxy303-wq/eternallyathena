"""
ATHENA-X - Main Entry Point - Complete Version with Trailing Stop-Loss
"""
import time
import pandas as pd
import numpy as np
from datetime import datetime, timedelta, time as dt_time
from zoneinfo import ZoneInfo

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
    get_lot_size_for_instrument
)

IST = ZoneInfo("Asia/Kolkata")

STATE = {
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

dhan = None
if DHAN_AVAILABLE:
    try:
        dhan = dhanhq(DhanContext(CLIENT_ID, ACCESS_TOKEN))
        log("Dhan connected")
    except Exception as e:
        log("Dhan connection failed: " + str(e))

logger = AthenaLogger()

# Setup Telegram
bot_token = "{{TELEGRAM_BOT_TOKEN}}"
chat_id = "{{TELEGRAM_CHAT_ID}}"
telegram.setup(bot_token, chat_id)

log("="*60)
log("ML Engine Status:")
log("="*60)
log("  Status: NOT TRAINED (will train on live trades)")
log("="*60)

# ============================================================
# MARKET HOURS FUNCTIONS - EXIT INSTEAD OF SLEEP
# ============================================================

def is_trading_day():
    today = datetime.now(IST).weekday()
    return today in [0, 1, 2, 3, 4]

def is_market_open():
    now = datetime.now(IST).time()
    return dt_time(9, 15) <= now <= dt_time(15, 30)

def get_next_market_open():
    now = datetime.now(IST)
    if is_market_open():
        return now
    for i in range(1, 8):
        check_date = now + timedelta(days=i)
        if check_date.weekday() in [0, 1, 2, 3, 4]:
            next_open = check_date.replace(hour=9, minute=15, second=0, microsecond=0)
            return next_open
    return None

def should_exit_market_hours():
    """Check if bot should exit to save cloud costs"""
    now = datetime.now(IST)
    
    # Non-trading day (weekend)
    if not is_trading_day():
        next_open = get_next_market_open()
        if next_open:
            log(f"📅 Non-trading day. Bot will restart at {next_open.strftime('%Y-%m-%d %H:%M')}")
        return True
    
    # After market close (3:30 PM) - exit to save costs
    if now.time() > dt_time(15, 30):
        next_open = get_next_market_open()
        if next_open:
            log(f"🔴 Market closed. Bot will restart at {next_open.strftime('%Y-%m-%d %H:%M')}")
        return True
    
    # Before market open (before 9:15 AM) - exit to save costs
    if now.time() < dt_time(9, 15):
        log(f"🔴 Market not open yet. Bot will restart at 9:15 AM")
        return True
    
    return False

def get_market_status_message():
    now = datetime.now(IST)
    if not is_trading_day():
        return "Non-trading day (Weekend/Holiday)"
    elif is_market_open():
        return "Market OPEN - Trading Active"
    else:
        next_open = get_next_market_open()
        if next_open:
            hours_until = (next_open - now).total_seconds() / 3600
            return f"Market CLOSED - Next Open in {hours_until:.1f} hours"
        return "Market CLOSED"

# ============================================================
# SHARPE RATIO FUNCTIONS
# ============================================================

def calculate_sharpe_ratio(returns, risk_free_rate=RISK_FREE_RATE):
    if len(returns) < 2:
        return 0
    avg_return = np.mean(returns)
    std_return = np.std(returns)
    if std_return == 0:
        return 0
    sharpe = (avg_return - risk_free_rate) / std_return
    return sharpe

def update_sharpe_ratio(pnl):
    if TRACK_SHARPE_RATIO:
        capital = get_capital()
        if capital > 0:
            daily_return = pnl / capital
            STATE["daily_returns"].append(daily_return)
            if len(STATE["daily_returns"]) > 365:
                STATE["daily_returns"] = STATE["daily_returns"][-365:]
            STATE["sharpe_ratio"] = calculate_sharpe_ratio(STATE["daily_returns"])
            log(f"Sharpe Ratio Updated: {STATE['sharpe_ratio']:.2f}")

# ============================================================
# TRAILING STOP-LOSS FUNCTIONS
# ============================================================

def update_trailing_stop(current_price):
    active = STATE['active_trade']
    if active is None:
        return
    trailing_data = active.get('trailing_stop')
    if trailing_data is None:
        return
    if not TRAILING_STOP_ENABLED:
        return
    
    entry = active['entry']
    direction = active['direction']
    
    if direction == 'BULLISH':
        profit_pct = (current_price - entry) / entry
        if profit_pct >= TRAILING_STOP_ACTIVATION:
            if current_price > trailing_data['best_price']:
                trailing_data['best_price'] = current_price
                new_stop = current_price * (1 - TRAILING_STOP_DISTANCE)
                if new_stop > active['stop']:
                    active['stop'] = new_stop
                    log(f"Trailing Stop Updated: {new_stop:.2f} (Profit: {profit_pct:.2%})")
                    telegram.send_status(f"Trailing Stop moved to {new_stop:.2f}")
    else:
        profit_pct = (entry - current_price) / entry
        if profit_pct >= TRAILING_STOP_ACTIVATION:
            if current_price < trailing_data['best_price']:
                trailing_data['best_price'] = current_price
                new_stop = current_price * (1 + TRAILING_STOP_DISTANCE)
                if new_stop < active['stop']:
                    active['stop'] = new_stop
                    log(f"Trailing Stop Updated: {new_stop:.2f} (Profit: {profit_pct:.2%})")
                    telegram.send_status(f"Trailing Stop moved to {new_stop:.2f}")
    
    STATE['active_trade']['stop'] = active['stop']
    STATE['active_trade']['last_update_time'] = datetime.now(IST).isoformat()

# ============================================================
# MAIN BOT FUNCTIONS
# ============================================================

def get_capital():
    if not dhan:
        return FALLBACK_CAPITAL
    try:
        funds = dhan.get_fund_limits()
        if isinstance(funds, dict):
            data = funds.get('data', funds)
            balance = data.get('availabelBalance')
            if balance is not None:
                return float(balance)
    except Exception:
        pass
    return FALLBACK_CAPITAL

def get_instrument_data(instrument_config):
    if not dhan:
        return pd.DataFrame()
    
    end_date = datetime.now(IST).date()
    start_date = end_date - timedelta(days=HISTORY_DAYS)
    
    try:
        response = dhan.intraday_minute_data(
            security_id=instrument_config['security_id'],
            exchange_segment=NIFTY_EXCHANGE_SEGMENT,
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
        log("Data error for " + instrument_config['name'] + ": " + str(e))
    
    return pd.DataFrame()

def calculate_quality_score(market, df):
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

def get_price_confirmation(df, market, wait_bars=CONFIRMATION_BARS):
    if len(df) < wait_bars + 1:
        return False
    latest = float(df.iloc[-1]['close'])
    wait_bars_ago = float(df.iloc[-wait_bars]['close'])
    if market['direction'] == 'BULLISH':
        return latest > wait_bars_ago
    else:
        return latest < wait_bars_ago

def is_optimal_time():
    current = datetime.now(IST).time()
    current_minutes = current.hour * 60 + current.minute
    if current_minutes < 9 * 60 + 30:
        return False
    if current_minutes > 15 * 60:
        return False
    for hour, minute in OPTIMAL_TRADE_TIMES:
        if current.hour == hour and abs(current.minute - minute) <= 5:
            return True
    if 10 * 60 <= current_minutes <= 14 * 60 + 30:
        return True
    return False

def analyze_market(df, instrument_name="NIFTY"):
    if df is None or df.empty or len(df) < 50:
        return None
    
    df = calculate_indicators(df)
    latest = df.iloc[-1]
    previous = df.iloc[-2]
    
    price = float(latest['close'])
    ema20 = float(latest['ema20'])
    ema50 = float(latest['ema50'])
    ema200 = float(latest['ema200'])
    sma20 = float(latest['sma20'])
    sma50 = float(latest['sma50'])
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
    
    tenkan = float(latest['tenkan'])
    kijun = float(latest['kijun'])
    senkou_a = float(latest['senkou_a'])
    senkou_b = float(latest['senkou_b'])
    chikou = float(latest['chikou'])
    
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
    
    if USE_SMA_CROSSOVER:
        if sma20 > sma50:
            bullish_score += 10
        else:
            bearish_score += 10
    
    if USE_ICHIMOKU:
        if price > senkou_a and price > senkou_b:
            bullish_score += 15
        elif price < senkou_a and price < senkou_b:
            bearish_score += 15
        if tenkan > kijun:
            bullish_score += 8
        else:
            bearish_score += 8
        if chikou > price:
            bullish_score += 7
        else:
            bearish_score += 7
    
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
    quality_score = calculate_quality_score(market_data, df)
    
    log("📊 " + instrument_name + " Analysis:")
    log("   Bullish Score: " + str(bullish_score) + " | Bearish Score: " + str(bearish_score))
    log("   Direction: " + direction + " | Score: " + str(score) + " | Confidence: " + str(round(confidence, 2)))
    log("   Quality Score: " + str(quality_score))
    
    ml_features = {
        'rsi': rsi_val,
        'ema_cross': 1 if ema20 > ema50 else -1,
        'vwap_ratio': price / vwap_val if vwap_val > 0 else 1,
        'atr_percent': (atr_val / price * 100) if price > 0 else 1,
        'volume_ratio': 1,
        'macd': macd,
        'adx': adx_val,
    }
    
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
        'sma20': sma20,
        'sma50': sma50,
        'macd': macd,
        'macd_hist': macd_hist,
        'adx': adx_val,
        'tenkan': tenkan,
        'kijun': kijun,
        'senkou_a': senkou_a,
        'senkou_b': senkou_b,
        'instrument': instrument_name,
        'ml_features': ml_features
    }

def get_nearest_expiry(security_id=NIFTY_SECURITY_ID):
    if not dhan:
        return None
    try:
        response = dhan.get_expiry_list(
            underlying_security_id=int(security_id),
            underlying_type="INDEX"
        )
        if response and 'data' in response and response['data']:
            return response['data'][0]
    except Exception:
        pass
    return None

def get_option_chain(security_id, expiry):
    if not dhan:
        return None
    try:
        return dhan.get_option_chain(
            underlying_security_id=int(security_id),
            expiry=expiry
        )
    except Exception:
        return None

def parse_option_chain(response):
    if response is None:
        return pd.DataFrame()
    data = response.get('data', response)
    rows = []
    if isinstance(data, dict):
        for strike_key, item in data.items():
            if not isinstance(item, dict):
                continue
            try:
                strike = float(item.get('strike_price', item.get('strikePrice', strike_key)))
            except Exception:
                continue
            ce = item.get('ce') or item.get('CE') or item.get('call') or {}
            pe = item.get('pe') or item.get('PE') or item.get('put') or {}
            rows.append({'strike': strike, 'ce': ce, 'pe': pe})
    return pd.DataFrame(rows)

def check_limits(capital):
    max_daily_loss = capital * DAILY_LOSS_PCT
    if STATE["realized_pnl_today"] <= -max_daily_loss:
        log("DAILY LOSS LIMIT REACHED")
        telegram.send_error("DAILY LOSS LIMIT REACHED")
        return False
    max_monthly_loss = capital * MONTHLY_LOSS_PCT
    if STATE["realized_pnl_month"] <= -max_monthly_loss:
        log("MONTHLY LOSS LIMIT REACHED")
        telegram.send_error("MONTHLY LOSS LIMIT REACHED")
        return False
    return True

def has_open_position():
    if not dhan:
        return False
    try:
        positions = dhan.get_positions()
        if isinstance(positions, list):
            for pos in positions:
                if pos.get('netQty', 0) != 0:
                    return True
    except Exception:
        pass
    return False

def check_signal_reversal():
    if STATE['active_trade'] is None:
        return False
    instrument_name = STATE['active_trade'].get('instrument', 'NIFTY')
    instrument_config = INSTRUMENTS.get(instrument_name)
    if not instrument_config:
        return False
    df = get_instrument_data(instrument_config)
    if df.empty:
        return False
    market = analyze_market(df, instrument_name)
    if market is None:
        return False
    entry_direction = STATE['active_trade'].get('direction')
    current_direction = market['direction']
    if entry_direction == 'BULLISH' and current_direction == 'BEARISH':
        log("Signal Reversal: Bullish -> Bearish on " + instrument_name)
        telegram.send_status("Signal Reversal: Bullish -> Bearish on " + instrument_name)
        return True
    elif entry_direction == 'BEARISH' and current_direction == 'BULLISH':
        log("Signal Reversal: Bearish -> Bullish on " + instrument_name)
        telegram.send_status("Signal Reversal: Bearish -> Bullish on " + instrument_name)
        return True
    return False

def close_trade(exit_price, exit_reason, current_time):
    active = STATE['active_trade']
    if active is None:
        return
    
    entry = active['entry']
    quantity = active['quantity']
    
    if active['direction'] == 'BULLISH':
        pnl = (exit_price - entry) * quantity
    else:
        pnl = (entry - exit_price) * quantity
    
    STATE['realized_pnl_today'] += pnl
    STATE['realized_pnl_month'] += pnl
    STATE['realized_pnl_year'] += pnl
    
    update_sharpe_ratio(pnl)
    
    if pnl > 0:
        STATE['wins'] += 1
        log(f"✅ WIN: +{pnl:.2f}")
        telegram.send_status(f"✅ WIN: +{pnl:.2f}")
    else:
        STATE['losses'] += 1
        log(f"❌ LOSS: {pnl:.2f}")
        telegram.send_status(f"❌ LOSS: {pnl:.2f}")
    
    entry_time = active.get('entry_time')
    if entry_time:
        if isinstance(entry_time, str):
            entry_time = datetime.fromisoformat(entry_time)
        holding_minutes = (current_time - entry_time).total_seconds() / 60
    else:
        holding_minutes = 0
    
    trade_record = {
        'timestamp': current_time.isoformat(),
        'instrument': active.get('instrument', 'NIFTY'),
        'option_type': active.get('option_type', 'CE'),
        'strike': active.get('strike', 0),
        'entry': entry,
        'exit': exit_price,
        'quantity': quantity,
        'pnl': pnl,
        'win': pnl > 0,
        'exit_reason': exit_reason,
        'rsi_at_entry': active.get('rsi', 50),
        'score_at_entry': active.get('score', 70),
        'confidence_at_entry': active.get('confidence', 0.5),
        'delta': active.get('delta', 0.5),
        'holding_minutes': holding_minutes
    }
    
    STATE['trade_history'].append(trade_record)
    telegram.send_status(f"📊 TRADE RECORD:\nInstrument: {trade_record['instrument']}\nOption: {trade_record['option_type']} {trade_record['strike']}\nP&L: {pnl:+.2f}\nExit: {exit_reason}\nHeld: {holding_minutes:.0f} min")
    
    ml_engine.add_trade_result({
        'win': pnl > 0,
        'pnl': pnl,
        'rsi_at_entry': active.get('rsi', 50),
        'ema_cross': active.get('ema_cross', 0),
        'vwap_ratio': 1,
        'atr_percent': 1,
        'volume_ratio': 1,
        'delta': active.get('delta', 0.5),
        'oi_at_entry': 10000,
        'market_score': active.get('score', 70),
        'distance_from_high': 0,
        'distance_from_low': 0,
    })
    
    logger.log_trade(trade_record)
    STATE['active_trade'] = None

def monitor_trade():
    if STATE['active_trade'] is None:
        return
    
    active = STATE['active_trade']
    instrument_name = active.get('instrument', 'NIFTY')
    instrument_config = INSTRUMENTS.get(instrument_name)
    if not instrument_config:
        return
    
    df = get_instrument_data(instrument_config)
    if df.empty:
        return
    
    current_price = float(df.iloc[-1]['close'])
    entry = active['entry']
    target = active['target']
    stop = active['stop']
    direction = active['direction']
    current_time = datetime.now(IST)
    
    update_trailing_stop(current_price)
    stop = active['stop']
    
    if direction == 'BULLISH' and current_price >= target:
        log(f"🎯 TARGET HIT! Exiting at {current_price}")
        close_trade(target, 'TARGET', current_time)
        return
    elif direction == 'BEARISH' and current_price <= target:
        log(f"🎯 TARGET HIT! Exiting at {current_price}")
        close_trade(target, 'TARGET', current_time)
        return
    
    if direction == 'BULLISH' and current_price <= stop:
        log(f"🛑 STOP LOSS HIT! Exiting at {current_price}")
        close_trade(stop, 'STOP_LOSS', current_time)
        return
    elif direction == 'BEARISH' and current_price >= stop:
        log(f"🛑 STOP LOSS HIT! Exiting at {current_price}")
        close_trade(stop, 'STOP_LOSS', current_time)
        return

def force_exit():
    if not has_open_position():
        STATE['active_trade'] = None
        return
    
    log("FORCE EXIT (3:15 PM)")
    telegram.send_status("FORCE EXIT (3:15 PM)")
    
    if not LIVE_TRADING:
        log("Paper exit")
        if STATE['active_trade'] is not None:
            instrument_name = STATE['active_trade'].get('instrument', 'NIFTY')
            instrument_config = INSTRUMENTS.get(instrument_name)
            if instrument_config:
                df = get_instrument_data(instrument_config)
                if not df.empty:
                    current_price = float(df.iloc[-1]['close'])
                    close_trade(current_price, 'FORCE_EXIT', datetime.now(IST))
        return
    
    if dhan:
        try:
            response = dhan.exit_all_positions()
            log("Exit: " + str(response))
            STATE['active_trade'] = None
            telegram.send_status("Positions exited")
        except Exception as e:
            log("Exit error: " + str(e))
            telegram.send_error("Exit error: " + str(e))

def generate_report(capital):
    total_trades = STATE['wins'] + STATE['losses']
    win_rate = (STATE['wins'] / total_trades * 100) if total_trades > 0 else 0
    monthly_target = capital * 0.125
    progress = (STATE['realized_pnl_month'] / monthly_target * 100) if monthly_target > 0 else 0
    
    print("\n" + "="*60)
    print("ATHENA-X PERFORMANCE REPORT")
    print("="*60)
    print("Today P&L: " + str(STATE['realized_pnl_today']))
    print("Month P&L: " + str(STATE['realized_pnl_month']))
    print("Win Rate: " + str(win_rate) + "% (" + str(STATE['wins']) + "W/" + str(STATE['losses']) + "L)")
    print("Target Progress: " + str(progress) + "%")
    
    if TRACK_SHARPE_RATIO:
        print("Sharpe Ratio: " + str(round(STATE['sharpe_ratio'], 2)))
        if STATE['sharpe_ratio'] > 1.0:
            print("  Excellent risk-adjusted performance")
        elif STATE['sharpe_ratio'] > 0.5:
            print("  Good risk-adjusted performance")
        else:
            print("  Needs improvement")
    
    if STATE['trade_history']:
        avg_hold = sum(t.get('holding_minutes', 0) for t in STATE['trade_history']) / len(STATE['trade_history'])
        print("Avg Holding Time: " + str(round(avg_hold, 1)) + " min")
    
    ml_stats = ml_engine.get_stats()
    if isinstance(ml_stats, dict):
        print("\nML Engine Stats:")
        print("  Trained: " + str(ml_stats.get('is_trained', False)))
        print("  Trades Learned: " + str(ml_stats.get('trades_learned', 0)))
    
    print("="*60)
    
    report_data = {
        'date': datetime.now(IST).strftime('%Y-%m-%d'),
        'today_pnl': STATE['realized_pnl_today'],
        'month_pnl': STATE['realized_pnl_month'],
        'wins': STATE['wins'],
        'losses': STATE['losses'],
        'win_rate': win_rate,
        'progress': progress,
        'sharpe_ratio': STATE['sharpe_ratio']
    }
    telegram.send_daily_report(report_data)

def reset_state():
    current_date = datetime.now(IST).date()
    current_month = current_date.replace(day=1)
    current_year = current_date.replace(month=1, day=1)
    
    if STATE['date'] != current_date:
        STATE['date'] = current_date
        STATE['trades_today'] = 0
        STATE['realized_pnl_today'] = 0.0
        STATE['active_trade'] = None
        STATE['trade_history'] = []
        STATE['daily_returns'] = []
        STATE['sharpe_ratio'] = 0
        log("New trading day")
        telegram.send_status("New trading day started")
    
    if STATE['month_start'] != current_month:
        STATE['month_start'] = current_month
        STATE['realized_pnl_month'] = 0.0
        log("New month")
    
    if STATE['year_start'] != current_year:
        STATE['year_start'] = current_year
        STATE['realized_pnl_year'] = 0.0
        log("New year")

def market_time_allowed():
    current = datetime.now(IST).time()
    return NO_TRADE_BEFORE <= current < NO_NEW_ENTRY_AFTER

def run():
    reset_state()
    
    # === MARKET HOURS CHECK - EXIT INSTEAD OF SLEEP ===
    if should_exit_market_hours():
        log("💤 Bot exiting to save cloud costs. Will restart at next market open.")
        return
    
    current = datetime.now(IST)
    current_time = current.time()
    
    if STATE['last_status_time'] is None or (current - STATE['last_status_time']).seconds > 1800:
        STATE['last_status_time'] = current
        log(get_market_status_message())
    
    if current_time >= FORCE_EXIT_TIME:
        force_exit()
        if current_time >= FORCE_EXIT_TIME and current_time < dt_time(15, 30):
            capital = get_capital()
            generate_report(capital)
        return
    
    if STATE['active_trade'] is not None:
        monitor_trade()
        if STATE['active_trade'] is not None:
            if check_signal_reversal():
                force_exit()
                return
            return
    
    if has_open_position():
        return
    
    if not market_time_allowed():
        return
    
    if STATE['trades_today'] >= MAX_TRADES_PER_DAY:
        return
    
    capital = get_capital()
    if not check_limits(capital):
        return
    
    for instrument_name, instrument_config in INSTRUMENTS.items():
        if not instrument_config.get('enabled', False):
            continue
        
        df = get_instrument_data(instrument_config)
        if df.empty:
            continue
        
        market = analyze_market(df, instrument_name)
        if market is None:
            continue
        
        if market['score'] < MIN_SIGNAL_SCORE:
            log(instrument_name + " score: " + str(market['score']) + " - below threshold")
            continue
        
        if market['confidence'] < MIN_CONFIDENCE:
            log(instrument_name + " confidence: " + str(round(market['confidence'], 2)) + " - below threshold")
            continue
        
        if market['quality_score'] < MIN_QUALITY_SCORE:
            log(instrument_name + " quality score: " + str(market['quality_score']) + " - below threshold")
            continue
        
        atr_percent = (market['atr'] / market['price']) * 100
        if atr_percent > MAX_VOLATILITY or atr_percent < MIN_VOLATILITY:
            log(instrument_name + " volatility: " + str(round(atr_percent, 2)) + "% - skipping")
            continue
        
        if not is_optimal_time():
            log("Not optimal time - skipping")
            continue
        
        if not get_price_confirmation(df, market):
            log("Waiting for price confirmation...")
            continue
        
        log("✅ " + instrument_name + " ALL CHECKS PASSED!")
        log("   Score: " + str(market['score']) + " | Confidence: " + str(round(market['confidence'], 2)) + " | Quality: " + str(market['quality_score']))
        log(instrument_name + " " + str(market['price']) + " | " + market['direction'])
        log("RSI=" + str(market['rsi']) + " ATR=" + str(market['atr']))
        log("ADX=" + str(market['adx']) + " MACD=" + str(market['macd']))
        
        if USE_ICHIMOKU:
            log("Ichimoku: Tenkan=" + str(round(market['tenkan'], 2)) + " Kijun=" + str(round(market['kijun'], 2)))
        
        if USE_SMA_CROSSOVER:
            log("SMA: SMA20=" + str(round(market['sma20'], 2)) + " SMA50=" + str(round(market['sma50'], 2)))
        
        ml_prediction = ml_engine.predict(market.get('ml_features', {}))
        if ml_engine.is_trained:
            log("ML: Win Prob=" + str(ml_prediction['win_probability']) + " | " + ml_prediction['recommendation'])
            if ml_prediction['recommendation'] == 'NO':
                log("ML says NO - skipping")
                telegram.send_status("ML says NO - skipping " + instrument_name)
                continue
        
        expiry = get_nearest_expiry(instrument_config['security_id'])
        if not expiry:
            continue
        
        chain = get_option_chain(instrument_config['security_id'], expiry)
        if not chain:
            continue
        
        chain_df = parse_option_chain(chain)
        if chain_df.empty:
            continue
        
        candidate = select_best_option(chain_df, market, instrument_name)
        if not candidate:
            continue
        
        trade = calculate_trade_params(candidate, capital, instrument_name)
        if not trade or trade['risk_reward'] < MIN_RISK_REWARD:
            continue
        
        execute_trade(dhan, market, candidate, trade, logger, STATE, ml_engine)
        break

if __name__ == "__main__":
    log("="*60)
    log("ATHENA-X STARTING - Complete Version with Trailing Stop-Loss")
    log("="*60)
    
    capital = get_capital()
    log("Balance: " + str(capital))
    log("Live Trading: " + str(LIVE_TRADING))
    log("ML Trained: " + str(ml_engine.is_trained))
    
    enabled = [name for name, cfg in INSTRUMENTS.items() if cfg.get('enabled', False)]
    log("Enabled Instruments: " + str(enabled))
    
    log("New Features Enabled:")
    log("  Ichimoku Cloud: " + str(USE_ICHIMOKU))
    log("  SMA Crossover: " + str(USE_SMA_CROSSOVER))
    log("  Sharpe Ratio Tracking: " + str(TRACK_SHARPE_RATIO))
    log("  Trailing Stop-Loss: " + str(TRAILING_STOP_ENABLED))
    
    log("Win Maximizer Settings:")
    log("  MIN_SIGNAL_SCORE: " + str(MIN_SIGNAL_SCORE))
    log("  MIN_CONFIDENCE: " + str(MIN_CONFIDENCE))
    log("  MIN_QUALITY_SCORE: " + str(MIN_QUALITY_SCORE))
    log("  CONFIRMATION_BARS: " + str(CONFIRMATION_BARS))
    
    log("="*60)
    log("⏰ Market Hours: 9:15 AM - 3:30 PM IST")
    log("📅 Trading Days: Monday - Friday")
    log("💤 Bot will EXIT outside market hours to save cloud costs")
    log("="*60)
    
    startup_msg = f"ATHENA-X STARTUP\nBalance: ₹{capital:,.2f}\nMode: {'LIVE' if LIVE_TRADING else 'PAPER'}\nML: {'TRAINED' if ml_engine.is_trained else 'Training'}\nInstruments: {enabled}"
    telegram.send_status(startup_msg)
    
    # Main loop with exit control
    while True:
        try:
            run()
        except Exception as e:
            error_msg = "Main loop error: " + str(e)
            log("Error: " + error_msg)
            telegram.send_error(error_msg)
            time.sleep(30)
        
        # Check if we should exit to save costs
        if should_exit_market_hours():
            log("💤 Exiting to save cloud costs. Dhan Cloud will restart at next market open.")
            telegram.send_status("💤 Bot sleeping. Will restart at next market open.")
            # Break the loop - script will end naturally
            break
        
        time.sleep(LOOP_SECONDS)
    
    # Script ends naturally
    log("="*60)
    log("ATHENA-X Stopped - Next market open will restart")
    log("="*60)