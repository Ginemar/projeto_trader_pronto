from agentes.coordenador import CoordenadorGeral
from agentes.agente_ia import AgenteIA
from agentes.agente_mercado import AgenteMercado
from agentes.agente_contexto import AgenteContexto
from agentes.agente_supervisor import AgenteSupervisor
from agentes.agente_correlacao_ibov import AgenteCorrelacaoIbov
from agentes.agente_sentinela import AgenteSentinela
from agentes.agente_catalisador import AgenteCatalisador
from agentes.agente_tape_reading import AgenteTapeReading
from core.knowledge_base import KnowledgeBase
import pandas as pd

class OrquestradorGlobal:
    def __init__(self):
        self.coordenador = CoordenadorGeral()
        self.agente_ia = AgenteIA()
        self.agente_mercado = AgenteMercado()
        self.agente_contexto = AgenteContexto()
        self.agente_correlacao = AgenteCorrelacaoIbov()
        self.agente_sentinela = AgenteSentinela()
        self.agente_catalisador = AgenteCatalisador()
        self.agente_tape = AgenteTapeReading()
        self.supervisor = AgenteSupervisor()
        self.kb = KnowledgeBase()

    def orquestrar_agentes(self, ia_res, contexto, liquidez, regime, micro, risco, vies_macro, poc, preco_atual, vwap=None, imbalance="NEUTRO", ativo="WIN", df_m5=None, df_m15=None, dados_noticias=None, hora_custom=None):
        """
        Orquestra os agentes de IA e passa pela validação final do Supervisor.
        """
        # ... (IA data normalization remains same) ...
        if "voto_final" in ia_res:
            ia_data = {
                "sinal": ia_res.get("voto_final", "NEUTRO"),
                "confianca": ia_res.get("prob", 50) / 100,
                "prob": ia_res.get("prob", 50),
                "threshold": ia_res.get("threshold", 0.70)
            }
        else:
            ia_data = ia_res

        # Aplica ajuste do AGENTE CATALISADOR (DESATIVADO)
        # ajuste_catalisador = self.agente_catalisador.obter_ajuste_probabilidade()
        # if ajuste_catalisador > 0:
        #    ia_data["prob"] = min(100, ia_data["prob"] + ajuste_catalisador)
        #    ia_data["confianca"] = ia_data["prob"] / 100

        # 1. Agente Mercado (Macro + Sentiment + Correlação)
        mercado_data = self.agente_mercado.analisar(ativo)

        # Injeta dados preditivos de notícias se houver
        if dados_noticias:
            mercado_data.update(dados_noticias)

        # 2. Agente de Correlação IBOV (Pesos Pesados)
        correlacao_data = {"sinal": "NEUTRO", "confianca": 0}
        if "WIN" in ativo.upper():
            correlacao_data = self.agente_correlacao.analisar()

        # 3. Agente Contexto (Regime + SMC + AMD + Session + MTF)
        df_m1 = pd.DataFrame(contexto.get('candles', [])) if 'candles' in contexto else None
        contexto_res = self.agente_contexto.analisar(df_m1, df_m5, df_m15, hora_custom=hora_custom)

        # 4. Agente Tape Reading (Order Flow)
        tape_res = self.agente_tape.analisar(ativo)

        # Injeta microestrutura bruta e tape para o Supervisor poder filtrar
        contexto_res['micro_raw'] = micro
        contexto_res['tape_data'] = tape_res
        contexto_res['correlacao_ibov'] = correlacao_data

        # 5. Especialização Evolutiva (KnowledgeBase)
        from datetime import datetime
        hora_atual = hora_custom.hour if hora_custom else datetime.now().hour
        multiplicador_kb = self.kb.obter_score_especializacao(ativo, hora_atual)

        # 6. AGENTE SENTINELA (Filtro desativado para entradas - agora monitora saídas)
        sentinela_res = {"score_falha": 0, "motivos": []}

        # 7. Decisão Base do Coordenador (Pesos Dinâmicos)
        decisao_base = self.coordenador.decidir(
            ia_data=ia_data,
            mercado_data=mercado_data,
            contexto_data=contexto_res,
            risco_permitido=risco['permitido'],
            preco_atual=preco_atual,
            tape_data=tape_res,
            motivo_risco=risco.get('motivo', 'Gestão de Risco')
        )

        # Aplica o bônus de correlação no score final (se for WIN)
        if "WIN" in ativo.upper() and decisao_base['direcao'] != "NEUTRO" and correlacao_data['sinal'] == decisao_base['direcao']:
            decisao_base["score"] += 0.10 # Bônus de confluência institucional
            
        # Aplica o conhecimento evolutivo ao score final
        decisao_base["score"] = round(decisao_base["score"] * multiplicador_kb, 3)

        # 6. META-AGENTE SUPERVISOR (Filtro de Confiança Final)
        decisao_final = self.supervisor.avaliar_decisao(
            ia_data=ia_data,
            mercado_data=mercado_data,
            contexto_data=contexto_res,
            decisao_atual=decisao_base,
            ativo=ativo,
            vwap_data=vwap,
            preco_atual=preco_atual,
            sentinela_data=sentinela_res,
            catalisador_fator=1.0 # DESATIVADO: Forçado para 1.0
        )

        # Injeta o Tape Reading completo para uso do Cérebro na gestão de saída
        decisao_final["tape_data"] = tape_res

        # DEBUG BACKTEST (Remover depois)
        if not decisao_final["executar"] and ia_data.get('prob', 0) > 60:
            pass # Silencioso por padrão, mas podemos habilitar prints aqui se necessário

        # NOVO: FORCE EXECUTION (Se o supervisor aprovar mas a IA for neutra, mantemos a direção do consenso)
        if decisao_final["executar"] and decisao_final["direcao"] == "NEUTRO":
             decisao_final["direcao"] = decisao_base["direcao"]

        return decisao_final
