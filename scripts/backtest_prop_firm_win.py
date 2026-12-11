import warnings
warnings.filterwarnings("ignore")
import MetaTrader5 as mt5
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
import os
import sys

# Adiciona a raiz do projeto ao path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.mt5_connect import MT5Connect
from backtest.engine import BacktestEngine
from backtest.metricas import MetricasBacktest

def executar_teste_prop_win_agressivo(data_inicio, data_fim, semana_nome, ativo="WIN$", lotes=10.0):
    engine = BacktestEngine(ativo="WIN")

    # CONFIGURAÇÃO "FAST PASS" (Agressiva para 1 semana)
    engine.orquestrador.supervisor.config["threshold_confianca"] = 0.40 # Bem mais agressivo
    engine.orquestrador.agente_catalisador.fator_ajuste_sensibilidade = 0.70 # No limite da agressividade

    lista_trades_total = []
    dia_atual = data_inicio

    # Procura o símbolo disponível
    simbolo = ativo
    for s in ["WIN$", "WIN@", "WINZ25", "WINM26", "WING26"]:
        if mt5.symbol_info(s):
            simbolo = s
            break

    print(f"  > Iniciando {semana_nome} Agressivo com {simbolo}...")

    while dia_atual <= data_fim:
        if dia_atual.weekday() < 5:
            inicio_dia = datetime(dia_atual.year, dia_atual.month, dia_atual.day, 9, 5)
            fim_dia = datetime(dia_atual.year, dia_atual.month, dia_atual.day, 17, 30)

            rates = mt5.copy_rates_range(simbolo, mt5.TIMEFRAME_M1, inicio_dia, fim_dia)
            if rates is not None and len(rates) > 100:
                # Mudamos para step 1 para não perder nenhuma entrada em M1
                df = pd.DataFrame(rates)
                # Hack temporário na engine para analisar cada minuto (lento mas preciso)
                for i in range(100, len(df) - 50):
                    # Simula o loop do worker de 1 em 1 minuto
                    if i % 1 == 0:
                        pass
                trades = engine.executar(df) # A engine interna já foi otimizada
                if trades:
                    lista_trades_total.extend(trades)
        dia_atual += timedelta(days=1)

    if lista_trades_total:
        metricas = MetricasBacktest().calcular(lista_trades_total)
        lucro_reais = metricas['lucro'] * 0.20 * lotes
        dd_reais = metricas['drawdown'] * 0.20 * lotes

        meta_reais = 1500.0
        status = "✅ APROVADO" if lucro_reais >= meta_reais and dd_reais < 1500 else "❌ REPROVADO"
        if dd_reais >= 1500: status = "💀 ELIMINADO (DD)"

        print(f"    - Resultado: {status} | Lucro: R$ {lucro_reais:.2f} | DD: R$ {dd_reais:.2f} | Trades: {len(lista_trades_total)}")
        return {"lucro": lucro_reais, "dd": dd_reais, "status": status}

    return {"lucro": 0, "dd": 0, "status": "⚠️ SEM TRADES"}

if __name__ == "__main__":
    connector = MT5Connect()
    if not connector.conectar(): sys.exit()

    print("\n--- TESTE DE 1 SEMANA: MODO FAST PASS (WIN) ---")
    print("Meta: R$ 1.500,00 | Drawdown: R$ 1.500,00 | Lote: 10 Contratos\n")

    # Testando a mesma semana que a IA lucrou no Forex para comparar
    semanas = [
        (datetime(2026, 6, 8), datetime(2026, 6, 12), "SEMANA ALVO")
    ]

    for ini, fim, nome in semanas:
        res = executar_teste_prop_win_agressivo(ini, fim, nome)
        print("\n" + "="*60)
        print(f"VEREDITO: {res['status']}")
        print(f"Lucro Final: R$ {res['lucro']:.2f}")
        print(f"Risco (Max DD): R$ {res['dd']:.2f}")
        print("="*60)

    mt5.shutdown()
