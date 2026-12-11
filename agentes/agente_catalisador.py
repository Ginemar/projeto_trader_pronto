import pandas as pd
import numpy as np
import os
import sys
import time
from datetime import datetime

def obter_raiz_projeto():
    if getattr(sys, 'frozen', False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

class AgenteCatalisador:
    """
    AGENTE CATALISADOR (TURBO v2.0)
    Monitora o mercado em busca de 'explosões' de preço que o robô não aproveitou.
    """
    def __init__(self):
        self.raiz = obter_raiz_projeto()
        self.explosao_minima_pts = 300 # EQUILIBRADO: Filtrando ruídos menores
        self.tempo_explosao_minutos = 10
        self.historico_explosões = []
        self.fator_ajuste_sensibilidade = 1.0
        self.limite_agressividade = 0.6 # EQUILIBRADO: Evita excesso de agressividade

    def monitorar_oportunidades_perdidas(self, ativo, candles, possui_posicao, ultima_decisao, tempo_agora=None, regime="NORMAL"):
        if candles.empty or possui_posicao:
            return None

        # No Backtest, usamos o tempo do candle. No Live, usamos o tempo real.
        agora = tempo_agora if tempo_agora else time.time()

        precos = candles['close'].tail(self.tempo_explosao_minutos)
        max_preco = precos.max()
        min_preco = precos.min()
        variacao = max_preco - min_preco

        limite_pts = self.explosao_minima_pts if "WIN" in ativo else (self.explosao_minima_pts / 10)

        if variacao >= limite_pts:
            motivo_falha = self._analisar_causa_miss(ultima_decisao)

            if motivo_falha == "IA_MUITO_FRACA_IGNORAR":
                return None

            explosao = {
                "timestamp": agora,
                "ativo": ativo,
                "variacao": variacao,
                "direcao": "ALTA" if precos.iloc[-1] > precos.iloc[0] else "BAIXA",
                "motivo_falha": motivo_falha,
                "ia_prob": ultima_decisao.get("ia_prob", 0) if ultima_decisao else 0,
                "regime": regime
            }

            self.historico_explosões.append(explosao)
            self._recalibrar_sistema(agora, regime)
            return explosao

        return None

    def _analisar_causa_miss(self, ultima_decisao):
        if not ultima_decisao: return "SEM_ANALISE"
        prob = ultima_decisao.get("ia_prob", 0)
        if prob < 20: return "IA_MUITO_FRACA_IGNORAR" # Só ignora se for quase zero
        if not ultima_decisao.get("executar", False): return "FILTRO_ATIVO"
        return "OUTRO"

    def _recalibrar_sistema(self, agora, regime="NORMAL"):
        # Janela de 1 hora de simulação (3600 segundos)
        misses_recentes = [e for e in self.historico_explosões if agora - e['timestamp'] < 3600]

        if len(misses_recentes) >= 1: # REAÇÃO GRADUAL: Ajuste moderado
            reducao = 0.08 * len(misses_recentes)
            self.fator_ajuste_sensibilidade = max(self.limite_agressividade, 1.0 - reducao)
            print(f" [CATALISADOR] Ajustando sensibilidade: {self.fator_ajuste_sensibilidade:.2f}")

    def obter_ajuste_probabilidade(self):
        """Retorna bônus de confiança (Turbo)"""
        if self.fator_ajuste_sensibilidade < 1.0:
            # Bônus agressivo: se sensibilidade for 0.7, bônus é +30%
            return (1.0 - self.fator_ajuste_sensibilidade) * 100
        return 0
