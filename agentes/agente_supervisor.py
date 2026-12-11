import sqlite3
import os
import json
import sys

class AgenteSupervisor:
    """
    META-AGENTE SUPERVISOR DINÂMICO
    Valida decisões com base em configurações carregáveis e performance histórica.
    """
    def __init__(self, db_path="trader_ia.db"):
        self.db_path = db_path
        self.config = self._carregar_config()

    def _carregar_config(self):
        try:
            caminho = "configuracoes.json"
            if os.path.exists(caminho):
                with open(caminho, 'r', encoding='utf-8') as f:
                    return json.load(f).get("sistema_decisao", {})
        except: pass
        return {"threshold_confianca": 0.65, "pesos_agentes": {"ia": 0.4, "macro": 0.3, "contexto": 0.3}}

    def avaliar_decisao(self, ia_data, mercado_data, contexto_data, decisao_atual, ativo, vwap_data=None, preco_atual=None, sentinela_data=None, hora_custom=None, catalisador_fator=1.0):
        if not decisao_atual["executar"]: return decisao_atual

        # --- MODO HIPER-AGRESSIVO: FILTROS DE CAUTELA DESATIVADOS ---
        # 1. Filtro de Horário (Desativado)
        # 2. Filtro de VWAP (Desativado)
        # 3. Punição por Perdas Recentes (Desativado)

        # Cálculo de Confiança Direto dos Agentes
        pesos = self.config.get("pesos_agentes", {"ia": 0.4, "macro": 0.2, "contexto": 0.4})
        c_ia = ia_data.get('confianca', 0.5)
        c_mercado = mercado_data.get('confianca', 0.5)
        c_contexto = contexto_data.get('confianca', 0.5)

        confianca_global = (
            (c_ia * pesos.get('ia', 0.4)) +
            (c_mercado * pesos.get('macro', 0.2)) +
            (c_contexto * pesos.get('contexto', 0.4))
        )

        threshold = self.config.get("threshold_confianca", 0.45)

        # O Supervisor agora apenas confirma se não há um impedimento crítico (como notícia forte)
        permitido, motivo = self._validar_filtros_seguranca(ia_data, mercado_data, contexto_data, decisao_atual, ativo, confianca_global)

        decisao_final = decisao_atual.copy()
        # DESTRAVAMENTO: Se passou pelo Coordenador (que já calculou score de tendência),
        # o Supervisor só bloqueia se o filtro de segurança (validar_filtros_seguranca) for explicitamente False.
        decisao_final["executar"] = permitido
        decisao_final["confianca_supervisor"] = round(confianca_global, 3)
        decisao_final["supervisor_motivo"] = motivo if not permitido else "Aprovado (Trend/Momentum)"

        return decisao_final

    def _avaliar_estatistica_horaria(self, ativo, hora_custom=None):
        try:
            from datetime import datetime
            agora = hora_custom if hora_custom else datetime.now()
            hora_min = agora.strftime("%H")
            if not os.path.exists(self.db_path): return {"status": "OK", "motivo": ""}
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            cursor.execute("SELECT lucro FROM operacoes WHERE ativo = ? AND strftime('%H', data) = ? AND lucro != 0 ORDER BY id DESC LIMIT 20", (ativo, hora_min))
            trades = cursor.fetchall()
            conn.close()
            if not trades or len(trades) < 5: return {"status": "EXPLORACAO", "motivo": "Coletando dados"}
            vitorias = sum(1 for t in trades if t[0] > 0)
            winrate = (vitorias / len(trades)) * 100
            if winrate < 35: return {"status": "BLOQUEAR", "motivo": f"Estatística Ruim: {round(winrate, 1)}%"}
            return {"status": "OK", "motivo": f"Winrate {round(winrate, 1)}%"}
        except: return {"status": "OK", "motivo": ""}

    def _obter_taxa_acerto_sistema(self):
        try:
            if not os.path.exists(self.db_path): return 1.0
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            cursor.execute("SELECT lucro FROM operacoes WHERE lucro != 0 ORDER BY id DESC LIMIT 50")
            trades = cursor.fetchall()
            conn.close()
            if not trades or len(trades) < 3: return 1.0
            vitorias = sum(1 for t in trades if t[0] > 0)
            momentum = 0.7 + ((vitorias / len(trades)) * 0.6)
            return round(momentum, 2)
        except: return 1.0

    def _obter_fator_oportunidades_perdidas(self):
        try:
            if not os.path.exists(self.db_path): return 1.0
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            cursor.execute("SELECT resultado_posterior FROM oportunidades_perdidas WHERE resultado_posterior != 0 ORDER BY id DESC LIMIT 5")
            resultados = [r[0] for r in cursor.fetchall()]
            conn.close()
            if not resultados: return 1.0
            if resultados.count(1) >= 3: return 1.2
            return 1.0
        except: return 1.0

    def _validar_filtros_seguranca(self, ia_data, mercado_data, contexto_data, decisao, ativo, confianca):
        if mercado_data.get('sentiment_global') == "RISK_OFF" and "WIN" in ativo and decisao["direcao"] == "COMPRA":
            return False, "SENTIMENTO_GLOBAL: Risk-Off"

        # --- FILTRO PROFISSIONAL DE TAPE READING ---
        tape = contexto_data.get("tape_data", {})
        if tape and tape.get("sinal") != "NEUTRO":
            # Se o Tape estiver contra a decisão do Coordenador, bloqueamos
            if tape["sinal"] != decisao["direcao"]:
                # Exceção: Se a confiança global for alta (>0.80), podemos ignorar o tape se for apenas ruído
                if confianca < 0.80:
                    return False, f"TAPE_CONTRA: Fluxo indica {tape['sinal']}"

        # Filtro de microestrutura (Flexível para Pernadas)
        if "WIN" in ativo:
            micro = contexto_data.get("micro_raw", {})
            if micro:
                buy_pct = micro.get("buy_pct", 50)
                sell_pct = micro.get("sell_pct", 50)
                delta = micro.get("delta", 0)

                if delta == 0:
                    return True, "MODO_GRAFICO_PURO (Operando por Price Action)"

                # Aumentamos a tolerância: só bloqueia se a agressão estiver MUITO contra (menos de 30%)
                # Mas se a Confiança for muito alta (>0.80), permitimos mesmo com fluxo baixo (Absorção)
                threshold_minimo = 30.0
                if confianca > 0.80: threshold_minimo = 15.0 # Quase ignora se o Book estiver muito forte

                if decisao["direcao"] == "COMPRA" and buy_pct < threshold_minimo:
                    return False, f"FLUXO COMPRA MUITO FRACO ({buy_pct}%)"
                if decisao["direcao"] == "VENDA" and sell_pct < threshold_minimo:
                    return False, f"FLUXO VENDA MUITO FRACO ({sell_pct}%)"

        return True, ""
