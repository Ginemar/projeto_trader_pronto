import MetaTrader5 as mt5
import pandas as pd
from datetime import datetime, timedelta
import random
import os
import json

from core.backtest_manager import BacktestManager

def run_backtests():
    if not mt5.initialize():
        print("Erro ao iniciar MT5")
        return

    manager = BacktestManager()
    ativo_backtest = "WIN$"

    hoje_sistema = datetime(2026, 6, 17)
    datas_testadas = []
    tentativas = 0

    print(f"--- INICIANDO BACKTEST EM 3 PREGÕES ALEATÓRIOS ({ativo_backtest}) ---")

    while len(datas_testadas) < 3 and tentativas < 100:
        tentativas += 1
        dias_atras = random.randint(1, 60)
        data_inicio = hoje_sistema - timedelta(days=dias_atras)

        if data_inicio.weekday() >= 5: continue

        data_str = data_inicio.strftime('%Y-%m-%d')
        # Para o BacktestManager pegar o dia todo, o fim deve ser o dia seguinte 00:00
        data_fim_obj = data_inicio + timedelta(days=1)
        data_fim_str = data_fim_obj.strftime('%Y-%m-%d')

        if data_str in [d[0] for d in datas_testadas]: continue

        inicio_dia = data_inicio.replace(hour=9, minute=0, second=0)
        fim_dia = data_inicio.replace(hour=18, minute=0, second=0)

        rates = mt5.copy_rates_range(ativo_backtest, mt5.TIMEFRAME_M1, inicio_dia, fim_dia)

        if rates is not None and len(rates) > 200:
            datas_testadas.append((data_str, data_fim_str))

    if not datas_testadas:
        print("Não foi possível encontrar dias com dados.")
        mt5.shutdown()
        return

    total_pontos = 0
    trades_totais = 0
    vitorias = 0

    for d_inicio, d_fim in datas_testadas:
        print(f"\n>> Simulando pregão: {d_inicio}")
        res = manager.executar_simulacao(ativo_backtest, inicio_str=d_inicio, fim_str=d_fim)

        if "error" in res:
            print(f"Erro no dia {d_inicio}: {res['error']}")
            continue

        dia_pontos = sum(t['pnl'] for t in manager.results)
        dia_trades = len(manager.results)
        dia_vitorias = sum(1 for t in manager.results if t['pnl'] > 0)

        total_pontos += dia_pontos
        trades_totais += dia_trades
        vitorias += dia_vitorias

        print(f"Resultado {d_inicio}: {dia_pontos:.0f} pts | Trades: {dia_trades} | Winrate: {(dia_vitorias/dia_trades*100 if dia_trades > 0 else 0):.1f}%")
        for t in manager.results:
            print(f"  [{t['data']}] {t['tipo']} | Prob: {t['prob']} | PnL: {t['pnl']} pts")

    print("\n" + "="*50)
    print("CONSOLIDADO DOS 3 PREGÕES ALEATÓRIOS")
    print(f"Total acumulado: {total_pontos:.0f} pontos")
    print(f"Total de operações: {trades_totais}")
    if trades_totais > 0:
        print(f"Taxa de acerto (Winrate): {(vitorias/trades_totais*100):.1f}%")
    print(f"Média de pontos por pregão: {total_pontos/len(datas_testadas):.1f}")
    print("="*50)

    mt5.shutdown()

if __name__ == "__main__":
    run_backtests()
