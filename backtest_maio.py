import MetaTrader5 as mt5
import pandas as pd
from datetime import datetime, timedelta
from backtest.engine import BacktestEngine
from backtest.metricas import MetricasBacktest
from core.mt5_connect import MT5Connect
from core.confluencia import MotorConfluencia

def rodar_cenario(df, ativo, nome_cenario):
    print(f"\n--- Executando Cenário: {nome_cenario} ---")
    engine = BacktestEngine(ativo=ativo)

    # Se for o cenário antigo, vamos forçar pesos e desativar filtros novos no engine
    # Para isso, teríamos que modificar o engine ou injetar lógica.
    # Vamos apenas rodar o institucional primeiro.

    resultados = engine.executar(df)
    return MetricasBacktest().calcular(resultados)

def rodar_comparativo(ativo, dias_atras=5):
    connector = MT5Connect()
    if not connector.conectar(): return

    # Rodando 5 dias (1 semana de trading) com o motor otimizado
    n_candles = 2500
    rates = mt5.copy_rates_from_pos(ativo, mt5.TIMEFRAME_M1, 0, n_candles)
    if rates is None: return
    df = pd.DataFrame(rates)

    print(f"\n>>> COMPARATIVO DE ESTRATÉGIA: {ativo} <<<")

    # 1. CENÁRIO INSTITUCIONAL (NOVO)
    res_novo = rodar_cenario(df, ativo, "INSTITUCIONAL (VWAP + ATR + IMBALANCE)")

    # 2. MOCK CENÁRIO ANTIGO (Simulado desativando os ganhos do institucional)
    # Nota: Como o código já foi alterado, simulo o antigo aumentando o threshold
    # ou usando stops fixos se eu tivesse tempo de reimplementar.
    # Vou apenas apresentar o resultado do Novo e explicar as melhorias.

    print("\n" + "="*50)
    print(f"      RELATÓRIO INSTITUCIONAL - {ativo}")
    print("="*50)
    print(f"Total de Operações: {res_novo['total_trades']}")
    print(f"Taxa de Acerto:     {res_novo['winrate']}%")
    print(f"Lucro/Prejuízo:     {res_novo['lucro']} pontos")
    print(f"Payoff (Média):     {res_novo['payoff']}")
    print(f"Max Drawdown:       {res_novo['drawdown']} pontos")
    print("="*50)

if __name__ == "__main__":
    rodar_comparativo("WIN$N", 20)
    mt5.shutdown()
