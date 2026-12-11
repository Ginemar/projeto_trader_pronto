import os
import joblib
import pandas as pd
import numpy as np
from typing import Dict, Any, Optional
from domain.interfaces.ml_model import IMLModel
from application.services.analysis.feature_service import FeatureEngineeringService

class RegimeClassifierModel(IMLModel):
    def __init__(self, model_path: str):
        self.model_path = model_path
        self.feature_service = FeatureEngineeringService()
        self.model = None
        self.load(model_path)

    def load(self, model_path: str) -> bool:
        if os.path.exists(model_path):
            try:
                self.model = joblib.load(model_path)
                return True
            except: return False
        return False

    def predict(self, df: pd.DataFrame) -> Dict[str, Any]:
        features = self.feature_service.prepare_regime_features(df)
        if features is None or features.empty: return {'regime': 'BAIXA_VOL', 'confidence': 0.0}
        if self.model:
            try:
                X = features.tail(1)
                regime = self.model.predict(X)[0]
                prob = np.max(self.model.predict_proba(X)[0])
                return {'regime': regime, 'confidence': float(prob)}
            except: pass
        return self._heuristic_fallback(features)

    def _heuristic_fallback(self, features: pd.DataFrame) -> Dict[str, Any]:
        last = features.iloc[-1]
        mean_vol = features['vol_std'].mean(); mean_bb = features['bb_width'].mean()
        if last['vol_std'] > mean_vol * 2.5: regime = 'CRISE'
        elif last['bb_width'] > mean_bb * 1.8: regime = 'ALTA_VOL'
        elif abs(last['slope_ema']) > 0.002: regime = 'TENDENCIA_FORTE' if last.get('hurst', 0.5) > 0.6 else 'TENDENCIA_FRACA'
        elif last.get('hurst', 0.5) < 0.45 or last['bb_width'] < mean_bb * 0.6: regime = 'LATERAL'
        else: regime = 'BAIXA_VOL'
        return {'regime': regime, 'confidence': 0.5}

    def train(self, df: pd.DataFrame): pass
