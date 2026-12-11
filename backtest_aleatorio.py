import MetaTrader5 as mt5
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
import random
from agentes.agente_sentinela import AgenteSentinela
from backtest.engine import BacktestEngine
from backtest.metricas import MetricasBacktest
from core.mt5_connect import MT5Connect

# SCRIPT DE ALTA PERFORMANCE - ESTRATÉGIA EXPLOSÃO 2.0
# Focado em Payoff Longo (1:4) e Cooldown Reduzido

def obter_dias_disponiveis(ativo, n_dias=30):
    rates = mt5.copy_rates_from_pos(ativo, mt5.TIMEFRAME_D1, 0, n_dias)
    if rates is None: return []
    hoje = datetime.now().date()
    return [datetime.fromtimestamp(r['time']).date() for r in rates if datetime.fromtimestamp(r['time']).date() < hoje]

def simular_trade_com_trailing(df, index_entrada, direcao, sl_pts, tp_pts):
    preco_entrada = df['close'].iloc[index_entrada]
    stop_atual = (preco_entrada - sl_pts) if direcao == "COMPRA" else (preco_entrada + sl_pts)
    alvo_final = (preco_entrada + tp_pts) if direcao == "COMPRA" else (preco_entrada - tp_pts)

    lucro_maximo_alcancado = 0

    for j in range(index_entrada + 1, min(index_entrada + 180, len(df))): # Janela maior (3h)
        high = df['high'].iloc[j]
        low = df['low'].iloc[j]
        close = df['close'].iloc[j]

        if direcao == "COMPRA":
            lucro_atual = high - preco_entrada
            # Break-even: Se andar 1x o stop, move stop para entrada
            if lucro_atual > sl_pts and stop_atual < preco_entrada:
                stop_atual = preco_entrada

            # Trailing: Se andar 2x o stop, trava 1x de lucro
            if lucro_atual > sl_pts * 2 and stop_atual < preco_entrada + (sl_pts * 0.5):
                stop_atual = preco_entrada + (sl_pts * 0.5)

            if low <= stop_atual:
                return {"lucro": stop_atual - preco_entrada, "resultado": "WIN" if stop_atual > preco_entrada else "LOSS"}
            if high >= alvo_final:
                return {"lucro": tp_pts, "resultado": "WIN"}
        else:
            lucro_atual = preco_entrada - low
            if lucro_atual > sl_pts and stop_atual > preco_entrada:
                stop_atual = preco_entrada

            if lucro_atual > sl_pts * 2 and stop_atual > preco_entrada - (sl_pts * 0.5):
                stop_atual = preco_entrada - (sl_pts * 0.5)

            if high >= stop_atual:
                return {"lucro": preco_entrada - stop_atual, "resultado": "WIN" if stop_atual < preco_entrada else "LOSS"}
            if low <= alvo_final:
                return {"lucro": tp_pts, "resultado": "WIN"}

    # Saída por tempo
    fim = df['close'].iloc[min(index_entrada + 179, len(df)-1)]
    lucro = (fim - preco_entrada) if direcao == "COMPRA" else (preco_entrada - fim)
    return {"lucro": lucro, "resultado": "TIME_EXIT"}

def rodar_teste_dia(engine, ativo, dia):
    inicio = datetime(dia.year, dia.month, dia.day, 9, 0)
    fim = datetime(dia.year, dia.month, dia.day, 17, 55)
    rates = mt5.copy_rates_range(ativo, mt5.TIMEFRAME_M1, inicio, fim)
    if rates is None or len(rates) < 100: return None

    df = pd.DataFrame(rates)
    sentinela = AgenteSentinela()
    resultados = []
    i = 100
    while i < len(df) - 50:
        df_slice = df.iloc[max(0, i-200) : i+1].copy()
        regime = engine.regime_analisador.detectar(df_slice)

        # Simulação VWAP rápida
        df_dia = df[(df.index <= i)].copy()
        df_dia['tp'] = (df_dia['high'] + df_dia['low'] + df_dia['close']) / 3
        vwap_val = (df_dia['tp'] * df_dia['tick_volume']).sum() / df_dia['tick_volume'].sum()
        vwap_data = {"vwap": vwap_val}

        # Filtro de Volume e Corpo Calibrado
        c = df_slice.iloc[-1]
        vol_medio = df_slice['tick_volume'].tail(20).mean()
        corpos_medios = abs(df_slice['close'] - df_slice['open']).tail(20).mean()

        explosao = (abs(c['close'] - c['open']) > corpos_medios * 1.4) and (c['tick_volume'] > vol_medio * 1.35)

        if explosao:
            direcao = "COMPRA" if c['close'] > c['open'] else "VENDA"

            # 1. AGENTE SENTINELA (Desativado filtro de entrada - monitora apenas saída agora)
            ia_res = engine.ia.predizer(df_slice)
            prob = ia_res.get('prob', 50)

            # Só entra se a IA apoiar ou for neutra (não contra)
            if (direcao == "COMPRA" and prob > 45) or (direcao == "VENDA" and prob < 55):
                atr = engine.regime_analisador.calcular_atr(df_slice)
                sl = max(130, round(atr * 2.5, 0)) # Stop mais técnico
                tp = round(sl * 4.0, 0) # ALVO LONGO (PAYOFF 1:4)

                res_trade = simular_trade_com_trailing(df, i, direcao, sl, tp)
                resultados.append(res_trade)
                i += 25 # COOLDOWN REDUZIDO (25 min)
            else:
                i += 1
        else:
            i += 1

    if not resultados: return None
    metricas = MetricasBacktest().calcular(resultados)
    metricas['wins'] = len([r for r in resultados if r['resultado'] == "WIN"])
    metricas['losses'] = len([r for r in resultados if r['resultado'] == "LOSS"])
    return metricas

def main():
    connector = MT5Connect()
    if not connector.conectar(): return
    ativo = "WIN$N"
    dias = obter_dias_disponiveis(ativo)
    sorteados = random.sample(dias, 3)
    engine = BacktestEngine(ativo=ativo)

    print("\n" + "="*80)
    print(f"      RESULTADO FINAL - ALTA PERFORMANCE (PAYOFF 1:4 + TRAILING)")
    print("="*80)
    total_pts = 0
    for dia in sorteados:
        res = rodar_teste_dia(engine, ativo, dia)
        if res:
            print(f"DATA: {dia} | Trades: {res['total_trades']} | Lucro: {res['lucro']} pts | WinRate: {res['winrate']}%")
            print(f"      Acertos: {res['wins']} | Erros: {res['losses']} | Payoff: {res['payoff']}")
            print("-" * 80)
            total_pts += res['lucro']
    print(f"SALDO ACUMULADO NOS 3 DIAS: {total_pts} PONTOS")
    print("="*80)
    mt5.shutdown()

if __name__ == "__main__":
    main()
