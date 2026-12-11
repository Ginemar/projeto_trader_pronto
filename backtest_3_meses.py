import MetaTrader5 as mt5
import pandas as pd
from datetime import datetime, timedelta
import sys
import os

# Adiciona o diretório raiz ao path para importar os módulos
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from backtest.engine import BacktestEngine
from core.mt5_connect import MT5Connect

def rodar_backtest_3_meses(ativo):
    connector = MT5Connect()
    if not connector.conectar():
        print("Erro ao conectar ao MT5")
        return

    # Definir período: 3 meses atrás até hoje
    fim = datetime.now()
    inicio = fim - timedelta(days=90)

    print(f"\nIniciando Backtest de 3 Meses para {ativo}")
    print(f"Periodo: {inicio.strftime('%d/%m/%Y')} ate {fim.strftime('%d/%m/%Y')}")
    print("-" * 45)

    # Buscar dados de 1 minuto
    rates = mt5.copy_rates_range(ativo, mt5.TIMEFRAME_M1, inicio, fim)
    if rates is None or len(rates) == 0:
        print(f"Erro ao baixar dados para {ativo}")
        mt5.shutdown()
        return

    df = pd.DataFrame(rates)
    df['time_dt'] = pd.to_datetime(df['time'], unit='s')

    # Inicializa engine de backtest
    engine = BacktestEngine(ativo=ativo)

    # Executa o backtest
    resultados = engine.executar(df)

    if not resultados:
        print(f"Nenhum trade realizado para {ativo} no periodo.")
        mt5.shutdown()
        return

    # Analisar resultados por semana
    df_res = pd.DataFrame(resultados)
    # Adicionar data aos resultados baseada no index do DataFrame original
    df_res['data'] = df_res['index'].apply(lambda idx: df['time_dt'].iloc[idx])
    df_res['semana'] = df_res['data'].dt.isocalendar().week
    df_res['ano'] = df_res['data'].dt.year

    # Agrupar por ano e semana
    agrupado = df_res.groupby(['ano', 'semana'])['lucro'].sum().reset_index()

    print("\n" + "="*45)
    print(f"      RESULTADOS POR SEMANA: {ativo}")
    print("="*45)
    semanas_negativas = 0
    for _, row in agrupado.iterrows():
        status = "✅ POSITIVO" if row['lucro'] > 0 else "❌ NEGATIVO"
        if row['lucro'] <= 0: semanas_negativas += 1
        print(f"Ano {row['ano']} Semana {row['semana']}: {row['lucro']:>8.2f} pts | {status}")

    print("="*45)
    print(f"Total de Semanas: {len(agrupado)}")
    print(f"Semanas Positivas: {len(agrupado) - semanas_negativas}")
    print(f"Semanas Negativas: {semanas_negativas}")
    print(f"Lucro Total Acumulado: {df_res['lucro'].sum():.2f} pts")
    print("="*45)

    mt5.shutdown()

if __name__ == "__main__":
    rodar_backtest_3_meses("WIN$N")
