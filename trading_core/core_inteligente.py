from trading_core.gestor_capital import GestorCapital

from trading_core.portfolio_estrategias import PortfolioEstrategias

from trading_core.seletor_dinamico import SeletorDinamico

from trading_core.avaliador_global import AvaliadorGlobal

class CoreInteligente:

    def __init__(self, capital_inicial):

        self.gestor = GestorCapital(capital_inicial)

        self.portfolio = PortfolioEstrategias()

        self.seletor = SeletorDinamico()

        self.avaliador = AvaliadorGlobal()

    def registrar_resultado(

        self,
        nome,
        resultados

    ):

        score = self.avaliador.avaliar_estrategia(

            resultados

        )

        self.portfolio.atualizar_score(

            nome,

            score

        )

        self.gestor.alocar(

            nome,

            score

        )

        self.portfolio.desativar_ruins()

    def executar_sistema(self):

        estrategias_ativas = self.seletor.selecionar(

            self.portfolio

        )

        capital = self.gestor.capital_por_estrategia()

        return {

            "estrategias_ativas": estrategias_ativas,

            "capital_alocado": capital

        }