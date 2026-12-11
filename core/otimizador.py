import json
import os
import sys
import random
import warnings
import MetaTrader5 as mt5
import pandas as pd
# from backtest.engine import BacktestEngine # Removido import global para evitar circularidade
from backtest.metricas import MetricasBacktest
from core.status import Status

# Silencia avisos de paralelismo do Scikit-Learn durante a otimização
warnings.filterwarnings("ignore", category=UserWarning, module="sklearn.utils.parallel")

class OtimizadorPesos:
    def __init__(self):
        self.config_path = self._obter_caminho_config()

    def _obter_caminho_config(self):
        if getattr(sys, 'frozen', False):
            return os.path.join(os.path.dirname(sys.executable), "configuracoes.json")
        return os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "configuracoes.json")

    def executar_otimizacao(self, n_simulacoes=20):
        Status.mostrar("INICIANDO OTIMIZAÇÃO DE PESOS...")
        from backtest.engine import BacktestEngine

        # 1. Obter dados para teste (últimos 3000 candles)
        rates = mt5.copy_rates_from_pos("WIN$", mt5.TIMEFRAME_M1, 0, 3000)
        if rates is None: return
        df = pd.DataFrame(rates)

        Status.mostrar("PRE-CALCULANDO SINAIS DOS AGENTES (MODO TURBO)...")
        # Pre-calcula os sinais para não precisar chamar MT5 e Agentes 3000x em cada simulação
        sinais_agentes = []
        engine = BacktestEngine()

        # Faz uma única passada para coletar os votos brutos de cada agente
        for i in range(100, len(df) - 50):
            df_slice = df.iloc[max(0, i-200) : i+1]

            # Votos Simples (Simulados para velocidade no Otimizador)
            ia_res = engine.ia.predizer(df_slice)

            # Simplificação extrema para o otimizador: Macro e Contexto fixos ou baseados em EMA
            ema = df_slice['close'].ewm(span=200).mean().iloc[-1]
            macro_sinal = "COMPRA" if df_slice['close'].iloc[-1] > ema else "VENDA"
            contexto_sinal = "COMPRA" if df_slice['close'].iloc[-1] > df_slice['open'].iloc[-1] else "VENDA"

            sinais_agentes.append({
                "index": i,
                "ia": {"direcao": ia_res.get("voto_final", "NEUTRO"), "score": ia_res.get("prob", 50) / 100},
                "macro": {"direcao": macro_sinal, "score": 0.8},
                "contexto": {"direcao": contexto_sinal, "score": 0.7},
                "close": df_slice['close'].iloc[-1],
                "atr": engine.regime_analisador.calcular_atr(df_slice)
            })

        melhor_lucro = -999999
        melhores_pesos = None

        Status.mostrar(f"EXECUTANDO {n_simulacoes} SIMULAÇÕES DE PESOS...")
        for i in range(n_simulacoes):
            p_ia = random.uniform(0.1, 0.6)
            p_macro = random.uniform(0.1, 0.5)
            p_contexto = 1.0 - (p_ia + p_macro)
            if p_contexto < 0.05: p_contexto = 0.05

            pesos = {"ia": round(p_ia, 2), "macro": round(p_macro, 2), "contexto": round(p_contexto, 2)}

            lucro_simulacao = 0
            for s in sinais_agentes:
                # Cálculo de Score Combinado (Lógica do Coordenador simplificada)
                score = 0
                voto_final = "NEUTRO"

                # Soma ponderada
                if s["ia"]["direcao"] == "COMPRA": score += s["ia"]["score"] * pesos["ia"]
                elif s["ia"]["direcao"] == "VENDA": score -= s["ia"]["score"] * pesos["ia"]

                if s["macro"]["direcao"] == "COMPRA": score += s["macro"]["score"] * pesos["macro"]
                else: score -= s["macro"]["score"] * pesos["macro"]

                if s["contexto"]["direcao"] == "COMPRA": score += s["contexto"]["score"] * pesos["contexto"]
                else: score -= s["contexto"]["score"] * pesos["contexto"]

                if score > 0.65: # Gatilho de compra
                    # Simulação ultra-rápida de resultado (simplificada)
                    p_futuro = df['close'].iloc[s["index"] + 5]
                    lucro_simulacao += (p_futuro - s["close"])
                elif score < -0.65: # Gatilho de venda
                    p_futuro = df['close'].iloc[s["index"] + 5]
                    lucro_simulacao += (s["close"] - p_futuro)

            if lucro_simulacao > melhor_lucro:
                melhor_lucro = lucro_simulacao
                melhores_pesos = pesos
                print(f"Novo melhor setup! Lucro: {round(melhor_lucro, 1)} | Pesos: {pesos}")

        if melhores_pesos:
            self._salvar_melhores_pesos(melhores_pesos)
            Status.mostrar(f"PESOS OTIMIZADOS! SETUP: {melhores_pesos}")
            self._salvar_melhores_pesos(melhores_pesos)
            Status.mostrar(f"PESOS OTIMIZADOS! NOVO SETUP: {melhores_pesos}")

    def _salvar_melhores_pesos(self, pesos):
        try:
            with open(self.config_path, 'r', encoding='utf-8') as f:
                config = json.load(f)

            if "sistema_decisao" not in config:
                config["sistema_decisao"] = {}
                
            config['sistema_decisao']['pesos_agentes'] = pesos

            with open(self.config_path, 'w', encoding='utf-8') as f:
                json.dump(config, f, indent=4)
        except Exception as e:
            print(f"Erro ao salvar pesos: {e}")
