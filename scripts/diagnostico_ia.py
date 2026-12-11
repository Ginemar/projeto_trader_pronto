import MetaTrader5 as mt5
import pandas as pd
import numpy as np
from datetime import datetime
import sys
import os

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from machine_learning.modelo_ia import TradingIA
from core.ativos import ContratoManager

def diagnosticar():
    mt5.initialize()
    ativo = ContratoManager.obter_ativo_atual("WIN")
    rates = mt5.copy_rates_from_pos(ativo, mt5.TIMEFRAME_M5, 0, 100)
    df = pd.DataFrame(rates)

    ia = TradingIA()
    X_raw = ia.preparar_features(df)
    X_last = X_raw.tail(1)
    X_scaled = ia.scaler.transform(X_last)

    print("\n--- DIAGNÓSTICO DE VOTOS DO ENSEMBLE ---")
    for name, model in ia.models.items():
        if model:
            pred = model.predict(X_scaled)[0]
            probs = model.predict_proba(X_scaled)[0]
            print(f"Modelo {name}: Voto {pred} | Probs: Neutro={probs[0]:.2f}, Compra={probs[1]:.2f}, Venda={probs[2]:.2f}")

    mt5.shutdown()

if __name__ == "__main__":
    diagnosticar()
