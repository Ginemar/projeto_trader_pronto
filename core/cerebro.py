import time
import pandas as pd
import numpy as np
import MetaTrader5 as mt5
import sys
import os
import json
import threading
from datetime import datetime

from core.mt5_connect import MT5Connect
from core.orquestrador import OrquestradorGlobal
from core.regime_mercado import RegimeMercado
from core.liquidez import Liquidez
from core.microestrutura import Microestrutura
from core.confluencia import MotorConfluencia
from core.executor_ordens import ExecutorOrdens
from core.filtro_horario import FiltroHorario
from core.controle_posicoes import ControlePosicoes
from core.risk_manager import RiskManager
from core.trailing_stop import TrailingStop
from core.break_even import BreakEven
from core.database import Database
from core.status import Status
from core.estado import estado
from core.estado_manager import EstadoManager
from core.ativos import ContratoManager
from core.self_evolution import SelfEvolution
from core.otimizador import OtimizadorPesos
from core.macro_analisador import MacroAnalisador
from core.indicadores_institucionais import IndicadoresInstitucionais
from machine_learning.modelo_ia import TradingIA
from core.knowledge_base import KnowledgeBase
from core.risk_adaptive import RiskAdaptive
from machine_learning.regime_classifier import RegimeClassifier
from meta_ia.evolucao_estrategias import EvolucaoEstrategias
from core.agente_noticias import AgenteNoticias
from core.time_stop_ia import TimeStopIA
from core.adaptive_market_learner import AdaptiveMarketLearner

