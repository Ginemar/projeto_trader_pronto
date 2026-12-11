import numpy as np

class AvaliadorGlobal:
    """
    AVALIADOR GLOBAL PRO
    Analisa a saúde da estratégia usando Winrate, Lucro, Sharpe Ratio e Drawdown.
    """
    def avaliar_estrategia(self, resultados):
        if len(resultados) < 5:
            return 0

        # 1. Winrate (0.30)
        winrate = len([r for r in resultados if r > 0]) / len(resultados)

        # 2. Lucro (0.30) - Normalizado para escala 0-1 (Simulação simplificada)
        lucro_total = sum(resultados)
        lucro_score = 1.0 if lucro_total > 0 else 0.0

        # 3. Sharpe Ratio (0.20)
        retorno_medio = np.mean(resultados)
        volatilidade = np.std(resultados)
        sharpe = (retorno_medio / volatilidade) if volatilidade > 0 else 0
        sharpe_score = min(max(sharpe, 0), 1.0) # Normaliza Sharpe entre 0 e 1

        # 4. Drawdown Score (0.20)
        drawdown_score = self._calcular_drawdown_score(resultados)

        # CÁLCULO DO SCORE PROFISSIONAL
        score = (
            winrate * 0.30 +
            lucro_score * 0.30 +
            sharpe_score * 0.20 +
            drawdown_score * 0.20
        )

        return round(score, 3)

    def _calcular_drawdown_score(self, resultados):
        """Calcula o Drawdown máximo e retorna um score de 0 a 1"""
        cum_sum = np.cumsum(resultados)
        pico = np.maximum.accumulate(cum_sum)

        # Evita divisão por zero se não houver picos
        pico_mask = pico != 0
        drawdowns = np.zeros_like(cum_sum)
        drawdowns[pico_mask] = (pico[pico_mask] - cum_sum[pico_mask]) / pico[pico_mask]

        max_drawdown = np.max(drawdowns) if len(drawdowns) > 0 else 0

        # Quanto menor o drawdown, maior o score
        if max_drawdown <= 0.05: return 1.0  # DD < 5% excelente
        if max_drawdown <= 0.15: return 0.7  # DD < 15% bom
        if max_drawdown <= 0.30: return 0.4  # DD < 30% perigoso
        return 0.1 # DD > 30% péssimo
