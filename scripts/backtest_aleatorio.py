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

def obter_pregoes_aleatorios(n_dias=5, meses_atras=3):
    """Gera uma lista de datas de pregões aleatórios nos últimos meses"""
    fim = datetime.now()
    inicio = fim - timedelta(days=meses_atras * 30)

    dias_uteis = []
    atual = inicio
    while atual <= fim:
        # 0=Segunda, 4=Sexta
        if atual.weekday() < 5:
            dias_uteis.append(atual)
        atual += timedelta(days=1)

    # Filtra dias que possivelmente não têm dados (futuro ou hoje cedo)
    dias_uteis = [d for d in dias_uteis if d < datetime.now() - timedelta(days=1)]

    if len(dias_uteis) < n_dias:
        return dias_uteis

    return random.sample(dias_uteis, n_dias)

def executar():
    print("--- INICIANDO VALIDAÇÃO ALEATÓRIA DO HUNTER ---")

    # Sorteia 5 dias aleatórios dos últimos 6 meses
    pregoes = obter_pregoes_aleatorios(n_dias=5, meses_atras=6)
    pregoes.sort() # Ordena por data para facilitar leitura

    print(f"Dias selecionados: {[d.strftime('%d/%m/%Y') for d in pregoes]}")

    for dia in pregoes:
        print("\n" + "="*80)
        print(f" EXECUTANDO BACKTEST: {dia.strftime('%d/%m/%Y')}")
        print("="*80)
        try:
            backtest_dia(dia)
        except Exception as e:
            print(f"Erro ao processar dia {dia.strftime('%d/%m/%Y')}: {e}")
            mt5.shutdown() # Garante limpeza em caso de erro individual

    print("\nPROCESSO DE VALIDAÇÃO CONCLUÍDO.")

if __name__ == "__main__":
    executar()
