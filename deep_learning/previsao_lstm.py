import numpy as np

from tensorflow.keras.models import load_model

class PrevisaoLSTM:

    def __init__(self):

        self.modelo = load_model(

            "deep_learning/modelos/lstm.h5"
        )

    def prever(

        self,
        sequencia

    ):

        entrada = np.array([sequencia])

        probabilidade = self.modelo.predict(

            entrada
        )[0][0]

        return round(

            probabilidade * 100,
            2

        )