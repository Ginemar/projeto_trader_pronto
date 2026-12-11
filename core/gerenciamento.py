class GerenciamentoRisco:

    def __init__(self):

        self.risco_por_trade = 1

    def calcular_lote(self, saldo):

        risco = saldo * (self.risco_por_trade / 100)

        lote = risco / 100

        return round(lote, 2)