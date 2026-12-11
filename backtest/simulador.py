class SimuladorTrade:

    def executar(

        self,
        entrada,
        stop,
        take,
        candles

    ):

        for _, candle in candles.iterrows():

            # stop hit

            if candle['low'] <= stop:

                return -1

            # take hit

            if candle['high'] >= take:

                return 2

        return 0