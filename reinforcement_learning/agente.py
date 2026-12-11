import numpy as np

class AgenteRL:

    def __init__(self):

        self.q_table = {}

        self.alpha = 0.1

        self.gamma = 0.9

        self.epsilon = 0.2

    def estado(self, obs):

        return str(round(obs, 2))

    def escolher_acao(self, estado):

        if np.random.rand() < self.epsilon:

            return np.random.choice([1, -1, 0])

        if estado not in self.q_table:

            self.q_table[estado] = [0, 0, 0]

        return np.argmax(

            self.q_table[estado]

        ) - 1

    def aprender(

        self,
        estado,
        acao,
        recompensa,
        prox_estado

    ):

        if estado not in self.q_table:

            self.q_table[estado] = [0, 0, 0]

        if prox_estado not in self.q_table:

            self.q_table[prox_estado] = [0, 0, 0]

        idx = acao + 1

        atual = self.q_table[estado][idx]

        max_futuro = max(

            self.q_table[prox_estado]

        )

        novo_valor = (

            atual +

            self.alpha * (

                recompensa +

                self.gamma * max_futuro -

                atual

            )

        )

        self.q_table[estado][idx] = novo_valor