import sqlite3
import os
import pandas as pd
from datetime import datetime

class KnowledgeBase:
    """
    BANCO DE CONHECIMENTO EVOLUTIVO
    Especializa o robô por Ativo, Horário e Comportamento.
    """
    def __init__(self, db_path="knowledge_base.db"):
        self.db_path = db_path
        self.inicializar_db()

    def inicializar_db(self):
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        # Tabela de Especialização por Ativo e Horário
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS performance_horaria (
                ativo TEXT,
                janela_horaria TEXT,
                total_trades INTEGER DEFAULT 0,
                vitorias INTEGER DEFAULT 0,
                lucro_total REAL DEFAULT 0,
                winrate REAL DEFAULT 0,
                PRIMARY KEY (ativo, janela_horaria)
            )
        """)

        # Tabela de Comportamento de Ativos
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS comportamento_ativos (
                ativo TEXT PRIMARY KEY,
                volatilidade_media REAL DEFAULT 0,
                payoff_medio REAL DEFAULT 0,
                melhor_horario TEXT,
                score_especializacao REAL DEFAULT 0
            )
        """)

        conn.commit()
        conn.close()

    def registrar_resultado(self, ativo, lucro, hora_abertura):
        """Registra o resultado para evolução do conhecimento"""
        try:
            # Define a janela horária (ex: 09:00-10:00)
            hora = int(hora_abertura.split(':')[0]) if ':' in str(hora_abertura) else 0
            if not isinstance(hora, int): hora = 0
            janela = f"{hora:02d}:00-{(hora+1):02d}:00"

            vitoria = 1 if lucro > 0 else 0

            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()

            # Atualiza performance horária
            cursor.execute("""
                INSERT INTO performance_horaria (ativo, janela_horaria, total_trades, vitorias, lucro_total)
                VALUES (?, ?, 1, ?, ?)
                ON CONFLICT(ativo, janela_horaria) DO UPDATE SET
                    total_trades = total_trades + 1,
                    vitorias = vitorias + ?,
                    lucro_total = lucro_total + ?,
                    winrate = (CAST(vitorias + ? AS REAL) / (total_trades + 1)) * 100
            """, (ativo, janela, vitoria, lucro, vitoria, lucro, vitoria))

            conn.commit()
            conn.close()
        except Exception as e:
            print(f"Erro KnowledgeBase: {e}")

    def obter_score_especializacao(self, ativo, hora_atual):
        """Retorna um multiplicador de confiança baseado no histórico do ativo e hora"""
        try:
            janela = f"{hora_atual:02d}:00-{(hora_atual+1):02d}:00"

            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            cursor.execute("SELECT winrate, total_trades FROM performance_horaria WHERE ativo = ? AND janela_horaria = ?", (ativo, janela))
            res = cursor.fetchone()
            conn.close()

            if not res or res[1] < 5: # Se não tem dados suficientes
                return 1.0

            winrate = res[0]
            # Se o winrate for > 65%, dá um bônus. Se for < 45%, dá uma penalidade.
            if winrate > 65: return 1.2
            if winrate < 45: return 0.7

            return 1.0
        except:
            return 1.0

    def obter_relatorio_especializacao(self):
        """Retorna os melhores horários para o Dashboard ou Logs"""
        try:
            conn = sqlite3.connect(self.db_path)
            df = pd.read_sql("SELECT * FROM performance_horaria WHERE total_trades >= 3 ORDER BY winrate DESC", conn)
            conn.close()
            return df
        except:
            return pd.DataFrame()
