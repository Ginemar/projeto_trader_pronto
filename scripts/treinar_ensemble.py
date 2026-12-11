import MetaTrader5 as mt5
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
import sys
import os

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from machine_learning.modelo_ia import TradingIA
from core.ativos import ContratoManager

def treinar():
    print("Iniciando treinamento do novo Ensemble de Modelos...")
    mt5.initialize()
    ativo = ContratoManager.obter_ativo_atual("WIN")

    # Baixa 30 dias de dados M5
    rates = mt5.copy_rates_from_pos(ativo, mt5.TIMEFRAME_M5, 0, 5000)
    df = pd.DataFrame(rates)

    # Cria a coluna target (PROFISSIONAL - Movimentos de 300 pts)
    df['next_max'] = df['high'].rolling(40).max().shift(-40)
    df['next_min'] = df['low'].rolling(40).min().shift(-40)

    df['target'] = 0
    # Se subir mais que 300 pontos
    df.loc[df['next_max'] > df['close'] + 300, 'target'] = 1
    # Se cair mais que 300 pontos
    df.loc[df['next_min'] < df['close'] - 300, 'target'] = 2

    ia = TradingIA()
    ia.treinar(df.dropna())

    print("Treinamento concluído. Modelos salvos.")
    mt5.shutdown()

if __name__ == "__main__":
    treinar()
