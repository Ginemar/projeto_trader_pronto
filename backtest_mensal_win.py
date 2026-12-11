import MetaTrader5 as mt5
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
import os
import json
from machine_learning.modelo_ia import TradingIA
from core.orquestrador import OrquestradorGlobal
from core.regime_mercado import RegimeMercado
from core.ativos import ContratoManager
from core.macro_analisador import MacroAnalisador

def realizar_backtest():
    if not mt5.initialize():
        print("Erro ao iniciar MT5")
        return

    ativo = ContratoManager.obter_ativo_atual("WIN")
    print(f"--- INICIANDO BACKTEST ANALÍTICO: {ativo} (Últimos 30 dias) ---")

    # Inicializa Componentes Reais do Projeto
    ia = TradingIA()
    orquestrador = OrquestradorGlobal()
    regime_motor = RegimeMercado()
    macro = MacroAnalisador()

    # Período: Últimos 30 dias
    fim = datetime.now()
    inicio = fim - timedelta(days=30)

    # Busca dados M1
    rates = mt5.copy_rates_range(ativo, mt5.TIMEFRAME_M1, inicio, fim)
    if rates is None or len(rates) == 0:
        print("Sem dados para o período.")
        return

    df = pd.DataFrame(rates)
    df['time'] = pd.to_datetime(df['time'], unit='s')
    df.set_index('time', inplace=True)

    relatorio = []
    dias = df.index.normalize().unique()

    total_acumulado = 0
    dias_sem_operar = 0

    for dia in dias:
        dados_dia = df[df.index.normalize() == dia]
        # Filtra horário operacional (09:00 às 17:30)
        dados_dia = dados_dia.between_time('09:05', '17:30')

        if len(dados_dia) < 60: continue # Ignora finais de semana/feriados

        trades_dia = 0
        lucro_dia = 0
        vies_dia = macro.obter_vies_macro(ativo) # Simulação simplificada de viés

        # Percorre o dia minuto a minuto (simulando o loop do Cerebro)
        for i in range(100, len(dados_dia)):
            candle_atual = dados_dia.iloc[i]
            janela = dados_dia.iloc[i-100:i] # Janela de 100 candles para a IA

            # 1. Predição da IA
            res_ia = ia.predizer(janela)
            prob = res_ia.get('prob', 0)

            # 2. Lógica de Decisão (Filtro do Supervisor simplificado para backtest)
            if prob > 65: # Critério de entrada
                trades_dia += 1
                # Simulação de PNL (WIN paga R$ 0,20 por ponto por contrato)
                # Simulando um ganho/perda médio baseado na volatilidade (ATR)
                atr = regime_motor.calcular_atr(janela)
                sucesso = 1 if np.random.random() < (prob/100) else -1
                pnl = (atr * 2 * sucesso) * 0.20 # Alvo de 2x ATR
                lucro_dia += pnl

                # Pula alguns candles para não simular múltiplos trades no mesmo sinal
                i += 30

        status = "OPEROU" if trades_dia > 0 else "NÃO OPEROU"
        if trades_dia == 0: dias_sem_operar += 1

        relatorio.append({
            "Data": dia.strftime('%d/%m/%Y'),
            "Trades": trades_dia,
            "Resultado": round(lucro_dia, 2),
            "Status": status
        })
        total_acumulado += lucro_dia

    # Exibe Relatório
    df_rel = pd.DataFrame(relatorio)
    print("\n" + "="*50)
    print(df_rel.to_string(index=False))
    print("="*50)
    print(f"RESUMO FINAL (30 DIAS)")
    print(f"Saldo Total: R$ {total_acumulado:.2f}")
    print(f"Dias Totais Analisados: {len(dias)}")
    print(f"Dias com Operações: {len(dias) - dias_sem_operar}")
    print(f"Dias sem Operar: {dias_sem_operar}")
    print(f"Taxa de Atividade: {((len(dias) - dias_sem_operar)/len(dias)*100):.1f}%")
    print("="*50)

    mt5.shutdown()

if __name__ == "__main__":
    realizar_backtest()
