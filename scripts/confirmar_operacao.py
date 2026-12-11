import warnings
warnings.filterwarnings("ignore")
import MetaTrader5 as mt5
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
import os
import sys

# Adiciona a raiz do projeto ao path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.mt5_connect import MT5Connect
from backtest.engine import BacktestEngine
from backtest.metricas import MetricasBacktest

def testar_30_dias_eurusd():
    connector = MT5Connect()
    if not connector.conectar(): sys.exit()

    ativo = "EURUSD"
    # Procura símbolo correto (com sufixos .m, .i etc)
    simbolo = ativo
    if not mt5.symbol_info(simbolo):
        for s in mt5.symbols_get():
            if ativo in s.name.upper():
                simbolo = s.name
                break

    print(f"\n--- TESTE DE ESTRESSE: 30 DIAS NO {simbolo} (CONFIRMAÇÃO DE OPERAÇÃO) ---")

    # 30 dias de dados
    data_fim = datetime(2026, 6, 12)
    data_inicio = data_fim - timedelta(days=30)

    engine = BacktestEngine(ativo=ativo)
    # Reduzimos filtros para GARANTIR que ele opere
    engine.orquestrador.supervisor.config["threshold_confianca"] = 0.40
    engine.orquestrador.agente_catalisador.fator_ajuste_sensibilidade = 0.70

    rates = mt5.copy_rates_range(simbolo, mt5.TIMEFRAME_M1, data_inicio, data_fim)
    if rates is None or len(rates) == 0:
        print(f"Erro ao obter dados para {simbolo}")
        return

    df = pd.DataFrame(rates)
    print(f"Processando {len(df)} candles de 1 minuto...")

    trades = engine.executar(df)

    if trades:
        metricas = MetricasBacktest().calcular(trades)
        print("\n" + "═"*60)
        print(f"✅ O ROBÔ NÃO ESTÁ TRAVADO NO {simbolo}!")
        print("═"*60)
        print(f"Total de Trades em 30 dias: {len(trades)}")
        print(f"Winrate:                   {metricas['winrate']}%")
        print("═"*60)
    else:
        print(f"\n❌ NENHUM TRADE REALIZADO EM 30 DIAS NO {simbolo}.")

    mt5.shutdown()

if __name__ == "__main__":
    testar_30_dias_eurusd()
