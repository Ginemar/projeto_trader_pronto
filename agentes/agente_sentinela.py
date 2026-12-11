import pandas as pd
import numpy as np
import os
import sys

class AgenteSentinela:
    """
    AGENTE SENTINELA (VERSÃO TREND SURFER)
    Focado em permitir que o trade alcance alvos de 500+ pontos.
    """
    def __init__(self):
        self.pico_lucro = {} # {ticket: {"max_pnl": 0}}

    def monitorar_saida(self, ticket, ativo, direcao, preco_entrada, preco_agora, candles, vwap_data=None, tape_data=None):
        if candles.empty: return {"encerrar": False}

        import MetaTrader5 as mt5
        info = mt5.symbol_info(ativo)
        tick_size = info.trade_tick_size if info else 1.0

        if direcao == "COMPRA":
            pnl = (preco_agora - preco_entrada) / tick_size
        else:
            pnl = (preco_entrada - preco_agora) / tick_size

        if ticket not in self.pico_lucro:
            self.pico_lucro[ticket] = {"max_pnl": 0}

        if pnl > self.pico_lucro[ticket]["max_pnl"]:
            self.pico_lucro[ticket]["max_pnl"] = pnl

        pico = self.pico_lucro[ticket]["max_pnl"]

        # --- LÓGICA DE SAÍDA PARA ALVOS LONGOS ---

        # 1. Proteção de Lucro Mínimo (Breakeven avançado)
        # Se já subiu 300 pontos, não deixamos mais perder (mínimo de 50 pts de trava)
        # Isso é gerenciado pelo TrailingStop, mas o Sentinela vigia reversões brutas.

        # 2. Saída por Inversão de Fluxo violenta (Tape Reading)
        if tape_data and tape_data.get("sinal") != "NEUTRO" and tape_data["sinal"] != direcao:
            # Se o fluxo inverter com muita força (>90% confiança) contra nós
            if tape_data.get("confianca", 0) > 0.92 and pnl > 100:
                 return {"encerrar": True, "motivo": "REVERSÃO BRUTA DE FLUXO (BOOK)"}

        # 3. Proteção contra Devolução (Só ativa após 400 pontos)
        # Se bater 400 pts, só sai se devolver mais de 50% (para buscar os 500+)
        if pico >= 400 and pnl < (pico * 0.5):
            return {"encerrar": True, "motivo": f"PROTEÇÃO DE TENDÊNCIA (Pico {pico} pts)"}

        # 4. Drawdown Máximo da Operação (Afrouxado)
        if pnl < -400: # Aceita 400 pontos de balanço antes do stop oficial
            return {"encerrar": True, "motivo": "STOP DE EMERGÊNCIA (DRAWDOWN)"}

        return {"encerrar": False}

    def limpar_ticket(self, ticket):
        if ticket in self.pico_lucro:
            del self.pico_lucro[ticket]
