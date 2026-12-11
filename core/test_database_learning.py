import importlib.util
import os
import tempfile
import unittest
from pathlib import Path

_module_spec = importlib.util.spec_from_file_location(
    "grb_database",
    Path(__file__).with_name("database.py"),
)
_module = importlib.util.module_from_spec(_module_spec)
_module_spec.loader.exec_module(_module)
Database = _module.Database


class DatabaseLearningMemoryTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.previous_cwd = os.getcwd()
        os.chdir(self.temp_dir.name)
        self.database = Database()

    def tearDown(self):
        self.database.fechar()
        os.chdir(self.previous_cwd)
        self.temp_dir.cleanup()

    def test_prediction_lifecycle_and_metrics(self):
        self.database.salvar_previsao_mercado({
            "symbol": "WIN",
            "candle_time": "2026-01-01 10:00:00",
            "horizon": 5,
            "reference_close": 100000.0,
            "features_json": "[0, 0, 0]",
            "probability_up": 0.7,
            "model_version": "test",
            "execution_mode": "demo",
        })
        pending = self.database.obter_previsoes_pendentes("WIN")
        self.assertEqual(len(pending), 1)
        self.database.resolver_previsao_mercado(
            pending[0]["id"], 100050.0, 1, 0.09, 0.3566749439
        )
        self.assertEqual(self.database.obter_previsoes_pendentes("WIN"), [])
        metrics = self.database.metricas_previsoes("WIN")
        self.assertEqual(metrics["resolved_predictions"], 1)
        self.assertAlmostEqual(metrics["brier_score"], 0.09, places=6)

    def test_neutral_outcome_is_not_counted_as_directional_loss(self):
        self.database.salvar_previsao_mercado({
            "symbol": "WIN",
            "candle_time": "2026-01-01 10:01:00",
            "horizon": 5,
            "reference_close": 100000.0,
            "features_json": "[0, 0, 0]",
            "probability_up": 0.5,
            "model_version": "test",
            "execution_mode": "real",
        })
        pending = self.database.obter_previsoes_pendentes("WIN")
        self.database.resolver_previsao_mercado(
            pending[0]["id"], 100001.0, None, None, None
        )
        self.assertEqual(self.database.metricas_previsoes("WIN"), {})


if __name__ == "__main__":
    unittest.main()
