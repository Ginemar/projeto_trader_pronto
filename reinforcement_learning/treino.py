from reinforcement_learning.ambiente import AmbienteTrading

from reinforcement_learning.agente import AgenteRL

class TreinoRL:

    def treinar(self, dados, epocas=10):

        agente = AgenteRL()

        for epoca in range(epocas):

            estado = AmbienteTrading(dados).reset()

            ambiente = AmbienteTrading(dados)

            done = False

            while not done:

                st = agente.estado(estado)

                acao = agente.escolher_acao(st)

                prox_estado, recompensa, done = ambiente.step(

                    acao

                )

                st_prox = agente.estado(prox_estado)

                agente.aprender(

                    st,

                    acao,

                    recompensa,

                    st_prox

                )

                estado = prox_estado

        print("Treinamento concluído")

        return agente