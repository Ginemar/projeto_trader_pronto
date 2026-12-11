import numpy as np
import joblib

from deep_learning.modelo_lstm import ModeloLSTM

class TreinamentoLSTM:

    def treinar(

        self,
        X,
        y

    ):

        modelo = ModeloLSTM().criar(

            (

                X.shape[1],
                X.shape[2]

            )

        )

        modelo.fit(

            X,
            y,

            epochs=20,

            batch_size=32,

            validation_split=0.2

        )

        modelo.save(

            "deep_learning/modelos/lstm.h5"
        )

        print("Modelo LSTM treinado")