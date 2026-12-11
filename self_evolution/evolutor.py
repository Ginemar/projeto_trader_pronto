from self_evolution.memoria_estrategica import MemoriaEstrategica

from self_evolution.analisador_performance import AnalisadorPerformance

from self_evolution.ajuste_pesos import AjustePesos

class Evolutor:

    def __init__(self, orquestrador):

        self.memoria = MemoriaEstrategica()

        self.analisador = AnalisadorPerformance()

        self.ajustador = AjustePesos()

        self.orquestrador = orquestrador

    def evoluir(self):

        # ==========================
        # CARREGAR HISTÓRICO
        # ==========================

        df = self.memoria.carregar_resultados()

        # ==========================
        # ANALISAR PERFORMANCE
        # ==========================

        stats = self.analisador.analisar(df)

        print("ESTATÍSTICAS:", stats)

        # ==========================
        # AJUSTAR PESOS
        # ==========================

        self.orquestrador = self.ajustador.ajustar(

            stats,

            self.orquestrador

        )

        print("Sistema evoluído")

        return self.orquestrador