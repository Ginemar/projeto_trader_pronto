class MotorConfluencia:

    def __init__(self):
        # Pesos Padrão (Foco em Tendência e Macro para 3000 pts/mês)
        self.peso_ia = 0.50
        self.peso_contexto = 0.30
        self.peso_liquidez = 0.10
        self.peso_regime = 0.10

        self._carregar_pesos_otimizados()

    def _carregar_pesos_otimizados(self):
        import json
        import os
        import sys
        try:
            if getattr(sys, 'frozen', False):
                base_path = os.path.dirname(sys.executable)
            else:
                base_path = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

            caminho = os.path.join(base_path, "configuracoes.json")
            if os.path.exists(caminho):
                with open(caminho, 'r') as f:
                    config = json.load(f)
                pesos = config.get('pesos_confluencia')
                if pesos:
                    self.peso_ia = pesos.get('ia', self.peso_ia)
                    self.peso_contexto = pesos.get('contexto', self.peso_contexto)
                    self.peso_liquidez = pesos.get('liquidez', self.peso_liquidez)
                    self.peso_regime = pesos.get('regime', self.peso_regime)
        except:
            pass

    def avaliar(
        self,
        ia_res,
        contexto,
        liquidez,
        regime,
        micro,
        risco,
        vies_macro="NEUTRO",
        poc=None,
        preco_atual=0,
        vwap=None,
        imbalance="NEUTRO",
        ativo="WIN"
    ):
        if not risco['permitido']:
            return {"executar": False, "direcao": "NEUTRO", "score": 0}

        direcao_bias = "NEUTRO"
        reg_nome = regime.get('regime', "")
        prob = ia_res.get('prob', 50)
        prob_ruido = ia_res.get('prob_ruido', 0)

        # --- GATILHO ESPECIAL: ESTICADA PÓS-COMPRESSÃO ---
        if reg_nome == "EXPLOSAO_MOLA":
            # REFINAMENTO: Só valida se a IA não estiver contra o movimento (Prob > 45%)
            # e se a confiança da IA for razoável, para evitar "esticadas de exaustão"
            if (regime.get('direcao') == "COMPRA" and prob > 45) or \
               (regime.get('direcao') == "VENDA" and prob < 55):
                direcao_bias = regime.get('direcao')
                score_explosao = 0.85
                return {"executar": True, "direcao": direcao_bias, "score": score_explosao, "motivo": "EXPLOSAO_MOLA_CALIBRADA"}
            else:
                return {"executar": False, "direcao": "NEUTRO", "score": 0, "motivo": "EXPLOSAO_CONTRA_IA"}

        # FILTRO DE CONFIANÇA DA IA (Se a IA detecta muito ruído, cancela)
        if prob_ruido > 45:
             return {"executar": False, "direcao": "NEUTRO", "score": 0, "motivo": "IA_DETECTOU_RUIDO"}

        # --- FILTRO INSTITUCIONAL (MULTIPLIERS) ---
        bonus_institucional = 1.0

        # Se imbalance a favor, aumenta o score
        if (imbalance == "IMBALANCE_COMPRA"):
            direcao_bias = "COMPRA"
            bonus_institucional += 0.15
        elif (imbalance == "IMBALANCE_VENDA"):
            direcao_bias = "VENDA"
            bonus_institucional += 0.15

        # Se estivermos a favor do VWAP (Preço > VWAP e tendência alta)
        if vwap:
            v_val = vwap['vwap']
            b_sup = vwap['banda_superior']
            b_inf = vwap['banda_inferior']

            # FILTRO DE EXAUSTÃO: Evita comprar no topo da banda ou vender no fundo
            if direcao_bias == "COMPRA" and preco_atual >= b_sup:
                return {"executar": False, "direcao": "NEUTRO", "score": 0, "motivo": "EXAUSTAO_VWAP_TOPO"}
            if direcao_bias == "VENDA" and preco_atual <= b_inf:
                return {"executar": False, "direcao": "NEUTRO", "score": 0, "motivo": "EXAUSTAO_VWAP_FUNDO"}

            if preco_atual > v_val and "TENDENCIA_ALTA" in reg_nome:
                bonus_institucional += 0.1
            elif preco_atual < v_val and "TENDENCIA_BAIXA" in reg_nome:
                bonus_institucional += 0.1

        if "WDO" in ativo:
            # Lógica Vencedora WDO
            if prob > 60: direcao_bias = "COMPRA"
            elif prob < 40: direcao_bias = "VENDA"

            if direcao_bias == "NEUTRO": return {"executar": False, "direcao": "NEUTRO", "score": 0}

            score_ia = prob / 100
            score_reg = 1.0 if regime.get('operar') else 0.5
            score_final = ((score_ia * 0.70) + (score_reg * 0.30)) * bonus_institucional

            return {"executar": score_final >= 0.55, "direcao": direcao_bias, "score": round(score_final, 3), "gatilho": 0.55}

        else:
            # Lógica Vencedora WIN
            if ("TENDENCIA_ALTA" in reg_nome or micro == "COMPRA_FORTE") and vies_macro != "VENDA":
                direcao_bias = "COMPRA"
            elif ("TENDENCIA_BAIXA" in reg_nome or micro == "VENDA_FORTE") and vies_macro != "COMPRA":
                direcao_bias = "VENDA"
            elif liquidez.get('stop_hunt') == "STOP_HUNT_BOTTOM" and vies_macro != "VENDA":
                direcao_bias = "COMPRA"
            elif liquidez.get('stop_hunt') == "STOP_HUNT_TOP" and vies_macro != "COMPRA":
                direcao_bias = "VENDA"

            if direcao_bias == "NEUTRO": return {"executar": False, "direcao": "NEUTRO", "score": 0}

            if reg_nome not in ["TENDENCIA_ALTA", "TENDENCIA_BAIXA"]:
                return {"executar": False, "direcao": "NEUTRO", "score": 0}

            score_ia = (prob / 100)
            score_ctx = 0.5 if contexto.get('bos') or contexto.get('fvg') else 0
            score_liq = 1.0 if liquidez.get('stop_hunt') else 0.0
            score_reg = 1.0 if regime.get('operar') else 0.0

            score_final = ((score_ia * 0.40) + (score_ctx * 0.20) + (score_liq * 0.20) + (score_reg * 0.20)) * bonus_institucional
            gatilho_final = 0.70 # Aumentado levemente para maior qualidade
            return {"executar": score_final >= gatilho_final, "direcao": direcao_bias, "score": round(score_final, 3), "gatilho": gatilho_final}
