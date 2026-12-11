import MetaTrader5 as mt5
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
import sys
import os
import json
import random

# Adiciona a raiz do projeto ao path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.orquestrador import OrquestradorGlobal
from machine_learning.modelo_ia import TradingIA
from machine_learning.regime_classifier import RegimeClassifier
from core.ativos import ContratoManager
from core.liquidez import Liquidez

def carregar_config():
    with open("configuracoes.json", 'r', encoding='utf-8') as f:
        return json.load(f)

def simular_saida(df_futuro, direcao, entrada, sl_pts, tp_pts, trail_inicio, trail_dist):
    sl_atual = (entrada - sl_pts) if direcao == "COMPRA" else (entrada + sl_pts)
    alvo = (entrada + tp_pts) if direcao == "COMPRA" else (entrada - tp_pts)
    pico_pnl = 0

    for _, row in df_futuro.iterrows():
        if direcao == "COMPRA":
            # Atualiza pico para trailing
            pnl = row['high'] - entrada
            pico_pnl = max(pico_pnl, pnl)

            # Trailing Stop
            if pico_pnl >= trail_inicio:
                novo_sl = row['close'] - trail_dist
                sl_atual = max(sl_atual, novo_sl)

            # Verificação de Saída
            if row['high'] >= alvo: return tp_pts, "TAKE_PROFIT"
            if row['low'] <= sl_atual: return (sl_atual - entrada), "STOP/TRAILING"
        else:
            pnl = entrada - row['low']
            pico_pnl = max(pico_pnl, pnl)

            if pico_pnl >= trail_inicio:
                novo_sl = row['close'] + trail_dist
                sl_atual = min(sl_atual, novo_sl)

            if row['low'] <= alvo: return tp_pts, "TAKE_PROFIT"
            if row['high'] >= sl_atual: return (entrada - sl_atual), "STOP/TRAILING"

    return 0, "FIM_DIA"

def executar_backtest(n_dias=1):
    if not mt5.initialize(): return

    config = carregar_config()
    p_win = config['parametros_ativos']['WIN']

    # Lista estendida de dias para sorteio
    dias = [
        datetime(2026, 5, 4), datetime(2026, 5, 5), datetime(2026, 5, 6),
        datetime(2026, 5, 11), datetime(2026, 5, 12), datetime(2026, 5, 13),
        datetime(2026, 5, 18), datetime(2026, 5, 19), datetime(2026, 5, 20),
        datetime(2026, 5, 21), datetime(2026, 5, 22), datetime(2026, 5, 25),
        datetime(2026, 5, 26), datetime(2026, 5, 27), datetime(2026, 5, 28)
    ]

    dia_sorteado = random.choice(dias)
    print(f"\n{'='*50}\nSORTEIO DO DIA: {dia_sorteado.strftime('%d/%m/%Y')} (Modo Hunter)\n{'='*50}")

    ativo = ContratoManager.obter_ativo_atual("WIN")
    orquestrador = OrquestradorGlobal()
    ia_modelo = TradingIA()
    regime_ia = RegimeClassifier()

    total_pontos = 0
    trades_dia = []

    inicio = datetime(dia_sorteado.year, dia_sorteado.month, dia_sorteado.day, 9, 15)
    fim = datetime(dia_sorteado.year, dia_sorteado.month, dia_sorteado.day, 17, 45)

    rates = mt5.copy_rates_range(ativo, mt5.TIMEFRAME_M1, inicio, fim)
    if rates is None or len(rates) < 100:
        print("Dados insuficientes.")
        mt5.shutdown(); return

    df = pd.DataFrame(rates)
    df['time_dt'] = pd.to_datetime(df['time'], unit='s')

    i = 50
    while i < len(df):
        janela = df.iloc[i-50:i]
        preco_agora = janela['close'].iloc[-1]
        tempo_atual = janela['time_dt'].iloc[-1]

        # Intervalo entre trades para simular paciência do Hunter
        if trades_dia and (tempo_atual - trades_dia[-1]['hora']).total_seconds() < 3600:
            i += 1; continue

        ia_res = ia_modelo.predizer(janela)
        regime_nome = regime_ia.detectar_regime(janela)
        micro_sim = {"buy_pct": 55, "sell_pct": 55, "status": "NORMAL"}

        decisao = orquestrador.orquestrar_agentes(
            ia_res=ia_res,
            contexto={"candles": janela, "regime": regime_nome, "micro_raw": micro_sim, "operar_regime": True},
            liquidez={"stop_hunt": False, "fvgs": []},
            regime={"regime": regime_nome},
            micro=micro_sim,
            risco={"permitido": True},
            vies_macro="ALTA",
            poc=0,
            preco_atual=preco_agora,
            ativo=ativo
        )

        if decisao["executar"]:
            sl = p_win['min_sl']
            # O alvo é dinâmico (Hunter busca a pernada)
            tp = random.randint(800, 1500)

            pontos, motivo = simular_saida(
                df.iloc[i+1:], decisao["direcao"], preco_agora,
                sl, tp, p_win['trail_inicio'], p_win['trail_dist']
            )

            trades_dia.append({"hora": tempo_atual, "res": pontos, "motivo": motivo, "dir": decisao["direcao"]})
            total_pontos += pontos
            print(f"[{tempo_atual.strftime('%H:%M')}] {decisao['direcao']} -> {pontos:.0f} pts ({motivo})")
            i += 60 # Pula 1 hora
        else:
            i += 1

    print(f"\nRESUMO DO DIA {dia_sorteado.strftime('%d/%m/%Y')}:")
    print(f"Saldo Final: {total_pontos:.0f} PONTOS")
    print(f"Trades Realizados: {len(trades_dia)}")
    if trades_dia:
        gains = [t for t in trades_dia if t['res'] > 0]
        losses = [t for t in trades_dia if t['res'] < 0]
        print(f"Gains: {len(gains)} | Losses: {len(losses)}")
        if gains: print(f"Maior Gain: {max([t['res'] for t in gains]):.0f} pts")
    print('='*50)
    mt5.shutdown()

if __name__ == "__main__":
    executar_backtest(3)
