import MetaTrader5 as mt5
import pandas as pd
import numpy as np

class IndicadoresInstitucionais:
    """
    Calcula indicadores de fluxo e volume utilizados por grandes players.
    Versão Otimizada para evitar gargalos de rede (Cache de 5 segundos).
    """
    _cache = {}

    @staticmethod
    def calcular_vwap(ativo):
        """Calcula o VWAP diário real ancorado na abertura do dia."""
        agora = time.time()
        cache_key = f"vwap_{ativo}"

        # Cache de 10 segundos para VWAP (não muda tão rápido)
        if cache_key in IndicadoresInstitucionais._cache:
            data, ts = IndicadoresInstitucionais._cache[cache_key]
            if agora - ts < 10:
                return data

        # Pega todos os candles de 1 min desde a abertura (máx 600 min)
        rates = mt5.copy_rates_from_pos(ativo, mt5.TIMEFRAME_M1, 0, 600)
        if rates is None: return None

        df = pd.DataFrame(rates)
        df['time'] = pd.to_datetime(df['time'], unit='s')

        # Filtra apenas o dia de hoje
        hoje = pd.Timestamp.now().date()
        df = df[df['time'].dt.date == hoje].copy()

        if df.empty: return None

        # Fórmula VWAP: soma(Preço Típico * Volume) / soma(Volume)
        df['typical_price'] = (df['high'] + df['low'] + df['close']) / 3
        df['tp_vol'] = df['typical_price'] * df['tick_volume']

        vwap = df['tp_vol'].sum() / df['tick_volume'].sum()

        # Desvio Padrão para Bandas de VWAP
        df['std_dev'] = (df['typical_price'] - vwap)**2
        variance = df['std_dev'].mean()
        std_dev = np.sqrt(variance)

        res = {
            "vwap": round(vwap, 2),
            "std_dev": round(std_dev, 2),
            "banda_superior": round(vwap + (std_dev * 2), 2),
            "banda_inferior": round(vwap - (std_dev * 2), 2)
        }

        IndicadoresInstitucionais._cache[cache_key] = (res, agora)
        return res

    @staticmethod
    def detectar_imbalance(ativo):
        """Detecta desbalanceamento agressivo entre Bid e Ask (Order Flow)."""
        cache_key = f"imb_{ativo}"
        agora = time.time()

        if cache_key in IndicadoresInstitucionais._cache:
            data, ts = IndicadoresInstitucionais._cache[cache_key]
            if agora - ts < 2: # Cache de 2 segundos para fluxo
                return data

        # Pega os últimos 100 ticks a partir de agora
        ticks = mt5.copy_ticks_from(ativo, int(time.time()), 100, mt5.COPY_TICKS_ALL)
        if ticks is None: return "NEUTRO"

        buy_vol = 0
        sell_vol = 0

        for t in ticks:
            if t['last'] >= t['ask']: buy_vol += t['volume']
            elif t['last'] <= t['bid']: sell_vol += t['volume']

        res = "NEUTRO"
        if buy_vol > sell_vol * 2.5: res = "IMBALANCE_COMPRA"
        elif sell_vol > buy_vol * 2.5: res = "IMBALANCE_VENDA"

        IndicadoresInstitucionais._cache[cache_key] = (res, agora)
        return res

import time
