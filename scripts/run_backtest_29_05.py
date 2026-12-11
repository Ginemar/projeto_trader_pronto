import MetaTrader5 as mt5
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
import sys
import os
import json

# Adiciona a raiz do projeto ao path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.orquestrador import OrquestradorGlobal
from core.regime_mercado import RegimeMercado
from core.liquidez import Liquidez
from core.microestrutura import Microestrutura
from machine_learning.modelo_ia import TradingIA
from core.status import Status
from core.ativos import ContratoManager
from core.risk_manager import RiskManager
from machine_learning.regime_classifier import RegimeClassifier

def backtest_dia(data_alvo, ativo_base="WIN"):
    print(f"--- INICIANDO BACKTEST HUNTER INSTITUCIONAL PARA {data_alvo.strftime('%d/%m/%Y')} ---")

    if not mt5.initialize():
        print("Falha ao iniciar MT5")
        return

    ativo = ContratoManager.obter_ativo_atual(ativo_base)

    inicio = datetime(data_alvo.year, data_alvo.month, data_alvo.day, 9, 0)
    fim = datetime(data_alvo.year, data_alvo.month, data_alvo.day, 18, 0)

    rates = mt5.copy_rates_range(ativo, mt5.TIMEFRAME_M1, inicio, fim)
    if rates is None or len(rates) == 0:
        print(f"Sem dados para {ativo}")
        mt5.shutdown(); return

    df_completo = pd.DataFrame(rates)
    df_completo['time_dt'] = pd.to_datetime(df_completo['time'], unit='s')

    orquestrador = OrquestradorGlobal()
    regime_ia = RegimeClassifier()
    ia_modelo = TradingIA()

    trades = []

    for i in range(100, len(df_completo)):
        df_atual = df_completo.iloc[:i+1]
        df_window = df_atual.tail(100)
        preco_agora = df_window['close'].iloc[-1]

        regime_nome = regime_ia.detectar_regime(df_window)
        regime_config = regime_ia.obter_config_por_regime(regime_nome)

        if regime_config.get("bloquear"): continue

        ia_res = ia_modelo.predizer(df_window)

        contexto_completo = {
            "candles": df_window, "regime": regime_nome, "operar_regime": True,
            "stop_hunt": False, "zona_pd": "EQUILIBRIUM"
        }

        decisao = orquestrador.orquestrar_agentes(
            ia_res=ia_res, contexto=contexto_completo, liquidez={"stop_hunt": False, "fvgs": []},
            regime={"regime": regime_nome}, micro={"status": "NEUTRO", "buy_vol": 0, "sell_vol": 0},
            risco={"permitido": True}, vies_macro="NEUTRO", poc=0, preco_atual=preco_agora, ativo=ativo
        )

        if decisao["executar"]:
            hora_trade = df_window['time_dt'].iloc[-1]
            if trades and (hora_trade - trades[-1]['hora_entrada']).total_seconds() < 7200: continue

            # CONFIGURAÇÃO MEGA HUNTER
            atr = df_window['close'].diff().abs().rolling(14).mean().iloc[-1]
            mult_sl = regime_config.get("sl_mult", 4.0)
            mult_tp = regime_config.get("tp_mult", 20.0)

            # Força parâmetros longos
            sl_pts = max(400, round(atr * mult_sl, 0))
            tp_pts = min(1200, round(sl_pts * (mult_tp / mult_sl), 0))

            resultado = simular_saida_trailing(df_completo.iloc[i+1:], decisao["direcao"], preco_agora, sl_pts, tp_pts, regime_config)

            trades.append({
                "hora_entrada": hora_trade, "direcao": decisao["direcao"],
                "score": decisao["score"], "resultado": resultado['lucro'],
                "motivo": resultado['motivo']
            })
            print(f"[{hora_trade}] ENTRADA {decisao['direcao']} | SL: {sl_pts} TP: {tp_pts} | Res: {resultado['lucro']} ({resultado['motivo']})")

    exibir_relatorio(trades)
    mt5.shutdown()

def simular_saida_trailing(df_futuro, direcao, entrada, sl_pts, tp_pts, config):
    trail_dist = config.get("trail_dist", 200)
    trail_inicio = config.get("trail_inicio", 300)

    sl_atual = (entrada - sl_pts) if direcao == "COMPRA" else (entrada + sl_pts)
    alvo = (entrada + tp_pts) if direcao == "COMPRA" else (entrada - tp_pts)
    pico_pnl = 0

    for _, row in df_futuro.iterrows():
        if direcao == "COMPRA":
            pnl = row['high'] - entrada
            pico_pnl = max(pico_pnl, pnl)

            if pico_pnl >= trail_inicio:
                novo_sl = row['close'] - trail_dist
                sl_atual = max(sl_atual, novo_sl)

            if row['high'] >= alvo: return {"lucro": tp_pts, "motivo": "ALVO_1000"}
            if row['low'] <= sl_atual: return {"lucro": sl_atual - entrada, "motivo": "TRAILING/STOP"}
        else:
            pnl = entrada - row['low']
            pico_pnl = max(pico_pnl, pnl)

            if pico_pnl >= trail_inicio:
                novo_sl = row['close'] + trail_dist
                sl_atual = min(sl_atual, novo_sl)

            if row['low'] <= alvo: return {"lucro": tp_pts, "motivo": "ALVO_1000"}
            if row['high'] >= sl_atual: return {"lucro": entrada - sl_atual, "motivo": "TRAILING/STOP"}

    return {"lucro": 0, "motivo": "FIM_DIA"}

def exibir_relatorio(trades):
    print("\n" + "="*40 + "\nRELATÓRIO HUNTER PROFISSIONAL\n" + "="*40)
    if not trades: print("Nenhum trade."); return
    df = pd.DataFrame(trades)
    print(f"Trades: {len(df)} | Winrate: {(len(df[df['resultado']>0])/len(df))*100:.2f}%")
    print(f"Total: {df['resultado'].sum():.2f} pts | Média/Trade: {df['resultado'].mean():.2f}")
    print("="*40)

if __name__ == "__main__":
    backtest_dia(datetime(2026, 5, 22)) # Testa o dia de tendência clara
