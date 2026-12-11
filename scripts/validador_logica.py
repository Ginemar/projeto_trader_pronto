import MetaTrader5 as mt5
import pandas as pd
from datetime import datetime
import sys
import os

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from core.ativos import ContratoManager
from machine_learning.modelo_ia import TradingIA
from machine_learning.regime_classifier import RegimeClassifier

def validar_dia(data_alvo):
    print(f"--- VALIDANDO LÓGICA IA PARA {data_alvo.strftime('%d/%m/%Y')} ---")
    mt5.initialize()
    ativo = ContratoManager.obter_ativo_atual("WIN")

    inicio = datetime(data_alvo.year, data_alvo.month, data_alvo.day, 9, 0)
    fim = datetime(data_alvo.year, data_alvo.month, data_alvo.day, 17, 30)

    rates = mt5.copy_rates_range(ativo, mt5.TIMEFRAME_M5, inicio, fim)
    if rates is None: return

    df = pd.DataFrame(rates)
    ia = TradingIA()
    regime_ia = RegimeClassifier()

    resultados = []
    for i in range(50, len(df)):
        window = df.iloc[i-50:i+1]
        res_ia = ia.predizer(window)
        regime = regime_ia.detectar_regime(window)

        # No validador, vamos relaxar para ver o que a IA está pensando
        if res_ia['prob'] > 55: # Baixamos de 60 para 55 para ver a tendência
            tempo = pd.to_datetime(window['time'].iloc[-1], unit='s')
            resultados.append({
                "hora": tempo.strftime("%H:%M"),
                "direcao": res_ia.get('voto_final'),
                "prob": res_ia['prob'],
                "consenso": f"{res_ia.get('consenso')}%",
                "regime": regime
            })

    df_res = pd.DataFrame(resultados)
    if not df_res.empty:
        print("\nSinais de Alta Probabilidade detectados pela IA:")
        print(df_res.to_string(index=False))
    else:
        print("\nIA não detectou oportunidades claras com os filtros atuais.")
    mt5.shutdown()

if __name__ == "__main__":
    # Testando um dia de maior volatilidade (15/05/2024)
    validar_dia(datetime(2024, 5, 15))
