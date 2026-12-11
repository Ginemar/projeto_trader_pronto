import random

class GeradorSinais:

    def gerar(self):

        sinal = random.choice([
            "COMPRA",
            "VENDA",
            "NADA"
        ])

        return sinal