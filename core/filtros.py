import datetime

class FiltrosInstitucionais:

    def __init__(self):

        self.manha_inicio = 9 * 60 + 5
        self.manha_fim = 11 * 60 + 30

    def verificar_mercado(self):

        agora = datetime.datetime.now()

        minutos = agora.hour * 60 + agora.minute

        if self.manha_inicio <= minutos <= self.manha_fim:
            return True

        return False