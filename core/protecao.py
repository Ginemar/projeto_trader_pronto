class ProtecaoTrader:

    def __init__(self):

        self.loss_diario = -500
        self.operacoes_maximas = 10

    def verificar_loss(self, resultado_dia):

        if resultado_dia <= self.loss_diario:

            print("LOSS DIÁRIO ATINGIDO")
            return False

        return True