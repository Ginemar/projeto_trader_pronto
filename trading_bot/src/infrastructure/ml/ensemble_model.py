import os
import joblib
import pandas as pd
import numpy as np
import warnings
from typing import Dict, Any, List, Optional
from domain.interfaces.ml_model import IMLModel
from application.services.analysis.feature_service import FeatureEngineeringService

warnings.filterwarnings('ignore', category=UserWarning)

class EnsembleTradingModel(IMLModel):
    def __init__(self, model_dir: str):
        self.model_dir = model_dir
        self.feature_service = FeatureEngineeringService()
        self.models: Dict[str, Any] = {}
        self.scaler: Any = None
        self.load(model_dir)

    def load(self, model_dir: str) -> bool:
        paths = {
            'mlp': os.path.join(model_dir, 'modelo_mlp.joblib'),
            'rf': os.path.join(model_dir, 'modelo_rf.joblib'),
            'xgb': os.path.join(model_dir, 'modelo_xgb.joblib'),
            'lgb': os.path.join(model_dir, 'modelo_lgb.joblib'),
            'scaler': os.path.join(model_dir, 'scaler_ensemble.joblib')
        }
        loaded = False
        for name, path in paths.items():
            if os.path.exists(path):
                try:
                    obj = joblib.load(path)
                    if name == 'scaler': self.scaler = obj
                    else:
                        self.models[name] = obj
                        loaded = True
                except Exception as e: print(f'Error loading model {name}: {e}')
        return loaded

    def predict(self, df: pd.DataFrame) -> Dict[str, Any]:
        if not self.models or not self.scaler: return {'prob': 50.0, 'voto_final': 'NEUTRO', 'threshold': 0.55}
        features = self.feature_service.prepare_trading_features(df)
        if features is None or features.empty: return {'prob': 50.0, 'voto_final': 'NEUTRO', 'threshold': 0.55}
        try:
            last_feature = features.tail(1)
            if hasattr(self.scaler, 'feature_names_in_'): last_feature = last_feature[self.scaler.feature_names_in_]
            scaled_features = self.scaler.transform(last_feature)
            votes = []; probs_list = []
            for name, model in self.models.items():
                pred = model.predict(scaled_features)[0]
                prob = model.predict_proba(scaled_features)[0]
                votes.append(pred); probs_list.append(prob)
            avg_probs = np.mean(probs_list, axis=0)
            voto_final_idx = int(max(set(votes), key=votes.count))
            prob_neutro = avg_probs[0]; prob_compra = avg_probs[1]; prob_venda = avg_probs[2]
            prob_final = max(prob_compra, prob_venda) * 100
            if voto_final_idx == 0:
                if prob_compra > prob_venda and prob_compra > 0.40: voto_final_idx = 1
                elif prob_venda > prob_compra and prob_venda > 0.40: voto_final_idx = 2
            voto_str = 'COMPRA' if voto_final_idx == 1 else ('VENDA' if voto_final_idx == 2 else 'NEUTRO')
            threshold = 0.45; consenso = votes.count(voto_final_idx) / len(votes)
            if consenso < 0.6: threshold += 0.05
            if prob_neutro > 0.7: threshold += 0.05
            return {'prob': round(float(prob_final), 2), 'threshold': round(float(threshold), 2), 'voto_final': voto_str, 'consenso': round(consenso * 100, 1), 'prob_ruido': round(float(prob_neutro * 100), 2)}
        except Exception as e:
            print(f'Prediction Error: {e}')
            return {'prob': 50.0, 'voto_final': 'NEUTRO', 'threshold': 0.55}

    def train(self, df: pd.DataFrame): pass
