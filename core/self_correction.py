import sqlite3
import pandas as pd
import os
import sys

class SelfCorrection:
    @staticmethod
    def obter_insights_aprendizado():
        """Retorna regimes e setups que devem ser evitados ou priorizados baseados no histórico"""
        try:
            if getattr(sys, 'frozen', False):
                db_path = os.path.join(os.path.dirname(sys.executable), "trader_ia.db")
            else:
                db_path = "trader_ia.db"

            if not os.path.exists(db_path):
                return {"regimes_bloqueados": [], "setups_vencedores": [], "setups_perdedores": []}

            conn = sqlite3.connect(db_path)

            # 1. Regimes com performance negativa
            regimes_bloqueados = pd.read_sql("SELECT regime_name FROM market_regimes WHERE lucro_acumulado < 0", conn)['regime_name'].tolist()

            # 2. Setups Vencedores (Best Setups)
            setups_vencedores = pd.read_sql("SELECT setup_name FROM best_setups", conn)['setup_name'].tolist()

            # 3. Setups Perdedores (Failed Setups)
            setups_perdedores = pd.read_sql("SELECT setup_name FROM failed_setups", conn)['setup_name'].tolist()

            conn.close()
            return {
                "regimes_bloqueados": regimes_bloqueados,
                "setups_vencedores": setups_vencedores,
                "setups_perdedores": setups_perdedores
            }
        except:
            return {"regimes_bloqueados": [], "setups_vencedores": [], "setups_perdedores": []}

    @staticmethod
    def obter_ajuste_performance():
        try:
            if getattr(sys, 'frozen', False):
                base_path = os.path.dirname(sys.executable)
            else:
                base_path = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

            db_path = os.path.join(base_path, "trader_ia.db")
            if not os.path.exists(db_path):
                return 1.0 # Sem ajuste

            conn = sqlite3.connect(db_path)
            # Analisa as últimas 20 operações
            df = pd.read_sql("SELECT lucro FROM operacoes ORDER BY id DESC LIMIT 20", conn)
            conn.close()

            if len(df) < 5:
                return 1.0

            win_rate = len(df[df['lucro'] > 0]) / len(df)

            # Se o win rate for baixo (< 40%), aumentamos o rigor (gatilho sobe)
            if win_rate < 0.4:
                return 1.2 # Exige 20% mais score
            # Se o win rate for alto (> 70%), podemos ser mais audazes
            elif win_rate > 0.7:
                return 0.9 # Aceita 10% menos score

            return 1.0
        except:
            return 1.0

    @staticmethod
    def analisar_oportunidades_perdidas():
        """
        Verifica as oportunidades perdidas no banco e checa no MT5
        se o preço atingiu o que seria o Take Profit ou Stop Loss.
        """
        import MetaTrader5 as mt5
        from datetime import datetime, timedelta

        try:
            if getattr(sys, 'frozen', False):
                db_path = os.path.join(os.path.dirname(sys.executable), "trader_ia.db")
            else:
                db_path = "trader_ia.db"

            conn = sqlite3.connect(db_path)
            cursor = conn.cursor()

            # Busca oportunidades não avaliadas (resultado_posterior = 0) e com menos de 24h
            ontem = (datetime.now() - timedelta(days=1)).strftime("%Y-%m-%d %H:%M:%S")
            cursor.execute("SELECT id, data, ativo, tipo, score FROM oportunidades_perdidas WHERE resultado_posterior = 0 AND data > ?", (ontem,))
            pendentes = cursor.fetchall()

            for op in pendentes:
                id_op, data_str, ativo, tipo, score = op
                data_evento = datetime.strptime(data_str, "%Y-%m-%d %H:%M:%S")

                # Só avalia se já passou 1 hora do evento
                if datetime.now() < data_evento + timedelta(minutes=60):
                    continue

                # Pega candles de 1 hora após o evento
                rates = mt5.copy_rates_range(ativo, mt5.TIMEFRAME_M1, data_evento, data_evento + timedelta(minutes=60))
                if rates is None or len(rates) < 10:
                    continue

                df = pd.DataFrame(rates)
                preco_entrada = df['open'].iloc[0]

                # Simula um alvo de 300 pts (WIN) ou 15 pts (WDO)
                alvo = 300 if "WIN" in ativo else 15
                stop = 150 if "WIN" in ativo else 8

                resultado = 0
                if tipo == "COMPRA":
                    max_atingido = df['high'].max() - preco_entrada
                    min_atingido = df['low'].min() - preco_entrada
                    if max_atingido >= alvo: resultado = 1 # Ganharia
                    elif min_atingido <= -stop: resultado = -1 # Perderia
                else:
                    max_atingido = preco_entrada - df['low'].max() # Errado, deveria ser preco_entrada - low
                    # Correção:
                    ganho_max = preco_entrada - df['low'].min()
                    perda_max = df['high'].max() - preco_entrada
                    if ganho_max >= alvo: resultado = 1
                    elif perda_max >= stop: resultado = -1

                cursor.execute("UPDATE oportunidades_perdidas SET resultado_posterior = ? WHERE id = ?", (resultado, id_op))

            conn.commit()
            conn.close()
        except Exception as e:
            print(f"Erro ao analisar oportunidades: {e}")
