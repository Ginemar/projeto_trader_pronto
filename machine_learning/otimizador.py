import random

class OtimizadorInteligente:

    def __init__(self):

        pass

    def gerar_variacoes(self):

        variacoes = []

        for _ in range(20):

            configuracao = {

                "stop": random.randint(80, 150),

                "take": random.randint(150, 400),

                "score_minimo": random.randint(70, 95)

            }

            variacoes.append(configuracao)

        return variacoes