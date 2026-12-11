import MetaTrader5 as mt5
import pandas as pd
import numpy as np
from datetime import datetime

class MacroAnalisador:
    def __init__(self):
        pass

    def obter_vies_macro(self, ativo):
        """
        Analisa a tendência dominante com foco em reversões de momentum.
        """
        # 1. Dados de H1 e M30 para tendência de fundo
        rates_h1 = mt5.copy_rates_from_pos(ativo, mt5.TIMEFRAME_H1, 0, 24)
        rates_m15 = mt5.copy_rates_from_pos(ativo, mt5.TIMEFRAME_M15, 0, 40)

        if rates_h1 is None or rates_m15 is None: return "NEUTRO"

        df_h1 = pd.DataFrame(rates_h1)
        df_m15 = pd.DataFrame(rates_m15)
        preco_atual = df_m15['close'].iloc[-1]

        # 2. DETECÇÃO DE EXTREMOS DO DIA (Mínima/Máxima)
        # Pega dados desde as 09:00
        agora = datetime.now()
        inicio_dia = datetime(agora.year, agora.month, agora.day, 9, 0)
        rates_hoje = mt5.copy_rates_from(ativo, mt5.TIMEFRAME_M1, inicio_dia, 600)

        if rates_hoje is not None:
            df_hoje = pd.DataFrame(rates_hoje)
            max_dia = df_hoje['high'].max()
            min_dia = df_hoje['low'].min()

            # --- LÓGICA DE REVERSÃO BRUTA ---
            # Se o preço subiu mais de 600 pontos da mínima, o viés de venda acabou
            if preco_atual > (min_dia + 600):
                vies_momentum = "COMPRA"
            # Se o preço caiu mais de 600 pontos da máxima, o viés de compra acabou
            elif preco_atual < (max_dia - 600):
                vies_momentum = "VENDA"
            else:
                vies_momentum = "NEUTRO"
        else:
            vies_momentum = "NEUTRO"

        # 3. TENDÊNCIA DE MÉDIO PRAZO (H1) - Mais reativa
        ema_9_h1 = df_h1['close'].ewm(span=9).mean().iloc[-1]
        vies_h1 = "COMPRA" if preco_atual > ema_9_h1 else "VENDA"

        # 4. TENDÊNCIA DE CURTO PRAZO (M15)
        ema_20_m15 = df_m15['close'].ewm(span=20).mean().iloc[-1]
        vies_m15 = "COMPRA" if preco_atual > ema_20_m15 else "VENDA"

        # --- DECISÃO FINAL DO VIÉS ---
        # Se o Momentum (Reversão) e o M15 estão juntos, eles mandam no dia.
        if vies_momentum != "NEUTRO" and vies_momentum == vies_m15:
            return vies_momentum

        # Se H1 e M15 estão alinhados, seguimos a tendência técnica
        if vies_h1 == vies_m15:
            return vies_h1

        return "NEUTRO"

    def calcular_poc_dia(self, ativo):
        rates = mt5.copy_rates_from_pos(ativo, mt5.TIMEFRAME_M1, 0, 600)
        if rates is None: return None
        df = pd.DataFrame(rates)
        df['price_bin'] = df['close'].round(0)
        profile = df.groupby('price_bin')['tick_volume'].sum()
        return profile.idxmax()
