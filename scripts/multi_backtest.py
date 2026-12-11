import MetaTrader5 as mt5
import pandas as pd
import numpy as np
from datetime import datetime
import sys
import os
import random

# Adiciona a raiz do projeto ao path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from scripts.run_backtest_29_05 import backtest_dia

def executar_multiplos_backtests(n_dias=3):
    if not mt5.initialize():
        print("Falha ao iniciar MT5")
        return

    # Lista de dias úteis recentes (excluindo fins de semana)
    # Vamos focar em Maio de 2026 (conforme o timeline do seu sistema)
    dias_disponiveis = [
        datetime(2026, 5, 4), datetime(2026, 5, 5), datetime(2026, 5, 6),
        datetime(2026, 5, 7), datetime(2026, 5, 8), datetime(2026, 5, 11),
        datetime(2026, 5, 12), datetime(2026, 5, 13), datetime(2026, 5, 14),
        datetime(2026, 5, 15), datetime(2026, 5, 18), datetime(2026, 5, 19),
        datetime(2026, 5, 20), datetime(2026, 5, 21), datetime(2026, 5, 22),
        datetime(2026, 5, 25), datetime(2026, 5, 26), datetime(2026, 5, 27)
    ]

    dias_sorteados = random.sample(dias_disponiveis, n_dias)

    print(f"DIAS SORTEADOS PARA VALIDAÇÃO: {[d.strftime('%d/%m/%Y') for d in dias_sorteados]}")

    for dia in dias_sorteados:
        print("\n" + "#"*60)
        backtest_dia(dia)
        print("#"*60 + "\n")

    mt5.shutdown()

if __name__ == "__main__":
    executar_multiplos_backtests(3)
