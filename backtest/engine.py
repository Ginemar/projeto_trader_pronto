import pandas as pd
import numpy as np
import MetaTrader5 as mt5
from core.regime_mercado import RegimeMercado
from core.liquidez import Liquidez
from core.confluencia import MotorConfluencia
from core.filtro_horario import FiltroHorario
from core.indicadores_institucionais import IndicadoresInstitucionais
from machine_learning.modelo_ia import TradingIA
from core.orquestrador import OrquestradorGlobal
from agentes.agente_mercado import AgenteMercado
from agentes.agente_contexto import AgenteContexto
from core.adaptive_market_learner import AdaptiveMarketLearner
import json
import os

class BacktestEngine:
    def __init__(self, ativo="WIN"):
        self.ativo = ativo
        self.regime_analisador = RegimeMercado()
        self.liquidez_analisador = Liquidez()
        self.orquestrador = OrquestradorGlobal()
        self.ia = TradingIA()
        self.filtro_horario = FiltroHorario()
        self.indicadores = IndicadoresInstitucionais()
        self.confluencia = MotorConfluencia()

        self.resultados = []
        try:
            with open("configuracoes.json", "r", encoding="utf-8") as handle:
                self.config = json.load(handle)
        except Exception:
            self.config = {}
        self.custos_simulacao = self.config.get("aprendizado_ia", {}).get("custos_simulacao", {})

    def executar(self, df):
        # print(f"Iniciando Backtest em {len(df)} candles...")
        self.resultados = []

        learner = AdaptiveMarketLearner(repository=None,
            config=self.config.get("aprendizado_ia", {}), persist=False)
        adaptive_predictions = learner.walk_forward(df, start=100)

        ultima_execucao = 0
        trades_hoje = 0
        data_atual = None
        stop_diario_atingido = False

        # Otimização: Converter data uma vez
        df['time_dt'] = pd.to_datetime(df['time'], unit='s')

        # Precisamos de pelo menos 100 candles para começar
        for i in range(100, len(df) - 50, 5): # Analisa a cada 5 minutos para velocidade
            # Otimização: Janela deslizante de 200 candles em vez de cópia completa
            df_slice = df.iloc[max(0, i-200) : i+1].copy()
            data_candle = df_slice['time_dt'].iloc[-1]

            # Reset diário
            if data_atual != data_candle.date():
                data_atual = data_candle.date()
                trades_hoje = 0
                stop_diario_atingido = False

            if stop_diario_atingido: continue
            if trades_hoje >= 8: continue # Aumentado limite diário
            if i - ultima_execucao < 15: continue # Cooldown menor para pegar mais trades (15 min)

            # 0. Filtro de Horário
            if not self.filtro_horario.permitido(horario_custom=data_candle)["permitido"]:
                continue

            # 1. Indicadores e Regime
            regime = self.regime_analisador.detectar(df_slice)
            atr = self.regime_analisador.calcular_atr(df_slice)

            # Simulação VWAP no Backtest (Simplificada via M1)
            # Filtra o dia atual do DataFrame original para ter o VWAP correto
            df_dia = df[(df['time_dt'].dt.date == data_candle.date()) & (df.index <= i)].copy()
            if not df_dia.empty:
                df_dia['tp'] = (df_dia['high'] + df_dia['low'] + df_dia['close']) / 3
                vwap_val = (df_dia['tp'] * df_dia['tick_volume']).sum() / df_dia['tick_volume'].sum()
                std_vwap = (df_dia['tp'] - vwap_val).std()
                vwap_data = {
                    "vwap": vwap_val,
                    "banda_superior": vwap_val + (std_vwap * 2),
                    "banda_inferior": vwap_val - (std_vwap * 2)
                }
            else: vwap_data = None

            # Simulação Imbalance Simplificada
            c = df_slice.iloc[-1]
            imbalance = "EQUILIBRIO"
            if c['tick_volume'] > df_slice['tick_volume'].tail(20).mean() * 1.5:
                imbalance = "IMBALANCE_COMPRA" if c['close'] > c['open'] else "IMBALANCE_VENDA"

            # 2. SMC e Liquidez
            fvgs = self.liquidez_analisador.detectar_fvg(df_slice)
            stop_hunt = self.liquidez_analisador.detectar_stop_hunt(df_slice)

            # 3. Microestrutura
            micro_res = {"status": "NEUTRO", "buy_vol": 0, "sell_vol": 0, "delta": 0, "divergencia": False}
            if abs(c['close'] - c['open']) > (c['high'] - c['low']) * 0.6:
                micro_res["status"] = "COMPRA_FORTE" if c['close'] > c['open'] else "VENDA_FORTE"

            # 4. Núcleo compartilhado de probabilidade direcional.
            p_info = adaptive_predictions.get(i, {
                "prob_up": 0.5, "prob_down": 0.5,
                "direction": "NEUTRO", "ready": False
            })
            preco_agora = c['close']
            ia_res = {
                "prob": round(max(p_info["prob_up"], p_info["prob_down"]) * 100.0, 2),
                "voto_final": p_info["direction"]
            }
            decisao = {
                "executar": bool(p_info["ready"] and p_info["direction"] in ("COMPRA", "VENDA")),
                "direcao": p_info["direction"],
                "score": max(p_info["prob_up"], p_info["prob_down"])
            }

            if decisao['executar']:
                # Calcula SL e TP Dinâmicos (Ajustado para Forex vs B3)
                symbol_info = mt5.symbol_info(self.ativo)
                is_forex = symbol_info.digits >= 4 if symbol_info else False

                if is_forex:
                    # Forex: ATR costuma ser 0.00010 (1 pip).
                    # Usamos 15 pips de stop base ou 2x ATR
                    sl_pips = max(12, round(atr / symbol_info.point * 1.5))
                    tp_pips = round(sl_pips * 2.5) # Payoff 1:2.5 para Forex

                    sl = sl_pips * symbol_info.point
                    tp = tp_pips * symbol_info.point
                    # No simulador de trade futuro, ele espera 'pontos' inteiros se não for forex
                    # mas para forex passaremos o valor bruto e ajustaremos lá
                    resultado = self._simular_trade_futuro_forex(df, i, decisao['direcao'], sl, tp)
                elif "WDO" in self.ativo:
                    sl = max(3.0, round(atr * 1.5, 1))
                    tp = round(sl * 3.0, 1)
                    resultado = self._simular_trade_futuro(df, i, decisao['direcao'], sl, tp)
                else:
                    sl = max(100, round(atr * 2.0, 0))
                    tp = round(sl * 3.5, 0)
                    resultado = self._simular_trade_futuro(df, i, decisao['direcao'], sl, tp)

                self.resultados.append(resultado)
                ultima_execucao = i
                trades_hoje += 1

            # Monitoramento de Oportunidades Perdidas (Agente Catalisador)
            decisao_log = decisao.copy()
            decisao_log["ia_prob"] = ia_res.get('prob', 0)
            self.orquestrador.agente_catalisador.monitorar_oportunidades_perdidas(
                self.ativo, df_slice, False, decisao_log,
                tempo_agora=data_candle.timestamp(),
                regime=regime.get("regime", "NORMAL")
            )

        return self.resultados

    def _simular_trade_futuro(self, df, index_entrada, direcao, sl_pts, tp_pts):
        preco_entrada = df['close'].iloc[index_entrada]
        custo = self._custo_execucao_pontos(df, index_entrada)

        if direcao == "COMPRA":
            sl = preco_entrada - sl_pts
            tp = preco_entrada + tp_pts
        else:
            sl = preco_entrada + sl_pts
            tp = preco_entrada - tp_pts

        for j in range(index_entrada + 1, min(index_entrada + 120, len(df))): # Aumentado para 120 min
            high = df['high'].iloc[j]
            low = df['low'].iloc[j]

            if direcao == "COMPRA":
                if low <= sl: return {"lucro": -sl_pts - custo, "resultado": "LOSS", "index": index_entrada}
                if high >= tp: return {"lucro": tp_pts - custo, "resultado": "WIN", "index": index_entrada}
            else:
                if high >= sl: return {"lucro": -sl_pts - custo, "resultado": "LOSS", "index": index_entrada}
                if low <= tp: return {"lucro": tp_pts - custo, "resultado": "WIN", "index": index_entrada}

        preco_fim = df['close'].iloc[min(index_entrada + 119, len(df)-1)]
        lucro = (preco_fim - preco_entrada) if direcao == "COMPRA" else (preco_entrada - preco_fim)
        return {"lucro": lucro - custo, "resultado": "TIME_EXIT", "index": index_entrada}

    def _custo_execucao_pontos(self, df, index_entrada):
        slippage = max(0.0, float(self.custos_simulacao.get("slippage_pontos", 5.0)))
        commission = max(0.0, float(self.custos_simulacao.get("corretagem_por_contrato", 0.0)))
        point_value = max(0.01, float(self.custos_simulacao.get("valor_por_ponto", 0.20)))
        spread = max(0.0, float(df.iloc[index_entrada].get("spread", 0.0))) if "spread" in df.columns else 0.0
        return (2.0 * slippage) + spread + (commission / point_value)

    def _simular_trade_futuro_forex(self, df, index_entrada, direcao, sl_preco_delta, tp_preco_delta):
        preco_entrada = df['close'].iloc[index_entrada]
        point = mt5.symbol_info(self.ativo).point

        if direcao == "COMPRA":
            sl = preco_entrada - sl_preco_delta
            tp = preco_entrada + tp_preco_delta
        else:
            sl = preco_entrada + sl_preco_delta
            tp = preco_entrada - tp_preco_delta

        for j in range(index_entrada + 1, min(index_entrada + 240, len(df))): # Forex demora mais pra andar
            high = df['high'].iloc[j]
            low = df['low'].iloc[j]

            if direcao == "COMPRA":
                if low <= sl: return {"lucro": -(sl_preco_delta/point), "resultado": "LOSS", "index": index_entrada}
                if high >= tp: return {"lucro": (tp_preco_delta/point), "resultado": "WIN", "index": index_entrada}
            else:
                if high >= sl: return {"lucro": -(sl_preco_delta/point), "resultado": "LOSS", "index": index_entrada}
                if low <= tp: return {"lucro": (tp_preco_delta/point), "resultado": "WIN", "index": index_entrada}

        preco_fim = df['close'].iloc[min(index_entrada + 239, len(df)-1)]
        lucro_pontos = (preco_fim - preco_entrada)/point if direcao == "COMPRA" else (preco_entrada - preco_fim)/point
        return {"lucro": lucro_pontos, "resultado": "TIME_EXIT", "index": index_entrada}
