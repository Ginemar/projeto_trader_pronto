import pandas as pd
import numpy as np
from typing import Optional

class FeatureEngineeringService:
    @staticmethod
    def calculate_rsi(series: pd.Series, period: int = 14) -> pd.Series:
        delta = series.diff()
        gain = (delta.where(delta > 0, 0)).rolling(window=period).mean()
        loss = (-delta.where(delta < 0, 0)).rolling(window=period).mean()
        rs = gain / (loss + 1e-9)
        return 100 - (100 / (1 + rs))

    @staticmethod
    def calculate_hurst(series: pd.Series, window: int = 30) -> float:
        try:
            lags = range(2, window // 2)
            tau = []
            for lag in lags:
                diffs = series[lag:].values - series[:-lag].values
                std = np.std(diffs)
                tau.append(std if std > 0 else 1e-6)
            poly = np.polyfit(np.log(lags), np.log(tau), 1)
            return float(poly[0] * 2.0)
        except: return 0.5

    def prepare_trading_features(self, df: pd.DataFrame) -> Optional[pd.DataFrame]:
        if len(df) < 100: return None
        f = pd.DataFrame(index=df.index)
        f['ret'] = df['close'].pct_change()
        f['vol_std'] = f['ret'].rolling(20).std()
        f['vol_z'] = (f['vol_std'] - f['vol_std'].rolling(50).mean()) / (f['vol_std'].rolling(50).std() + 1e-9)
        f['rsi'] = self.calculate_rsi(df['close'])
        f['v_norm'] = df['tick_volume'] / (df['tick_volume'].rolling(50).mean() + 1e-9)
        f['ema_diff'] = (df['close'].ewm(span=9).mean() - df['close'].ewm(span=21).mean()) / (df['close'] + 1e-9)
        f['chaos'] = f['vol_std'].rolling(10).std()
        sma20 = df['close'].rolling(20).mean()
        std20 = df['close'].rolling(20).std()
        f['bb_width'] = (std20 * 4) / (sma20 + 1e-9)
        f['body_pct'] = abs(df['close'] - df['open']) / (df['high'] - df['low'] + 1e-6)
        f['vol_ema'] = df['tick_volume'] / (df['tick_volume'].ewm(span=20).mean() + 1e-9)
        return f.dropna()

    def prepare_regime_features(self, df: pd.DataFrame) -> Optional[pd.DataFrame]:
        if len(df) < 50: return None
        f = pd.DataFrame(index=df.index)
        retornos = df['close'].pct_change()
        f['vol_std'] = retornos.rolling(20).std()
        f['atr_norm'] = (df['high'] - df['low']).rolling(20).mean() / (df['close'] + 1e-9)
        ema20 = df['close'].ewm(span=20).mean()
        f['slope_ema'] = (ema20 - ema20.shift(5)) / (ema20.shift(5) + 1e-9)
        sma20 = df['close'].rolling(20).mean()
        std20 = df['close'].rolling(20).std()
        f['bb_width'] = (std20 * 4) / (sma20 + 1e-9)
        f['vol_relativo'] = df['tick_volume'] / (df['tick_volume'].rolling(50).mean() + 1e-9)
        return f.dropna()
