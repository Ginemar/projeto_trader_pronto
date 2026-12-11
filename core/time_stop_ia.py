import time
import MetaTrader5 as mt5
from core.status import Status

class TimeStopIA:
    """
    IA de Gestão de Tempo: Calcula dinamicamente quanto tempo um trade
    deve permanecer aberto antes de ser considerado 'estagnado'.
    """
    def __init__(self):
        self.tempos_entrada = {} # {ticket: timestamp_abertura}
        self.expectativa_tempo = {} # {ticket: segundos_limite}

    def calcular_limite_dinamico(self, ticket, ativo, regime, atr, ia_prob):
        """
        Define o tempo limite baseado no 'DNA' do mercado no momento.
        """
        # Base: 10 minutos (600s)
        tempo_base = 600

        # 1. Ajuste por Regime
        if regime in ["TREND_ALTA", "TREND_BAIXA"]:
            tempo_base = 900 # Tendências demoram mais para maturar
        elif regime in ["RANGE", "SCALPING"]:
            tempo_base = 300 # Scalping deve ser rápido (5 min)

        # 2. Ajuste por Volatilidade (ATR)
        # Se ATR está alto, o preço se move rápido -> Diminuímos o tempo
        if atr > 100: # Exemplo para WIN
            tempo_base *= 0.8

        # 3. Ajuste por Confiança da IA
        # Se a IA está muito certa (>85%), esperamos uma explosão rápida
        if ia_prob > 85:
            tempo_base *= 0.7

        self.tempos_entrada[ticket] = time.time()
        self.expectativa_tempo[ticket] = tempo_base

        minutos = round(tempo_base / 60, 1)
        Status.ia_diz(f"⏱️ Time-Stop IA para #{ticket}: Tolerância de {minutos} min.")

    def verificar_exposicao(self, ticket, ativo, preco_abertura, preco_atual, tp_original):
        """
        Verifica se o tempo expirou e se o trade 'andou'.
        """
        if ticket not in self.tempos_entrada: return False

        tempo_decorrido = time.time() - self.tempos_entrada[ticket]
        limite = self.expectativa_tempo.get(ticket, 600)

        if tempo_decorrido > limite:
            # Cálculo de progresso: quanto do alvo já foi percorrido?
            alvo_total = abs(tp_original - preco_abertura)
            progresso = abs(preco_atual - preco_abertura)

            if alvo_total > 0:
                pct_concluido = (progresso / alvo_total) * 100

                # Se passou o tempo e não andamos nem 30% do caminho para o alvo...
                if pct_concluido < 30:
                    Status.ia_diz(f"⌛ TIME-STOP: Trade #{ticket} estagnado ({round(pct_concluido,1)}% do alvo). Encerrando...")
                    return True # Sinaliza para fechar

        return False

    def limpar_ticket(self, ticket):
        if ticket in self.tempos_entrada: del self.tempos_entrada[ticket]
        if ticket in self.expectativa_tempo: del self.expectativa_tempo[ticket]
