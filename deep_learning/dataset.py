import numpy as np

class DatasetLSTM:

    def criar_sequencias(

        self,
        dados,
        janela=20

    ):

        X = []

        y = []

        for i in range(

            janela,
            len(dados)

        ):

            X.append(

                dados[i-janela:i]

            )

            y.append(

                dados[i]
            )

        return (

            np.array(X),

            np.array(y)

        )