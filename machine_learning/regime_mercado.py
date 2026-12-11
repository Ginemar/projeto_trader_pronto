import numpy as np

class RegimeMercado:

    def __init__(self):

        pass

    # ===================================
    # VOLATILIDADE
    # ===================================

    def volatilidade(

        self,
        df

    ):

        return np.std(
            df['close'].tail(50)
        )

    # ===================================
    # DIREÇÃO
    # ===================================

    def direcao(

        self,
        df

    ):

        media20 = df['close'].tail(20).mean()

        media50 = df['close'].tail(50).mean()

        distancia = abs(
            media20 - media50
        )

        if distancia > 150:

            return "TENDENCIA_FORTE"

        elif distancia > 50:

            return "TENDENCIA_MEDIA"

        return "LATERAL"

    # ===================================
    # COMPRESSÃO
    # ===================================

    def compressao(

        self,
        df

    ):

        ultimos = df.tail(20)

        ranges = (

            ultimos['high'] -

            ultimos['low']

        )

        media_range = ranges.mean()

        if media_range < 30:

            return True

        return False

    # ===================================
    # CAOS
    # ===================================

    def caos(

        self,
        df

    ):

        sombras_grandes = 0

        ultimos = df.tail(30)

        for _, candle in ultimos.iterrows():

            corpo = abs(

                candle['close'] -

                candle['open']

            )

            sombra = (

                candle['high'] -

                candle['low']

            )

            if sombra > corpo * 4:

                sombras_grandes += 1

        return sombras_grandes >= 8

    # ===================================
    # REGIME FINAL
    # ===================================

    def detectar(

        self,
        df

    ):

        vol = self.volatilidade(df)

        direcao = self.direcao(df)

        compressao = self.compressao(df)

        caos = self.caos(df)

        # ===============================

        if caos:

            return {

                "regime": "CAOTICO",

                "operar": False,

                "agressividade": 0.2

            }

        # ===============================

        if compressao:

            return {

                "regime": "COMPRESSAO",

                "operar": False,

                "agressividade": 0.3

            }

        # ===============================

        if direcao == "TENDENCIA_FORTE":

            return {

                "regime": "TENDENCIA_FORTE",

                "operar": True,

                "agressividade": 1.5

            }

        # ===============================

        if vol > 200:

            return {

                "regime": "EXPANSAO",

                "operar": True,

                "agressividade": 1.2

            }

        # ===============================

        return {

            "regime": "LATERAL",

            "operar": False,

            "agressividade": 0.5

        }