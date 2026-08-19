"""
Telegram Notifier - Uses Environment Variables
"""
import os
import requests
from logger import log

class TelegramNotifier:
    def __init__(self):
        # Read from environment
        self.bot_token = os.environ.get('TELEGRAM_BOT_TOKEN', '')
        self.chat_id = os.environ.get('TELEGRAM_CHAT_ID', '')
        self._enabled = None
        self._checked = False
    
    def _check_enabled(self):
        if self._enabled is not None:
            return self._enabled
        
        if self.bot_token and self.chat_id:
            self._enabled = True
            if not self._checked:
                log("Telegram notifier ENABLED ✅")
                self._checked = True
                self.send("✅ Athena-X Telegram Bot Connected Successfully!")
        else:
            self._enabled = False
            if not self._checked:
                log("Telegram notifier DISABLED - credentials not set")
                self._checked = True
        
        return self._enabled
    
    def send(self, message):
        if not self._check_enabled():
            return False
        
        try:
            url = f"https://api.telegram.org/bot{self.bot_token}/sendMessage"
            data = {
                'chat_id': self.chat_id,
                'text': message[:4000],
                'parse_mode': 'HTML'
            }
            response = requests.post(url, json=data, timeout=5)
            
            if response.status_code == 200:
                return True
            else:
                log(f"Telegram error: {response.status_code}")
                return False
                
        except Exception as e:
            log(f"Telegram send error: {str(e)}")
            return False
    
    def send_trade_alert(self, trade_data):
        msg = f"""
📊 <b>ATHENA-X TRADE ALERT</b>

🎯 <b>Option:</b> {trade_data.get('option_type', 'CE')} {trade_data.get('strike', 0)}
💰 <b>Entry:</b> {trade_data.get('entry', 0):.2f}
🎯 <b>Target:</b> {trade_data.get('target', 0):.2f} (1%)
🛑 <b>Stop:</b> {trade_data.get('stop', 0):.2f} (0.5%)
📦 <b>Qty:</b> {trade_data.get('quantity', 0)}
⚠️ <b>Risk:</b> {trade_data.get('risk', 0):.2f}
📈 <b>Win Prob:</b> {trade_data.get('win_prob', 0.7):.0%}
        """
        self.send(msg.strip())
    
    def send_daily_report(self, report_data):
        msg = f"""
📈 <b>ATHENA-X DAILY REPORT</b>

📅 <b>Date:</b> {report_data.get('date', '')}
💰 <b>Today P&L:</b> {report_data.get('today_pnl', 0):+,.2f}
📊 <b>Month P&L:</b> {report_data.get('month_pnl', 0):+,.2f}
🏆 <b>Wins:</b> {report_data.get('wins', 0)}
📉 <b>Losses:</b> {report_data.get('losses', 0)}
📈 <b>Win Rate:</b> {report_data.get('win_rate', 0):.1f}%
🎯 <b>Target Progress:</b> {report_data.get('progress', 0):.1f}%
        """
        self.send(msg.strip())
    
    def send_error(self, error_msg):
        self.send(f"❌ <b>ATHENA-X ERROR</b>\n\n{error_msg[:500]}")
    
    def send_status(self, status_msg):
        self.send(f"ℹ️ <b>ATHENA-X STATUS</b>\n\n{status_msg[:500]}")
    
    def send_ml_prediction(self, prediction):
        msg = f"""
🧠 <b>ML PREDICTION</b>

📊 <b>Win Probability:</b> {prediction.get('win_probability', 0.5):.1%}
📈 <b>Confidence:</b> {prediction.get('confidence', 0.5):.1%}
💡 <b>Recommendation:</b> {prediction.get('recommendation', 'MAYBE')}
        """
        self.send(msg.strip())

telegram = TelegramNotifier()