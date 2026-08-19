"""
ATHENA-X Dashboard - Flask Web App (Complete with ML + Orders)
"""
import os
from flask import Flask, render_template, jsonify
from flask_cors import CORS
from datetime import datetime
from zoneinfo import ZoneInfo

# Load environment variables from .env file
from dotenv import load_dotenv
load_dotenv()

from config import FLASK_SECRET_KEY
from bot import get_bot_state, start_bot, bot
from logger import log
from ml_engine import ml_engine

IST = ZoneInfo("Asia/Kolkata")

app = Flask(__name__)
app.secret_key = FLASK_SECRET_KEY
CORS(app)

# Start bot in background
bot_thread = None

@app.route('/')
def dashboard():
    """Main dashboard page with all features including ML and Orders"""
    return """
    <!DOCTYPE html>
    <html lang="en">
    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>ATHENA-X Dashboard</title>
        <style>
            * { margin: 0; padding: 0; box-sizing: border-box; }
            body {
                background: #0a0e1a;
                color: white;
                font-family: 'Segoe UI', Arial, sans-serif;
                padding: 20px;
                min-height: 100vh;
            }
            .container { max-width: 1400px; margin: 0 auto; }
            
            .header {
                background: #111827;
                padding: 20px 30px;
                border-radius: 12px;
                margin-bottom: 20px;
                border: 1px solid #1a2a3a;
                display: flex;
                justify-content: space-between;
                align-items: center;
                flex-wrap: wrap;
            }
            .header h1 {
                font-size: 28px;
                font-weight: 700;
                background: linear-gradient(135deg, #00d4ff, #7b2ffc);
                -webkit-background-clip: text;
                -webkit-text-fill-color: transparent;
                background-clip: text;
            }
            .header .subtitle {
                color: #6b7280;
                font-size: 14px;
            }
            
            .status-badge {
                padding: 6px 18px;
                border-radius: 20px;
                font-size: 14px;
                font-weight: 600;
                display: inline-block;
            }
            .status-running { background: #00c853; color: #fff; }
            .status-paused { background: #ff9800; color: #fff; }
            .status-stopped { background: #f44336; color: #fff; }
            .status-initializing { background: #9e9e9e; color: #fff; }
            
            .controls {
                display: flex;
                gap: 10px;
                flex-wrap: wrap;
                margin: 10px 0;
            }
            .btn {
                padding: 10px 24px;
                border: none;
                border-radius: 8px;
                font-weight: 600;
                font-size: 14px;
                cursor: pointer;
                transition: all 0.3s ease;
            }
            .btn:hover { transform: translateY(-2px); opacity: 0.9; }
            .btn-start { background: #00c853; color: #fff; }
            .btn-start:hover { background: #00e676; }
            .btn-stop { background: #f44336; color: #fff; }
            .btn-stop:hover { background: #ef5350; }
            .btn-refresh { background: #1a2a3a; color: #fff; }
            .btn-refresh:hover { background: #2a3a5a; }
            
            .grid {
                display: grid;
                grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
                gap: 20px;
                margin-bottom: 20px;
            }
            .card {
                background: #111827;
                padding: 20px;
                border-radius: 12px;
                border: 1px solid #1a2a3a;
                transition: all 0.3s ease;
            }
            .card:hover { border-color: #2a3a5a; transform: translateY(-3px); }
            .card-label {
                color: #6b7280;
                font-size: 12px;
                text-transform: uppercase;
                letter-spacing: 1px;
            }
            .card-value {
                font-size: 28px;
                font-weight: 700;
                margin-top: 8px;
                color: #00d4ff;
            }
            .card-value.green { color: #00c853; }
            .card-value.red { color: #f44336; }
            .card-value.yellow { color: #ff9800; }
            .card-value.bullish { color: #00c853; }
            .card-value.bearish { color: #f44336; }
            .card-value.neutral { color: #ff9800; }
            .card-value.ml-trained { color: #b388ff; }
            .card-value.ml-untrained { color: #6b7280; }
            .card-value.order-active { color: #ff6d00; }
            .card-value.order-none { color: #6b7280; }
            
            .ml-box {
                background: linear-gradient(135deg, #111827, #1a0a2a);
                padding: 20px;
                border-radius: 12px;
                border: 1px solid #2a1a4a;
                margin-bottom: 20px;
            }
            .ml-box .label {
                color: #6b7280;
                font-size: 12px;
                text-transform: uppercase;
                letter-spacing: 1px;
            }
            .ml-box .value {
                font-size: 18px;
                font-weight: 600;
                margin-top: 5px;
            }
            .ml-grid {
                display: grid;
                grid-template-columns: repeat(auto-fit, minmax(180px, 1fr));
                gap: 15px;
                margin-top: 10px;
            }
            .ml-item {
                background: #0a0e1a;
                padding: 15px;
                border-radius: 8px;
                text-align: center;
                border: 1px solid #1a2a3a;
            }
            .ml-item .label {
                color: #6b7280;
                font-size: 11px;
                text-transform: uppercase;
            }
            .ml-item .value {
                font-size: 24px;
                font-weight: 700;
                margin-top: 5px;
            }
            .ml-item .value.high { color: #00c853; }
            .ml-item .value.medium { color: #ff9800; }
            .ml-item .value.low { color: #f44336; }
            .ml-item .value.trained { color: #b388ff; }
            .ml-item .value.untrained { color: #6b7280; }
            
            .signal-box {
                background: #111827;
                padding: 20px;
                border-radius: 12px;
                border: 1px solid #1a2a3a;
                margin-bottom: 20px;
                display: flex;
                justify-content: space-between;
                align-items: center;
                flex-wrap: wrap;
            }
            .signal-box .label {
                color: #6b7280;
                font-size: 12px;
                text-transform: uppercase;
                letter-spacing: 1px;
            }
            .signal-box .value {
                font-size: 18px;
                font-weight: 600;
                margin-top: 5px;
            }
            .signal-box .score {
                font-size: 36px;
                font-weight: 700;
                color: #00d4ff;
            }
            
            .order-box {
                background: #111827;
                padding: 20px;
                border-radius: 12px;
                border: 1px solid #1a2a3a;
                margin-bottom: 20px;
            }
            .order-box .label {
                color: #6b7280;
                font-size: 12px;
                text-transform: uppercase;
                letter-spacing: 1px;
            }
            .order-box .value {
                font-size: 18px;
                font-weight: 600;
                margin-top: 5px;
            }
            .order-grid {
                display: grid;
                grid-template-columns: repeat(auto-fit, minmax(150px, 1fr));
                gap: 15px;
                margin-top: 10px;
            }
            .order-item {
                background: #0a0e1a;
                padding: 12px;
                border-radius: 8px;
                text-align: center;
                border: 1px solid #1a2a3a;
            }
            .order-item .label {
                color: #6b7280;
                font-size: 11px;
                text-transform: uppercase;
            }
            .order-item .value {
                font-size: 20px;
                font-weight: 700;
                margin-top: 5px;
                color: #ff6d00;
            }
            .order-item .value.bullish { color: #00c853; }
            .order-item .value.bearish { color: #f44336; }
            
            .chart-container {
                background: #111827;
                padding: 20px;
                border-radius: 12px;
                border: 1px solid #1a2a3a;
                margin-bottom: 20px;
                height: 200px;
                display: flex;
                align-items: center;
                justify-content: center;
                color: #6b7280;
            }
            
            .trades-section {
                background: #111827;
                padding: 20px;
                border-radius: 12px;
                border: 1px solid #1a2a3a;
            }
            .trades-section .header {
                display: flex;
                justify-content: space-between;
                align-items: center;
                margin-bottom: 15px;
                padding: 0;
                border: none;
                background: transparent;
            }
            table {
                width: 100%;
                border-collapse: collapse;
            }
            th {
                text-align: left;
                padding: 12px;
                color: #6b7280;
                font-size: 12px;
                text-transform: uppercase;
                border-bottom: 1px solid #1a2a3a;
                letter-spacing: 0.5px;
            }
            td {
                padding: 12px;
                border-bottom: 1px solid #0f1a2a;
                font-size: 14px;
            }
            .win { color: #00c853; }
            .loss { color: #f44336; }
            .active-trade { color: #ff6d00; font-weight: bold; }
            
            #message {
                margin-top: 20px;
                padding: 12px 20px;
                background: #111827;
                border-radius: 8px;
                color: #6b7280;
                font-size: 13px;
                border: 1px solid #1a2a3a;
            }
            
            .flex-row {
                display: flex;
                align-items: center;
                gap: 15px;
                flex-wrap: wrap;
            }
            
            .ml-highlight {
                border-color: #7b2ffc !important;
                background: linear-gradient(135deg, #111827, #150825) !important;
            }
            
            .order-highlight {
                border-color: #ff6d00 !important;
                background: linear-gradient(135deg, #111827, #1a0a00) !important;
            }
            
            @media (max-width: 768px) {
                .header { flex-direction: column; align-items: flex-start; gap: 10px; }
                .grid { grid-template-columns: repeat(2, 1fr); }
                .card-value { font-size: 22px; }
                .signal-box { flex-direction: column; align-items: flex-start; gap: 10px; }
                .ml-grid { grid-template-columns: 1fr 1fr; }
                .order-grid { grid-template-columns: 1fr 1fr; }
            }
            @media (max-width: 480px) {
                .grid { grid-template-columns: 1fr; }
                .ml-grid { grid-template-columns: 1fr; }
                .order-grid { grid-template-columns: 1fr; }
                .controls { width: 100%; }
                .btn { flex: 1; text-align: center; }
            }
        </style>
    </head>
    <body>
        <div class="container">
            <!-- Header -->
            <div class="header">
                <div>
                    <h1>⚡ ATHENA-X</h1>
                    <div class="subtitle">AI Trading Bot Dashboard</div>
                </div>
                <div class="flex-row">
                    <span class="status-badge status-initializing" id="statusBadge">INITIALIZING</span>
                    <span style="color: #6b7280; font-size: 13px;" id="lastUpdate">-</span>
                </div>
            </div>

            <!-- Controls -->
            <div class="controls">
                <button class="btn btn-start" onclick="startBot()">▶ Start</button>
                <button class="btn btn-stop" onclick="stopBot()">⏹ Stop</button>
                <button class="btn btn-refresh" onclick="refreshData()">🔄 Refresh</button>
            </div>

            <!-- Stats Grid - 10 cards -->
            <div class="grid">
                <div class="card">
                    <div class="card-label">Current Price</div>
                    <div class="card-value" id="price">--</div>
                </div>
                <div class="card">
                    <div class="card-label">Direction</div>
                    <div class="card-value neutral" id="direction">NEUTRAL</div>
                </div>
                <div class="card">
                    <div class="card-label">Signal Score</div>
                    <div class="card-value" id="signalScore">--</div>
                </div>
                <div class="card">
                    <div class="card-label">Confidence</div>
                    <div class="card-value" id="confidence">--</div>
                </div>
                <div class="card">
                    <div class="card-label">Today's P&L</div>
                    <div class="card-value" id="pnl">₹0.00</div>
                </div>
                <div class="card">
                    <div class="card-label">Win Rate</div>
                    <div class="card-value" id="winRate">0%</div>
                </div>
                <div class="card">
                    <div class="card-label">Trades Today</div>
                    <div class="card-value" id="trades">0</div>
                </div>
                <div class="card">
                    <div class="card-label">W / L</div>
                    <div class="card-value" id="winLoss">0 / 0</div>
                </div>
                <div class="card ml-highlight">
                    <div class="card-label">🧠 ML Status</div>
                    <div class="card-value" id="mlStatus" style="font-size: 20px;">--</div>
                </div>
                <div class="card ml-highlight">
                    <div class="card-label">📊 ML Accuracy</div>
                    <div class="card-value" id="mlAccuracy">--</div>
                </div>
            </div>

            <!-- Active Trade Box -->
            <div class="order-box order-highlight" id="activeTradeBox" style="display: none;">
                <div style="display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; margin-bottom: 10px;">
                    <div>
                        <div class="label">🟢 Active Trade</div>
                        <div class="value" id="activeTradeInstrument" style="color: #ff6d00;">--</div>
                    </div>
                    <div>
                        <span class="status-badge status-running" id="activeTradeStatus">ACTIVE</span>
                    </div>
                </div>
                <div class="order-grid">
                    <div class="order-item">
                        <div class="label">Entry</div>
                        <div class="value" id="activeEntry">--</div>
                    </div>
                    <div class="order-item">
                        <div class="label">Target</div>
                        <div class="value" id="activeTarget" style="color: #00c853;">--</div>
                    </div>
                    <div class="order-item">
                        <div class="label">Stop Loss</div>
                        <div class="value" id="activeStop" style="color: #f44336;">--</div>
                    </div>
                    <div class="order-item">
                        <div class="label">Direction</div>
                        <div class="value" id="activeDirection">--</div>
                    </div>
                    <div class="order-item">
                        <div class="label">Quantity</div>
                        <div class="value" id="activeQuantity">--</div>
                    </div>
                    <div class="order-item">
                        <div class="label">Option</div>
                        <div class="value" id="activeOption" style="font-size: 16px;">--</div>
                    </div>
                </div>
                <div style="margin-top: 10px; color: #6b7280; font-size: 12px;" id="activeTradeTime">--</div>
            </div>

            <!-- No Active Trade -->
            <div class="order-box" id="noActiveTrade">
                <div style="display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap;">
                    <div>
                        <div class="label">📋 Active Trade</div>
                        <div class="value" style="color: #6b7280;">No active trade</div>
                    </div>
                    <div>
                        <span class="status-badge status-stopped">IDLE</span>
                    </div>
                </div>
            </div>

            <!-- Regular Signal Box -->
            <div class="signal-box">
                <div>
                    <div class="label">📡 Latest Signal</div>
                    <div class="value" id="signalDetails">Waiting for signal...</div>
                    <div style="color: #6b7280; font-size: 12px; margin-top: 5px;" id="signalTime">-</div>
                </div>
                <div style="text-align: right;">
                    <div class="label">Quality Score</div>
                    <div class="score" id="qualityScore">--</div>
                </div>
            </div>

            <!-- ML Signal Box -->
            <div class="signal-box ml-highlight">
                <div>
                    <div class="label">🧠 ML Prediction</div>
                    <div class="value" id="mlPrediction" style="color: #b388ff;">Waiting for ML data...</div>
                    <div style="color: #6b7280; font-size: 12px; margin-top: 5px;">
                        Win Probability: <span id="mlWinProb" style="color: #b388ff; font-weight: bold;">--</span> | 
                        Recommendation: <span id="mlRecommendation" style="color: #b388ff; font-weight: bold;">--</span>
                    </div>
                </div>
                <div style="text-align: right;">
                    <div class="label">Model</div>
                    <div class="score" id="mlModel" style="font-size: 18px; color: #b388ff;">--</div>
                    <div style="color: #6b7280; font-size: 12px; margin-top: 5px;" id="mlTradesLearned">0 trades learned</div>
                </div>
            </div>

            <!-- Chart Placeholder -->
            <div class="chart-container" id="chartContainer">
                <div style="text-align: center;">
                    <div style="font-size: 48px; margin-bottom: 10px;">📈</div>
                    <div id="chartStatus">⏳ Connect to Dhan to see live chart</div>
                </div>
            </div>

            <!-- Recent Trades -->
            <div class="trades-section">
                <div class="header">
                    <span style="font-weight: 600;">📊 Recent Trades</span>
                    <span style="color: #6b7280; font-size: 13px;" id="tradeCount">0 trades</span>
                </div>
                <div style="overflow-x: auto;">
                    <table>
                        <thead>
                            <tr>
                                <th>Time</th>
                                <th>Instrument</th>
                                <th>Type</th>
                                <th>Entry</th>
                                <th>Exit</th>
                                <th>P&L</th>
                                <th>Result</th>
                            </tr>
                        </thead>
                        <tbody id="tradesBody">
                            <tr><td colspan="7" style="text-align: center; color: #6b7280; padding: 30px;">No trades yet</td></tr>
                        </tbody>
                    </table>
                </div>
            </div>

            <!-- Message -->
            <div id="message">✅ Dashboard loaded successfully</div>
        </div>

        <script>
            function getStatusClass(status) {
                const map = {
                    'RUNNING': 'status-running',
                    'PAUSED': 'status-paused',
                    'STOPPED': 'status-stopped',
                    'INITIALIZING': 'status-initializing'
                };
                return map[status] || 'status-initializing';
            }

            function formatTime(iso) {
                if (!iso) return '-';
                try {
                    return new Date(iso).toLocaleTimeString('en-IN', { hour12: false });
                } catch { return '-'; }
            }

            function formatPnl(value) {
                const num = value || 0;
                return (num >= 0 ? '+' : '') + '₹' + num.toFixed(2);
            }

            async function refreshData() {
                try {
                    // Get status
                    const statusRes = await fetch('/api/status');
                    const data = await statusRes.json();

                    // Update status badge
                    const badge = document.getElementById('statusBadge');
                    const status = data.status || 'UNKNOWN';
                    badge.textContent = status;
                    badge.className = 'status-badge ' + getStatusClass(status);

                    // Update last update time
                    document.getElementById('lastUpdate').textContent = data.last_update ? 
                        'Updated: ' + formatTime(data.last_update) : '-';

                    // Update price
                    document.getElementById('price').textContent = data.current_price ? 
                        '₹' + data.current_price.toFixed(2) : '--';

                    // Update direction
                    const dir = data.direction || 'NEUTRAL';
                    const dirEl = document.getElementById('direction');
                    dirEl.textContent = dir;
                    dirEl.className = 'card-value ' + 
                        (dir === 'BULLISH' ? 'bullish' : dir === 'BEARISH' ? 'bearish' : 'neutral');

                    // Update signal score
                    document.getElementById('signalScore').textContent = data.score || '--';

                    // Update confidence
                    document.getElementById('confidence').textContent = data.confidence ? 
                        (data.confidence * 100).toFixed(1) + '%' : '--';

                    // Update P&L
                    const pnl = data.realized_pnl_today || 0;
                    const pnlEl = document.getElementById('pnl');
                    pnlEl.textContent = formatPnl(pnl);
                    pnlEl.className = 'card-value ' + (pnl >= 0 ? 'green' : 'red');

                    // Update win rate
                    document.getElementById('winRate').textContent = (data.win_rate || 0).toFixed(1) + '%';

                    // Update trades
                    document.getElementById('trades').textContent = data.trades_today || 0;

                    // Update W/L
                    document.getElementById('winLoss').textContent = (data.wins || 0) + ' / ' + (data.losses || 0);

                    // Update signal
                    if (data.latest_signal) {
                        const signal = data.latest_signal;
                        document.getElementById('signalDetails').textContent = 
                            signal.direction + ' | Score: ' + signal.score + ' | ₹' + signal.price.toFixed(2);
                        document.getElementById('signalTime').textContent = formatTime(data.last_update);
                        document.getElementById('qualityScore').textContent = signal.quality_score || '--';
                    }

                    // Update Active Trade
                    const activeTrade = data.active_trade;
                    if (activeTrade && Object.keys(activeTrade).length > 0) {
                        document.getElementById('activeTradeBox').style.display = 'block';
                        document.getElementById('noActiveTrade').style.display = 'none';
                        
                        document.getElementById('activeTradeInstrument').textContent = activeTrade.instrument || 'NIFTY';
                        document.getElementById('activeEntry').textContent = '₹' + (activeTrade.entry || 0).toFixed(2);
                        document.getElementById('activeTarget').textContent = '₹' + (activeTrade.target || 0).toFixed(2);
                        document.getElementById('activeStop').textContent = '₹' + (activeTrade.stop || 0).toFixed(2);
                        
                        const dirTrade = activeTrade.direction || 'NEUTRAL';
                        const dirElTrade = document.getElementById('activeDirection');
                        dirElTrade.textContent = dirTrade;
                        dirElTrade.className = 'value ' + (dirTrade === 'BULLISH' ? 'bullish' : dirTrade === 'BEARISH' ? 'bearish' : '');
                        
                        document.getElementById('activeQuantity').textContent = activeTrade.quantity || 0;
                        document.getElementById('activeOption').textContent = (activeTrade.option_type || '--') + ' ' + (activeTrade.strike || '');
                        document.getElementById('activeTradeTime').textContent = 'Entry Time: ' + formatTime(activeTrade.entry_time);
                    } else {
                        document.getElementById('activeTradeBox').style.display = 'none';
                        document.getElementById('noActiveTrade').style.display = 'block';
                    }

                    // Update chart status
                    document.getElementById('chartStatus').textContent = 
                        data.is_running ? '🟢 Live Data Streaming' : '⏸ Waiting for market data...';

                    // Get ML data
                    try {
                        const mlRes = await fetch('/api/ml');
                        const mlData = await mlRes.json();
                        
                        if (mlData.is_trained) {
                            document.getElementById('mlStatus').textContent = '✅ Trained';
                            document.getElementById('mlStatus').className = 'card-value ml-trained';
                            document.getElementById('mlAccuracy').textContent = (mlData.accuracy * 100).toFixed(1) + '%';
                            document.getElementById('mlModel').textContent = mlData.model_type || '--';
                            document.getElementById('mlTradesLearned').textContent = mlData.trades_learned + ' trades learned';
                            document.getElementById('mlPrediction').textContent = 'Model ready for predictions';
                        } else {
                            document.getElementById('mlStatus').textContent = '⏳ Training...';
                            document.getElementById('mlStatus').className = 'card-value ml-untrained';
                            document.getElementById('mlAccuracy').textContent = '--';
                            document.getElementById('mlModel').textContent = 'Waiting for data';
                            document.getElementById('mlTradesLearned').textContent = mlData.trades_learned + ' trades so far (need 10)';
                            document.getElementById('mlPrediction').textContent = 'Need 10 trades to train';
                            document.getElementById('mlWinProb').textContent = '--';
                            document.getElementById('mlRecommendation').textContent = '--';
                        }
                    } catch (e) {
                        document.getElementById('mlStatus').textContent = '⚠️ Error';
                        document.getElementById('mlStatus').className = 'card-value red';
                        document.getElementById('mlAccuracy').textContent = '--';
                    }

                    // Get trades
                    const tradesRes = await fetch('/api/trades');
                    const tradesData = await tradesRes.json();
                    const trades = tradesData.trades || [];
                    document.getElementById('tradeCount').textContent = tradesData.total + ' trades';

                    const tbody = document.getElementById('tradesBody');
                    if (trades.length === 0) {
                        tbody.innerHTML = '<tr><td colspan="7" style="text-align: center; color: #6b7280; padding: 30px;">No trades yet</td></tr>';
                    } else {
                        tbody.innerHTML = trades.slice(-10).reverse().map(t => {
                            const pnl = t.pnl || 0;
                            return `
                                <tr>
                                    <td>${formatTime(t.timestamp)}</td>
                                    <td>${t.instrument || 'NIFTY'}</td>
                                    <td>${t.option_type || '--'} ${t.strike || ''}</td>
                                    <td>₹${(t.entry || 0).toFixed(2)}</td>
                                    <td>₹${(t.exit || 0).toFixed(2)}</td>
                                    <td class="${pnl >= 0 ? 'win' : 'loss'}">${formatPnl(pnl)}</td>
                                    <td class="${t.win ? 'win' : 'loss'}">${t.win ? '✅ WIN' : '❌ LOSS'}</td>
                                </tr>
                            `;
                        }).join('');
                    }

                    document.getElementById('message').textContent = '✅ Updated: ' + new Date().toLocaleTimeString();

                } catch (e) {
                    console.error('Error:', e);
                    document.getElementById('message').textContent = '❌ Error: ' + e.message;
                }
            }

            async function startBot() {
                try {
                    const res = await fetch('/api/start');
                    const data = await res.json();
                    alert(data.message || 'Bot started!');
                    refreshData();
                } catch (e) {
                    alert('Error: ' + e.message);
                }
            }

            async function stopBot() {
                if (!confirm('Are you sure you want to stop the bot?')) return;
                try {
                    const res = await fetch('/api/stop');
                    const data = await res.json();
                    alert(data.message || 'Bot stopped!');
                    refreshData();
                } catch (e) {
                    alert('Error: ' + e.message);
                }
            }

            // Initial load
            refreshData();
            // Auto-refresh every 5 seconds
            setInterval(refreshData, 5000);
            console.log('✅ ATHENA-X Dashboard ready');
        </script>
    </body>
    </html>
    """

