"""Aprendizado direcional online para o WIN.

O mesmo modelo e os mesmos parâmetros são usados em qualquer ambiente de execução.
O modo de execução é armazenado apenas como metadado para auditoria; nunca participa
da extração de atributos, do treinamento ou da decisão.
"""
from __future__ import annotations

import json
import math
from typing import Any, Dict, Optional

import numpy as np
import pandas as pd


MODEL_KEY = "grb_adaptive_directional_v1"
MODEL_VERSION = "1.0.0"


class AdaptiveMarketLearner:
    """Regressão logística online treinada somente após o horizonte observado."""

    def __init__(self, repository, config: Optional[Dict[str, Any]] = None):
        self.repository = repository
        self.config = config or {}
        self.horizon = max(1, int(self.config.get("horizonte_velas", 5)))
        self.min_samples = max(20, int(self.config.get("min_amostras", 80)))
        self.learning_rate = float(self.config.get("taxa_aprendizado", 0.025))
        self.l2 = float(self.config.get("regularizacao_l2", 0.0005))
        self.threshold = float(self.config.get("probabilidade_minima", 0.60))
        self.auto_enabled = bool(self.config.get("operar_automaticamente", False))
        self.cost_points = max(0.0, float(self.config.get("custo_estimado_pontos", 0.0)))
        self.weights = np.zeros(14, dtype=float)
        self.bias = 0.0
        self.samples = 0
        self.last_metrics: Dict[str, float] = {}
        self._load_state()

    @staticmethod
    def _sigmoid(value: float) -> float:
        value = max(-35.0, min(35.0, float(value)))
        return 1.0 / (1.0 + math.exp(-value))

    @staticmethod
    def _features(df: pd.DataFrame) -> Optional[np.ndarray]:
        required = {"open", "high", "low", "close"}
        if not required.issubset(df.columns) or len(df) < 25:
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
            return 0.0 if base == 0 else float((last / base) - 1.0)

        candle_range = max(float(high.iloc[-1] - low.iloc[-1]), 1e-9)
        body = float(close.iloc[-1] - opn.iloc[-1])
        upper = float(high.iloc[-1] - max(close.iloc[-1], opn.iloc[-1]))
        lower = float(min(close.iloc[-1], opn.iloc[-1]) - low.iloc[-1])
        close_location = (float(close.iloc[-1]) - float(low.iloc[-1])) / candle_range

        returns = close.pct_change().replace([np.inf, -np.inf], np.nan).dropna()
        vol5 = float(returns.tail(5).std()) if len(returns) >= 5 else 0.0
        vol20 = float(returns.tail(20).std()) if len(returns) >= 20 else 0.0

        volume_ratio = 1.0
        if "tick_volume" in df.columns:
            volume = pd.to_numeric(df["tick_volume"], errors="coerce").fillna(0.0)
            mean_volume = float(volume.tail(20).mean())
            if mean_volume > 0:
                volume_ratio = max(0.0, float(volume.iloc[-1]) / mean_volume)

        raw = np.array([
            ret(1) * 1000.0, ret(2) * 1000.0, ret(3) * 1000.0,
            ret(5) * 1000.0, ret(10) * 1000.0, ret(20) * 1000.0,
            body / candle_range, upper / candle_range, lower / candle_range,
            close_location, math.log1p(volume_ratio), vol5 * 1000.0,
            vol20 * 1000.0, (vol5 - vol20) * 1000.0
        ], dtype=float)
        if not np.all(np.isfinite(raw)):
            return None
        return np.clip(raw, -5.0, 5.0)

    def _load_state(self) -> None:
        try:
            state = self.repository.load_learning_state(MODEL_KEY)
            if not state:
                return
            data = json.loads(state) if isinstance(state, str) else state
            weights = np.asarray(data.get("weights", []), dtype=float)
            if weights.shape == (14,) and np.all(np.isfinite(weights)):
                self.weights = weights
                self.bias = float(data.get("bias", 0.0))
                self.samples = max(0, int(data.get("samples", 0)))
        except Exception as exc:
            print(f"[GRB AI] Estado do modelo não carregado: {exc}")

    def _save_state(self) -> None:
        state = {
            "version": MODEL_VERSION,
            "weights": self.weights.tolist(),
            "bias": self.bias,
            "samples": self.samples,
        }
        self.repository.save_learning_state(MODEL_KEY, json.dumps(state))

    def _learn_from_resolved(self, df: pd.DataFrame, symbol: str) -> int:
        if "time" not in df.columns:
            return 0
        times = pd.to_datetime(df["time"], errors="coerce")
        closes = pd.to_numeric(df["close"], errors="coerce")
        index_by_time = {str(t): i for i, t in enumerate(times)}
        trained = 0

        for prediction in self.repository.get_pending_market_predictions(symbol):
            key = str(pd.to_datetime(prediction["candle_time"]))
            index = index_by_time.get(key)
            if index is None:
                continue
            target_index = index + int(prediction["horizon"])
            if target_index >= len(df):
                continue
            future_close = float(closes.iloc[target_index])
            reference_close = float(prediction["reference_close"])
            if not math.isfinite(future_close) or not math.isfinite(reference_close) or reference_close == 0:
                continue
            label = 1 if future_close > reference_close else 0
            x = np.asarray(json.loads(prediction["features_json"]), dtype=float)
            if x.shape != (14,) or not np.all(np.isfinite(x)):
                self.repository.resolve_market_prediction(
                    prediction["id"], future_close, label, None, None
                )
                continue

            probability = self._sigmoid(float(np.dot(self.weights, x) + self.bias))
            clipped = min(1.0 - 1e-9, max(1e-9, probability))
            brier = (probability - label) ** 2
            log_loss = -(label * math.log(clipped) + (1 - label) * math.log(1 - clipped))

            error = probability - label
            self.weights -= self.learning_rate * (error * x + self.l2 * self.weights)
            self.bias -= self.learning_rate * error
            self.samples += 1
            self.repository.resolve_market_prediction(
                prediction["id"], future_close, label, brier, log_loss
            )
            trained += 1

        if trained:
            self._save_state()
        return trained

    def evaluate(self, df: pd.DataFrame, symbol: str, execution_mode: str = "unknown") -> Dict[str, Any]:
        """Resolve previsões maduras e registra no máximo uma previsão por candle."""
        trained_now = self._learn_from_resolved(df, symbol)
        features = self._features(df)
        if features is None:
            return {
                "ready": False, "prob_up": 0.5, "prob_down": 0.5,
                "samples": self.samples, "direction": "NEUTRO",
                "reason": "Dados insuficientes para extrair padrões."
            }

        probability_up = self._sigmoid(float(np.dot(self.weights, features) + self.bias))
        probability_down = 1.0 - probability_up
        candle_time = str(pd.to_datetime(df["time"].iloc[-1])) if "time" in df.columns else ""
        close = float(df["close"].iloc[-1])

        if candle_time:
            self.repository.save_market_prediction({
                "symbol": symbol,
                "candle_time": candle_time,
                "horizon": self.horizon,
                "reference_close": close,
                "features_json": json.dumps(features.tolist()),
                "probability_up": probability_up,
                "model_version": MODEL_VERSION,
                "execution_mode": execution_mode,
            })

        ready = self.samples >= self.min_samples
        direction = "NEUTRO"
        reason = "Aguardando histórico rotulado suficiente."
        if ready:
            if probability_up >= self.threshold:
                direction, reason = "COMPRA", "Probabilidade direcional acima do limite."
            elif probability_down >= self.threshold:
                direction, reason = "VENDA", "Probabilidade direcional abaixo do limite."
            else:
                reason = "Vantagem estatística insuficiente; não operar."

        metrics = self.repository.get_prediction_metrics(symbol, limit=200)
        if metrics:
            self.last_metrics = metrics

        return {
            "ready": ready,
            "prob_up": probability_up,
            "prob_down": probability_down,
            "samples": self.samples,
            "min_samples": self.min_samples,
            "direction": direction,
            "reason": reason,
            "execute": bool(ready and self.auto_enabled and direction != "NEUTRO"),
            "automatic_execution_enabled": self.auto_enabled,
            "horizon": self.horizon,
            "trained_now": trained_now,
            "metrics": self.last_metrics,
            "model_version": MODEL_VERSION,
        }
