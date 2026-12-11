import importlib.util
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

_module_spec = importlib.util.spec_from_file_location(
    "grb_adaptive_market_learner",
    Path(__file__).with_name("adaptive_market_learner.py"),
)
_module = importlib.util.module_from_spec(_module_spec)
_module_spec.loader.exec_module(_module)
AdaptiveMarketLearner = _module.AdaptiveMarketLearner


def make_candles(size=140):
    index = np.arange(size, dtype=float)
    close = 100000.0 + index * 1.7 + np.sin(index / 3.0) * 18.0
    open_price = close - np.cos(index / 4.0) * 4.0
    high = np.maximum(open_price, close) + 3.0 + (index % 3)
    low = np.minimum(open_price, close) - 3.0 - (index % 2)
    return pd.DataFrame({
        "time": pd.date_range("2026-01-01 09:00:00", periods=size, freq="min"),
        "open": open_price,
        "high": high,
        "low": low,
        "close": close,
        "tick_volume": 100 + (index % 17) * 4,
    })


class AdaptiveMarketLearnerTests(unittest.TestCase):
    def test_feature_vector_has_fixed_finite_shape(self):
        features = AdaptiveMarketLearner.extract_features(make_candles())
        self.assertEqual(features.shape, (14,))
        self.assertTrue(np.isfinite(features).all())

    def test_walk_forward_does_not_use_future_candles(self):
        candles = make_candles()
        changed_future = candles.copy()
        changed_future.loc[60:, ["open", "high", "low", "close"]] *= 1.25

        config = {"horizonte_velas": 3, "min_amostras": 20}
        first = AdaptiveMarketLearner(config=config, persist=False).walk_forward(candles, start=30)
        second = AdaptiveMarketLearner(config=config, persist=False).walk_forward(changed_future, start=30)

        for index in range(30, 60):
            self.assertAlmostEqual(
                first[index]["prob_up"], second[index]["prob_up"], places=12
            )

    def test_labels_are_used_only_after_configured_horizon(self):
        learner = AdaptiveMarketLearner(
            config={"horizonte_velas": 3, "min_amostras": 20, "movimento_minimo_pontos": 0},
            persist=False,
        )
        predictions = learner.walk_forward(make_candles(), start=30)
        self.assertEqual(predictions[33]["samples"], 1)
        self.assertEqual(predictions[34]["samples"], 2)


    def test_neutral_moves_do_not_increase_training_samples(self):
        candles = make_candles()
        learner = AdaptiveMarketLearner(
            config={"horizonte_velas": 3, "min_amostras": 20,
                    "movimento_minimo_pontos": 100000},
            persist=False,
        )
        predictions = learner.walk_forward(candles, start=30)
        self.assertEqual(learner.samples, 0)
        self.assertTrue(all(item["direction"] == "NEUTRO" for item in predictions.values()))

    def test_direction_has_neutral_zone(self):
        learner = AdaptiveMarketLearner(
            config={"min_amostras": 20, "probabilidade_minima": 0.60},
            persist=False,
        )
        learner.samples = 20
        self.assertEqual(learner._direction(0.70), "COMPRA")
        self.assertEqual(learner._direction(0.30), "VENDA")
        self.assertEqual(learner._direction(0.50), "NEUTRO")


if __name__ == "__main__":
    unittest.main()
