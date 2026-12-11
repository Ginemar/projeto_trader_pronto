import random
import numpy as np

class MonteCarlo:

    def __init__(self):

        pass

    # ====================================
    # DRAWDOWN
    # ====================================

    def calcular_drawdown(

        self,
        curva

    ):

        pico = curva[0]

        max_dd = 0

        for valor in curva:

            if valor > pico:

                pico = valor

            dd = pico - valor

            if dd > max_dd:

                max_dd = dd

        return max_dd

    # ====================================
    # SIMULAÇÃO
    # ====================================

    def simular(

        self,
        resultados,
        simulacoes=1000

    ):

        metricas = []

        for _ in range(simulacoes):

            sequencia = resultados.copy()

            random.shuffle(sequencia)

            capital = 10000

            curva = [capital]

            for r in sequencia:

                capital += r

                curva.append(capital)

            lucro_final = capital - 10000

            drawdown = self.calcular_drawdown(

                curva
            )

            metricas.append({

                "lucro": lucro_final,

                "drawdown": drawdown

            })

        return metricas

    # ====================================
    # RESUMO
    # ====================================

    def resumo(

        self,
        metricas

    ):

        lucros = [

            m['lucro']

            for m in metricas

        ]

        dds = [

            m['drawdown']

            for m in metricas

        ]

        return {

            "lucro_medio":

                round(np.mean(lucros), 2),

            "lucro_max":

                round(np.max(lucros), 2),

            "lucro_min":

                round(np.min(lucros), 2),

            "drawdown_medio":

                round(np.mean(dds), 2),

            "drawdown_max":

                round(np.max(dds), 2)

        }