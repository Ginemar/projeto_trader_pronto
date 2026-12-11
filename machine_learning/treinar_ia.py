import os
import sys

# Adiciona a raiz do projeto ao path para permitir execuções diretas
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import MetaTrader5 as mt5
import pandas as pd
import numpy as np
from machine_learning.modelo_ia import TradingIA
from core.mt5_connect import MT5Connect
from core.status import Status

def coletar_dados_e_treinar(ativo="WIN$", timeframe=mt5.TIMEFRAME_M1, n_candles=200000):
    connector = MT5Connect()
    if not connector.conectar():
        print("Falha ao conectar para treinamento.")
        return

    print(f"Baixando {n_candles} candles de {ativo}...")
    rates = mt5.copy_rates_from_pos(ativo, timeframe, 0, n_candles)
    if rates is None:
        print("Erro ao obter dados.")
        return

    df = pd.DataFrame(rates)

    prices = df['close'].values
    highs = df['high'].values
    lows = df['low'].values

    # Criar Target Inteligente (Reward based)
    # 1 se atingir Take Profit (ex: 300 pts) antes de Stop Loss (ex: 150 pts)
    # Isso ensina a IA a buscar Payoff, não apenas direção.

    # --- OTIMIZAÇÃO: GERAÇÃO DE TARGETS (Loop Otimizado sem Multiprocessing) ---
    Status.ia_diz("Gerando alvos (Targets) inteligentes (Modo Otimizado)...")

    n = len(prices) - 60
    targets = np.zeros(n, dtype=int)

    for i in range(n):
        p_entrada = prices[i]
        # Parâmetros de TP/SL
        tp_c, sl_c = p_entrada + 300, p_entrada - 150
        tp_v, sl_v = p_entrada - 300, p_entrada + 150

        # Janela de look-ahead (60 candles)
        h_win = highs[i+1 : i+61]
        l_win = lows[i+1 : i+61]

        # Compra: Primeiro evento entre TP e SL
        idx_tp_c = np.where(h_win >= tp_c)[0]
        idx_sl_c = np.where(l_win <= sl_c)[0]
        t_tp_c = idx_tp_c[0] if len(idx_tp_c) > 0 else 999
        t_sl_c = idx_sl_c[0] if len(idx_sl_c) > 0 else 999

        if t_tp_c < t_sl_c and t_tp_c != 999:
            targets[i] = 1
            continue

        # Venda: Primeiro evento entre TP e SL
        idx_tp_v = np.where(l_win <= tp_v)[0]
        idx_sl_v = np.where(h_win >= sl_v)[0]
        t_tp_v = idx_tp_v[0] if len(idx_tp_v) > 0 else 999
        t_sl_v = idx_sl_v[0] if len(idx_sl_v) > 0 else 999

        if t_tp_v < t_sl_v and t_tp_v != 999:
            targets[i] = 2

    # Ajusta o DF para o tamanho dos targets
    df = df.iloc[:n].copy()
    df['target'] = targets

    # --- NOVO: VALIDAÇÃO WALK-FORWARD ---
    from machine_learning.walk_forward import WalkForwardValidator
    validator = WalkForwardValidator(n_windows=3)
    resultado = validator.validar(df)

    oos_score = resultado["score"]

    Status.ia_diz("=======================================")
    Status.ia_diz("📊 RELATÓRIO DE PERFORMANCE (TESTE OOS)")
    Status.ia_diz(f"Saldo Total: {resultado['pontos']} pontos")
    Status.ia_diz(f"Drawdown Máx: {resultado['drawdown']} pontos")
    Status.ia_diz(f"Precisão Média: {round(oos_score*100, 2)}%")
    Status.ia_diz("=======================================")

    # Com Payoff 2:1, 40% de precisão já é lucrativo.
    if oos_score < 0.40:
        Status.ia_diz("❌ REPROVADA: Precisão insuficiente fora da amostra.")
        return

    ia = TradingIA()
    print("Iniciando treinamento da IA Final...")
    ia.treinar(df)

if __name__ == "__main__":
    # Tenta treinar com o ativo contínuo do índice
    coletar_dados_e_treinar("WIN$")
    import MetaTrader5 as mt5
    mt5.shutdown()
