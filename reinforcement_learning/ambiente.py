import numpy as np

class AmbienteTrading:

    def __init__(self, dados):

        self.dados = dados

        self.index = 0

        self.capital = 10000

    def reset(self):

        self.index = 0

        self.capital = 10000

        return self.observar()

    def observar(self):

        return self.dados[self.index]

    def step(self, acao):

        preco = self.dados[self.index]

        recompensa = 0

        # ==========================
        # AÇÃO COMPRA
        # ==========================

        if acao == 1:

            if self.index + 1 < len(self.dados):

                variacao = (

                    self.dados[self.index + 1]

                    - preco

                )

                recompensa = variacao

        # ==========================
        # AÇÃO VENDA
        # ==========================

        elif acao == -1:

            if self.index + 1 < len(self.dados):

                variacao = (

                    preco

                    - self.dados[self.index + 1]

                )

                recompensa = variacao

        # ==========================

        self.capital += recompensa

        self.index += 1

        done = self.index >= len(self.dados) - 1

        return (

            self.observar(),

            recompensa,

            done

        )