class Cerebro:
    def __init__(self):
        print("Inicializando módulos...")
        self.rodando = True
        self.ultimo_trade = {}
        self.cooldown = 30
        self.workers = {} # {ativo: Thread}

        # MÓDULOS DE IA E SENTINELAS
        self.kb = KnowledgeBase()
        self.risk_adaptive = RiskAdaptive()
        self.regime_ia = RegimeClassifier()
        self.auto_descoberta = EvolucaoEstrategias()
        self.noticias = AgenteNoticias()
        self.time_stop_ia = TimeStopIA()

        # AUTO-EVOLUÇÃO (BLOQUEADO PELO USUÁRIO PARA TRAVAR CONFIGURAÇÃO)
        # self.evolucao = SelfEvolution(dias_para_retreinar=7)
        # if self.evolucao.executar_evolucao():
        #     self.otimizador = OtimizadorPesos()
        #     self.otimizador.executar_otimizacao(n_simulacoes=20)

        # IA DEFINITIVA
        self.ia_modelo = TradingIA()

        # Carregar Configurações
        self.config = self.carregar_config()
        self.magic_number = self.config.get("magic_number", 123456)

        # MT5
        self.mt5 = MT5Connect()
        if not self.mt5.conectar():
            raise Exception("Falha conexão MT5")

        # MÓDULOS
        self.orquestrador = OrquestradorGlobal()
        self.regime = RegimeMercado()
        self.liquidez = Liquidez()
        self.micro = Microestrutura()
        self.confluencia = MotorConfluencia()
        self.executor = ExecutorOrdens()
        self.filtro_horario = FiltroHorario()
        self.controle_posicoes = ControlePosicoes()
        self.risk_manager = RiskManager()
        self.trailing = TrailingStop()
        self.break_even = BreakEven()
        self.database = Database()
        self.adaptive_learner = AdaptiveMarketLearner(
            self.database, self.config.get("aprendizado_ia", {})
        )
        self.macro = MacroAnalisador()

        Status.mostrar("SISTEMA INICIALIZADO - PRONTO PARA OPERAR")
        Status.ia_diz("Cérebro carregado. Iniciando monitoramento de ativos...")
        print(f"Módulos carregados.")

    def carregar_config(self):
        if getattr(sys, 'frozen', False):
            base_path = os.path.dirname(sys.executable)
        else:
            base_path = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        caminho = os.path.join(base_path, "configuracoes.json")

        # Log de diagnóstico (apenas uma vez)
        if not hasattr(self, '_config_log_feito'):
            print(f"DEBUG: Carregando configurações de: {caminho}")
            self._config_log_feito = True

        # Tenta carregar com retentativas
        for _ in range(3):
            if os.path.exists(caminho):
                try:
                    with open(caminho, 'r', encoding='utf-8') as f:
                        return json.load(f)
                except:
                    time.sleep(0.1)

        # Fallback se falhar
        return {"volume": 1.0, "ativos_disponiveis": {"WIN": {"habilitado": True, "tipo": "AUTO_WIN"}}}

    def obter_candles(self, ativo, timeframe, quantidade=100):
        try:
            rates = mt5.copy_rates_from_pos(ativo, timeframe, 0, quantidade)
            if rates is None:
                return pd.DataFrame()
            df = pd.DataFrame(rates)
            df['time'] = pd.to_datetime(df['time'], unit='s')
            return df
        except:
            return pd.DataFrame()

    def obter_ativos_para_operar(self):
        self.config = self.carregar_config()
        self.magic_number = self.config.get("magic_number", 123456)

        ativos_finais = set()
        ativos_config = self.config.get("ativos_disponiveis", {})

        # 1. Pega os habilitados no Dashboard
        from core.ativos import ContratoManager
        for nome, dados in ativos_config.items():
            if dados.get("habilitado"):
                try:
                    ativo_alvo = ""
                    if nome == "WIN": ativo_alvo = ContratoManager.obter_ativo_atual("WIN")
                    elif nome == "WDO": ativo_alvo = ContratoManager.obter_ativo_atual("WDO")
                    else: ativo_alvo = nome

                    # VERIFICA SE O ATIVO EXISTE NESTA CORRETORA/MT5
                    if mt5.symbol_select(ativo_alvo, True):
                        ativos_finais.add(ativo_alvo)
                    else:
                        # Se for um erro de contrato vencido ou ativo não existente na corretora
                        if time.time() % 300 < 10:
                            print(f"ℹ️ [SISTEMA] Ativo {ativo_alvo} ignorado (Não existe nesta corretora).")
                except: pass

        # 2. Adiciona o que estiver com gráfico aberto (se não estiver desativado)
        try:
            charts = mt5.charts_get()
            if charts:
                for c in charts:
                    if c.symbol not in ativos_finais:
                        # Só adiciona se o prefixo não estiver explicitamente desativado
                        prefixo = "WIN" if "WIN" in c.symbol.upper() else ("WDO" if "WDO" in c.symbol.upper() else c.symbol)
                        if ativos_config.get(prefixo, {}).get("habilitado", True):
                            ativos_finais.add(c.symbol)
        except: pass

        if ativos_finais:
            # Só loga a cada 10 minutos para não poluir o console
            if not hasattr(self, '_ultimo_log_monitoramento') or time.time() - self._ultimo_log_monitoramento > 600:
                print(f"✅ [SISTEMA] Monitorando: {', '.join(ativos_finais)}")
                self._ultimo_log_monitoramento = time.time()

        return list(ativos_finais)

    def verificar_ativo_habilitado(self, ativo_resolvido):
        """Verifica se o ativo ainda deve estar rodando"""
        try:
            # Verifica se foi desativado no Dashboard
            config = self.carregar_config()
            ativos_config = config.get("ativos_disponiveis", {})
            prefixo = "WIN" if "WIN" in ativo_resolvido.upper() else ("WDO" if "WDO" in ativo_resolvido.upper() else ativo_resolvido)

            habilitado_no_dash = ativos_config.get(prefixo, {}).get("habilitado", True)
            return habilitado_no_dash
        except:
            return True

    def executar(self):
        """Gerenciador de Threads (Main Loop)"""
        print("\n" + "="*40)
        print("🚀 TRADER IA HUNTER - MULTI-THREAD ATIVO")
        print("="*40)

        while self.rodando:
            try:
                ativos_habilitados_atualmente = self.obter_ativos_para_operar()

                if not ativos_habilitados_atualmente:
                    if time.time() % 30 < 5:
                        print("🔍 [AVISO] Nenhum ativo habilitado encontrado. Verifique o MetaTrader ou Dashboard.")

                # Limpeza periódica de workers mortos na lista
                workers_para_remover = [a for a, t in self.workers.items() if not t.is_alive()]
                for a in workers_para_remover:
                    del self.workers[a]

                # Inicia novos workers apenas para ativos habilitados que não estão rodando
                for ativo in ativos_habilitados_atualmente:
                    if ativo not in self.workers:
                        t = threading.Thread(target=self.worker_ativo, args=(ativo,), daemon=True)
                        t.start()
                        self.workers[ativo] = t

                self.atualizar_historico_lucros()
                time.sleep(5)
            except KeyboardInterrupt: self.rodando = False
            except Exception as e:
                print(f"Erro no Gerenciador: {e}")
                time.sleep(5)

    def worker_ativo(self, ativo):
        """Loop individual por ativo (Reação ao Tick)"""
        ultimo_minuto = -1
        ultima_analise = 0
        ultima_msg_viva = 0

        # Só imprime se passar na primeira validação
        if not self.verificar_ativo_habilitado(ativo):
            return

        print(f"🚀 [{ativo}] SISTEMA OPERANDO (Monitorando Ticks...)")

        while self.rodando:
            try:
                # Verificação de Saúde e Bloqueios
                if not self.verificar_ativo_habilitado(ativo):
                    print(f"🛑 [{ativo}] Worker encerrado (Desativado no Dashboard)")
                    break


                # Verificação de Saúde e Bloqueios
                if not self.executor.diagnosis.verificar_saude_mt5():
                    if time.time() - ultima_msg_viva > 60:
                        print(f"⚠️ [{ativo}] Falha de conexão com MT5...")
                        ultima_msg_viva = time.time()
                    time.sleep(1); continue

                if self.executor.breaker.esta_bloqueado():
                    if time.time() - ultima_msg_viva > 300:
                        Status.ia_diz(f"⚠️ SISTEMA BLOQUEADO (Circuit Breaker) para {ativo}")
                        ultima_msg_viva = time.time()
                    time.sleep(5); continue

                tick = mt5.symbol_info_tick(ativo)
                if not tick:
                    if time.time() - ultima_msg_viva > 60:
                        print(f"⚠️ [{ativo}] Ativo não encontrado ou sem cotação (Market Watch). Verifique o contrato!")
                        ultima_msg_viva = time.time()
                    mt5.symbol_select(ativo, True)
                    time.sleep(2); continue

                # Lógica de frequência de análise
                agora = time.time()
                minuto = time.localtime(tick.time).tm_min
                possui_posicao = self.controle_posicoes.possui_posicao(ativo)

                # Reduzi o tempo de análise para 2s para capturar pernadas instantâneas
                precisa_rodar = (minuto != ultimo_minuto) or (agora - ultima_analise > 2) or possui_posicao

                if precisa_rodar:
                    self.processar_ciclo(ativo, tick)
                    ultimo_minuto = minuto
                    ultima_analise = agora
                    ultima_msg_viva = agora

                # Heartbeat de monitoramento (a cada 5 minutos)
                if agora - ultima_msg_viva > 300:
                    Status.ia_diz(f"📡 [{ativo}] Sistema operando e monitorando o mercado...")
                    ultima_msg_viva = agora

                time.sleep(0.1)
            except Exception as e:
                print(f"❌ Erro Crítico no Worker {ativo}: {e}")
                time.sleep(5)

    def processar_ciclo(self, ativo, tick):
        """Lógica Completa e Inteligente (Antigo loop executar)"""
        preco_agora = tick.last

        # 1. Update Dashboard Status
        # Força atualização do RiskManager para capturar lucro do dia e banca atualizada (Equity real)
        permitido_res = self.risk_manager.permitido()

        lucro_dia = self.risk_manager.lucro_do_dia()
        equity_real = self.risk_manager.balance

        # 2. Notícias e Filtros
        moeda = "BRL" if any(x in ativo for x in ["WIN", "WDO"]) else "USD"
        noticia = self.noticias.verificar_calendario(moeda)

        estado.update({
            "preco": preco_agora,
            "ativo": ativo,
            "saldo": self.risk_manager.saldo_manual if self.risk_manager.usar_saldo_manual else equity_real,
            "equity": equity_real,
            "lucro_dia": lucro_dia,
            "noticia_bloqueio": noticia["motivo"] if not noticia["permitido"] else "Nenhuma",
            "status": "OPERANDO" if permitido_res["permitido"] else permitido_res["motivo"],
            "ultima_atualizacao": datetime.now().strftime("%H:%M:%S")
        })
        EstadoManager.salvar(estado)

        if not noticia["permitido"] and noticia.get("impacto", 0) >= 3:
            if time.time() % 600 < 15:
                Status.ia_diz(f"📰 [{ativo}] Operações pausadas por notícias de alto impacto.")
            return

        horario_res = self.filtro_horario.permitido()
        if not horario_res["permitido"]:
            if time.time() % 600 < 15:
                Status.ia_diz(f"🕒 [{ativo}] Fora do horário operacional: {horario_res['motivo']}")
            return

        # 3. Análise Multi-Timeframe
        candles = self.obter_candles(ativo, mt5.TIMEFRAME_M1, 101)
        candles_m5 = self.obter_candles(ativo, mt5.TIMEFRAME_M5, 100)
        candles_m15 = self.obter_candles(ativo, mt5.TIMEFRAME_M15, 100)

        if candles.empty:
            if time.time() % 60 < 5: # Loga a cada minuto aproximadamente
                Status.ia_diz(f"⚠️ [{ativo}] Aguardando dados do MT5 (Market Watch)...")
            return

        # O último candle ainda está em formação; cérebro e backtest usam
        # a mesma janela de 100 candles fechados para aprender e parametrizar risco.
        candles_fechados = candles.iloc[:-1].copy() if len(candles) > 1 else candles.copy()
        vies_macro = self.macro.obter_vies_macro(ativo)
        regime_nome = self.regime_ia.detectar_regime(candles_fechados)
        regime_config = self.regime_ia.obter_config_por_regime(regime_nome)

        # O regime permanece como contexto/telemetria; não é veto obrigatório
        # para a IA descobrir padrões próprios de entrada.

        # 4. Indicadores Institucionais e Fluxo
        # Ensemble antigo continua disponível para comparação/telemetria, mas
        # não determina mais a entrada nem precisa concordar com regime/indicadores.
        ia_res = self.ia_modelo.predizer(candles)
        # O aplicativo não consulta nem classifica a conta MT5 (real/demo).
        # A mesma inteligência e os mesmos critérios são usados em qualquer conta.
        # "mt5" identifica somente a origem da execução, sem revelar o tipo de conta.
        execution_mode = "mt5"
        current_ai_config = self.carregar_config().get("aprendizado_ia", {})
        self.adaptive_learner.auto_enabled = bool(current_ai_config.get("operar_automaticamente", False))
        prob_minima = self.adaptive_learner.threshold * 100.0
        # Nunca rotula previsões nem treina com candle ainda aberto.
        learned = self.adaptive_learner.evaluate(
            candles_fechados, ativo, execution_mode=execution_mode
        )
        prob = round(max(learned.get("prob_up", 0.5), learned.get("prob_down", 0.5)) * 100.0, 2)
        direcao = learned.get("direction", "NEUTRO")

        # Atualiza estado para o Dashboard (Termômetros individuais por ativo)
        # Identifica o prefixo do ativo para salvar no dicionário de estados
        prefixo = "WIN" if "WIN" in ativo.upper() else ("WDO" if "WDO" in ativo.upper() else ("BIT" if "BIT" in ativo.upper() else ativo))

        if "ia_ativos" not in estado:
            estado["ia_ativos"] = {}

        estado["ia_ativos"][prefixo] = {
            "prob": prob,
            "prob_alta": round(learned.get("prob_up", 0.5) * 100.0, 2),
            "prob_baixa": round(learned.get("prob_down", 0.5) * 100.0, 2),
            "sinal": direcao,
            "amostras_aprendidas": learned.get("samples", 0),
            "aprendizado_pronto": learned.get("ready", False),
            "execucao_automatica": self.adaptive_learner.auto_enabled,
            "modelo": learned.get("model_version", "v1"),
            "horizonte_velas": learned.get("horizon", 5),
            "metricas_aprendizado": learned.get("metrics", {}),
            "ultima_atualizacao": datetime.now().strftime("%H:%M:%S")
        }

        # Mantém compatibilidade com o termômetro principal (que agora será do WIN por padrão)
        if prefixo == "WIN":
            estado.update({
                "ia_prob": prob,
                "ia_sinal": direcao
            })

        EstadoManager.salvar(estado)

        # --- FEEDBACK EM TEMPO REAL (Para você ver o que ela está pensando) ---
        if prob > 75:
            Status.ia_diz(f"🚀 [{ativo}] SINAL FORTE: {prob}% ({direcao})")
        elif prob > 60:
            Status.ia_diz(f"🔍 [{ativo}] Analisando: {prob}% ({direcao})")
        elif prob > 40:
            if time.time() % 120 < 15: # Avisa a cada 2 minutos se o mercado estiver "morno"
                Status.ia_diz(f"⚖️ [{ativo}] Mercado em lateralidade/ruído ({prob}%). Aguardando sinal claro.")

        vwap = IndicadoresInstitucionais.calcular_vwap(ativo)
        imbalance = IndicadoresInstitucionais.detectar_imbalance(ativo)

        micro = self.micro.fluxo_agressao(ativo)
        imbalance_fluxo = self.micro.analisar_imbalance_niveis(ativo)
        fvgs = self.liquidez.detectar_fvg(candles)

        if vwap and abs(preco_agora - vwap['vwap']) < (40 if "WIN" in ativo else 4.0):
            Status.ia_diz(f"🎯 [{ativo}] Região VWAP Detectada")

        if micro.get("absorcao") and micro.get("absorcao") != "False":
            Status.ia_diz(f"🔥 [{ativo}] TAPE: {micro['absorcao']} detectada!")

        # 5. Orquestração e Decisão
        micro['imbalance_niveis'] = imbalance_fluxo['imbalance']
        contexto_comp = {"candles": candles, "regime": regime_nome, "stop_hunt": self.liquidez.detectar_stop_hunt(candles)}
        dados_noticias = {"previsao_noticia": noticia.get("previsao", "NEUTRO"), "impacto_noticia": noticia.get("impacto", 0)}

        # Coleta Tape Reading para telemetria antes da orquestração se necessário,
        # mas o Orquestrador já faz isso. Vamos pegar da decisão.

        decisao = self.orquestrador.orquestrar_agentes(
            ia_res, contexto_comp, {"fvgs": fvgs}, {"regime": regime_nome, "config": regime_config},
            micro, self.risk_manager.permitido(), vies_macro, self.macro.calcular_poc_dia(ativo),
            preco_agora, vwap, imbalance, ativo, candles_m5, candles_m15, dados_noticias=dados_noticias
        )

        # Os agentes legados seguem alimentando telemetria e gestão de posição,
        # mas a direção de ENTRADA vem exclusivamente do aprendizado observado.
        decisao = dict(decisao)
        decisao.update({
            "executar": bool(learned.get("execute", False) and permitido_res.get("permitido", False)),
            "direcao": learned.get("direction", "NEUTRO"),
            "score": round(max(learned.get("prob_up", 0.5), learned.get("prob_down", 0.5)), 4),
            "prob": prob,
            "setup": "GRB_ADAPTIVE_" + str(learned.get("model_version", "v1")),
            "supervisor_motivo": learned.get("reason", "Sem vantagem estatística."),
            "aprendizado": learned,
        })

        # --- NOVO: PAINEL DE INTELIGÊNCIA (CONSOLE REPORT) ---
        score = decisao.get("score", 0)
        direcao_final = decisao.get("direcao", "NEUTRO")
        tape = decisao.get("tape_data", {})

        print(f"\n--- 🧠 PAINEL DE INTELIGÊNCIA [{ativo}] | {datetime.now().strftime('%H:%M:%S')} ---")
        print(f"🤖 IA Ensemble: {prob:.1f}% ({direcao})")
        print(f"📊 Regime: {regime_nome} | Macro: {vies_macro}")

        if tape:
            print(f"📼 Tape Reading: {tape.get('sinal')} | {tape.get('motivo')}")
            print(f"   Agressão: B {micro.get('buy_pct')}% vs S {micro.get('sell_pct')}% | Delta: {micro.get('delta')}")

        print(f"🎯 DECISÃO FINAL: {direcao_final} (Score: {score:.3f})")

        if not decisao["executar"] and direcao_final != "NEUTRO":
             print(f"🛡️ BLOQUEIO: {decisao.get('supervisor_motivo', 'Filtro de Confiança')}")
        print("-" * 50)

        telemetria = {
            "ia_prob": prob, "regime": regime_nome, "delta": micro.get('delta', 0),
            "buy_pct": micro.get('buy_pct', 50), "absorcao": micro.get('absorcao', False),
            "imbalance": imbalance, "vies_macro": vies_macro, "dist_vwap": round(preco_agora - vwap['vwap'], 2) if vwap else 0,
            "ultima_analise": datetime.now().strftime("%H:%M:%S")
        }

        telemetria["supervisor_score"] = decisao.get("score", 0)
        telemetria["supervisor_motivo"] = decisao.get("supervisor_motivo", "N/A")
        telemetria["direcao_final"] = decisao.get("direcao", "NEUTRO")

        # Atualiza estado global para o Dashboard com telemetria detalhada
        if "telemetria_agentes" not in estado: estado["telemetria_agentes"] = {}
        estado["telemetria_agentes"][prefixo] = telemetria
        EstadoManager.salvar(estado)

        # 6. Gestão de Posição
        self.trailing.aplicar(ativo)
        self.break_even.aplicar(ativo)

        if self.controle_posicoes.possui_posicao(ativo):
            # Monitoramento Ativo (Sentinela + Tape Exit)
            self.monitorar_tese_invalida(ativo, decisao, regime_nome, candles, vwap, tape_res=decisao.get("tape_data"))
            self.gerenciar_posicao_mtf(ativo, candles_m5, candles_m15)
            return

        # 7. Execução de Entrada
        info_ultimo = self.ultimo_trade.get(ativo, 0)
        if isinstance(info_ultimo, dict):
            if time.time() < info_ultimo["timestamp"] and decisao["direcao"] == info_ultimo["direcao_bloqueada"]:
                return
        elif time.time() - info_ultimo < self.cooldown:
            return

        # A decisão estatística já foi tomada pelo mesmo núcleo adaptativo.
        # Nenhum score externo pode forçar uma entrada contra o aprendizado.
        deve_atirar = bool(
            decisao.get("executar", False)
            and decisao.get("direcao") in ("COMPRA", "VENDA")
        )

        if deve_atirar:
            # --- IDENTIFICAÇÃO DO TIPO DE ATIVO PARA PARÂMETROS ---
            ativo_up = ativo.upper()
            if "WIN" in ativo_up: prefixo = "WIN"
            elif "WDO" in ativo_up: prefixo = "WDO"
            elif any(x in ativo_up for x in ["BIT", "BTC"]): prefixo = "BIT"
            else: prefixo = "FOREX"

            p_ativo = self.config.get("parametros_ativos", {}).get(prefixo, {})

            # Atualiza estado global com parâmetros de saída do ativo para Trailing/BE
            estado.update({
                "be_gatilho": p_ativo.get("be_gatilho", 150 if prefixo == "WIN" else 15),
                "be_offset": p_ativo.get("be_offset", 30 if prefixo == "WIN" else 5),
                "trail_inicio": p_ativo.get("trail_inicio", 450 if prefixo == "WIN" else 40),
                "trail_dist": p_ativo.get("trail_dist", 350 if prefixo == "WIN" else 20),
                "magic_number": self.magic_number
            })

            atr = self.regime.calcular_atr(candles_fechados)
            escala = self.risk_manager.obter_escala_banca()

            # --- CÁLCULO DE SL/TP POR TIPO DE ATIVO ---
            if prefixo == "FOREX":
                symbol_info = mt5.symbol_info(ativo)
                # Converte Pips da config para pontos do MT5 (1 pip = 10 pontos em 5 casas)
                sl_pts = p_ativo.get("sl_pips", 15) * 10
                tp_pts = p_ativo.get("tp_pips", 40) * 10
            else:
                # B3 e Crypto usam ATR Dinâmico com ajuste de Regime
                mult_sl = regime_config.get("sl_mult") or p_ativo.get("sl_atr_mult", 3.0)
                mult_tp = regime_config.get("tp_mult") or p_ativo.get("tp_atr_mult", 7.0)

                sl_pts = max(p_ativo.get("min_sl", 300), round(atr * mult_sl * escala))
                # Garante que o TP seja de no mínimo 500 pontos para o WIN (Foco em Pernada)
                min_tp_win = 550 if "WIN" in ativo_up else 0
                tp_pts = max(min_tp_win, round(sl_pts * (mult_tp / mult_sl)))

            risco = self.risk_adaptive.calcular_percentual_risco() * regime_config.get("agressividade", 1.0)
            vol = self.risk_manager.calcular_lote(sl_pts, risco * 1.5, ativo, prob/100)

            # Limite de lote da config
            vol = max(0.01, min(vol, p_ativo.get("max_lote", 10.0)))
            if prefixo != "FOREX": vol = round(vol, 0) # Lote inteiro para B3

            ticket = self.executor.comprar(ativo, vol, sl_pts, tp_pts) if decisao["direcao"] == "COMPRA" else self.executor.vender(ativo, vol, sl_pts, tp_pts)

            # Obtém login da conta atual para salvar separadamente
            conta_info = mt5.account_info()
            login_atual = conta_info.login if conta_info else 0

            if ticket:
                self.ultimo_trade[ativo] = time.time()
                # self.time_stop_ia.calcular_limite_dinamico(ticket, ativo, regime_nome, atr, prob)
                self.database.salvar_operacao(ativo, decisao["direcao"], vol, preco_agora, sl_pts, tp_pts, 0, "IA", ticket, regime=regime_nome, telemetria=telemetria, conta=login_atual)
            else:
                self.ultimo_trade[ativo] = time.time() + 30

        elif prob >= prob_minima:
            # IA quis entrar, mas Supervisor bloqueou
            motivo = decisao.get("supervisor_motivo", "Filtro de Contexto/Risco")
            Status.ia_diz(f"🛡️ [{ativo}] Entrada Abortada: {motivo}")

            conta_info = mt5.account_info()
            login_atual = conta_info.login if conta_info else 0

            self.database.salvar_oportunidade_perdida(ativo, decisao.get("direcao", "N"), decisao.get("score", 0), decisao.get("confianca_supervisor", 0), motivo, "IA", telemetria=telemetria, conta=login_atual)

        # 8. Monitoramento de Oportunidades Perdidas (Agente Catalisador)
        possui_pos_final = self.controle_posicoes.possui_posicao(ativo)
        decisao_log = decisao.copy()
        decisao_log["ia_prob"] = prob
        self.orquestrador.agente_catalisador.monitorar_oportunidades_perdidas(
            ativo, candles, possui_pos_final, decisao_log, regime=regime_nome
        )

    def atualizar_historico_lucros(self):
        """Busca no histórico do MT5 o resultado final das ordens e atualiza abertas"""
        import MetaTrader5 as mt5
        from datetime import datetime, timedelta

        # 1. ATUALIZA POSIÇÕES ABERTAS (Lucro em Tempo Real)
        posicoes = mt5.positions_get()
        tickets_abertos = []
        if posicoes:
            for p in posicoes:
                if p.magic == self.magic_number:
                    tickets_abertos.append(p.identifier)
                    self.database.atualizar_lucro(p.identifier, p.profit + p.swap)
        
        if estado.get("tickets_abertos") != tickets_abertos:
            estado["tickets_abertos"] = tickets_abertos
            EstadoManager.salvar(estado)

        # 2. ATUALIZA POSIÇÕES FECHADAS (Histórico)
        fim = datetime.now()
        inicio = fim - timedelta(days=1)
        history_deals = mt5.history_deals_get(inicio, fim)
        if history_deals:
            for deal in history_deals:
                pos_id = deal.position_id
                lucro_financeiro = deal.profit + deal.swap + deal.commission
                if pos_id > 0 and deal.entry == mt5.DEAL_ENTRY_OUT:
                    self.database.atualizar_lucro(pos_id, lucro_financeiro)
                    pos_info = mt5.history_orders_get(ticket=pos_id)
                    if pos_info:
                        ativo = pos_info[0].symbol
                        hora_abertura = datetime.fromtimestamp(pos_info[0].time_setup).strftime("%H:%M")
                        self.kb.registrar_resultado(ativo, lucro_financeiro, hora_abertura)

    def monitorar_tese_invalida(self, ativo, decisao_atual, regime_atual, candles=None, vwap=None, tape_res=None):
        """Verifica se a tese que abriu o trade ainda é válida ou se o Sentinela manda sair"""
        import MetaTrader5 as mt5
        posicoes = mt5.positions_get(symbol=ativo)
        if not posicoes: return

        for p in posicoes:
            if p.magic != self.magic_number: continue

            # --- MONITORAMENTO DO AGENTE SENTINELA (Trailing Stop Inteligente) ---
            if candles is not None:
                direcao_str = "COMPRA" if p.type == mt5.POSITION_TYPE_BUY else "VENDA"
                sentinela_res = self.orquestrador.agente_sentinela.monitorar_saida(
                    p.ticket, ativo, direcao_str, p.price_open, candles['close'].iloc[-1], candles, vwap, tape_res
                )

                if sentinela_res.get("encerrar"):
                    Status.ia_diz(f"🛡️ [{ativo}] AGENTE SENTINELA: Encerrando por {sentinela_res['motivo']}")
                    self.executor.fechar_posicao(ativo, p.ticket, p.type, p.volume, "SENTINELA_EXIT")
                    self.orquestrador.agente_sentinela.limpar_ticket(p.ticket)
                    continue

            # --- REVERSÃO DE ALTA CONFIANÇA ---
            ia_prob = decisao_atual.get("prob", 0)
            virada_compra = (p.type == mt5.POSITION_TYPE_SELL and decisao_atual.get("direcao") == "COMPRA" and ia_prob > 88)
            virada_venda = (p.type == mt5.POSITION_TYPE_BUY and decisao_atual.get("direcao") == "VENDA" and ia_prob > 88)

            if virada_compra or virada_venda:
                lado = "COMPRA" if virada_compra else "VENDA"
                Status.ia_diz(f"⚠️ REVERSÃO DE ALTA CONFIANÇA! IA detectou {lado} ({ia_prob}%). Encerrando posição anterior.")
                self.executor.fechar_posicao(ativo, p.ticket, p.type, p.volume, "VIRADA_IA")
            elif regime_atual in ["EXTREME_VOLATILITY", "BLOQUEAR"]:
                Status.ia_diz(f"🛡️ Proteção: Regime de mercado ficou perigoso ({regime_atual}). Encerrando trade prematuramente.")
                self.executor.fechar_posicao(ativo, p.ticket, p.type, p.volume, "REGIME_PERIGOSO")
                self.ultimo_trade[ativo] = time.time() + 600 # Bloqueia por 10min

    def gerenciar_posicao_mtf(self, ativo, df_m5, df_m15):
        import MetaTrader5 as mt5
        posicoes = mt5.positions_get(symbol=ativo)
        if not posicoes: return
        direcao_m15 = self.regime.direcao(df_m15)
        direcao_m5 = self.regime.direcao(df_m5)
        tick = mt5.symbol_info_tick(ativo)
        if not tick: return

        for p in posicoes:
            if p.magic != self.magic_number: continue
            pnl_pontos = (tick.bid - p.price_open) if p.type == mt5.POSITION_TYPE_BUY else (p.price_open - tick.ask)
            esticar_alvo = (p.type == mt5.POSITION_TYPE_BUY and "ALTA" in direcao_m15 and "ALTA" in direcao_m5) or (p.type == mt5.POSITION_TYPE_SELL and "BAIXA" in direcao_m15 and "BAIXA" in direcao_m5)

            if esticar_alvo and pnl_pontos > 200:
                prefixo = "WIN" if "WIN" in ativo else ("WDO" if "WDO" in ativo else "WIN")
                sl_original = abs(p.price_open - p.sl) if p.sl != 0 else 300
                # PROFISSIONAL: Se a tendência é forte nos 3 tempos, buscamos um Alvo de 5:1 (Trend Surfing)
                alvo_estendido = p.price_open + (sl_original * 5) if p.type == mt5.POSITION_TYPE_BUY else p.price_open - (sl_original * 5)
                tick_size = mt5.symbol_info(ativo).trade_tick_size
                alvo_estendido = round(alvo_estendido / tick_size) * tick_size

                # SÓ ALTERA SE O NOVO ALVO FOR MAIOR QUE O ATUAL (Nunca diminui o lucro pretendido)
                if p.type == mt5.POSITION_TYPE_BUY and alvo_estendido > p.tp:
                    mt5.order_send({"action": mt5.TRADE_ACTION_SLTP, "symbol": ativo, "position": p.ticket, "sl": p.sl, "tp": float(alvo_estendido)})
                elif p.type == mt5.POSITION_TYPE_SELL and alvo_estendido < p.tp:
                    mt5.order_send({"action": mt5.TRADE_ACTION_SLTP, "symbol": ativo, "position": p.ticket, "sl": p.sl, "tp": float(alvo_estendido)})
            
            tick_size = mt5.symbol_info(ativo).trade_tick_size
            # Reduzida a agressividade da saída por MTF para permitir carregar o trade
            # Antes: 50 pts de folga. Agora: 100 pts de folga se a tendência M5 virar contra.
            if p.type == mt5.POSITION_TYPE_BUY and "BAIXA" in direcao_m5 and pnl_pontos > 150:
                novo_sl = round((tick.bid - 100) / tick_size) * tick_size
                if novo_sl > p.sl: mt5.order_send({"action": mt5.TRADE_ACTION_SLTP, "symbol": ativo, "position": p.ticket, "sl": float(novo_sl), "tp": p.tp})
            elif p.type == mt5.POSITION_TYPE_SELL and "ALTA" in direcao_m5 and pnl_pontos > 150:
                novo_sl = round((tick.ask + 100) / tick_size) * tick_size
                if p.sl == 0 or novo_sl < p.sl: mt5.order_send({"action": mt5.TRADE_ACTION_SLTP, "symbol": ativo, "position": p.ticket, "sl": float(novo_sl), "tp": p.tp})
