from database.banco import BancoDados

class AprendizadoOperacional:

    def __init__(self):

        self.banco = BancoDados()

    def registrar(

        self,
        dados_operacao

    ):

        self.banco.salvar_operacao(
            dados_operacao
        )

        print("Operação salva para aprendizado")

    def precisa_retreinar(self, total_operacoes):
        return total_operacoes >= 50
