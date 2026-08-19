"""
ATHENA-X ML Engine - XGBoost
"""
import numpy as np
from sklearn.preprocessing import StandardScaler
from sklearn.model_selection import train_test_split
from logger import log

try:
    import xgboost as xgb
    XGBOOST_AVAILABLE = True
    log("XGBoost available - using gradient boosting")
except ImportError:
    XGBOOST_AVAILABLE = False
    log("XGBoost not available - using Random Forest")

class AthenaML:
    def __init__(self):
        self.model = None
        self.scaler = StandardScaler()
        self.is_trained = False
        self.trade_history = []
        self.trades_learned = 0
        self.model_type = "RandomForest"
        self.feature_importance = {}
        self.training_stats = {}
        
    def add_trade_result(self, trade_data):
        self.trade_history.append(trade_data)
        self.trades_learned = len(self.trade_history)
        log(f"ML: Added trade to history ({self.trades_learned} total)")
        
        if self.trades_learned >= 10:
            return self.train()
        else:
            log(f"ML: Need {10 - self.trades_learned} more trades to train")
            return False
    
    def train(self):
        if self.trades_learned < 10:
            log(f"ML: Need at least 10 trades (have {self.trades_learned})")
            return False
        
        try:
            features = []
            labels = []
            
            for trade in self.trade_history:
                features.append([
                    trade.get('rsi_at_entry', 50),
                    trade.get('ema_cross', 0),
                    trade.get('vwap_ratio', 1),
                    trade.get('atr_percent', 1),
                    trade.get('volume_ratio', 1),
                    trade.get('delta', 0.5),
                    trade.get('oi_at_entry', 10000),
                    trade.get('market_score', 70),
                    trade.get('distance_from_high', 0),
                    trade.get('distance_from_low', 0),
                ])
                labels.append(1 if trade.get('win', False) else 0)
            
            X = np.array(features)
            y = np.array(labels)
            
            X_scaled = self.scaler.fit_transform(X)
            X_train, X_val, y_train, y_val = train_test_split(
                X_scaled, y, test_size=0.2, random_state=42
            )
            
            if XGBOOST_AVAILABLE:
                try:
                    log("ML: Training XGBoost...")
                    model = xgb.XGBClassifier(
                        n_estimators=100,
                        max_depth=6,
                        learning_rate=0.1,
                        subsample=0.8,
                        colsample_bytree=0.8,
                        random_state=42,
                        use_label_encoder=False,
                        eval_metric='logloss'
                    )
                    model.fit(X_train, y_train)
                    xgb_accuracy = model.score(X_val, y_val)
                    log(f"ML: XGBoost Accuracy: {xgb_accuracy:.2%}")
                    
                    self.model = model
                    self.is_trained = True
                    self.model_type = "XGBoost"
                    self.feature_importance = dict(zip(
                        ['RSI', 'EMA_Cross', 'VWAP_Ratio', 'ATR%', 'Volume_Ratio',
                         'Delta', 'OI', 'Market_Score', 'Dist_High', 'Dist_Low'],
                        model.feature_importances_
                    ))
                    self.training_stats = {
                        'trades_used': self.trades_learned,
                        'accuracy': xgb_accuracy,
                        'model': 'XGBoost',
                        'success': True
                    }
                    
                    sorted_features = sorted(self.feature_importance.items(), key=lambda x: x[1], reverse=True)
                    log(f"ML: Top 3 features: {sorted_features[:3]}")
                    log(f"ML: Trained on {self.trades_learned} trades using XGBoost")
                    return True
                except Exception as e:
                    log(f"ML: XGBoost failed - {str(e)}")
            
            from sklearn.ensemble import RandomForestClassifier
            rf_model = RandomForestClassifier(
                n_estimators=100,
                max_depth=10,
                min_samples_split=5,
                random_state=42
            )
            rf_model.fit(X_train, y_train)
            rf_accuracy = rf_model.score(X_val, y_val)
            
            log(f"ML: Random Forest Accuracy: {rf_accuracy:.2%}")
            
            self.model = rf_model
            self.is_trained = True
            self.model_type = "RandomForest"
            self.feature_importance = dict(zip(
                ['RSI', 'EMA_Cross', 'VWAP_Ratio', 'ATR%', 'Volume_Ratio',
                 'Delta', 'OI', 'Market_Score', 'Dist_High', 'Dist_Low'],
                rf_model.feature_importances_
            ))
            self.training_stats = {
                'trades_used': self.trades_learned,
                'accuracy': rf_accuracy,
                'model': 'RandomForest',
                'success': True
            }
            
            sorted_features = sorted(self.feature_importance.items(), key=lambda x: x[1], reverse=True)
            log(f"ML: Top 3 features: {sorted_features[:3]}")
            log(f"ML: Trained on {self.trades_learned} trades using Random Forest")
            return True
            
        except Exception as e:
            log(f"ML: Training failed - {str(e)}")
            return False
    
    def predict(self, market_data):
        if not self.is_trained:
            return {
                'win_probability': 0.5,
                'confidence': 0,
                'recommendation': 'MAYBE'
            }
        
        try:
            features = np.array([[
                market_data.get('rsi', 50),
                market_data.get('ema_cross', 0),
                market_data.get('vwap_ratio', 1),
                market_data.get('atr_percent', 1),
                market_data.get('volume_ratio', 1),
                market_data.get('delta', 0.5),
                market_data.get('oi', 10000),
                market_data.get('market_score', 70),
                market_data.get('distance_from_high', 0),
                market_data.get('distance_from_low', 0),
            ]])
            
            X_scaled = self.scaler.transform(features)
            prob = float(self.model.predict_proba(X_scaled)[0][1])
            confidence = max(prob, 1 - prob)
            
            if prob >= 0.65:
                recommendation = 'YES'
            elif prob >= 0.50:
                recommendation = 'MAYBE'
            else:
                recommendation = 'NO'
            
            return {
                'win_probability': prob,
                'confidence': confidence,
                'recommendation': recommendation
            }
            
        except Exception as e:
            log(f"ML: Prediction failed - {str(e)}")
            return {
                'win_probability': 0.5,
                'confidence': 0,
                'recommendation': 'MAYBE'
            }
    
    def get_stats(self):
        if not self.is_trained:
            return {
                'is_trained': False,
                'trades_learned': self.trades_learned,
                'message': 'Model not trained yet (need 10 trades)'
            }
        
        return {
            'is_trained': True,
            'trades_learned': self.trades_learned,
            'model_type': self.model_type,
            'accuracy': self.training_stats.get('accuracy', 0),
            'feature_importance': self.feature_importance
        }

ml_engine = AthenaML()