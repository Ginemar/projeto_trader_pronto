import pandas as pd

class SmartMoneyConcepts:

    def __init__(self):

        pass

    # =========================
    # BOS
    # =========================

    def detectar_bos(self, df):

        ultimo_topo = df['high'].iloc[-3]
        topo_anterior = df['high'].iloc[-5]

        ultimo_fundo = df['low'].iloc[-3]
        fundo_anterior = df['low'].iloc[-5]

        if ultimo_topo > topo_anterior:
            return "BOS_ALTA"

        if ultimo_fundo < fundo_anterior:
            return "BOS_BAIXA"

        return None

    # =========================
    # CHOCH
    # =========================

    def detectar_choch(self, df):

        maximos = df['high'].tail(10)
        minimos = df['low'].tail(10)

        if maximos.iloc[-1] < maximos.iloc[-2]:
            return "CHOCH_BAIXA"

        if minimos.iloc[-1] > minimos.iloc[-2]:
            return "CHOCH_ALTA"

        return None

    # =========================
    # FVG
    # =========================

    def detectar_fvg(self, df):

        for i in range(2, len(df)):

            candle1_high = df['high'].iloc[i - 2]
            candle3_low = df['low'].iloc[i]

            # FVG de alta
            if candle3_low > candle1_high:

                return {
                    "tipo": "FVG_ALTA",
                    "inicio": candle1_high,
                    "fim": candle3_low
                }

            candle1_low = df['low'].iloc[i - 2]
            candle3_high = df['high'].iloc[i]

            # FVG de baixa
            if candle3_high < candle1_low:

                return {
                    "tipo": "FVG_BAIXA",
                    "inicio": candle3_high,
                    "fim": candle1_low
                }

        return None

    # =========================
    # LIQUIDEZ
    # =========================

    def detectar_sweep(self, df):

        topo_anterior = df['high'].iloc[-2]
        topo_atual = df['high'].iloc[-1]

        fechamento = df['close'].iloc[-1]

        # Sweep de topo
        if topo_atual > topo_anterior and fechamento < topo_anterior:

            return "SWEEP_TOP"

        fundo_anterior = df['low'].iloc[-2]
        fundo_atual = df['low'].iloc[-1]

        # Sweep de fundo
        if fundo_atual < fundo_anterior and fechamento > fundo_anterior:

            return "SWEEP_BOTTOM"

        return None