import MetaTrader5 as mt5
import pandas as pd

class Mercado:

    def __init__(self, ativo, timeframe):

        self.ativo = ativo
        self.timeframe = timeframe

    def obter_candles(self, quantidade=200):

        candles = mt5.copy_rates_from_pos(
            self.ativo,
            self.timeframe,
            0,
            quantidade
        )

        df = pd.DataFrame(candles)

        df['time'] = pd.to_datetime(df['time'], unit='s')

        return df