import MetaTrader5 as mt5
from datetime import datetime
import json
import os
import sys

class RiskManager:

    def __init__(self):
        # Magic number padrão de segurança
        self.magic_number = 123457
        self.trading_bloqueado = False
        self.operacoes_hoje = 0
        self.losses_seguidos = 0

        # Inicializa variáveis com valores nulos para serem preenchidas pelo config
        self.balance = 0.0
        self.meta_diaria = 0.0
        self.loss_diario = 0.0
        self.max_losses_seguidos = 3
        self.usar_saldo_manual = True
        self.saldo_manual = 0.0
        self.bloquear_conta_real = False

        # Primeira carga de parâmetros
        self._atualizar_parametros()

    def _carregar_config(self):
        if getattr(sys, 'frozen', False):
            base_path = os.path.dirname(sys.executable)
        else:
            base_path = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        caminho = os.path.join(base_path, "configuracoes.json")
        try:
            if os.path.exists(caminho):
                with open(caminho, 'r', encoding='utf-8') as f:
                    return json.load(f)
        except: pass
        return {}

    def _atualizar_parametros(self):
        """Atualiza as regras de risco baseadas no arquivo de configuração e saldo atual."""
        config = self._carregar_config()
        if not config:
            return # Mantém valores atuais se falhar ao ler

        gr = config.get("gestao_risco", {})
        
        # 1. Carrega Magic Number (Fundamental para monitorar o lucro correto)
        self.magic_number = config.get("magic_number", 123456)
        
        self.usar_saldo_manual = gr.get("usar_saldo_manual", True)
        self.saldo_manual = float(gr.get("saldo_manual", 200.0))
        self.bloquear_conta_real = gr.get("bloquear_conta_real", False)
        pct_meta = float(gr.get("meta_diaria_pct", 20.0))
        pct_loss = float(gr.get("max_drawdown_diario_pct", 30.0))
        self.max_losses_seguidos = int(gr.get("max_losses_seguidos", 3))

        # 2. Define a BANCA BASE (Saldo inicial para cálculo de Metas/Stops)
        conta = mt5.account_info()
        banca_base = self.saldo_manual if self.usar_saldo_manual else (conta.balance if conta else 200.0)

        # 3. Calcula o Lucro do Dia para os ativos deste Magic Number
        lucro_atual = self.lucro_do_dia()

        # 4. ATUALIZAÇÃO: Banca Operacional (Equity) = Saldo + Lucro Fechado + Lucro Flutuante
        lucro_flutuante = 0
        if self.usar_saldo_manual:
            # Busca lucro de posições abertas para este Magic Number
            posicoes = mt5.positions_get(magic=self.magic_number)
            if posicoes:
                for p in posicoes:
                    lucro_flutuante += (p.profit + p.swap)

            self.balance = banca_base + lucro_atual + lucro_flutuante
        else:
            # Em modo automático, a banca operacional é a Equity real da conta
            self.balance = conta.equity if conta else banca_base

        # 5. Define Metas e Stops sobre a Banca Inicial
        self.meta_diaria = banca_base * (pct_meta / 100)
        self.loss_diario = -(banca_base * (pct_loss / 100))

        # 6. --- NOVO: MODO MESA PROPRIETÁRIA (USD) ---
        self.meta_global_usd = float(gr.get("meta_global_usd", 0.0))
        self.max_dd_global_usd = float(gr.get("max_drawdown_global_usd", 0.0))

    def obter_escala_banca(self):
        """Ajusta a agressividade global baseada no tamanho da conta."""
        if self.balance < 400:
            return 0.35 
        elif self.balance < 1000:
            return 0.70 
        return 1.0      

    def lucro_do_dia(self):
        """Calcula o PnL fechado do dia baseado no Magic Number configurado."""
        agora = datetime.now()
        inicio = datetime(agora.year, agora.month, agora.day)

        # Re-inicializa MT5 se necessário para garantir o histórico
        if not mt5.initialize():
            return 0

        deals = mt5.history_deals_get(inicio, agora)
        if deals is None or len(deals) == 0:
            return 0

        lucro_total = 0
        sequencia_loss = 0
        # Ordena por tempo para calcular a sequência de perdas corretamente
        sorted_deals = sorted(list(deals), key=lambda x: x.time)
        
        for deal in sorted_deals:
            # Filtra estritamente pelo Magic Number atual
            if deal.magic != self.magic_number:
                continue

            lucro_operacao = (deal.profit + deal.swap + deal.commission)
            lucro_total += lucro_operacao
            
            # Conta sequência de losses apenas em fechamentos
            if deal.entry == mt5.DEAL_ENTRY_OUT:
                if lucro_operacao < 0:
                    sequencia_loss += 1
                elif lucro_operacao > 0:
                    sequencia_loss = 0

        self.losses_seguidos = sequencia_loss

        # --- NOVO: Contagem de Trades Diários para o Setup Direcional Único ---
        # Contamos quantas posições foram FECHADAS hoje
        posicoes_fechadas = len(set([d.position_id for d in sorted_deals if d.entry == mt5.DEAL_ENTRY_OUT]))
        self.trades_hoje = posicoes_fechadas

        return lucro_total

    def permitido(self):
        """Validação final de segurança antes de qualquer entrada."""
        self._atualizar_parametros()
        lucro = self.lucro_do_dia()
        bloqueado = False
        motivo = "OK"

        # Carrega limite de trades do config
        config = self._carregar_config()
        max_trades = config.get("sistema_decisao", {}).get("max_trades_dia_por_ativo", 10)

        # 0. Limite de Trades por Ativo (Aumentado para permitir múltiplas operações)
        if hasattr(self, 'trades_hoje') and self.trades_hoje >= max_trades:
            bloqueado = True
            motivo = f"Limite de {max_trades} trade(s) diário(s) atingido"

        # 0.1 Cooldown entre operações (Evita entrar na mesma pernada várias vezes)
        # Se você quer livre, deixamos passar, mas o Cerebro.py já tem um cooldown de 30s.

        # 1. Trava de Conta Real (Segurança máxima)
        #elif self.bloquear_conta_real:
        #    info = mt5.account_info()
        #    if info and info.trade_mode == mt5.ACCOUNT_TRADE_MODE_REAL:
        #       bloqueado = True
        #        motivo = "TRAVA CONTA REAL ATIVA"

        # 1. Verificação de perdas consecutivas
        if self.losses_seguidos >= self.max_losses_seguidos:
            bloqueado = True
            motivo = f"Max Losses ({self.losses_seguidos}/{self.max_losses_seguidos})"

        # Verificação de Stop Diário
        elif lucro <= self.loss_diario:
            bloqueado = True
            motivo = f"Stop Diário Atingido: R$ {round(lucro, 2)}"

        # Verificação de Meta Diária
        elif lucro >= self.meta_diaria:
            bloqueado = True
            motivo = f"Meta Diária Batida: R$ {round(lucro, 2)}"

        # 2. Verificação de Mesa Proprietária (Global USD)
        if not bloqueado and self.meta_global_usd > 0:
            # Assume que lucro e loss no Forex já estão em USD
            # Se for WIN/WDO precisaria de conversão, mas aqui focamos no Desafio Forex
            if lucro >= self.meta_global_usd:
                bloqueado = True
                motivo = f"🏆 META DA MESA ATINGIDA: ${round(lucro, 2)}"
            elif lucro <= -self.max_dd_global_usd:
                bloqueado = True
                motivo = f"⚠️ LIMITE DE DRAWDOWN DA MESA: ${round(lucro, 2)}"

        self.trading_bloqueado = bloqueado
        return {"permitido": not bloqueado, "motivo": motivo}

    def calcular_lote(self, pontos_stop=200, risco_por_trade_pct=1.0, ativo="WIN", winrate_ia=0.5):
        """
        Cálculo de Lote com Avanço Automático: 1 contrato a cada R$ 2000 de banca.
        """
        self._atualizar_parametros()
        config = self._carregar_config()
        capital_por_contrato = config.get("gestao_risco", {}).get("capital_por_contrato", 2000.0)

        # 1. Avanço Automático (Compound Interest)
        # Calcula quantos contratos a banca atual suporta (Equity Dinâmica)
        lote_sugerido = int(self.balance / capital_por_contrato)
        lote_final = max(1, lote_sugerido)

        # 2. Respeita o limite máximo definido para o ativo
        prefixo = "WIN" if "WIN" in ativo.upper() else "FOREX"
        max_lote_ativo = config.get("parametros_ativos", {}).get(prefixo, {}).get("max_lote", 10.0)
        
        lote_final = min(lote_final, max_lote_ativo)

        # Se for Forex, ajusta para escala de microlotes (0.1 por contrato de banca)
        if prefixo == "FOREX":
            return round(lote_final * 0.1, 2)
            
        return float(lote_final)
