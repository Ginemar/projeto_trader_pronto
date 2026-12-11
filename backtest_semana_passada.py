import MetaTrader5 as mt5
import pandas as pd
from datetime import datetime, timedelta
import sys
import os

# Adiciona o diretório raiz ao path para importar os módulos
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from backtest.engine import BacktestEngine
from backtest.metricas import MetricasBacktest
from core.mt5_connect import MT5Connect

def rodar_backtest_semana(ativo):
    connector = MT5Connect()
    if not connector.conectar():
        print("Erro ao conectar ao MT5")
        return

    # Definir período: Semana solicitada (08/06 a 12/06)
    segunda_alvo = datetime(2026, 6, 8, 9, 0, 0)
    sexta_alvo = datetime(2026, 6, 12, 18, 0, 0)

    print(f"\nIniciando Backtest Personalizado para {ativo}")
    print(f"Periodo: {segunda_alvo.strftime('%d/%m/%Y')} ate {sexta_alvo.strftime('%d/%m/%Y')}")
    print("-" * 45)

    # Buscar dados de 1 minuto
    rates = mt5.copy_rates_range(ativo, mt5.TIMEFRAME_M1, segunda_alvo, sexta_alvo)
    if rates is None or len(rates) == 0:
        print(f"Erro ao baixar dados para {ativo}")
        return

    df = pd.DataFrame(rates)

    # Inicializa engine de backtest
    engine = BacktestEngine(ativo=ativo)

    # Executa o backtest
    resultados = engine.executar(df)

    # Calcula métricas
    if not resultados:
        print(f"Nenhum trade realizado para {ativo} no periodo.")
        return

    metricas = MetricasBacktest().calcular(resultados)

    print("\n" + "="*45)
    print(f"      RESULTADOS SEMANA PASSADA: {ativo}")
    print("="*45)
    print(f"Total de Trades: {metricas['total_trades']}")
    print(f"Winrate:        {metricas['winrate']}%")
    print(f"Lucro Total:    {metricas['lucro']} pontos")
    print(f"Payoff:         {metricas['payoff']}")
    print(f"Max Drawdown:   {metricas['drawdown']} pontos")
    print("="*45)

if __name__ == "__main__":
    # Tenta rodar para WIN e WDO (Contratos contínuos para backtest)
    # Ajuste os nomes dos ativos conforme sua corretora ($N, Z23, etc)
    ativos = ["WIN$N", "WDO$N"]

    for ativo in ativos:
        rodar_backtest_semana(ativo)

    mt5.shutdown()
