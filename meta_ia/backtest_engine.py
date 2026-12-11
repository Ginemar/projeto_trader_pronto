import pandas as pd
import numpy as np

class BacktestEngine:
    """
    MOTOR DE BACKTEST ULTRA-RÁPIDO
    Valida as estratégias geradas pela IA em dados históricos.
    """
    def executar(self, estrategia, df):
        if df.empty or len(df) < 200:
            return []

        resultados = []
        logica = estrategia["logica"]
        componentes = estrategia["componentes"]
        params = estrategia["params"]

        # Simulação simplificada de sinais baseada nos componentes
        for i in range(50, len(df) - 1):
            sinal_compra = 0
            sinal_venda = 0
            confluencias = 0

            # 1. Lógica RSI
            if "RSI" in componentes:
                rsi_val = df['rsi'].iloc[i] if 'rsi' in df.columns else 50
                if rsi_val < params["rsi_limite_baixo"]: sinal_compra += 1
                elif rsi_val > params["rsi_limite_alto"]: sinal_venda += 1
                confluencias += 1

            # 2. Lógica EMA (Cruzamento ou Posição)
            if "EMA" in componentes:
                if 'ema_curta' in df.columns and 'ema_longa' in df.columns:
                    if df['ema_curta'].iloc[i] > df['ema_longa'].iloc[i]: sinal_compra += 1
                    else: sinal_venda += 1
                confluencias += 1

            # 3. Lógica SMC (FVG / OB / Liquidez)
            if "FVG" in componentes and df.get('fvg_presente', pd.Series([False]*len(df))).iloc[i]:
                sinal_compra += 1; confluencias += 1

            if "OB" in componentes and df.get('ob_presente', pd.Series([False]*len(df))).iloc[i]:
                sinal_compra += 1; confluencias += 1

            # Decisão de Entrada
            direcao = 0
            if sinal_compra >= params["min_confluencias"]: direcao = 1
            elif sinal_venda >= params["min_confluencias"]: direcao = -1

            if direcao != 0:
                # Simula o resultado do próximo candle (simplificado)
                retorno = df['close'].iloc[i+1] / df['close'].iloc[i] - 1
                resultado_financeiro = retorno if direcao == 1 else -retorno
                resultados.append(resultado_financeiro)

        return resultados
