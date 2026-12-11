class PortfolioEstrategias:

    def __init__(self):

        self.estrategias = {}

    def adicionar(self, nome, estrategia):

        self.estrategias[nome] = {

            "estrategia": estrategia,

            "score": 0.5,

            "ativo": True

        }

    def atualizar_score(self, nome, score):

        if nome in self.estrategias:

            self.estrategias[nome]["score"] = score

    def desativar_ruins(self):

        for k in self.estrategias:

            if self.estrategias[k]["score"] < 0.4:

                self.estrategias[k]["ativo"] = False