import sqlite3
import threading
import os
import sys
import json
from datetime import datetime

class Database:
    def __init__(self):
        # Determina o caminho do banco de dados (mesma pasta do executável se estiver congelado)
        if getattr(sys, 'frozen', False):
            base_dir = os.path.dirname(sys.executable)
        else:
            base_dir = os.getcwd()

        self.db_path = os.path.join(base_dir, "trader_ia.db")

        self.conexao = sqlite3.connect(self.db_path, check_same_thread=False)
        self.cursor = self.conexao.cursor()
        self.lock = threading.Lock()
        self.criar_tabelas()

    def criar_tabelas(self):
        # Garante que as tabelas básicas existam
        self.cursor.execute("""
            CREATE TABLE IF NOT EXISTS operacoes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                data TEXT, ativo TEXT, tipo TEXT, volume REAL,
                preco REAL, stop REAL, take REAL, lucro REAL, setup TEXT,
                regime TEXT, contexto TEXT, ticket INTEGER, rsi REAL, volatilidade REAL,
                spread REAL, hora REAL, telemetria TEXT, conta INTEGER
            )
        """)

        # Novas Tabelas de Memória de Longo Prazo
        self.cursor.execute("""
            CREATE TABLE IF NOT EXISTS trade_patterns (
                pattern_name TEXT PRIMARY KEY,
                total_trades INTEGER DEFAULT 0,
                vitorias INTEGER DEFAULT 0,
                lucro_acumulado REAL DEFAULT 0,
                winrate REAL DEFAULT 0
            )
        """)

        self.cursor.execute("""
            CREATE TABLE IF NOT EXISTS market_regimes (
                regime_name TEXT PRIMARY KEY,
                total_trades INTEGER DEFAULT 0,
                vitorias INTEGER DEFAULT 0,
                lucro_acumulado REAL DEFAULT 0
            )
        """)

        self.cursor.execute("CREATE TABLE IF NOT EXISTS best_setups (setup_name TEXT PRIMARY KEY, score REAL)")
        self.cursor.execute("CREATE TABLE IF NOT EXISTS failed_setups (setup_name TEXT PRIMARY KEY, score REAL)")

        self.cursor.execute("""
            CREATE TABLE IF NOT EXISTS oportunidades_perdidas (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                data TEXT, ativo TEXT, tipo TEXT, score REAL,
                confianca REAL, motivo_bloqueio TEXT, setup TEXT,
                resultado_posterior REAL DEFAULT 0, telemetria TEXT, conta INTEGER
            )
        """)

        self.cursor.execute("""
            CREATE TABLE IF NOT EXISTS reacao_noticias (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                evento TEXT,
                moeda TEXT,
                impacto INTEGER,
                variacao_pts REAL,
                direcao TEXT,
                data TEXT
            )
        """)

        # Memória de previsões direcionais e estado persistente do mesmo modelo.
        self.cursor.execute("""
            CREATE TABLE IF NOT EXISTS market_predictions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                symbol TEXT NOT NULL,
                candle_time TEXT NOT NULL,
                horizon INTEGER NOT NULL,
                reference_close REAL NOT NULL,
                features_json TEXT NOT NULL,
                probability_up REAL NOT NULL,
                model_version TEXT NOT NULL,
                execution_mode TEXT NOT NULL DEFAULT 'unknown',
                resolved INTEGER NOT NULL DEFAULT 0,
                future_close REAL,
                label INTEGER,
                brier REAL,
                log_loss REAL,
                created_at TEXT NOT NULL,
                UNIQUE(symbol, candle_time, horizon, model_version)
            )
        """)
        self.cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_market_predictions_pending
            ON market_predictions(symbol, resolved, candle_time)
        """)
        self.cursor.execute("""
            CREATE TABLE IF NOT EXISTS learning_state (
                state_key TEXT PRIMARY KEY,
                state_json TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
        """)

        # Migração: Garante que colunas novas e antigas existam
        self.cursor.execute("PRAGMA table_info(operacoes)")
        colunas = [c[1] for c in self.cursor.fetchall()]
        for coluna in ['rsi','volatilidade','spread','hora','ticket','regime','contexto', 'telemetria', 'conta']:
            if coluna not in colunas:
                try:
                    tipo = "TEXT" if coluna == "telemetria" else ("INTEGER" if coluna == "conta" else "REAL DEFAULT 0")
                    self.cursor.execute(f"ALTER TABLE operacoes ADD COLUMN {coluna} {tipo}")
                except: pass

        self.cursor.execute("PRAGMA table_info(oportunidades_perdidas)")
        colunas_missed = [c[1] for c in self.cursor.fetchall()]
        for coluna in ['telemetria', 'conta']:
            if coluna not in colunas_missed:
                try:
                    tipo = "TEXT" if coluna == "telemetria" else "INTEGER"
                    self.cursor.execute(f"ALTER TABLE oportunidades_perdidas ADD COLUMN {coluna} {tipo}")
                except: pass

        self.conexao.commit()

    def salvar_operacao(self, ativo, tipo, volume, preco, stop, take, lucro, setup, ticket=0, rsi=0, volatilidade=0, spread=0, hora=0, regime=None, contexto=None, telemetria=None, conta=0):
        with self.lock:
            data = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            tele_json = json.dumps(telemetria) if telemetria else None
            self.cursor.execute("""
                INSERT INTO operacoes (data, ativo, tipo, volume, preco, stop, take, lucro, setup, ticket, rsi, volatilidade, spread, hora, regime, contexto, telemetria, conta)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (data, ativo, tipo, volume, preco, stop, take, lucro, setup, ticket, rsi, volatilidade, spread, hora, regime, contexto, tele_json, conta))
            self.conexao.commit()

    def atualizar_lucro(self, ticket, lucro):
        with self.lock:
            # 1. Atualiza a operação
            self.cursor.execute("UPDATE operacoes SET lucro = ? WHERE ticket = ?", (lucro, ticket))

            # 2. Sincroniza Memória de Longo Prazo
            self.cursor.execute("SELECT setup, regime FROM operacoes WHERE ticket = ?", (ticket,))
            res = self.cursor.fetchone()
            if res:
                setup, regime = res
                vitoria = 1 if lucro > 0 else 0

                # Atualiza Patterns (Setups)
                if setup:
                    self.cursor.execute("""
                        INSERT INTO trade_patterns (pattern_name, total_trades, vitorias, lucro_acumulado)
                        VALUES (?, 1, ?, ?)
                        ON CONFLICT(pattern_name) DO UPDATE SET
                            total_trades = total_trades + 1,
                            vitorias = vitorias + ?,
                            lucro_acumulado = lucro_acumulado + ?,
                            winrate = (CAST(vitorias + ? AS REAL) / (total_trades + 1)) * 100
                    """, (setup, vitoria, lucro, vitoria, lucro, vitoria))

                # Atualiza Regimes
                if regime:
                    self.cursor.execute("""
                        INSERT INTO market_regimes (regime_name, total_trades, vitorias, lucro_acumulado)
                        VALUES (?, 1, ?, ?)
                        ON CONFLICT(regime_name) DO UPDATE SET
                            total_trades = total_trades + 1,
                            vitorias = vitorias + ?,
                            lucro_acumulado = lucro_acumulado + ?
                    """, (regime, vitoria, lucro, vitoria, lucro))

                self._atualizar_rankings()
            self.conexao.commit()

    def _atualizar_rankings(self):
        # rankings são atualizados dentro do lock do método chamador
        self.cursor.execute("DELETE FROM best_setups")
        self.cursor.execute("INSERT INTO best_setups (setup_name, score) SELECT pattern_name, winrate FROM trade_patterns WHERE total_trades >= 5 AND winrate >= 65")
        self.cursor.execute("DELETE FROM failed_setups")
        self.cursor.execute("INSERT INTO failed_setups (setup_name, score) SELECT pattern_name, winrate FROM trade_patterns WHERE total_trades >= 5 AND winrate <= 40")

    def obter_memoria_setup(self, setup_name):
        with self.lock:
            self.cursor.execute("SELECT winrate FROM trade_patterns WHERE pattern_name = ?", (setup_name,))
            res = self.cursor.fetchone()
            return res[0] if res else 50.0

    def salvar_oportunidade_perdida(self, ativo, tipo, score, confianca, motivo_bloqueio, setup, telemetria=None, conta=0):
        data = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        tele_json = json.dumps(telemetria) if telemetria else None
        with self.lock:
            self.cursor.execute("""
                INSERT INTO oportunidades_perdidas (data, ativo, tipo, score, confianca, motivo_bloqueio, setup, telemetria, conta)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (data, ativo, tipo, score, confianca, motivo_bloqueio, setup, tele_json, conta))
            self.conexao.commit()


    def salvar_previsao_mercado(self, data):
        """Registra uma previsão; o modo de execução é metadado, não feature."""
        with self.lock:
            self.cursor.execute("""
                INSERT OR IGNORE INTO market_predictions
                (symbol, candle_time, horizon, reference_close, features_json,
                 probability_up, model_version, execution_mode, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                data["symbol"], data["candle_time"], int(data["horizon"]),
                float(data["reference_close"]), data["features_json"],
                float(data["probability_up"]), data["model_version"],
                str(data.get("execution_mode", "unknown")),
                datetime.now().isoformat(timespec="seconds")
            ))
            self.conexao.commit()

    def obter_previsoes_pendentes(self, symbol):
        with self.lock:
            self.cursor.execute("""
                SELECT id, candle_time, horizon, reference_close, features_json,
                       probability_up
                FROM market_predictions
                WHERE symbol = ? AND resolved = 0
                ORDER BY candle_time ASC
            """, (symbol,))
            columns = [item[0] for item in self.cursor.description]
            return [dict(zip(columns, row)) for row in self.cursor.fetchall()]

    def resolver_previsao_mercado(self, prediction_id, future_close, label, brier, log_loss):
        with self.lock:
            self.cursor.execute("""
                UPDATE market_predictions
                SET resolved = 1, future_close = ?, label = ?, brier = ?, log_loss = ?
                WHERE id = ? AND resolved = 0
            """, (future_close, int(label) if label is not None else None, brier, log_loss, prediction_id))
            self.conexao.commit()

    def salvar_estado_aprendizado(self, state_key, state_json):
        with self.lock:
            self.cursor.execute("""
                INSERT INTO learning_state(state_key, state_json, updated_at)
                VALUES (?, ?, ?)
                ON CONFLICT(state_key) DO UPDATE SET
                    state_json = excluded.state_json,
                    updated_at = excluded.updated_at
            """, (state_key, state_json, datetime.now().isoformat(timespec="seconds")))
            self.conexao.commit()

    def carregar_estado_aprendizado(self, state_key):
        with self.lock:
            self.cursor.execute(
                "SELECT state_json FROM learning_state WHERE state_key = ?",
                (state_key,)
            )
            row = self.cursor.fetchone()
            return row[0] if row else None

    def metricas_previsoes(self, symbol, limit=200):
        with self.lock:
            self.cursor.execute("""
                SELECT COUNT(*), AVG(brier), AVG(log_loss),
                       AVG(CASE WHEN (probability_up >= 0.5 AND label = 1)
                                 OR (probability_up < 0.5 AND label = 0)
                                THEN 1.0 ELSE 0.0 END)
                FROM (
                    SELECT probability_up, label, brier, log_loss
                    FROM market_predictions
                    WHERE symbol = ? AND resolved = 1 AND label IS NOT NULL
                    ORDER BY id DESC LIMIT ?
                )
            """, (symbol, max(1, int(limit))))
            row = self.cursor.fetchone()
            if not row or not row[0]:
                return {}
            return {
                "resolved_predictions": int(row[0]),
                "brier_score": float(row[1]) if row[1] is not None else 0.0,
                "log_loss": float(row[2]) if row[2] is not None else 0.0,
                "directional_accuracy": float(row[3]) if row[3] is not None else 0.0,
            }

    def fechar(self):
        self.conexao.close()
