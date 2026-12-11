import pandas as pd
from typing import Dict, List, Any, Optional
from domain.interfaces.analysis import ILiquidityService

class LiquidityService(ILiquidityService):
    def detect_pools(self, df: pd.DataFrame) -> Dict[str, int]:
        h = df['high'].tail(50); l = df['low'].tail(50)
        eh = sum(1 for i in range(len(h)-1) if abs(h.iloc[i] - h.iloc[i+1]) < 5)
        el = sum(1 for i in range(len(l)-1) if abs(l.iloc[i] - l.iloc[i+1]) < 5)
        return {'equal_highs': eh, 'equal_lows': el}

    def detect_stop_hunt(self, df: pd.DataFrame) -> Optional[str]:
        if len(df) < 2: return None
        u = df.iloc[-1]; p = df.iloc[-2]
        if u['high'] > p['high'] and u['close'] < p['high']: return 'STOP_HUNT_TOP'
        if u['low'] < p['low'] and u['close'] > p['low']: return 'STOP_HUNT_BOTTOM'
        return None

    def detect_fvg(self, df: pd.DataFrame) -> List[Dict[str, Any]]:
        fvgs = []
        if len(df) < 5: return fvgs
        for i in range(len(df) - 3, len(df) - 13, -1):
            if i < 1: break
            c1, c2, c3 = df.iloc[i-1], df.iloc[i], df.iloc[i+1]
            if c3['low'] > c1['high']: fvgs.append({'tipo': 'BULLISH', 'topo': c3['low'], 'fundo': c1['high'], 'candle_index': i})
            elif c3['high'] < c1['low']: fvgs.append({'tipo': 'BEARISH', 'topo': c1['low'], 'fundo': c3['high'], 'candle_index': i})
        return fvgs

    def detect_order_blocks(self, df: pd.DataFrame) -> List[Dict[str, Any]]:
        obs = []
        if len(df) < 20: return obs
        for i in range(len(df) - 5, 5, -1):
            ca, cp = df.iloc[i], df.iloc[i+1]
            if ca['close'] < ca['open'] and cp['close'] > ca['high']:
                if (cp['close'] - cp['open']) > (abs(ca['close'] - ca['open']) * 2): obs.append({'tipo': 'BULLISH', 'topo': ca['high'], 'fundo': ca['low'], 'preco': ca['close']})
            elif ca['close'] > ca['open'] and cp['close'] < ca['low']:
                if (ca['close'] - ca['open']) > (abs(cp['close'] - cp['open']) * 2): obs.append({'tipo': 'BEARISH', 'topo': ca['high'], 'fundo': ca['low'], 'preco': ca['close']})
        return obs
