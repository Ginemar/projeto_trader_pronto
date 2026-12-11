import MetaTrader5 as mt5
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
import os
import sys

# Importamos os agentes reais para fidelidade máxima
from core.regime_mercado import RegimeMercado
from core.macro_analisador import MacroAnalisador
from agentes.agente_contexto import AgenteContexto
from agentes.coordenador import CoordenadorGeral
from machine_learning.modelo_ia import TradingIA

class BacktestFiel:
    def __init__(self):
        print("Iniciando Motores para Backtest Fiel...")
        self.ia = TradingIA()
        self.regime = RegimeMercado()
        self.macro = MacroAnalisador()
        self.contexto = AgenteContexto()
        self.coordenador = CoordenadorGeral()

    def rodar_mes(self, ano=2024, mes=5):
        if not mt5.initialize():
            return "Erro MT5"

        ativo = "WIN$" # Série contínua para backtest
        inicio = datetime(ano, mes, 1)
        if mes == 12: fim = datetime(ano + 1, 1, 1)
        else: fim = datetime(ano, mes + 1, 1)

        # Coleta dados do mês
        rates = mt5.copy_rates_range(ativo, mt5.TIMEFRAME_M1, inicio, fim)
        if rates is None: return "Sem dados"

        df_full = pd.DataFrame(rates)
        df_full['time'] = pd.to_datetime(df_full['time'], unit='s')

        dias = df_full['time'].dt.date.unique()
        resultados = []

        print(f"Analisando {len(dias)} pregões em {mes}/{ano}...")

        for dia in dias:
            df_dia = df_full[df_full['time'].dt.date == dia].reset_index(drop=True)
            if len(df_dia) < 100: continue

            operou_hoje = False
            pnl_dia = 0

            # Simulamos o loop do Cerebro
            for i in range(60, len(df_dia) - 1):
                if operou_hoje: break

                candle_atual = df_dia.iloc[i]
                # Filtro de horário (Igual ao robô real: 09:15 às 11:30 para o tiro principal)
                if not (9 <= candle_atual['time'].hour <= 11): continue
                if candle_atual['time'].hour == 9 and candle_atual['time'].minute < 15: continue

                # Prepara dados para os agentes
                df_hist = df_dia.iloc[:i+1]

                # 1. Macro (Tendência do Dia)
                vies_macro = self.macro.obter_vies_macro(ativo) # No backtest ele olha o histórico disponível

                # 2. IA
                ia_res = self.ia.predizer(df_hist)

                # 3. Contexto (MTF e Pernada)
                # Simplificamos o MTF no backtest usando o histórico do M1
                contexto_res = self.contexto.analisar(df_hist)

                # 4. Decisão do Coordenador (Sem Tape no backtest histórico, mas com pesos reais)
                # Simulamos um Tape neutro para ver se a tendência e IA carregam
                tape_fake = {"sinal": "NEUTRO", "confianca": 0.5}

                decisao = self.coordenador.decidir(
                    ia_data=ia_res,
                    mercado_data={"sinal": vies_macro, "confianca": 0.8},
                    contexto_data=contexto_res,
                    risco_permitido=True,
                    preco_atual=candle_atual['close'],
                    tape_data=tape_fake
                )

                # Lógica de Gatilho do Cerebro (A que acabamos de refatorar)
                prob = ia_res.get('prob', 0)
                score = decisao.get('score', 0)

                deve_atirar = False
                if decisao["executar"]:
                    if prob >= 40: deve_atirar = True
                    elif score >= 0.75: deve_atirar = True

                if deve_atirar:
                    direcao = decisao["direcao"]
                    preco_entrada = candle_atual['close']

                    # Gestão de Trade (Alvo 550, Stop 300 - conforme refatorado)
                    alvo = 550
                    stop = 300
                    trailing_inicio = 400
                    trailing_dist = 300
                    be_gatilho = 150

                    max_pnl = 0
                    pnl_trade = -stop
                    protegido_be = False

                    # Segue o trade até o fim do dia
                    for j in range(i + 1, len(df_dia)):
                        c_j = df_dia.iloc[j]
                        if direcao == "COMPRA":
                            pnl_atual = c_j['high'] - preco_entrada
                            drawdown = c_j['low'] - preco_entrada
                        else:
                            pnl_atual = preco_entrada - c_j['low']
                            drawdown = preco_entrada - c_j['high']

                        max_pnl = max(max_pnl, pnl_atual)

                        # Alvo
                        if pnl_atual >= alvo:
                            pnl_trade = alvo; break

                        # Stop Inicial
                        if drawdown <= -stop and not protegido_be:
                            pnl_trade = -stop; break

                        # Break Even
                        if pnl_atual >= be_gatilho:
                            protegido_be = True

                        if protegido_be and drawdown <= 10: # Offset de 10 pts
                            pnl_trade = 10; break

                        # No fim do dia encerra
                        if j == len(df_dia) - 1:
                            pnl_trade = pnl_atual

                    resultados.append({
                        "data": dia,
                        "hora": candle_atual['time'].strftime('%H:%M'),
                        "tipo": direcao,
                        "pnl": pnl_trade,
                        "max_pico": max_pnl
                    })
                    operou_hoje = True
                    print(f"[{dia}] Trade {direcao} às {candle_atual['time'].strftime('%H:%M')} | Resultado: {pnl_trade} pts (Pico: {max_pnl})")

        mt5.shutdown()
        return resultados

if __name__ == "__main__":
    backtest = BacktestFiel()
    res = backtest.rodar_mes(2024, 5) # Maio de 2024

    if isinstance(res, list):
        df_res = pd.DataFrame(res)
        total_pts = df_res['pnl'].sum()
        winrate = (len(df_res[df_res['pnl'] > 0]) / len(df_res)) * 100
        print("\n" + "="*50)
        print(f"RESULTADO BACKTEST FIEL - MAIO/2024")
        print(f"Total de Pontos: {total_pts}")
        print(f"Taxa de Acerto: {winrate:.1f}%")
        print(f"Total de Trades: {len(df_res)}")
        print(f"Média por Trade: {total_pts/len(df_res):.1f} pts")
        print("="*50)
