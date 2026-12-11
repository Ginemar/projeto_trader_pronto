class SeletorDinamico:

    def selecionar(self, portfolio):

        ativas = {}

        for k, v in portfolio.estrategias.items():

            if v["ativo"]:

                ativas[k] = v

        return ativas