import MetaTrader5 as mt5

class MT5Connect:

    def conectar(self):

        print("Conectando ao MetaTrader 5...")

        if not mt5.initialize():

            print("ERRO AO INICIALIZAR MT5")

            return False

        info = mt5.account_info()

        if info is None:

            print("MT5 conectado mas sem login.")

            return False

        print("\n===================================")

        print("MT5 CONECTADO COM SUCESSO")

        print("LOGIN:", info.login)

        print("SERVIDOR:", info.server)
        print("BALANCE:", info.balance)

        # Identifica tipo de conta
        tipo_conta = "DEMO"
        if info.trade_mode == mt5.ACCOUNT_TRADE_MODE_REAL:
            tipo_conta = "REAL"
        elif info.trade_mode == mt5.ACCOUNT_TRADE_MODE_CONTEST:
            tipo_conta = "CONTEST"

        from core.estado import estado
        from core.estado_manager import EstadoManager
        estado["tipo_conta"] = tipo_conta
        estado["conta_login"] = info.login
        EstadoManager.salvar(estado)

        print("TIPO DE CONTA:", tipo_conta)
        print("===================================")

        return True