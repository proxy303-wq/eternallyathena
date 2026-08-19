"""
Order management for Athena-X - With Trailing Stop-Loss
"""
from datetime import datetime
from zoneinfo import ZoneInfo
import pandas as pd
from config import *
from telegram import telegram
from logger import log

IST = ZoneInfo("Asia/Kolkata")

def safe_get(option, keys):
    if not isinstance(option, dict):
        return None
    for key in keys:
        value = option.get(key)
        if value is not None:
            return value
    return None

def get_option_security_id(option):
    val = safe_get(option, ['security_id', 'securityId', 'securityID'])
    return str(val) if val else None

def get_option_ltp(option):
    try:
        val = safe_get(option, ['ltp', 'last_price', 'lastPrice'])
        return float(val) if val else 0
    except Exception:
        return 0

def get_option_delta(option):
    try:
        greeks = option.get('greeks', {})
        val = greeks.get('delta') or option.get('delta')
        return float(val) if val else 0
    except Exception:
        return 0

def get_option_oi(option):
    try:
        val = safe_get(option, ['oi', 'open_interest', 'openInterest'])
        return float(val) if val else 0
    except Exception:
        return 0

def get_option_iv(option):
    try:
        val = option.get('implied_volatility')
        return float(val) if val else 0
    except Exception:
        return 0

def get_lot_size_for_instrument(instrument_name):
    if instrument_name == "NIFTY":
        return NIFTY_LOT_SIZE
    elif instrument_name == "BANKNIFTY":
        return BANKNIFTY_LOT_SIZE
    elif instrument_name == "FINNIFTY":
        return FINNIFTY_LOT_SIZE
    return 25

def calculate_trade_params(candidate, capital, instrument_name="NIFTY"):
    entry = candidate['entry_price']
    risk_per_unit = entry * RISK_PCT
    if risk_per_unit <= 0:
        return None
    
    max_loss = capital * RISK_PCT
    raw_quantity = max_loss / risk_per_unit
    lot_size = get_lot_size_for_instrument(instrument_name)
    lots = int(raw_quantity / lot_size)
    if lots < 1:
        return None
    
    quantity = lots * lot_size
    
    if candidate['option_type'] == 'CE':
        target = entry * (1 + TARGET_PCT)
        stop = entry * (1 - RISK_PCT)
    else:
        target = entry * (1 - TARGET_PCT)
        stop = entry * (1 + RISK_PCT)
    
    risk_reward = abs(target - entry) / abs(stop - entry)
    
    return {
        'entry': entry,
        'target': target,
        'stop': stop,
        'quantity': quantity,
        'lots': lots,
        'risk': quantity * risk_per_unit,
        'target_money': capital * TARGET_PCT,
        'risk_reward': risk_reward,
        'instrument': instrument_name
    }

def parse_option_chain(response):
    """
    Parse option chain response from Dhan API.
    The response structure is:
    {
        'data': {
            'last_price': 24154.9,
            'oc': {
                '17850.0': {
                    'ce': { ... },
                    'pe': { ... }
                },
                ...
            }
        }
    }
    """
    if response is None:
        return pd.DataFrame()
    
    data = response.get('data', {})
    # The option chain is in 'oc'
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

def select_best_option(chain_df, market, instrument_name="NIFTY"):
    """
    Select the best option based on market conditions.
    Uses the parsed option chain DataFrame from parse_option_chain().
    """
    if chain_df.empty:
        return None
    
    current_price = market['price']
    predicted_move = market.get('expected_move', current_price * 0.01)
    direction = market['direction']
    
    if direction == 'BULLISH':
        predicted_target = current_price + predicted_move
        option_type = 'CE'
        price_col = 'ce_ltp'
        delta_col = 'ce_delta'
        oi_col = 'ce_oi'
    else:
        predicted_target = current_price - predicted_move
        option_type = 'PE'
        price_col = 'pe_ltp'
        delta_col = 'pe_delta'
        oi_col = 'pe_oi'
    
    # Find ATM and target strikes
    atm_strike = min(chain_df['strike'], key=lambda x: abs(x - current_price))
    target_strike = min(chain_df['strike'], key=lambda x: abs(x - predicted_target))
    
    strike_step = 100 if instrument_name == "BANKNIFTY" else 50
    
    candidates = []
    for idx, row in chain_df.iterrows():
        strike = float(row['strike'])
        
        # Skip options with no price
        ltp = row.get(price_col, 0)
        if ltp <= 0:
            continue
        
        # Check delta range
        delta = abs(row.get(delta_col, 0))
        if not (MIN_DELTA <= delta <= MAX_DELTA):
            continue
        
        # Calculate scores
        distance_to_atm = abs(strike - atm_strike)
        distance_to_target = abs(strike - target_strike)
        
        distance_to_target_score = max(0, 100 - (distance_to_target / strike_step * 15))
        atm_bonus = max(0, 10 - (distance_to_atm / strike_step * 5))
        
        oi = row.get(oi_col, 0)
        oi_score = min(20, oi / 10000)
        
        delta_score = 50 - abs(delta - 0.50) * 50
        
        # IV score (prefer options with reasonable IV)
        iv = row.get('ce_iv' if option_type == 'CE' else 'pe_iv', 0)
        iv_score = max(0, 10 - abs(iv - 0.2) * 20) if iv > 0 else 0
        
        total_score = distance_to_target_score + atm_bonus + oi_score + delta_score + iv_score
        
        security_id = row.get('ce_security_id' if option_type == 'CE' else 'pe_security_id', '')
        if not security_id:
            continue
        
        candidates.append({
            'strike': strike,
            'option_type': option_type,
            'security_id': str(security_id),
            'entry_price': ltp,
            'delta': delta,
            'score': total_score,
            'oi': oi,
            'iv': iv,
            'instrument': instrument_name,
            'row': row
        })
    
    if not candidates:
        return None
    
    candidates.sort(key=lambda x: x['score'], reverse=True)
    best = candidates[0]
    
    log(f"Selected: {instrument_name} {best['option_type']} {best['strike']} | "
        f"ATM: {atm_strike} | Target: {target_strike} | "
        f"Delta: {best['delta']:.2f} | Score: {best['score']:.0f}")
    
    return best

