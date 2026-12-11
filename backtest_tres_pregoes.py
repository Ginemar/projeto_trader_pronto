import MetaTrader5 as mt5
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
import os
import sys

# Adiciona a raiz do projeto ao path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from core.mt5_connect import MT5Connect
from backtest.engine import BacktestEngine
from backtest.metricas import MetricasBacktest
from core.confluencia import MotorConfluencia

def avaliar_win_pro(self, ia_res, contexto, liquidez, regime, micro, risco, vies_macro="NEUTRO", poc=None, preco_atual=0):
    # Lógica simplificada para backtest focada na nova IA e Sentinela
    if not risco['permitido']: return {"executar": False, "direcao": "NEUTRO", "score": 0}

    score_ia = (ia_res.get('prob', 50) / 100)
    score_sentinela = ia_res.get('confianca_sentinela', 1.0) # Confiança do Sentinela

    # Se o sentinela estiver muito preocupado (confiança baixa), filtramos
    if score_sentinela < 0.4:
        return {"executar": False, "direcao": "NEUTRO", "score": 0}

    direcao = ia_res.get('sinal', 'NEUTRO')
    if direcao == "NEUTRO": return {"executar": False, "direcao": "NEUTRO", "score": 0}

    # Score final ponderado
    score_final = (score_ia * 0.7) + (score_sentinela * 0.3)

    return {"executar": score_final >= 0.6, "direcao": direcao, "score": round(score_final, 3)}

def executar_backtest_aleatorio(n_pregoes=3):
    connector = MT5Connect()
    if not connector.conectar():
        print("Erro ao conectar ao MT5")
        return

    # Substitui a função de avaliação do motor
    # Nota: O engine do backtest chama MotorConfluencia.avaliar internamente
    MotorConfluencia.avaliar = avaliar_win_pro

    ativo = "WIN$"
    print(f"\n--- INICIANDO BACKTEST EM {n_pregoes} PREGÕES ALEATÓRIOS ({ativo}) ---")

    resultados_globais = []

    # Gerar datas aleatórias nos últimos 30 dias (evitando fins de semana)
    dias_validos = []
    curr = datetime.now() - timedelta(days=1)
    while len(dias_validos) < n_pregoes * 2: # Pega mais para filtrar FDS
        if curr.weekday() < 5: # Segunda a Sexta
            dias_validos.append(curr)
        curr -= timedelta(days=1)

    selected_days = np.random.choice(dias_validos, n_pregoes, replace=False)

    for dia in selected_days:
        inicio = datetime(dia.year, dia.month, dia.day, 9, 0)
        fim = datetime(dia.year, dia.month, dia.day, 17, 50)

        print(f"\n📅 Testando dia: {dia.strftime('%d/%m/%Y')}...")
        rates = mt5.copy_rates_range(ativo, mt5.TIMEFRAME_M1, inicio, fim)

        if rates is None or len(rates) < 100:
            print(f"Dados insuficientes para o dia {dia.strftime('%d/%m/%Y')}")
            continue

        df = pd.DataFrame(rates)
        engine = BacktestEngine(ativo="WIN")
        trades = engine.executar(df)

        if not trades:
            print("Nenhum trade realizado neste dia.")
            continue

        metricas = MetricasBacktest().calcular(trades)
        resultados_globais.append(metricas)

        print(f"✅ Trades: {metricas['total_trades']} | Winrate: {metricas['winrate']}% | Lucro: {metricas['lucro']} pts")

    if resultados_globais:
        print("\n" + "═"*50)
        print("📊 RESUMO FINAL DOS 3 PREGÕES")
        print("═"*50)
        avg_winrate = np.mean([m['winrate'] for m in resultados_globais])
        total_pts = sum([m['lucro'] for m in resultados_globais])
        print(f"Winrate Médio: {avg_winrate:.2f}%")
        print(f"Lucro Acumulado: {total_pts} pontos")
        print("═"*50)
    else:
        print("\nNenhum resultado gerado.")

if __name__ == "__main__":
    executar_backtest_aleatorio()
    mt5.shutdown()
