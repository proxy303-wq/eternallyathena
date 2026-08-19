"""
Technical indicators for market analysis
"""
import pandas as pd
import numpy as np

def ema(series, period):
    return series.ewm(span=period, adjust=False).mean()

def rsi(series, period=14):
    delta = series.diff()
    gain = delta.clip(lower=0)
    loss = -delta.clip(upper=0)
    avg_gain = gain.ewm(alpha=1.0/period, adjust=False).mean()
    avg_loss = loss.ewm(alpha=1.0/period, adjust=False).mean()
    rs = avg_gain / avg_loss.replace(0, np.nan)
    return (100 - (100 / (1 + rs))).fillna(50)

def atr(df, period=14):
    high = df["high"]
    low = df["low"]
    close = df["close"]
    prev_close = close.shift(1)
    tr1 = high - low
    tr2 = (high - prev_close).abs()
    tr3 = (low - prev_close).abs()
    true_range = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)
    return true_range.ewm(alpha=1.0/period, adjust=False).mean()

def macd(series, fast=12, slow=26, signal=9):
    """Calculate MACD indicator"""
    ema_fast = ema(series, fast)
    ema_slow = ema(series, slow)
    macd_line = ema_fast - ema_slow
    signal_line = ema(macd_line, signal)
    histogram = macd_line - signal_line
    return macd_line, signal_line, histogram

def calculate_indicators(df):
    if df is None or df.empty:
        return df
    df = df.copy()
    close = df['close']
    
    # EMAs
    df['ema20'] = ema(close, 20)
    df['ema50'] = ema(close, 50)
    df['ema200'] = ema(close, 200)
    
    # RSI
    df['rsi'] = rsi(close, 14)
    
    # ATR
    df['atr'] = atr(df, 14)
    
    # VWAP
    typical = (df['high'] + df['low'] + df['close']) / 3
    volume = df.get('volume', pd.Series(1, index=df.index))
    volume = pd.to_numeric(volume, errors="coerce").fillna(1)
    df['vwap'] = (typical * volume).cumsum() / volume.cumsum().replace(0, np.nan)
    
    # MACD
    macd_line, signal_line, histogram = macd(close)
    df['macd'] = macd_line
    df['macd_signal'] = signal_line
    df['macd_hist'] = histogram
    
    # Bollinger Bands
    sma20 = close.rolling(window=20).mean()
    std20 = close.rolling(window=20).std()
    df['bb_upper'] = sma20 + (std20 * 2)
    df['bb_middle'] = sma20
    df['bb_lower'] = sma20 - (std20 * 2)
    
    # ADX (simplified)
    high = df['high']
    low = df['low']
    plus_dm = high.diff()
    minus_dm = low.diff()
    plus_dm[plus_dm < 0] = 0
    minus_dm[minus_dm > 0] = 0
    minus_dm = abs(minus_dm)
    atr_val = df['atr']
    plus_di = 100 * (plus_dm.rolling(14).mean() / atr_val)
    minus_di = 100 * (minus_dm.rolling(14).mean() / atr_val)
    dx = 100 * abs(plus_di - minus_di) / (plus_di + minus_di)
    df['adx'] = dx.rolling(14).mean()
    
    # Support and Resistance (simplified)
    df['resistance'] = df['high'].rolling(20).max()
    df['support'] = df['low'].rolling(20).min()
    
    # SMA for crossover
    df['sma20'] = close.rolling(window=20).mean()
    df['sma50'] = close.rolling(window=50).mean()
    
    # Ichimoku (simplified)
    df['tenkan'] = (df['high'].rolling(9).max() + df['low'].rolling(9).min()) / 2
    df['kijun'] = (df['high'].rolling(26).max() + df['low'].rolling(26).min()) / 2
    df['senkou_a'] = ((df['tenkan'] + df['kijun']) / 2).shift(26)
    df['senkou_b'] = ((df['high'].rolling(52).max() + df['low'].rolling(52).min()) / 2).shift(26)
    df['chikou'] = df['close'].shift(-26)
    
    return df