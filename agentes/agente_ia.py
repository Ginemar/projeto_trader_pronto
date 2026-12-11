from machine_learning.modelo_ia import TradingIA
from core.self_correction import SelfCorrection

class AgenteIA:
    def __init__(self):
        self.ia = TradingIA()

    def analisar(self, df):
        """
        Retorna a probabilidade da IA, o gatilho ajustado e parâmetros de saída.
        """
        resultado = self.ia.predizer(df)

        prob = resultado.get("prob", 50)
        voto = resultado.get("voto_final", "NEUTRO")

        # AJUSTE AGRESSIVO: Aumentamos o fôlego do trade para melhorar o Payoff
        return {
            "sinal": voto,
            "confianca": prob / 100,
            "prob": prob,
            "threshold": resultado.get("threshold", 0.55),
            "volatilidade": resultado.get("volatilidade", 0),
            "consenso": resultado.get("consenso", 0),
            "parametros_saida": {
                "be_gatilho": 180,
                "be_offset": 30,
                "trail_inicio": 250,
                "trail_dist": 80
            }
        }
