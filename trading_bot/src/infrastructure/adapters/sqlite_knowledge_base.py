import sqlite3
import pandas as pd
from typing import Any
from domain.interfaces.knowledge_base import IKnowledgeBase

class SQLiteKnowledgeBase(IKnowledgeBase):
    def __init__(self, db_path: str):
        self.db_path = db_path
        self._initialize_db()

    def _initialize_db(self):
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute('CREATE TABLE IF NOT EXISTS performance_horaria (ativo TEXT, janela_horaria TEXT, total_trades INTEGER DEFAULT 0, vitorias INTEGER DEFAULT 0, lucro_total REAL DEFAULT 0, winrate REAL DEFAULT 0, PRIMARY KEY (ativo, janela_horaria))')
        cursor.execute('CREATE TABLE IF NOT EXISTS comportamento_ativos (ativo TEXT PRIMARY KEY, volatilidade_media REAL DEFAULT 0, payoff_medio REAL DEFAULT 0, melhor_horario TEXT, score_especializacao REAL DEFAULT 0)')
        conn.commit()
        conn.close()

    def record_result(self, symbol: str, profit: float, opening_time: str):
        try:
            hora = int(opening_time.split(':')[0]) if ':' in str(opening_time) else 0
            janela = f'{hora:02d}:00-{(hora+1):02d}:00'
            vitoria = 1 if profit > 0 else 0
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            cursor.execute('INSERT INTO performance_horaria (ativo, janela_horaria, total_trades, vitorias, lucro_total) VALUES (?, ?, 1, ?, ?) ON CONFLICT(ativo, janela_horaria) DO UPDATE SET total_trades = total_trades + 1, vitorias = vitorias + ?, lucro_total = lucro_total + ?, winrate = (CAST(vitorias + ? AS REAL) / (total_trades + 1)) * 100', (symbol, janela, vitoria, profit, vitoria, profit, vitoria))
            conn.commit()
            conn.close()
        except Exception as e:
            print(f'Error in SQLiteKnowledgeBase.record_result: {e}')

    def get_specialization_score(self, symbol: str, current_hour: int) -> float:
        try:
            janela = f'{current_hour:02d}:00-{(current_hour+1):02d}:00'
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            cursor.execute('SELECT winrate, total_trades FROM performance_horaria WHERE ativo = ? AND janela_horaria = ?', (symbol, janela))
            res = cursor.fetchone()
            conn.close()
            if not res or res[1] < 5: return 1.0
            winrate = res[0]
            if winrate > 65: return 1.2
            if winrate < 45: return 0.7
            return 1.0
        except: return 1.0

    def get_performance_report(self) -> Any:
        try:
            conn = sqlite3.connect(self.db_path)
            df = pd.read_sql('SELECT * FROM performance_horaria WHERE total_trades >= 3 ORDER BY winrate DESC', conn)
            conn.close()
            return df
        except: return pd.DataFrame()
