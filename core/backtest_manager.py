import MetaTrader5 as mt5
import pandas as pd
from datetime import datetime, timedelta
import random
import os
import json

from core.ativos import ContratoManager
from machine_learning.regime_classifier import RegimeClassifier
from core.adaptive_market_learner import AdaptiveMarketLearner
from core.regime_mercado import RegimeMercado


class BacktestManager:
    def __init__(self):
        self.is_running = False
        self.progress = 0
        self.results = []
        self.equity_curve = [1000]
        self.initial_balance = 1000.0
        self.current_prob = 0
        self.current_date = ""
        self.regime_ia = RegimeClassifier()
        self.regime_estatistico = RegimeMercado()

    def _carregar_config(self):
        caminho = "configuracoes.json"
        if os.path.exists(caminho):
            with open(caminho, "r", encoding="utf-8") as f:
                return json.load(f)
        return {}

    def executar_simulacao(self, ativo_nome, inicio_str=None, fim_str=None, aleatorio=False):
        if not mt5.initialize():
            return {"error": "MT5 não iniciado"}

        config = self._carregar_config()
        self.is_running = True
        self.results = []
        self.equity_curve = [1000]
        self.progress = 0

        ativo = ContratoManager.obter_ativo_atual(ativo_nome)
        prefixo = "WIN" if "WIN" in ativo_nome.upper() else "FOREX"

        if aleatorio:
            fim = datetime.now() - timedelta(days=random.randint(5, 60))
            inicio = fim - timedelta(days=15)
        else:
            inicio = datetime.strptime(inicio_str, "%Y-%m-%d")
            fim = datetime.strptime(fim_str, "%Y-%m-%d")

        rates = mt5.copy_rates_range(ativo, mt5.TIMEFRAME_M1, inicio, fim)
        if rates is None or len(rates) == 0:
            self.is_running = False
            return {"error": "Sem dados"}

        df = pd.DataFrame(rates)
        df["time"] = pd.to_datetime(df["time"], unit="s")
        df = df.set_index("time").between_time("09:05", "17:30").reset_index()
        total_steps = len(df)

        risk_config = config.get("gestao_risco", {})
        initial_balance = (
            float(risk_config.get("saldo_manual", 1000.0))
            if risk_config.get("usar_saldo_manual", True) else 1000.0
        )
        saldo = initial_balance
        self.initial_balance = initial_balance
        self.equity_curve = [initial_balance]
        daily_loss_limit = initial_balance * float(risk_config.get("max_drawdown_diario_pct", 15.0)) / 100.0
        daily_profit_target = initial_balance * float(risk_config.get("meta_diaria_pct", 5.0)) / 100.0
        max_trades_day = int(config.get("sistema_decisao", {}).get("max_trades_dia_por_ativo", 10))
        max_consecutive_losses = int(risk_config.get("max_losses_seguidos", 2))
        daily_pnl = 0.0
        consecutive_losses = 0
        trades_day = 0
        current_day = None
        stop_diario_atingido = False

        p_ativo = config.get("parametros_ativos", {}).get(prefixo, {})
        ai_config = config.get("aprendizado_ia", {})
        costs = ai_config.get("custos_simulacao", {})
        slippage = max(0.0, float(costs.get("slippage_pontos", 5.0)))
        commission = max(0.0, float(costs.get("corretagem_por_contrato", 0.0)))
        point_value = max(0.01, float(costs.get("valor_por_ponto", 0.20)))

        learner = AdaptiveMarketLearner(repository=None, config=ai_config, persist=False)
        print("Executando validação walk-forward do aprendizado adaptativo...")
        adaptive_predictions = learner.walk_forward(df, start=100)
        print("Validação walk-forward concluída.")

        i = 100
        while i < total_steps - 241:
            if not self.is_running:
                break

            self.progress = int((i / total_steps) * 100)
            candle_day = pd.Timestamp(df.iloc[i]["time"]).date()
            if candle_day != current_day:
                current_day = candle_day
                daily_pnl = 0.0
                consecutive_losses = 0
                trades_day = 0
                stop_diario_atingido = False

            if stop_diario_atingido or trades_day >= max_trades_day or consecutive_losses >= max_consecutive_losses:
                i += 1
                continue

            p_info = adaptive_predictions.get(i, {
                "prob_up": 0.5, "prob_down": 0.5,
                "direction": "NEUTRO", "ready": False, "samples": 0
            })
            direction = p_info["direction"]
            probability = round(max(p_info["prob_up"], p_info["prob_down"]) * 100.0, 2)
            self.current_prob = probability
            self.current_date = df.iloc[i]["time"].strftime("%d/%m %H:%M")

            window = df.iloc[max(0, i - 99):i + 1]
            regime_name = self.regime_ia.detectar_regime(window)
            regime_config = self.regime_ia.obter_config_por_regime(regime_name)

            # A mesma regra probabilística usada no cérebro ao vivo.
            should_simulate = bool(p_info["ready"] and direction in ("COMPRA", "VENDA"))
            if not should_simulate:
                i += 1
                continue

            # O sinal nasce no fechamento do candle i; execução simulada no próximo open.
            entry_index = i + 1
            entry_price = float(df.iloc[entry_index]["open"])
            atr = self.regime_estatistico.calcular_atr(window)
            scale = 0.35 if saldo < 400 else (0.70 if saldo < 1000 else 1.0)
            multiplier_sl = float(regime_config.get("sl_mult") or p_ativo.get("sl_atr_mult", 3.0))
            multiplier_tp = float(regime_config.get("tp_mult") or p_ativo.get("tp_atr_mult", 7.0))
            multiplier_sl = max(multiplier_sl, 0.01)

            stop_points = max(
                float(p_ativo.get("min_sl", 300)),
                round(atr * multiplier_sl * scale)
            )
            minimum_target = 550 if prefixo == "WIN" else 0
            target_points = max(
                minimum_target,
                round(stop_points * (multiplier_tp / multiplier_sl))
            )
            be_trigger = float(p_ativo.get("be_gatilho", 150 if prefixo == "WIN" else 50))
            be_offset = float(p_ativo.get("be_offset", 30 if prefixo == "WIN" else 10))
            trail_start = float(p_ativo.get("trail_inicio", 400 if prefixo == "WIN" else 15))
            trail_distance = float(p_ativo.get("trail_dist", 300 if prefixo == "WIN" else 10))

            capital_per_contract = max(1.0, float(risk_config.get("capital_por_contrato", 2000.0)))
            volume = min(
                float(p_ativo.get("max_lote", 10.0)),
                max(1.0, float(int(saldo / capital_per_contract)))
            )
            spread = (
                max(0.0, float(df.iloc[entry_index].get("spread", 0.0)))
                if "spread" in df.columns else 0.0
            )
            round_trip_cost_points = (
                (2.0 * slippage) + spread + ((commission * volume) / point_value)
            )

            if direction == "COMPRA":
                stop_price = entry_price - stop_points
                target_price = entry_price + target_points
            else:
                stop_price = entry_price + stop_points
                target_price = entry_price - target_points

            gross_points = 0.0
            exit_index = None
            for j in range(entry_index, min(entry_index + 240, total_steps)):
                candle_high = float(df.iloc[j]["high"])
                candle_low = float(df.iloc[j]["low"])
                if direction == "COMPRA":
                    if candle_low <= stop_price:
                        gross_points, exit_index = stop_price - entry_price, j
                        break
                    if candle_high >= target_price:
                        gross_points, exit_index = target_points, j
                        break

                    favorable_points = candle_high - entry_price
                    if favorable_points >= be_trigger:
                        stop_price = max(stop_price, entry_price + be_offset)
                    if favorable_points >= trail_start:
                        stop_price = max(stop_price, candle_high - trail_distance)
                    if candle_low <= stop_price:
                        gross_points, exit_index = stop_price - entry_price, j
                        break
                else:
                    if candle_high >= stop_price:
                        gross_points, exit_index = entry_price - stop_price, j
                        break
                    if candle_low <= target_price:
                        gross_points, exit_index = target_points, j
                        break

                    favorable_points = entry_price - candle_low
                    if favorable_points >= be_trigger:
                        stop_price = min(stop_price, entry_price - be_offset)
                    if favorable_points >= trail_start:
                        stop_price = min(stop_price, candle_low + trail_distance)
                    if candle_high >= stop_price:
                        gross_points, exit_index = entry_price - stop_price, j
                        break

            if exit_index is None:
                exit_index = min(entry_index + 239, total_steps - 1)
                final_close = float(df.iloc[exit_index]["close"])
                gross_points = (
                    final_close - entry_price
                    if direction == "COMPRA" else entry_price - final_close
                )

            net_points = gross_points - round_trip_cost_points
            financial_result = net_points * point_value * volume
            saldo += financial_result
            daily_pnl += financial_result
            trades_day += 1
            if financial_result < 0:
                consecutive_losses += 1
            elif financial_result > 0:
                consecutive_losses = 0

            if daily_pnl <= -daily_loss_limit or daily_pnl >= daily_profit_target:
                stop_diario_atingido = True

            self.results.append({
                "data": self.current_date,
                "tipo": direction,
                "prob": f"{probability}%",
                "pnl": round(net_points, 0),
                "resultado": round(financial_result, 2),
                "saldo_momento": round(saldo, 2),
            })
            self.equity_curve.append(round(saldo, 2))

            # Não abre nova posição enquanto a simulada anterior estiver aberta.
            i = exit_index + 1

        self.progress = 100
        self.is_running = False
        return {"status": "concluido"}


backtest_singleton = BacktestManager()
