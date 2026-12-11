import MetaTrader5 as mt5
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
import sys
import os
import random

# Adiciona a raiz do projeto ao path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.orquestrador import OrquestradorGlobal
from core.regime_mercado import RegimeMercado
from core.liquidez import Liquidez
from core.microestrutura import Microestrutura
from machine_learning.modelo_ia import TradingIA
from machine_learning.regime_classifier import RegimeClassifier
from core.ativos import ContratoManager

def executar_teste_aleatorio():
    if not mt5.initialize():
        print("Erro ao iniciar MT5")
        return

    # Escolhe um dia aleatório dos últimos 10 dias úteis (para garantir que temos ticks)
    dias_atras = random.randint(1, 10)
    data_alvo = datetime.now() - timedelta(days=dias_atras)

    # Ajusta para não ser fim de semana
    if data_alvo.weekday() >= 5:
        data_alvo -= timedelta(days=2)

    print(f"=== INICIANDO TESTE INSTITUCIONAL (ESTRESSE 65%) - DIA: {data_alvo.strftime('%d/%m/%Y')} ===")

    ativo = ContratoManager.obter_ativo_atual("WIN")
    inicio = datetime(data_alvo.year, data_alvo.month, data_alvo.day, 9, 30)
    fim = datetime(data_alvo.year, data_alvo.month, data_alvo.day, 17, 0)

    # Pegamos os candles
    rates = mt5.copy_rates_range(ativo, mt5.TIMEFRAME_M1, inicio, fim)
    if rates is None or len(rates) < 100:
        print(f"Dados insuficientes para {data_alvo.strftime('%Y-%m-%d')}")
        mt5.shutdown(); return

    df = pd.DataFrame(rates)
    df['time_dt'] = pd.to_datetime(df['time'], unit='s')

    # Inicializa Motores
    orquestrador = OrquestradorGlobal()
    regime_ia = RegimeClassifier()
    ia_modelo = TradingIA()
    micro_engine = Microestrutura()
    liquidez_engine = Liquidez()

    resultados = []

    # Simulação minuto a minuto
    for i in range(50, len(df)):
        janela = df.iloc[i-50:i]
        tempo_atual = janela['time_dt'].iloc[-1]
        preco_agora = janela['close'].iloc[-1]

        # 1. Regime
        regime_nome = regime_ia.detectar_regime(janela)

        # 2. IA Predição
        ia_res = ia_modelo.predizer(janela)

        # 3. Microestrutura Real (Tenta pegar os ticks daquele minuto)
        t_inicio = int(janela['time'].iloc[-1]) - 300 # 5 min
        t_fim = int(janela['time'].iloc[-1])
        ticks = mt5.copy_ticks_range(ativo, t_inicio, t_fim, mt5.COPY_TICKS_ALL)

        # Simulamos o fluxo de agressão
        micro_status = {"status": "NEUTRO", "buy_pct": 50, "sell_pct": 50}
        if ticks is not None and len(ticks) > 0:
            b_vol = sum(t['volume'] for t in ticks if t['last'] >= t['ask'])
            s_vol = sum(t['volume'] for t in ticks if t['last'] <= t['bid'])
            total = b_vol + s_vol
            if total > 0:
                micro_status = {
                    "status": "COMPRA" if b_vol > s_vol else "VENDA",
                    "buy_pct": round(b_vol/total*100, 1),
                    "sell_pct": round(s_vol/total*100, 1)
                }

        # 4. Contexto
        fvgs = liquidez_engine.detectar_fvg(janela)
        contexto_res = {
            "candles": janela,
            "regime": regime_nome,
            "zona_pd": "DISCOUNT" if preco_agora < janela['low'].min() + (janela['high'].max() - janela['low'].min())*0.3 else "PREMIUM" if preco_agora > janela['high'].max() - (janela['high'].max() - janela['low'].min())*0.3 else "EQUILIBRIUM"
        }

        # Orquestração
        decisao = orquestrador.orquestrar_agentes(
            ia_res=ia_res,
            contexto=contexto_res,
            liquidez={"stop_hunt": False, "fvgs": fvgs},
            regime={"regime": regime_nome},
            micro=micro_status,
            risco={"permitido": True},
            vies_macro="ALTA",
            poc=0,
            preco_atual=preco_agora,
            ativo=ativo
        )

        if decisao["executar"]:
            print(f"[{tempo_atual.strftime('%H:%M')}] SINAL: {decisao['direcao']} | Conf: {decisao['confianca_supervisor']} | Fluxo: {micro_status['buy_pct']}%/{micro_status['sell_pct']}%")
            resultados.append(decisao)
        elif "ESTRESSE" in decisao.get("supervisor_motivo", ""):
            print(f"[{tempo_atual.strftime('%H:%M')}] BLOQUEIO ESTRESSE: Fluxo {micro_status['buy_pct']}%/{micro_status['sell_pct']}%")

    print(f"\nFim do Teste. Sinais gerados: {len(resultados)}")
    mt5.shutdown()

if __name__ == "__main__":
    executar_teste_aleatorio()
