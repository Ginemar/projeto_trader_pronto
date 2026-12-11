class GestorCapital:

    def __init__(self, capital_inicial):

        self.capital_total = capital_inicial

        self.alocacoes = {}

    def alocar(self, estrategia_id, score):

        peso = max(0.05, min(score, 0.5))

        self.alocacoes[estrategia_id] = peso

    def capital_por_estrategia(self):

        distribuicao = {}

        for k, v in self.alocacoes.items():

            distribuicao[k] = self.capital_total * v

        return distribuicao