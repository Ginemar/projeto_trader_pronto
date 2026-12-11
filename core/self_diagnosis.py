import MetaTrader5 as mt5
import time
from core.status import Status

class SelfDiagnosis:
    """
    SISTEMA DE AUTO-DIAGNÓSTICO E AUTO-CORREÇÃO
    Monitora a saúde da conexão, execução de ordens e slippage.
    """
    def __init__(self):
        self.erros_consecutivos = 0
        self.historico_slippage = []
        self.limite_slippage = 50 # Pontos (WIN)
        self.ultima_verificacao = time.time()

    def verificar_saude_mt5(self):
        """Verifica se a conexão com o terminal está ativa"""
        if not mt5.terminal_info():
            self.erros_consecutivos += 1
            Status.ia_diz("⚠️ Alerta: Conexão com MT5 perdida. Tentando reconectar...")
            return self._tentar_reconexao()

        terminal = mt5.terminal_info()._asdict()
        if not terminal.get('connected'):
            self.erros_consecutivos += 1
            return self._tentar_reconexao()

        self.erros_consecutivos = 0
        return True

    def _tentar_reconexao(self):
        """Tenta reiniciar a conexão com o terminal MetaTrader 5"""
        mt5.shutdown()
        time.sleep(2)
        if mt5.initialize():
            Status.ia_diz("✅ Conexão MT5 restabelecida com sucesso.")
            return True
        return False

    def analisar_execucao(self, request, result):
        """Analisa o resultado de uma ordem enviada para detectar problemas"""
        if result is None:
            Status.ia_diz("❌ Erro Crítico: Sem resposta do servidor MT5 ao enviar ordem.")
            return False

        if result.retcode != mt5.TRADE_RETCODE_DONE:
            erro_msg = self._obter_mensagem_erro(result.retcode)
            Status.ia_diz(f"❌ Ordem rejeitada: {erro_msg} (Código: {result.retcode})")

            # Auto-correção para erros comuns
            if result.retcode == mt5.TRADE_RETCODE_REQUOTE:
                Status.ia_diz("Requote detectado. Tentando ajuste de desvio (deviation).")
                request['deviation'] += 5
            elif result.retcode == mt5.TRADE_RETCODE_PRICE_OFF:
                Status.ia_diz("Preço mudou. Atualizando tick e reenviando...")

            return False

        # Cálculo de Slippage (Diferença entre preço solicitado e executado)
        preco_solicitado = request.get('price')
        preco_executado = result.price

        if preco_solicitado and preco_executado:
            slippage = abs(preco_executado - preco_solicitado)
            self.historico_slippage.append(slippage)
            if len(self.historico_slippage) > 10: self.historico_slippage.pop(0)

            if slippage > self.limite_slippage:
                Status.ia_diz(f"⚠️ Alto Slippage detectado: {slippage} pontos. Monitorando latência.")

        return True

    def _obter_mensagem_erro(self, retcode):
        mensagens = {
            10004: "Requote",
            10006: "Rejeitado",
            10013: "Tamanho de lote inválido",
            10015: "Preço inválido",
            10016: "Stops inválidos",
            10018: "Mercado fechado",
            10019: "Saldo insuficiente",
            10027: "Muitas requisições (Spam)"
        }
        return mensagens.get(retcode, "Erro desconhecido")

    def monitorar_latencia(self):
        """Verifica se o atraso entre o robô e a corretora está muito alto"""
        if time.time() - self.ultima_verificacao < 60: return

        try:
            # Mede tempo de resposta de um ping simples (via terminal_info)
            start = time.time()
            mt5.terminal_info()
            latencia = (time.time() - start) * 1000

            if latencia > 200:
                Status.ia_diz(f"🐢 Latência Alta: {round(latencia, 2)}ms. Execuções podem sofrer atrasos.")

            self.ultima_verificacao = time.time()
        except: pass
