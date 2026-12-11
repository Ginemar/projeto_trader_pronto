import numpy as np
import pandas as pd
from typing import Dict, Any
from domain.interfaces.analysis import IMarketRegimeService

class MarketRegimeService(IMarketRegimeService):
    def detect_regime(self, df: pd.DataFrame) -> Dict[str, Any]:
        if df is None or len(df) < 30: return {'regime': 'LATERAL', 'operar': False, 'direcao': 'NEUTRO'}
        dir_v = self._detect_direction(df); explosao = self._detect_explosion(df); caos = self._detect_chaos(df)
        if caos: return {'regime': 'CAOTICO', 'operar': False, 'direcao': 'NEUTRO'}
        if explosao != 'NEUTRO': return {'regime': 'EXPLOSAO', 'operar': True, 'direcao': 'COMPRA' if explosao == 'ALTA' else 'VENDA'}
        if 'TENDENCIA' in dir_v: return {'regime': dir_v, 'operar': True, 'direcao': 'COMPRA' if 'ALTA' in dir_v else 'VENDA'}
        if self._detect_compression(df): return {'regime': 'COMPRESSAO', 'operar': False, 'direcao': 'NEUTRO'}
        return {'regime': 'LATERAL', 'operar': False, 'direcao': 'NEUTRO'}

    def calculate_volatility(self, df: pd.DataFrame) -> float:
        if len(df) < 30: return 50.0
        return float(np.std(df['close'].tail(30)))

    def _calculate_atr(self, df: pd.DataFrame, period: int = 14) -> float:
        if len(df) < period + 1: return 100.0
        hl = df['high'] - df['low']; hc = np.abs(df['high'] - df['close'].shift()); lc = np.abs(df['low'] - df['close'].shift())
        tr = np.max(pd.concat([hl, hc, lc], axis=1), axis=1)
        return float(tr.rolling(period).mean().iloc[-1])

    def _detect_direction(self, df: pd.DataFrame) -> str:
        pa = df['close'].iloc[-1]; atr = self._calculate_atr(df)
        v3 = pa - df['close'].iloc[-3]; v7 = pa - df['close'].iloc[-7]; t = atr * 1.2
        if abs(v3) > t: return 'TENDENCIA_ALTA_FORTE' if v3 > 0 else 'TENDENCIA_BAIXA_FORTE'
        m9 = df['close'].tail(9).mean(); m21 = df['close'].tail(21).mean(); d = m9 - m21
        if abs(v7) > atr * 1.5 or abs(d) > atr * 0.5: return 'TENDENCIA_ALTA_MEDIA' if v7 > 0 else 'TENDENCIA_BAIXA_MEDIA'
        return 'LATERAL'

    def _detect_compression(self, df: pd.DataFrame) -> bool:
        if len(df) < 20: return False
        s = df['close'].tail(20).std(); v = df['close'].rolling(50).std().mean()
        return s < v * 0.6 if v > 0 else False

    def _detect_explosion(self, df: pd.DataFrame) -> str:
        if len(df) < 5: return 'NEUTRO'
        ca = abs(df['close'].iloc[-1] - df['open'].iloc[-1]); cm = abs(df['close'] - df['open']).tail(10).mean()
        va = df['tick_volume'].iloc[-1]; vm = df['tick_volume'].tail(10).mean()
        if ca > cm * 1.8 and va > vm * 1.2: return 'ALTA' if df['close'].iloc[-1] > df['open'].iloc[-1] else 'BAIXA'
        return 'NEUTRO'

    def _detect_chaos(self, df: pd.DataFrame) -> bool:
        if len(df) < 20: return False
        m = df['close'].tail(20).mean(); c = 0
        for i in range(len(df)-10, len(df)):
            if i < 1: continue
            if (df['close'].iloc[i-1] < m and df['close'].iloc[i] > m) or (df['close'].iloc[i-1] > m and df['close'].iloc[i] < m): c += 1
        return c > 6
