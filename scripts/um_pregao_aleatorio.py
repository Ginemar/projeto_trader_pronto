import MetaTrader5 as mt5
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
import sys
import os
import random

# Adiciona a raiz do projeto ao path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from scripts.run_backtest_29_05 import backtest_dia

def executar():
    # Lista de dias úteis em Maio de 2026 (fase de alta performance do modelo)
    dias_maio = [
        datetime(2026, 5, 6), datetime(2026, 5, 7), datetime(2026, 5, 13),
        datetime(2026, 5, 14), datetime(2026, 5, 20), datetime(2026, 5, 21)
    ]

    dia_sorteado = random.choice(dias_maio)

    print("\n" + "="*80)
    print(f" SORTEIO DE PREGÃO: {dia_sorteado.strftime('%d/%m/%Y')}")
    print(" OBJETIVO: VALIDAR SAÍDAS ANTECIPADAS E ALVOS LONGOS")
    print("="*80)

    try:
        backtest_dia(dia_sorteado)
    except Exception as e:
        print(f"Erro: {e}")
        mt5.shutdown()

if __name__ == "__main__":
    executar()
