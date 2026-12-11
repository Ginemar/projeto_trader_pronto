import sys
import os
from datetime import datetime

# Adiciona a raiz do projeto ao path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from scripts.run_backtest_29_05 import backtest_dia

if __name__ == "__main__":
    # Vamos testar um dia de volatilidade em Março/2026
    dia_teste = datetime(2026, 3, 11)
    print(f"Iniciando teste focado para o dia: {dia_teste.strftime('%d/%m/%Y')}")
    backtest_dia(dia_teste)
