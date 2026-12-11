import sqlite3
import os
import json
import pandas as pd

class RiskAdaptive:
    """
    GERENCIAMENTO DE RISCO ADAPTATIVO DINÂMICO
    Calcula o risco baseado na curva de equidade e performance recente.
    """
    def __init__(self, db_path="trader_ia.db"):
        self.db_path = db_path
        self.config = self._carregar_config()

    def _carregar_config(self):
        try:
            if os.path.exists("configuracoes.json"):
                with open("configuracoes.json", 'r', encoding='utf-8') as f:
                    cfg = json.load(f)
                    return {
                        "risco_base": cfg.get("risco_base_pct", 1.0),
                        "params": cfg.get("gestao_risco", {}).get("risco_dinamico", {})
                    }
        except: pass
        return {"risco_base": 1.0, "params": {"min_risco": 0.25, "max_risco": 2.0}}

    def calcular_percentual_risco(self):
        if not self.config["params"].get("habilitado", True):
            return self.config["risco_base"]

        try:
            if not os.path.exists(self.db_path): return self.config["risco_base"]

            conn = sqlite3.connect(self.db_path)
            df = pd.read_sql("SELECT lucro FROM operacoes WHERE lucro != 0 ORDER BY id DESC LIMIT 20", conn)
            conn.close()

            if len(df) < 5: return self.config["risco_base"]

            # Lógica Matemática: Risco proporcional ao Winrate
            winrate = (len(df[df['lucro'] > 0]) / len(df))

            # Mapeia linearmente winrate (0% a 100%) para (min_risco a max_risco)
            min_r = self.config["params"].get("min_risco", 0.25)
            max_r = self.config["params"].get("max_risco", 2.0)

            risco_calculado = min_r + (winrate * (max_r - min_r))

            # Pequeno ajuste de "Skin in the game": se lucro total recente < 0, reduz risco
            if df['lucro'].sum() < 0:
                risco_calculado *= 0.7

            return round(max(min_r, min(max_r, risco_calculado)), 2)
        except:
            return self.config["risco_base"]
