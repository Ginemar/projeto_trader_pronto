import pandas as pd

class MetricasBacktest:
    def calcular(self, resultados):
        if not resultados:
            return {
                "total_trades": 0, "wins": 0, "losses": 0,
                "winrate": 0, "lucro": 0, "payoff": 0, "drawdown": 0
            }

        df = pd.DataFrame(resultados)

        total = len(df)
        wins = len(df[df['lucro'] > 0])
        losses = len(df[df['lucro'] < 0])

        winrate = (wins / total * 100) if total > 0 else 0
        lucro_total = df['lucro'].sum()

        media_gain = df[df['lucro'] > 0]['lucro'].mean() if wins > 0 else 0
        media_loss = abs(df[df['lucro'] < 0]['lucro'].mean()) if losses > 0 else 1

        payoff = (media_gain / media_loss) if media_loss > 0 else 0

        # Cálculo do Drawdown Máximo (em pontos)
        df['cum_lucro'] = df['lucro'].cumsum()
        df['peak'] = df['cum_lucro'].cummax()
        df['drawdown'] = df['peak'] - df['cum_lucro']
        max_drawdown = df['drawdown'].max()

        return {
            "total_trades": total,
            "wins": wins,
            "losses": losses,
            "winrate": round(winrate, 2),
            "lucro": round(lucro_total, 2),
            "payoff": round(payoff, 2),
            "drawdown": round(max_drawdown, 2)
        }
