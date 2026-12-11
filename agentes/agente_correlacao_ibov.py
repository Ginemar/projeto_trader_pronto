import MetaTrader5 as mt5
import pandas as pd
import numpy as np

class AgenteCorrelacaoIbov:
    """
    AGENTE INSTITUCIONAL DE ARBITRAGEM (LAG DETECTOR)
    Monitora a divergência entre os Pesos Pesados e o Mini-Índice.
    """
    def __init__(self):
        self.pesos_pesados = {
            "VALE3": 0.15, "PETR4": 0.12, "ITUB4": 0.08, "BBDC4": 0.05,
            "BBAS3": 0.04, "B3SA3": 0.04, "ABEV3": 0.03, "WEGE3": 0.03
        }

    def analisar(self):
        """Identifica momentos onde as ações andaram mas o WIN ainda não."""
        # 1. Calcula Variação Média das Ações (Weighted Avg) nos últimos 5 min
        var_acoes_ponderada = 0
        soma_pesos = 0
        
        for ativo, peso in self.pesos_pesados.items():
            mt5.symbol_select(ativo, True)
            rates = mt5.copy_rates_from_pos(ativo, mt5.TIMEFRAME_M1, 0, 6)
            if rates is not None and len(rates) >= 6:
                p_atual = rates[-1]['close']
                p_ref = rates[0]['close'] # 5 minutos atrás
                var = (p_atual - p_ref) / p_ref
                var_acoes_ponderada += (var * peso)
                soma_pesos += peso

        avg_var_acoes = (var_acoes_ponderada / soma_pesos) if soma_pesos > 0 else 0

        # 2. Calcula Variação do WIN no mesmo período
        win_rates = mt5.copy_rates_from_pos("WIN$", mt5.TIMEFRAME_M1, 0, 6)
        avg_var_win = 0
        if win_rates is not None and len(win_rates) >= 6:
            w_atual = win_rates[-1]['close']
            w_ref = win_rates[0]['close']
            avg_var_win = (w_atual - w_ref) / w_ref

        # 3. Calcula o LAG (Divergência)
        # Se ações subiram 0.5% e WIN apenas 0.1%, o LAG é 0.4% (Oportunidade de COMPRA)
        lag = avg_var_acoes - avg_var_win

        sinal = "NEUTRO"

        # Um LAG de 0.03% (aprox 30-40 pts no WIN) já é operável
        threshold_lag = 0.0003

        if lag > threshold_lag:
            sinal = "COMPRA"
        elif lag < -threshold_lag:
            sinal = "VENDA"

        # --- NOVO: Verificação de WDO (Arbitragem Inversa) ---
        try:
            from core.ativos import ContratoManager
            wdo = ContratoManager.obter_ativo_atual("WDO")
            wdo_rates = mt5.copy_rates_from_pos(wdo, mt5.TIMEFRAME_M1, 0, 6)
            if wdo_rates is not None and len(wdo_rates) >= 6:
                var_wdo = (wdo_rates[-1]['close'] - wdo_rates[0]['close']) / wdo_rates[0]['close']
                # Se WIN sobe e WDO cai (ou vice-versa), aumenta a confiança (Sinal 1.15x)
                if (sinal == "COMPRA" and var_wdo < -0.0002) or (sinal == "VENDA" and var_wdo > 0.0002):
                     lag *= 1.5
        except: pass

        confianca = abs(lag) * 100
        return {
            "sinal": sinal,
            "confianca": min(1.0, confianca * 6), # Escala 0 a 1 ajustada
            "lag_percentual": round(lag * 100, 4),
            "acao_var": round(avg_var_acoes * 100, 3),
            "win_var": round(avg_var_win * 100, 3)
        }
