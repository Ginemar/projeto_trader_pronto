import sqlite3
import os
import json
import sys

class CoordenadorGeral:
    """
    COORDENADOR GERAL (VERSÃO TENDÊNCIA SOBERANA)
    Prioriza a tendência do dia e pernadas de momentum sobre o consenso burocrático.
    """
    def __init__(self, db_path="trader_ia.db"):
        self.db_path = db_path
        self.config_completa = self._carregar_config_completa()
        self.pesos = { 'ia': 0.35, 'macro': 0.45, 'contexto': 0.20 } # Macro tem mais peso

    def _carregar_config_completa(self):
        base_path = os.path.dirname(sys.executable) if getattr(sys, 'frozen', False) else os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        caminho = os.path.join(base_path, "configuracoes.json")
        try:
            if os.path.exists(caminho):
                with open(caminho, 'r', encoding='utf-8') as f:
                    return json.load(f)
        except: pass
        return {}

    def decidir(self, ia_data, mercado_data, contexto_data, risco_permitido, preco_atual, tape_data=None, motivo_risco="Gestão de Risco"):
        if not risco_permitido:
            return {"executar": False, "direcao": "NEUTRO", "score": 0, "supervisor_motivo": f"Risco: {motivo_risco}"}

        # --- DADOS DOS AGENTES ---
        sinal_ia = ia_data.get('sinal', 'NEUTRO')
        conf_ia = ia_data.get('confianca', 0.5)

        sinal_macro = mercado_data.get('sinal', 'NEUTRO')
        conf_macro = mercado_data.get('confianca', 0.5)

        sinal_ctx = contexto_data.get('sinal', 'NEUTRO')
        conf_ctx = contexto_data.get('confianca', 0.5)
        regime = contexto_data.get('regime', 'LATERAL')

        # --- LÓGICA DE TENDÊNCIA SOBERANA ---
        # Se o Macro e o Contexto (MTF) estão alinhados, temos uma tendência de alta probabilidade.
        direcao_final = "NEUTRO"
        score_final = 0

        # Prioridade 1: Macro + Contexto alinhados
        if sinal_macro != "NEUTRO" and sinal_macro == sinal_ctx:
            direcao_final = sinal_macro
            score_final = (conf_macro * 0.5) + (conf_ctx * 0.5)
            # Se a IA confirmar, bônus de confiança
            if sinal_ia == direcao_final:
                score_final = min(1.0, score_final + 0.15)

        # Prioridade 2: Explosão / Pernada / Tendência Forte (Momentum)
        # Se o regime detectou movimento forte, a direção do movimento MANDA
        elif "FORTE" in regime or regime == "EXPLOSAO":
            direcao_final = sinal_ctx if sinal_ctx != "NEUTRO" else sinal_ia
            score_final = 0.88 # Força entrada por força de movimento

        # Prioridade 3: IA + Tape (Fluxo confirma a entrada)
        elif sinal_ia != "NEUTRO" and tape_data and tape_data.get("sinal") == sinal_ia:
            direcao_final = sinal_ia
            score_final = (conf_ia * 0.6) + (tape_data.get("confianca", 0.5) * 0.4)

        # --- NOVA PRIORIDADE 4: TAPE FORTE (BOOK LEADING) ---
        # Se o Book estiver com pressão muito forte (> 0.70 de confiança), ele atira sozinho
        elif tape_data and tape_data.get("confianca", 0) > 0.68:
            direcao_final = tape_data["sinal"]
            score_final = tape_data["confianca"]
            regime = "MOMENTUM_BOOK"

        # Gatilho de confiança (Threshold dinâmico)
        gatilho = 0.55 if regime in ["EXPLOSAO", "TENDENCIA_FORTE"] else 0.65
        deve_executar = (score_final >= gatilho) and (direcao_final != "NEUTRO")

        motivo_bloqueio = ""
        if not deve_executar:
            motivo_bloqueio = f"Sem Tendência Clara (Macro: {sinal_macro}, Ctx: {sinal_ctx}, IA: {sinal_ia})"

        return {
            "executar": deve_executar,
            "direcao": direcao_final,
            "score": round(score_final, 3),
            "gatilho": gatilho,
            "setup": f"TENDENCIA_{regime}",
            "supervisor_motivo": motivo_bloqueio,
            "agentes": { "ia": conf_ia, "macro": conf_macro, "contexto": conf_ctx }
        }