@app.route('/api/status')
def api_status():
    """Get bot status"""
    return jsonify(get_bot_state())

@app.route('/api/ml')
def api_ml():
    """Get ML engine status"""
    return jsonify(ml_engine.get_stats())

@app.route('/api/start')
def api_start():
    """Start the bot"""
    global bot_thread
    if not bot.running:
        bot_thread = start_bot()
        return jsonify({"status": "started", "message": "Bot started"})
    return jsonify({"status": "already_running", "message": "Bot is already running"})

@app.route('/api/stop')
def api_stop():
    """Stop the bot"""
    bot.stop()
    return jsonify({"status": "stopped", "message": "Bot stopped"})

@app.route('/api/trades')
def api_trades():
    """Get trade history"""
    return jsonify({
        "trades": bot.STATE['trade_history'][-50:],
        "total": len(bot.STATE['trade_history'])
    })

@app.route('/api/health')
def api_health():
    """Health check for Railway"""
    return jsonify({
        "status": "healthy",
        "time": datetime.now(IST).isoformat(),
        "bot_running": bot.running
    })

@app.route('/api/config')
def api_config():
    """Get current config settings"""
    import config
    return jsonify({
        "live_trading": config.LIVE_TRADING,
        "fallback_capital": config.FALLBACK_CAPITAL,
        "min_signal_score": config.MIN_SIGNAL_SCORE,
        "min_confidence": config.MIN_CONFIDENCE,
        "min_quality_score": config.MIN_QUALITY_SCORE,
        "min_risk_reward": config.MIN_RISK_REWARD,
        "max_trades_per_day": config.MAX_TRADES_PER_DAY,
        "trailing_stop": config.TRAILING_STOP_ENABLED,
        "instruments": list(config.INSTRUMENTS.keys()),
        "loop_seconds": config.LOOP_SECONDS,
        "target_pct": config.TARGET_PCT * 100,
        "risk_pct": config.RISK_PCT * 100,
        "ema_fast": config.EMA_FAST,
        "ema_slow": config.EMA_SLOW,
        "rsi_period": config.RSI_PERIOD,
        "atr_period": config.ATR_PERIOD
    })

if __name__ == "__main__":
    log("ATHENA-X Dashboard Starting...")
    log("="*60)
    log("🚀 Dashboard URL: http://localhost:5000")
    log("🧠 ML API: http://localhost:5000/api/ml")
    log("="*60)
    
    # Start bot automatically
    start_bot()
    
    app.run(host='0.0.0.0', port=5000, debug=False)