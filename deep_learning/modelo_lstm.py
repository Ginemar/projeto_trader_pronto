from tensorflow.keras.models import Sequential

from tensorflow.keras.layers import (

    Dense,
    LSTM,
    Dropout

)

class ModeloLSTM:

    def criar(

        self,
        shape

    ):

        modelo = Sequential()

        # ===========================
        # LSTM 1
        # ===========================

        modelo.add(

            LSTM(

                128,

                return_sequences=True,

                input_shape=shape

            )

        )

        modelo.add(
            Dropout(0.2)
        )

        # ===========================
        # LSTM 2
        # ===========================

        modelo.add(

            LSTM(64)

        )

        modelo.add(
            Dropout(0.2)
        )

        # ===========================
        # OUTPUT
        # ===========================

        modelo.add(

            Dense(

                1,

                activation='sigmoid'

            )

        )

        # ===========================

        modelo.compile(

            optimizer='adam',

            loss='binary_crossentropy',

            metrics=['accuracy']

        )

        return modelo