class RelatorioBacktest:

    def imprimir(self, metricas):

        print("\n========== BACKTEST ==========")

        for k, v in metricas.items():

            print(f"{k}: {v}")

        print("==============================")