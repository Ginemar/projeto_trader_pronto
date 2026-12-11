import MetaTrader5 as mt5

class ControlePosicoes:

    def __init__(self):

        pass

    # ==========================================
    # EXISTE POSIÇÃO ABERTA
    # ==========================================

    def possui_posicao(self, ativo):

        posicoes = mt5.positions_get(

            symbol=ativo

        )

        if posicoes is None:

            return False

        if len(posicoes) > 0:

            return True

        return False

    # ==========================================
    # QUANTIDADE DE POSIÇÕES
    # ==========================================

    def quantidade(self, ativo):

        posicoes = mt5.positions_get(

            symbol=ativo

        )

        if posicoes is None:

            return 0

        return len(posicoes)

    # ==========================================
    # MOSTRAR POSIÇÕES
    # ==========================================

    def mostrar(self, ativo):

        posicoes = mt5.positions_get(

            symbol=ativo

        )

        if posicoes is None:

            print("Nenhuma posição encontrada.")

            return

        print("\n===================================")

        print("POSIÇÕES ABERTAS")

        for posicao in posicoes:

            print(

                "Ticket:",
                posicao.ticket,

                "| Tipo:",
                posicao.type,

                "| Volume:",
                posicao.volume,

                "| Lucro:",
                posicao.profit

            )

        print("===================================")