import numpy as np

class AvaliadorEstrategias:

    def avaliar(self, resultados):

        if len(resultados) == 0:

            return {

                "score": 0,

                "winrate": 0

            }

        wins = len([r for r in resultados if r > 0])

        winrate = wins / len(resultados)

        lucro = sum(resultados)

        drawdown = min(resultados)

        score = (

            winrate * 0.5 +

            lucro * 0.4 +

            (1 + drawdown) * 0.1

        )

        return {

            "score": score,

            "winrate": winrate,

            "lucro": lucro

        }