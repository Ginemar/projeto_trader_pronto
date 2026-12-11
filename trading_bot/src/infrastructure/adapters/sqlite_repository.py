import sqlite3
import threading
import os
import json
from datetime import datetime
from typing import Any, Dict, Optional
from domain.interfaces.repository import IRepository

class SQLiteRepository(IRepository):
    def __init__(self, db_path: str):
        self.db_path = db_path
        self.conexao = sqlite3.connect(self.db_path, check_same_thread=False)
        self.cursor = self.conexao.cursor()
        self.lock = threading.Lock()
        self._create_tables()

    def _create_tables(self):
        with self.lock:
            self.cursor.execute('CREATE TABLE IF NOT EXISTS operacoes (id INTEGER PRIMARY KEY AUTOINCREMENT, data TEXT, ativo TEXT, tipo TEXT, volume REAL, preco REAL, stop REAL, take REAL, lucro REAL, setup TEXT, regime TEXT, contexto TEXT, ticket INTEGER, rsi REAL, volatilidade REAL, spread REAL, hora REAL, telemetria TEXT, conta INTEGER)')
            self.cursor.execute('CREATE TABLE IF NOT EXISTS trade_patterns (pattern_name TEXT PRIMARY KEY, total_trades INTEGER DEFAULT 0, vitorias INTEGER DEFAULT 0, lucro_acumulado REAL DEFAULT 0, winrate REAL DEFAULT 0)')
            self.cursor.execute('CREATE TABLE IF NOT EXISTS market_regimes (regime_name TEXT PRIMARY KEY, total_trades INTEGER DEFAULT 0, vitorias INTEGER DEFAULT 0, lucro_acumulado REAL DEFAULT 0)')
            self.cursor.execute('CREATE TABLE IF NOT EXISTS best_setups (setup_name TEXT PRIMARY KEY, score REAL)')
            self.cursor.execute('CREATE TABLE IF NOT EXISTS failed_setups (setup_name TEXT PRIMARY KEY, score REAL)')
            self.cursor.execute('CREATE TABLE IF NOT EXISTS oportunidades_perdidas (id INTEGER PRIMARY KEY AUTOINCREMENT, data TEXT, ativo TEXT, tipo TEXT, score REAL, confianca REAL, motivo_bloqueio TEXT, setup TEXT, resultado_posterior REAL DEFAULT 0, telemetria TEXT, conta INTEGER)')
            self.cursor.execute('CREATE TABLE IF NOT EXISTS reacao_noticias (id INTEGER PRIMARY KEY AUTOINCREMENT, evento TEXT, moeda TEXT, impacto INTEGER, variacao_pts REAL, direcao TEXT, data TEXT)')
            self.conexao.commit()

    def save_trade(self, trade_data: Dict[str, Any]):
        with self.lock:
            data_str = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            tele_json = json.dumps(trade_data.get('telemetria')) if trade_data.get('telemetria') else None
            self.cursor.execute('INSERT INTO operacoes (data, ativo, tipo, volume, preco, stop, take, lucro, setup, ticket, rsi, volatilidade, spread, hora, regime, contexto, telemetria, conta) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)', (data_str, trade_data.get('ativo'), trade_data.get('tipo'), trade_data.get('volume'), trade_data.get('preco'), trade_data.get('stop'), trade_data.get('take'), trade_data.get('lucro', 0), trade_data.get('setup'), trade_data.get('ticket'), trade_data.get('rsi', 0), trade_data.get('volatilidade', 0), trade_data.get('spread', 0), trade_data.get('hora', 0), trade_data.get('regime'), trade_data.get('contexto'), tele_json, trade_data.get('conta', 0)))
            self.conexao.commit()

    def update_trade_result(self, ticket: int, profit: float):
        with self.lock:
            self.cursor.execute('UPDATE operacoes SET lucro = ? WHERE ticket = ?', (profit, ticket))
            self.cursor.execute('SELECT setup, regime FROM operacoes WHERE ticket = ?', (ticket,))
            res = self.cursor.fetchone()
            if res:
                setup, regime = res
                win = 1 if profit > 0 else 0
                if setup: self._update_pattern_stats(setup, win, profit)
                if regime: self._update_regime_stats(regime, win, profit)
                self._refresh_rankings()
            self.conexao.commit()

    def _update_pattern_stats(self, setup: str, win: int, profit: float):
        self.cursor.execute('INSERT INTO trade_patterns (pattern_name, total_trades, vitorias, lucro_acumulado) VALUES (?, 1, ?, ?) ON CONFLICT(pattern_name) DO UPDATE SET total_trades = total_trades + 1, vitorias = vitorias + ?, lucro_acumulado = lucro_acumulado + ?, winrate = (CAST(vitorias + ? AS REAL) / (total_trades + 1)) * 100', (setup, win, profit, win, profit, win))

    def _update_regime_stats(self, regime: str, win: int, profit: float):
        self.cursor.execute('INSERT INTO market_regimes (regime_name, total_trades, vitorias, lucro_acumulado) VALUES (?, 1, ?, ?) ON CONFLICT(regime_name) DO UPDATE SET total_trades = total_trades + 1, vitorias = vitorias + ?, lucro_acumulado = lucro_acumulado + ?', (regime, win, profit, win, profit))

    def _refresh_rankings(self):
        self.cursor.execute('DELETE FROM best_setups')
        self.cursor.execute('INSERT INTO best_setups (setup_name, score) SELECT pattern_name, winrate FROM trade_patterns WHERE total_trades >= 5 AND winrate >= 65')
        self.cursor.execute('DELETE FROM failed_setups')
        self.cursor.execute('INSERT INTO failed_setups (setup_name, score) SELECT pattern_name, winrate FROM trade_patterns WHERE total_trades >= 5 AND winrate <= 40')

    def get_setup_performance(self, setup_name: str) -> float:
        with self.lock:
            self.cursor.execute('SELECT winrate FROM trade_patterns WHERE pattern_name = ?', (setup_name,))
            res = self.cursor.fetchone()
            return res[0] if res else 50.0

    def save_missed_opportunity(self, data: Dict[str, Any]):
        data_str = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        tele_json = json.dumps(data.get('telemetria')) if data.get('telemetria') else None
        with self.lock:
            self.cursor.execute('INSERT INTO oportunidades_perdidas (data, ativo, tipo, score, confianca, motivo_bloqueio, setup, telemetria, conta) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)', (data_str, data.get('ativo'), data.get('tipo'), data.get('score'), data.get('confianca'), data.get('motivo_bloqueio'), data.get('setup'), tele_json, data.get('conta', 0)))
            self.conexao.commit()

    def save_news_reaction(self, news_data: Dict[str, Any]):
        data_str = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        with self.lock:
            self.cursor.execute('INSERT INTO reacao_noticias (evento, moeda, impacto, variacao_pts, direcao, data) VALUES (?, ?, ?, ?, ?, ?)', (news_data.get('evento'), news_data.get('moeda'), news_data.get('impacto'), news_data.get('variacao_pts'), news_data.get('direcao'), data_str))
            self.conexao.commit()


    def save_market_prediction(self, data: Dict[str, Any]) -> None:
        """Grava uma previsão por candle. execution_mode é somente auditoria."""
        with self.lock:
            self.cursor.execute(
                """INSERT OR IGNORE INTO market_predictions
                (symbol, candle_time, horizon, reference_close, features_json,
                 probability_up, model_version, execution_mode, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (data["symbol"], data["candle_time"], int(data["horizon"]),
                 float(data["reference_close"]), data["features_json"],
                 float(data["probability_up"]), data["model_version"],
                 str(data.get("execution_mode", "unknown")),
                 datetime.now().isoformat(timespec="seconds"))
            )
            self.conexao.commit()

    def get_pending_market_predictions(self, symbol: str):
        with self.lock:
            self.cursor.execute(
                """SELECT id, candle_time, horizon, reference_close, features_json
                FROM market_predictions WHERE symbol = ? AND resolved = 0
                ORDER BY candle_time ASC""", (symbol,)
            )
            columns = [item[0] for item in self.cursor.description]
            return [dict(zip(columns, row)) for row in self.cursor.fetchall()]

    def resolve_market_prediction(self, prediction_id: int, future_close: float,
                                  label: int, brier: Optional[float],
                                  log_loss: Optional[float]) -> None:
        with self.lock:
            self.cursor.execute(
                """UPDATE market_predictions
                SET resolved = 1, future_close = ?, label = ?, brier = ?, log_loss = ?
                WHERE id = ? AND resolved = 0""",
                (future_close, int(label), brier, log_loss, prediction_id)
            )
            self.conexao.commit()

    def save_learning_state(self, state_key: str, state_json: str) -> None:
        with self.lock:
            self.cursor.execute(
                """INSERT INTO learning_state(state_key, state_json, updated_at)
                VALUES (?, ?, ?) ON CONFLICT(state_key) DO UPDATE SET
                state_json = excluded.state_json, updated_at = excluded.updated_at""",
                (state_key, state_json, datetime.now().isoformat(timespec="seconds"))
            )
            self.conexao.commit()

    def load_learning_state(self, state_key: str) -> Optional[str]:
        with self.lock:
            self.cursor.execute(
                "SELECT state_json FROM learning_state WHERE state_key = ?",
                (state_key,)
            )
            row = self.cursor.fetchone()
            return row[0] if row else None

    def get_prediction_metrics(self, symbol: str, limit: int = 200) -> Dict[str, float]:
        with self.lock:
            self.cursor.execute(
                """SELECT COUNT(*), AVG(brier), AVG(log_loss),
                AVG(CASE WHEN (probability_up >= 0.5 AND label = 1)
                          OR (probability_up < 0.5 AND label = 0)
                         THEN 1.0 ELSE 0.0 END)
                FROM (SELECT probability_up, label, brier, log_loss
                      FROM market_predictions
                      WHERE symbol = ? AND resolved = 1
                      ORDER BY id DESC LIMIT ?)""",
                (symbol, max(1, int(limit)))
            )
            row = self.cursor.fetchone()
            if not row or not row[0]:
                return {}
            return {
                "resolved_predictions": int(row[0]),
                "brier_score": float(row[1]) if row[1] is not None else 0.0,
                "log_loss": float(row[2]) if row[2] is not None else 0.0,
                "directional_accuracy": float(row[3]) if row[3] is not None else 0.0,
            }

    def close(self):
        self.conexao.close()
