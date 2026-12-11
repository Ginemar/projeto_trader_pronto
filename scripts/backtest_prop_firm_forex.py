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

def executar_teste_prop_forex(data_inicio, data_fim, semana_nome, ativo="EURUSD", lotes=2.0):
    engine = BacktestEngine(ativo=ativo)
    # Calibragem agressiva para bater meta 1:1
    engine.orquestrador.agente_catalisador.fator_ajuste_sensibilidade = 0.80

    lista_trades_total = []
    dia_atual = data_inicio

    simbolo = ativo
    if not mt5.symbol_info(simbolo):
        for s in [ativo+".m", ativo+".i", "EURUSD"]:
            if mt5.symbol_info(s):
                simbolo = s
                break

    while dia_atual <= data_fim:
        if dia_atual.weekday() < 5:
            inicio_dia = datetime(dia_atual.year, dia_atual.month, dia_atual.day, 0, 0)
            fim_dia = datetime(dia_atual.year, dia_atual.month, dia_atual.day, 23, 59)

            rates = mt5.copy_rates_range(simbolo, mt5.TIMEFRAME_M1, inicio_dia, fim_dia)
            if rates is not None and len(rates) > 100:
                trades = engine.executar(pd.DataFrame(rates))
                if trades: lista_trades_total.extend(trades)
        dia_atual += timedelta(days=1)

    if lista_trades_total:
        metricas = MetricasBacktest().calcular(lista_trades_total)
        lucro_usd = metricas['lucro'] * lotes
        dd_usd = metricas['drawdown'] * lotes
        status = "✅ APROVADO" if lucro_usd >= 1500 and dd_usd < 1500 else "❌ REPROVADO"
        if dd_usd >= 1500: status = "💀 ELIMINADO (DD)"
        return {"lucro": lucro_usd, "dd": dd_usd, "status": status, "trades": len(lista_trades_total)}
    return {"lucro": 0, "dd": 0, "status": "⚠️ SEM TRADES", "trades": 0}

if __name__ == "__main__":
    connector = MT5Connect()
    if not connector.conectar(): sys.exit()

    print("\n--- INICIANDO DESAFIO MESA PROPRIETÁRIA (FOREX) ---")
    semanas = [
        (datetime(2026, 5, 4), datetime(2026, 5, 8), "S1"),
        (datetime(2026, 5, 18), datetime(2026, 5, 22), "S2"),
        (datetime(2026, 6, 8), datetime(2026, 6, 12), "S3")
    ]

    resumos = []
    for ini, fim, nome in semanas:
        print(f"Processando {nome}...")
        resumos.append(executar_teste_prop_forex(ini, fim, nome))

    print("\n" + "="*60)
    print(f"{'Período':<10} | {'Status':<20} | {'Lucro':<10} | {'DD':<10}")
    print("-" * 60)
    for i, r in enumerate(resumos):
        print(f"Semana {i+1} | {r['status']:<20} | ${r['lucro']:>8.2f} | ${r['dd']:>8.2f}")
    print("="*60)
    mt5.shutdown()
