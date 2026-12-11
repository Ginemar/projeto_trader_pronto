import pandas as pd
import numpy as np
from sklearn.ensemble import RandomForestClassifier
import joblib
import os

class RegimeClassifier:
    """
    CLASSIFICADOR DE REGIME POR IA
    Classifica o mercado em: TENDENCIA_FORTE, TENDENCIA_FRACA, LATERAL, ALTA_VOL, BAIXA_VOL, CRISE
    """
    def __init__(self, model_path="machine_learning/modelo_regime.joblib"):
        self.model_path = model_path
        self.model = self._carregar_modelo()

    def _carregar_modelo(self):
        if os.path.exists(self.model_path):
            try: return joblib.load(self.model_path)
            except: return None
        return None

    def preparar_features_regime(self, df):
        """Extrai características que definem o comportamento do mercado"""
        if len(df) < 50: return None

        f = pd.DataFrame(index=df.index)

        # 1. Volatilidade (ATR e Desvio Padrão)
        retornos = df['close'].pct_change()
        f['vol_std'] = retornos.rolling(20).std()
        f['atr_norm'] = (df['high'] - df['low']).rolling(20).mean() / df['close']

        # 2. Força de Tendência (ADX e Inclinação de EMA)
        ema20 = df['close'].ewm(span=20).mean()
        f['slope_ema'] = (ema20 - ema20.shift(5)) / ema20.shift(5)

        # 3. Dispersão (Bandas de Bollinger Width)
        sma20 = df['close'].rolling(20).mean()
        std20 = df['close'].rolling(20).std()
        f['bb_width'] = (std20 * 4) / sma20

        # 4. Caos (Hurst Exponent simplificado)
        f['hurst'] = self._hurst_fast(df['close'])

        # 5. Volume
        f['vol_relativo'] = df['tick_volume'] / df['tick_volume'].rolling(50).mean()

        return f.dropna()

    def _hurst_fast(self, series, window=30):
        try:
            lags = [2, 4, 8, 16]
            tau = [np.std(series.values[lag:] - series.values[:-lag]) for lag in lags]
            poly = np.polyfit(np.log(lags), np.log(tau), 1)
            return poly[0]
        except: return 0.5

    def detectar_regime(self, df):
        """Retorna o regime atual classificado pela IA ou fallback estatístico"""
        features = self.preparar_features_regime(df)
        if features is None or features.empty:
            return "BAIXA_VOL"

        # Se tivermos modelo treinado, usamos IA
        if self.model:
            X = features.tail(1)
            classe = self.model.predict(X)[0]
            return classe

        # Fallback: Lógica Heurística Avançada se não houver modelo IA salvo
        last = features.iloc[-1]

        # Detecção de CRISE / ALTA VOL
        if last['vol_std'] > features['vol_std'].mean() * 2.5:
            return "CRISE"
        if last['bb_width'] > features['bb_width'].mean() * 1.8:
            return "ALTA_VOL"

        # Detecção de TENDÊNCIA
        if abs(last['slope_ema']) > 0.002:
            return "TENDENCIA_FORTE" if last['hurst'] > 0.6 else "TENDENCIA_FRACA"

        # Detecção de LATERAL / BAIXA VOL
        if last['hurst'] < 0.45 or last['bb_width'] < features['bb_width'].mean() * 0.6:
            return "LATERAL"

        return "BAIXA_VOL"

    def obter_config_por_regime(self, regime):
        """Define parâmetros operacionais baseados no regime detectado - VALORES REALISTAS"""
        configs = {
            "TENDENCIA_FORTE": {
                "tp_mult": 6.0,   # Aumentado para buscar alvos mais longos
                "sl_mult": 1.5,
                "agressividade": 2.0,
                "trail_inicio": 450,
                "trail_dist": 400  # Aumentado de 250 para 400 (Dá mais espaço para o trade correr)
            },
            "TENDENCIA_FRACA": {
                "tp_mult": 4.0,
                "sl_mult": 1.5,
                "agressividade": 1.2,
                "trail_inicio": 350,
                "trail_dist": 300
            },
            "LATERAL": {
                "tp_mult": 2.0,
                "sl_mult": 2.0,   # Proporção 1:1 em mercado lateral
                "agressividade": 0.8,
                "trail_inicio": 150,
                "trail_dist": 100
            },
            "ALTA_VOL": {
                "tp_mult": 5.0,
                "sl_mult": 2.5,
                "agressividade": 0.7,
                "trail_inicio": 500,
                "trail_dist": 350
            },
            "BAIXA_VOL": {
                "tp_mult": 2.5,
                "sl_mult": 1.2,
                "agressividade": 1.0,
                "trail_inicio": 150,
                "trail_dist": 100
            },
            "CRISE": {
                "tp_mult": 6.0,
                "sl_mult": 3.0,
                "agressividade": 0.5, 
                "bloquear": False
            }
        }
        return configs.get(regime, configs["BAIXA_VOL"])
