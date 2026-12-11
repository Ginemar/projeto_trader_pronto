import MetaTrader5 as mt5
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
import random
import os
import json
import sys

from machine_learning.modelo_ia import TradingIA
from core.orquestrador import OrquestradorGlobal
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
        self.current_prob = 0
        self.current_date = ""
        self.ia = None
        self.orquestrador = None
        self.regime_ia = RegimeClassifier()
        self.regime_estatistico = RegimeMercado()

    def _carregar_config(self):
        caminho = "configuracoes.json"
        if os.path.exists(caminho):
            with open(caminho, 'r', encoding='utf-8') as f:
                return json.load(f)
        return {}

    def executar_simulacao(self, ativo_nome, inicio_str=None, fim_str=None, aleatorio=False):
        if not mt5.initialize(): return {"error": "MT5 não iniciado"}
        if self.ia is None: self.ia = TradingIA()
        if self.orquestrador is None: self.orquestrador = OrquestradorGlobal()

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
            inicio = datetime.strptime(inicio_str, '%Y-%m-%d')
            fim = datetime.strptime(fim_str, '%Y-%m-%d')

        rates = mt5.copy_rates_range(ativo, mt5.TIMEFRAME_M1, inicio, fim)
        if rates is None or len(rates) == 0:
            self.is_running = False
            return {"error": "Sem dados"}

        df = pd.DataFrame(rates)
        df['time'] = pd.to_datetime(df['time'], unit='s')
        df = df.set_index('time').between_time('09:05', '17:30').reset_index()

        total_steps = len(df)
        saldo = 1000

        # Parâmetros do Ativo
        p_ativo = config.get("parametros_ativos", {}).get(prefixo, {})

        # Mesmo algoritmo e limite probabilístico do cérebro principal.
        # O histórico é percorrido em ordem: nenhum candle futuro é usado na previsão.
        learner = AdaptiveMarketLearner(repository=None,
            config=config.get("aprendizado_ia", {}), persist=False)
        print("Executando validação walk-forward do aprendizado adaptativo...")
        adaptive_predictions = learner.walk_forward(df, start=100)
        print("Validação walk-forward concluída.")

        i = 100
        while i < total_steps - 120:
            if not self.is_running: break

            self.progress = int((i / total_steps) * 100)

            # A previsão é calculada apenas com candles disponíveis até i.
            p_info = adaptive_predictions.get(i, {
                "prob_up": 0.5, "prob_down": 0.5,
                "direction": "NEUTRO", "ready": False, "samples": 0
            })
            voto_str = p_info["direction"]
            prob_base = round(max(p_info["prob_up"], p_info["prob_down"]) * 100.0, 2)
            res_ia = {"prob": prob_base, "voto_final": voto_str}
            decisao = {
                "executar": bool(p_info["ready"] and voto_str in ("COMPRA", "VENDA")),
                "direcao": voto_str,
                "score": max(p_info["prob_up"], p_info["prob_down"]),
            }

            self.current_prob = prob_base
            self.current_date = df.iloc[i]['time'].strftime('%d/%m %H:%M')

            janela = df.iloc[i-100:i]
            regime_nome = self.regime_ia.detectar_regime(janela)
            regime_config = self.regime_ia.obter_config_por_regime(regime_nome)

            # A entrada não depende de consenso com regime, macro ou indicadores.
            # O regime continua sendo usado somente para dimensionar saídas/risco.

            # DEBUG BACKTEST
            if res_ia['prob'] > 40 and i % 60 == 0:
                print(f"  [DEBUG {self.current_date}] IA: {res_ia['voto_final']} ({res_ia['prob']:.1f}%) | Score: {decisao['score']:.3f} | Exec: {decisao['executar']}")

            if decisao["executar"]:
                direcao = decisao['direcao']
                preco_entrada = df.iloc[i]['close']

                # --- CÁLCULO DE SL/TP DINÂMICO (IGUAL AO CEREBRO.PY) ---
                atr = self.regime_estatistico.calcular_atr(janela)
                mult_sl = regime_config.get("sl_mult") or p_ativo.get("sl_atr_mult", 3.0)
                mult_tp = regime_config.get("tp_mult") or p_ativo.get("tp_atr_mult", 7.0)

                sl_pts = max(p_ativo.get("min_sl", 100), round(atr * mult_sl))
                tp_pts = round(sl_pts * (mult_tp / mult_sl))

                resultado_pontos = 0
                custos = config.get("aprendizado_ia", {}).get("custos_simulacao", {})
                slippage = max(0.0, float(custos.get("slippage_pontos", 5.0)))
                commission = max(0.0, float(custos.get("corretagem_por_contrato", 0.0)))
                point_value = max(0.01, float(custos.get("valor_por_ponto", 0.20)))
                spread_points = max(0.0, float(df.iloc[i].get("spread", 0.0))) if "spread" in df.columns else 0.0
                round_trip_cost_points = (2.0 * slippage) + spread_points + (commission / point_value)

                # Simulação da movimentação do preço
                for j in range(i+1, min(i+240, total_steps)): # Aumentado tempo de permanência
                    p_high = df.iloc[j]['high']
                    p_low = df.iloc[j]['low']

                    if direcao == "COMPRA":
                        if p_low <= preco_entrada - sl_pts:
                            resultado_pontos = -sl_pts; break
                        if p_high >= preco_entrada + tp_pts:
                            resultado_pontos = tp_pts; break
                    else:
                        if p_high >= preco_entrada + sl_pts:
                            resultado_pontos = -sl_pts; break
                        if p_low <= preco_entrada - tp_pts:
                            resultado_pontos = tp_pts; break

                if resultado_pontos == 0: # Expirou tempo
                    resultado_pontos = (df.iloc[min(i+239, total_steps-1)]['close'] - preco_entrada) * (1 if direcao == "COMPRA" else -1)

                resultado_pontos_liquido = resultado_pontos - round_trip_cost_points
                saldo += resultado_pontos_liquido * point_value
                self.results.append({
                    "data": self.current_date,
                    "tipo": direcao,
                    "prob": f"{prob_base}%",
                    "pnl": round(resultado_pontos_liquido, 0),
                    "resultado": round(resultado_pontos_liquido * point_value, 2),
                    "saldo_momento": round(saldo, 2)
                })
                self.equity_curve.append(round(saldo, 2))
                i += 120 # Pula o tempo do trade
            else:
                i += 1

        self.progress = 100
        self.is_running = False
        return {"status": "concluido"}

backtest_singleton = BacktestManager()
