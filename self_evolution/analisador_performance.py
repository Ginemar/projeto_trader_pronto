import pandas as pd

class AnalisadorPerformance:

    def analisar(self, df):

        total = len(df)

        wins = len(df[df['win'] == 1])

        winrate = wins / total if total > 0 else 0

        lucro_total = df['resultado'].sum()

        return {

            "winrate": winrate,

            "lucro": lucro_total,

            "total_trades": total

        }