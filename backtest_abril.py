import MetaTrader5 as mt5
import pandas as pd
from datetime import datetime
from backtest.engine import BacktestEngine
from backtest.metricas import MetricasBacktest
from core.mt5_connect import MT5Connect

def rodar_backtest_abril(ativo):
    connector = MT5Connect()
    if not connector.conectar(): return

    print(f"\n>>> INICIANDO BACKTEST INSTITUCIONAL: {ativo} (ABRIL/2026) <<<")

    # Baixando os dados disponíveis (limite observado de ~38k candles)
    rates = mt5.copy_rates_from_pos(ativo, mt5.TIMEFRAME_M1, 0, 40000)

    if rates is None or len(rates) == 0:
        print(f"Erro ao baixar dados para {ativo}.")
        return

    df_full = pd.DataFrame(rates)
    df_full['time_dt'] = pd.to_datetime(df_full['time'], unit='s')

    # Filtrando apenas o mês de Abril de 2026 (ano corrente dos dados)
    df = df_full[df_full['time_dt'].dt.month == 4].copy()

    if df.empty:
        print("Não foram encontrados dados para o mês de Abril no histórico carregado.")
        return

    print(f"Dados de Abril carregados: {len(df)} candles de 1 minuto.")
    print(f"Período: {df['time_dt'].min()} até {df['time_dt'].max()}")

    # Engine com as melhorias institucionais
    engine = BacktestEngine(ativo=ativo)
    resultados = engine.executar(df)

    metricas = MetricasBacktest().calcular(resultados)

    print("\n" + "="*50)
    print(f"      RELATÓRIO FINAL ABRIL - {ativo}")
    print("="*50)
    print(f"Total de Operações: {metricas['total_trades']}")
    print(f"Taxa de Acerto:     {metricas['winrate']}%")
    print(f"Lucro/Prejuízo:     {metricas['lucro']} pontos")
    print(f"Payoff (Média):     {metricas['payoff']}")
    print(f"Max Drawdown:       {metricas['drawdown']} pontos")
    print("="*50)

    return metricas

if __name__ == "__main__":
    # Usando o contrato WINM26 que confirmamos ter dados
    rodar_backtest_abril("WINM26")
    mt5.shutdown()
