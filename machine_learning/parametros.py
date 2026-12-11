class ParametrosTrader:

    def __init__(self):

        self.stop = 100

        self.take = 200

        self.score_minimo = 80

        self.risco = 1.0

        self.agressividade = 1.0

    def atualizar(

        self,
        stop,
        take,
        score

    ):

        self.stop = stop

        self.take = take

        self.score_minimo = score