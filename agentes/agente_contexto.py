import pandas as pd
from core.liquidez import Liquidez
from core.regime_mercado import RegimeMercado
from datetime import datetime

class AgenteContexto:
    def __init__(self):
        self.liquidez = Liquidez()
        self.regime = RegimeMercado()

    def analisar(self, df_m1, df_m5=None, df_m15=None, hora_custom=None):
        """
        Analisa o regime de mercado, pontos de liquidez e validação Multi-Timeframe.
        Focado em capturar a 'Pernada' de 500+ pontos.
        """
        if df_m1 is None or df_m1.empty:
             return {"sinal": "NEUTRO", "confianca": 0, "regime": "DESCONHECIDO"}

        regime_m1 = self.regime.detectar(df_m1)
        fvgs = self.liquidez.detectar_fvg(df_m1)
        stop_hunt = self.liquidez.detectar_stop_hunt(df_m1)

        # --- ANÁLISE MULTI-TIMEFRAME (REFATORADA PARA TENDÊNCIA) ---
        direcao_m15 = self.regime.direcao(df_m15) if df_m15 is not None else "LATERAL"
        direcao_m5 = self.regime.direcao(df_m5) if df_m5 is not None else "LATERAL"
        direcao_m1 = regime_m1["direcao"]

        score_mtf = 0

        # 1. Voto Direcional M15 (Peso 50%) - Tendência Principal
        if "ALTA" in direcao_m15: score_mtf += 0.50
        elif "BAIXA" in direcao_m15: score_mtf -= 0.50

        # 2. Voto Direcional M5 (Peso 30%) - Confirmação de Médio Prazo
        if "ALTA" in direcao_m5: score_mtf += 0.30
        elif "BAIXA" in direcao_m5: score_mtf -= 0.30

        # 3. Voto Direcional M1 (Peso 20%) - Gatilho de Curto Prazo
        if direcao_m1 == "COMPRA": score_mtf += 0.20
        elif direcao_m1 == "VENDA": score_mtf -= 0.20

        # --- NOVA LÓGICA DE ALINHAMENTO ---
        # Não penalizamos o M1 se ele estiver iniciando uma pernada a favor do M15
        # mesmo que o M5 ainda não tenha virado.

        sinal_final = "NEUTRO"
        if score_mtf >= 0.40: sinal_final = "COMPRA"
        elif score_mtf <= -0.40: sinal_final = "VENDA"

        confianca_mtf = abs(score_mtf)

        # Se houver alinhamento total (M1, M5 e M15), confiança máxima
        if (direcao_m1 == "COMPRA" and "ALTA" in direcao_m5 and "ALTA" in direcao_m15) or \
           (direcao_m1 == "VENDA" and "BAIXA" in direcao_m5 and "BAIXA" in direcao_m15):
            confianca_mtf = 1.0
            sinal_final = "COMPRA" if direcao_m1 == "COMPRA" else "VENDA"

        # --- Zonas de Valor e SMC ---
        zona_pd = self._analisar_premium_discount(df_m1)
        amd_status = self._analisar_amd(df_m1, hora_custom=hora_custom)

        # Bônus por confluência técnica (SMC/Liquidez)
        if sinal_final == "COMPRA":
            if zona_pd == "DISCOUNT": confianca_mtf += 0.10
            if stop_hunt == "STOP_HUNT_BOTTOM": confianca_mtf += 0.15
        elif sinal_final == "VENDA":
            if zona_pd == "PREMIUM": confianca_mtf += 0.10
            if stop_hunt == "STOP_HUNT_TOP": confianca_mtf += 0.15

        return {
            "sinal": sinal_final,
            "confianca": round(min(confianca_mtf, 1.0), 2),
            "regime": regime_m1["regime"],
            "direcao_m15": direcao_m15,
            "direcao_m5": direcao_m5,
            "zona_pd": zona_pd,
            "amd": amd_status,
            "stop_hunt": stop_hunt
        }

    def _analisar_premium_discount(self, df):
        max_periodo = df['high'].tail(100).max()
        min_periodo = df['low'].tail(100).min()
        preco_atual = df['close'].iloc[-1]
        meio = (max_periodo + min_periodo) / 2
        if preco_atual < meio: return "DISCOUNT"
        if preco_atual > meio: return "PREMIUM"
        return "EQUILIBRIUM"

    def _analisar_amd(self, df, hora_custom=None):
        try:
            df_copy = df.copy()
            df_copy['time_dt'] = pd.to_datetime(df_copy['time'], unit='s')
            hoje = hora_custom.date() if hora_custom else datetime.now().date()
            abertura = df_copy[(df_copy['time_dt'].dt.date == hoje) & (df_copy['time_dt'].dt.hour == 9)]
            if len(abertura) < 30: return "ACUMULACAO"
            range_high = abertura['high'].max()
            range_low = abertura['low'].min()
            preco_atual = df_copy['close'].iloc[-1]
            if preco_atual > range_high + 50: return "DISTRIBUICAO_ALTA"
            if preco_atual < range_low - 50: return "DISTRIBUICAO_BAIXA"
            return "ACUMULACAO"
        except: return "NEUTRO"
