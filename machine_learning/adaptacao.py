from machine_learning.otimizador import OtimizadorInteligente

from machine_learning.avaliador import AvaliadorPerformance

class AdaptacaoAutomatica:

    def __init__(self):

        self.otimizador = OtimizadorInteligente()

        self.avaliador = AvaliadorPerformance()

    def otimizar(

        self,
        engine_backtest

    ):

        melhor_score = -999999

        melhor_config = None

        variacoes = self.otimizador.gerar_variacoes()

        for config in variacoes:

            resultados = engine_backtest.executar_com_config(

                config
            )

            performance = self.avaliador.avaliar(

                resultados
            )

            if performance > melhor_score:

                melhor_score = performance

                melhor_config = config

        return melhor_config