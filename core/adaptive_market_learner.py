"""Núcleo único de aprendizado direcional online do GRB Trader.

Treina somente depois que o horizonte futuro de uma previsão estiver completo.
Não usa tipo de conta ou modo de execução como atributo nem como regra decisória.
"""
from __future__ import annotations

import json
import math
from typing import Any, Dict, Optional

import numpy as np
import pandas as pd


MODEL_KEY = "grb_adaptive_directional_v1"
MODEL_VERSION = "1.0.0"
FEATURE_COUNT = 14


class AdaptiveMarketLearner:
    def __init__(self, repository=None, config: Optional[Dict[str, Any]] = None,
                 persist: bool = True):
        self.repository = repository
        self.config = config or {}
        self.persist = bool(persist and repository is not None)
        self.horizon = max(1, int(self.config.get("horizonte_velas", 5)))
        self.min_samples = max(20, int(self.config.get("min_amostras", 80)))
        self.learning_rate = float(self.config.get("taxa_aprendizado", 0.025))
        self.l2 = float(self.config.get("regularizacao_l2", 0.0005))
        self.threshold = min(0.95, max(0.51, float(self.config.get("probabilidade_minima", 0.60))))
        self.min_move_points = max(0.0, float(self.config.get("movimento_minimo_pontos", 10.0)))
        self.auto_enabled = bool(self.config.get("operar_automaticamente", False))
        self.weights = np.zeros(FEATURE_COUNT, dtype=float)
        self.bias = 0.0
        self.samples = 0
        if self.persist:
            self._load_state()

    @staticmethod
    def _sigmoid(value: float) -> float:
        value = max(-35.0, min(35.0, float(value)))
        return 1.0 / (1.0 + math.exp(-value))

    @staticmethod
    def extract_features(df: pd.DataFrame) -> Optional[np.ndarray]:
        required = {"open", "high", "low", "close"}
        if df is None or len(df) < 25 or not required.issubset(df.columns):
            return None
        close = pd.to_numeric(df["close"], errors="coerce").astype(float)
        opn = pd.to_numeric(df["open"], errors="coerce").astype(float)
        high = pd.to_numeric(df["high"], errors="coerce").astype(float)
        low = pd.to_numeric(df["low"], errors="coerce").astype(float)
        last = float(close.iloc[-1])
        if not math.isfinite(last) or last == 0:
            return None

        def ret(period: int) -> float:
            base = float(close.iloc[-period - 1])
            return 0.0 if base == 0 else (last / base) - 1.0

        candle_range = max(float(high.iloc[-1] - low.iloc[-1]), 1e-9)
        body = float(close.iloc[-1] - opn.iloc[-1])
        upper = float(high.iloc[-1] - max(close.iloc[-1], opn.iloc[-1]))
        lower = float(min(close.iloc[-1], opn.iloc[-1]) - low.iloc[-1])
        location = (float(close.iloc[-1]) - float(low.iloc[-1])) / candle_range
        returns = close.pct_change().replace([np.inf, -np.inf], np.nan).dropna()
        vol5 = float(returns.tail(5).std()) if len(returns) >= 5 else 0.0
        vol20 = float(returns.tail(20).std()) if len(returns) >= 20 else 0.0

        volume_ratio = 1.0
        if "tick_volume" in df.columns:
            volume = pd.to_numeric(df["tick_volume"], errors="coerce").fillna(0.0)
            mean_volume = float(volume.tail(20).mean())
            if mean_volume > 0:
                volume_ratio = max(0.0, float(volume.iloc[-1]) / mean_volume)

        values = np.array([
            ret(1) * 1000.0, ret(2) * 1000.0, ret(3) * 1000.0,
            ret(5) * 1000.0, ret(10) * 1000.0, ret(20) * 1000.0,
            body / candle_range, upper / candle_range, lower / candle_range,
            location, math.log1p(volume_ratio), vol5 * 1000.0,
            vol20 * 1000.0, (vol5 - vol20) * 1000.0
        ], dtype=float)
        if not np.all(np.isfinite(values)):
            return None
        return np.clip(values, -5.0, 5.0)

    def _load_state(self) -> None:
        try:
            raw = self.repository.carregar_estado_aprendizado(MODEL_KEY)
            if not raw:
                return
            state = json.loads(raw) if isinstance(raw, str) else raw
            weights = np.asarray(state.get("weights", []), dtype=float)
            if weights.shape == (FEATURE_COUNT,) and np.all(np.isfinite(weights)):
                self.weights = weights
                self.bias = float(state.get("bias", 0.0))
                self.samples = max(0, int(state.get("samples", 0)))
        except Exception as exc:
            print(f"[GRB AI] Não foi possível carregar o estado salvo: {exc}")

    def _save_state(self) -> None:
        if not self.persist:
            return
        state = {
            "version": MODEL_VERSION,
            "weights": self.weights.tolist(),
            "bias": self.bias,
            "samples": self.samples,
        }
        self.repository.salvar_estado_aprendizado(MODEL_KEY, json.dumps(state))

    def _update(self, features: np.ndarray, label: int) -> tuple[float, float]:
        probability = self._sigmoid(float(np.dot(self.weights, features) + self.bias))
        clipped = min(1.0 - 1e-9, max(1e-9, probability))
        brier = (probability - label) ** 2
        log_loss = -(label * math.log(clipped) + (1 - label) * math.log(1 - clipped))
        error = probability - label
        self.weights -= self.learning_rate * (error * features + self.l2 * self.weights)
        self.bias -= self.learning_rate * error
        self.samples += 1
        return brier, log_loss

    def _direction(self, probability_up: float) -> str:
        if self.samples < self.min_samples:
            return "NEUTRO"
        if probability_up >= self.threshold:
            return "COMPRA"
        if probability_up <= (1.0 - self.threshold):
            return "VENDA"
        return "NEUTRO"

    def evaluate(self, df: pd.DataFrame, symbol: str,
                 execution_mode: str = "unknown") -> Dict[str, Any]:
        """Resolve previsões maduras, aprende e registra uma previsão para o candle atual."""
        trained = 0
        if self.repository is None or "time" not in df.columns:
            return {"ready": False, "prob_up": 0.5, "prob_down": 0.5,
                    "samples": self.samples, "direction": "NEUTRO",
                    "reason": "Persistência de previsões indisponível."}

        times = pd.to_datetime(df["time"], errors="coerce")
        closes = pd.to_numeric(df["close"], errors="coerce")
        indexes = {str(t): i for i, t in enumerate(times)}
        for item in self.repository.obter_previsoes_pendentes(symbol):
            key = str(pd.to_datetime(item["candle_time"]))
            idx = indexes.get(key)
            if idx is None:
                continue
            target_idx = idx + int(item["horizon"])
            if target_idx >= len(df):
                continue
            future = float(closes.iloc[target_idx])
            reference = float(item["reference_close"])
            if not math.isfinite(future) or not math.isfinite(reference) or reference == 0:
                continue
            movement = future - reference
            if abs(movement) < self.min_move_points:
                self.repository.resolver_previsao_mercado(item["id"], future, None, None, None)
                continue
            label = int(movement > 0)
            features = np.asarray(json.loads(item["features_json"]), dtype=float)
            if features.shape != (FEATURE_COUNT,) or not np.all(np.isfinite(features)):
                continue
            # A probabilidade armazenada é a que existia antes de conhecer o resultado.
            p = min(1.0 - 1e-9, max(1e-9, float(item["probability_up"])))
            brier = (p - label) ** 2
            log_loss = -(label * math.log(p) + (1 - label) * math.log(1 - p))
            self._update(features, label)
            self.repository.resolver_previsao_mercado(item["id"], future, label, brier, log_loss)
            trained += 1
        if trained:
            self._save_state()

        features = self.extract_features(df)
        if features is None:
            return {"ready": False, "prob_up": 0.5, "prob_down": 0.5,
                    "samples": self.samples, "direction": "NEUTRO",
                    "reason": "Dados insuficientes para reconhecer padrões."}

        p_up = self._sigmoid(float(np.dot(self.weights, features) + self.bias))
        candle_time = str(pd.to_datetime(df["time"].iloc[-1]))
        self.repository.salvar_previsao_mercado({
            "symbol": symbol, "candle_time": candle_time,
            "horizon": self.horizon, "reference_close": float(closes.iloc[-1]),
            "features_json": json.dumps(features.tolist()),
            "probability_up": p_up, "model_version": MODEL_VERSION,
            "execution_mode": str(execution_mode),
        })
        direction = self._direction(p_up)
        ready = self.samples >= self.min_samples
        metrics = self.repository.metricas_previsoes(symbol, limit=200)
        return {
            "ready": ready, "prob_up": p_up, "prob_down": 1.0 - p_up,
            "samples": self.samples, "min_samples": self.min_samples,
            "direction": direction,
            "reason": ("Probabilidade direcional acima do limite." if direction != "NEUTRO"
                       else "Aguardando amostras suficientes ou vantagem estatística."),
            "execute": bool(ready and self.auto_enabled and direction != "NEUTRO"),
            "automatic_execution_enabled": self.auto_enabled,
            "horizon": self.horizon, "trained_now": trained,
            "metrics": metrics, "model_version": MODEL_VERSION,
        }

    def walk_forward(self, df: pd.DataFrame, start: int = 100) -> Dict[int, Dict[str, Any]]:
        """Backtest cronológico: cada rótulo só atualiza o modelo após o horizonte."""
        predictions: Dict[int, Dict[str, Any]] = {}
        pending = {}
        for i in range(max(25, start), len(df)):
            # Primeiro prevê o candle atual sem conhecer seu fechamento futuro.
            features = self.extract_features(df.iloc[:i + 1])
            if features is None:
                continue
            p_up = self._sigmoid(float(np.dot(self.weights, features) + self.bias))
            direction = self._direction(p_up)
            predictions[i] = {
                "prob_up": p_up, "prob_down": 1.0 - p_up,
                "samples": self.samples, "ready": self.samples >= self.min_samples,
                "direction": direction,
            }
            pending[i] = (features, float(df.iloc[i]["close"]), p_up)

            # Só agora o fechamento do candle i pode resolver a previsão i-horizon.
            old_index = i - self.horizon
            if old_index in pending:
                old_features, old_close, old_probability = pending.pop(old_index)
                movement = float(df.iloc[i]["close"]) - old_close
                if abs(movement) >= self.min_move_points:
                    self._update(old_features, int(movement > 0))
        return predictions
