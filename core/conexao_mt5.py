import MetaTrader5 as mt5

class ConexaoMT5:

    def __init__(self):

        self.conectado = False

    def conectar(self):

        if not mt5.initialize():

            print("Erro ao conectar MT5")
            return False

        conta = mt5.account_info()

        if conta is None:

            print("Conta não encontrada")
            return False

        self.conectado = True

        print(f"Conectado na conta: {conta.login}")

        return True

    def desconectar(self):

        mt5.shutdown()