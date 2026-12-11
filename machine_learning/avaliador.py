class AvaliadorPerformance:

    def avaliar(

        self,
        resultados

    ):

        total = len(resultados)

        wins = len([
            r for r in resultados
            if r > 0
        ])

        if total == 0:

            return 0

        winrate = wins / total

        lucro = sum(resultados)

        score = (

            winrate * 0.6 +

            lucro * 0.4

        )

        return score