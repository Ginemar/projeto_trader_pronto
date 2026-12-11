import MetaTrader5 as mt5
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
import os
import sys

# Adiciona a raiz do projeto ao path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from core.mt5_connect import MT5Connect
from backtest.engine import BacktestEngine
from backtest.metricas import MetricasBacktest

def executar_backtest_semana():
    connector = MT5Connect()
    if not connector.conectar():
        print("Erro ao conectar ao MT5")
        return

    ativo = "WIN$"
    print(f"\n--- INICIANDO BACKTEST SEMANAL (08/06 a 12/06) - {ativo} ---")

    # Período solicitado
    data_inicio = datetime(2026, 6, 8)
    data_fim = datetime(2026, 6, 12)

    resultados_globais = []
    lista_trades_total = []

    # Criamos a engine uma única vez para persistir o aprendizado do Catalisador
    engine = BacktestEngine(ativo="WIN")

    dia_atual = data_inicio
    while dia_atual <= data_fim:
        if dia_atual.weekday() < 5: # Apenas dias úteis
            inicio_dia = datetime(dia_atual.year, dia_atual.month, dia_atual.day, 9, 0)
            fim_dia = datetime(dia_atual.year, dia_atual.month, dia_atual.day, 17, 50)

            print(f"\n[DIA]: {dia_atual.strftime('%d/%m/%Y')}...")
            rates = mt5.copy_rates_range(ativo, mt5.TIMEFRAME_M1, inicio_dia, fim_dia)

            if rates is not None and len(rates) > 100:
                df = pd.DataFrame(rates)
                trades = engine.executar(df)

                if trades:
                    metricas = MetricasBacktest().calcular(trades)
                    resultados_globais.append(metricas)
                    lista_trades_total.extend(trades)
                    print(f"✅ Trades: {metricas['total_trades']} | Lucro: {metricas['lucro']} pts | Winrate: {metricas['winrate']}%")
                else:
                    print("⚠️ Nenhum trade realizado neste dia.")
            else:
                print(f"❌ Sem dados para o dia {dia_atual.strftime('%d/%m/%Y')}")

        dia_atual += timedelta(days=1)

    if lista_trades_total:
        resumo_final = MetricasBacktest().calcular(lista_trades_total)
        print("\n" + "═"*60)
        print(f"📊 RELATÓRIO FINAL DA SEMANA (08/06 - 12/06)")
        print("═"*60)
        print(f"Total de Trades:    {resumo_final['total_trades']}")
        print(f"Winrate Geral:      {resumo_final['winrate']}%")
        print(f"Lucro Acumulado:    {resumo_final['lucro']} pontos")
        print(f"Fator de Lucro:     {resumo_final.get('profit_factor', 'N/A')}")
        print(f"Payoff Médio:       {resumo_final.get('payoff', 'N/A')}")
        print(f"Drawdown Máximo:    {resumo_final['drawdown']} pontos")
        print("═"*60)
    else:
        print("\nNenhum trade foi executado no período selecionado.")

if __name__ == "__main__":
    executar_backtest_semana()
    mt5.shutdown()