def execute_trade(dhan, market, candidate, trade, logger, state, ml_engine=None):
    from logger import log
    
    instrument = trade.get('instrument', 'NIFTY')
    
    log("="*60)
    log("ATHENA-X TRADE EXECUTION - " + instrument)
    log("="*60)
    log("Direction: " + market['direction'])
    log("Option: " + candidate['option_type'] + " " + str(candidate['strike']))
    log("Entry: " + str(trade['entry']))
    log("Target: " + str(trade['target']) + " (1%)")
    log("Stop: " + str(trade['stop']) + " (0.5%)")
    log("Trailing Stop: " + ("ENABLED" if TRAILING_STOP_ENABLED else "DISABLED"))
    log("Lots: " + str(trade['lots']) + " | Quantity: " + str(trade['quantity']))
    log("Risk: " + str(trade['risk']))
    log("="*60)
    
    alert_data = {
        'option_type': candidate['option_type'],
        'strike': candidate['strike'],
        'entry': trade['entry'],
        'target': trade['target'],
        'stop': trade['stop'],
        'quantity': trade['quantity'],
        'risk': trade['risk'],
        'win_prob': 0.7,
        'trailing_stop': TRAILING_STOP_ENABLED
    }
    
    if ml_engine and ml_engine.is_trained:
        ml_data = market.get('ml_features', {})
        prediction = ml_engine.predict(ml_data)
        alert_data['win_prob'] = prediction.get('win_probability', 0.7)
        log("ML Prediction: Win Prob " + str(prediction['win_probability']) + 
            " | Confidence " + str(prediction['confidence']) +
            " | " + prediction['recommendation'])
        telegram.send_ml_prediction(prediction)
    
    telegram.send_trade_alert(alert_data)
    
    logger.log_trade({
        'timestamp': datetime.now(IST).isoformat(),
        'symbol': instrument,
        'option_type': candidate['option_type'],
        'strike': candidate['strike'],
        'entry': trade['entry'],
        'exit': 0,
        'quantity': trade['quantity'],
        'pnl': 0,
        'exit_reason': 'OPEN'
    })
    
    state['trades_today'] += 1
    
    # Store trailing stop data if enabled
    trailing_data = {}
    if TRAILING_STOP_ENABLED:
        trailing_data = {
            'best_price': trade['entry'],
            'current_stop': trade['stop'],
            'activation_price': trade['entry'] * (1 + TRAILING_STOP_ACTIVATION) if candidate['option_type'] == 'CE' else trade['entry'] * (1 - TRAILING_STOP_ACTIVATION),
            'direction': market['direction'],
            'option_type': candidate['option_type']
        }
    
    state['active_trade'] = {
        'security_id': candidate['security_id'],
        'quantity': trade['quantity'],
        'entry': trade['entry'],
        'stop': trade['stop'],
        'target': trade['target'],
        'direction': market['direction'],
        'option_type': candidate['option_type'],
        'strike': candidate['strike'],
        'instrument': instrument,
        'rsi': market.get('rsi', 50),
        'ema_cross': 1 if market.get('ema20', 0) > market.get('ema50', 0) else -1,
        'delta': candidate.get('delta', 0.5),
        'score': market.get('score', 70),
        'confidence': market.get('confidence', 0.5),
        'entry_time': datetime.now(IST).isoformat(),
        'trailing_stop': trailing_data if TRAILING_STOP_ENABLED else None,
        'last_update_time': datetime.now(IST).isoformat()
    }
    
    if not LIVE_TRADING:
        log("PAPER MODE — NO REAL ORDER")
        telegram.send_status("PAPER TRADE: " + instrument + " " + candidate['option_type'] + " " + str(candidate['strike']))
        return {'paper': True}
    
    if dhan:
        try:
            response = dhan.place_super_order(
                security_id=candidate['security_id'],
                exchange_segment="NSE_FNO",
                transaction_type="BUY",
                quantity=trade['quantity'],
                order_type="LIMIT",
                price=round(trade['entry'], 2),
                target_price=round(trade['target'], 2),
                stop_loss_price=round(trade['stop'], 2),
                trailing_jump=0
            )
            log("Order placed: " + str(response))
            telegram.send_status("LIVE ORDER PLACED: " + instrument + " " + str(response))
            return response
        except Exception as e:
            log("Order error: " + str(e))
            telegram.send_error("Order failed: " + str(e))
    
    return None

def get_option_chain_data(dhan, security_id, expiry):
    """
    Fetch option chain data from Dhan API.
    Returns parsed DataFrame with option data.
    """
    if not dhan:
        return pd.DataFrame()
    try:
        response = dhan.option_chain(
            underlying_security_id=int(security_id),
            expiry=expiry
        )
        return parse_option_chain(response)
    except Exception as e:
        log(f"Error fetching option chain: {str(e)}")
        return pd.DataFrame()