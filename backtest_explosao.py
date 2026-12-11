import MetaTrader5 as mt5
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from backtest.engine import BacktestEngine
from backtest.metricas import MetricasBacktest
from core.mt5_connect import MT5Connect

def rodar_backtest_explosao(ativo="WIN$N", num_candles=1000):
    connector = MT5Connect()
    if not connector.conectar():
        print("Falha ao conectar ao MT5 para obter dados.")
        return

    print(f"\n>>> INICIANDO BACKTEST: FOCO EM ESTICADAS (EXPLOSÃO DE MOLA) <<<")
    print(f"Ativo: {ativo} | Período: Últimos {num_candles} candles (M1)")

    # 1. Obtém dados reais do MT5
    rates = mt5.copy_rates_from_pos(ativo, mt5.TIMEFRAME_M1, 0, num_candles)
    if rates is None:
        print("Erro ao obter dados do MT5.")
        return

    df = pd.DataFrame(rates)

    # 2. Inicializa o Engine
    engine = BacktestEngine(ativo=ativo)

    # 3. Executa o Backtest
    print("Processando inteligência dos agentes (Aguarde, pode levar alguns minutos)...")
    # Reduzimos o número de candles para o teste ser mais rápido no terminal
    resultados = engine.executar(df)

    # 4. Calcula Métricas
    if not resultados:
        print("\n[AVISO] Nenhum trade executado com os filtros atuais nos últimos candles.")
        return

    metricas = MetricasBacktest().calcular(resultados)

    # 5. Relatório Detalhado
    print("\n" + "="*60)
    print(f"      RELATÓRIO DE PERFORMANCE - ESTRATÉGIA EXPLOSÃO")
    print("="*60)
    print(f"Total de Operações: {metricas['total_trades']}")
    print(f"Taxa de Acerto:     {metricas['winrate']}%")
    print(f"Lucro Total:        {metricas['lucro']} pontos")
    print(f"Payoff (Média):     {metricas['payoff']}")
    print(f"Max Drawdown:       {metricas['drawdown']} pontos")

    wins = len([r for r in resultados if r['resultado'] == "WIN"])
    losses = len([r for r in resultados if r['resultado'] == "LOSS"])
    times = len([r for r in resultados if r['resultado'] == "TIME_EXIT"])

    print("-" * 30)
    print(f"Wins: {wins} | Losses: {losses} | Saída por Tempo: {times}")

    if metricas['lucro'] > 0:
        print("\n✅ CONCLUSÃO: A estratégia de esticada pós-compressão foi LUCRATIVA.")
    else:
        print("\n❌ CONCLUSÃO: A estratégia precisa de ajustes nos filtros de exaustão.")
    print("="*60)

if __name__ == "__main__":
    # Rodar para o WIN com 1000 candles para ser mais rápido
    rodar_backtest_explosao("WIN$N", 1000)
    mt5.shutdown()
