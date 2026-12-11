import MetaTrader5 as mt5

class ExecutorOrdens:

    def __init__(self):

        pass

    def comprar(self, ativo, lote, stop, take):

        tick = mt5.symbol_info_tick(ativo)

        preco = tick.ask

        request = {

            "action": mt5.TRADE_ACTION_DEAL,
            "symbol": ativo,
            "volume": lote,
            "type": mt5.ORDER_TYPE_BUY,
            "price": preco,
            "sl": preco - stop,
            "tp": preco + take,
            "deviation": 20,
            "magic": 20260528,
            "comment": "Trader IA",
            "type_time": mt5.ORDER_TIME_GTC,
            "type_filling": mt5.ORDER_FILLING_IOC

        }

        resultado = mt5.order_send(request)

        print(resultado)

    def vender(self, ativo, lote, stop, take):

        tick = mt5.symbol_info_tick(ativo)

        preco = tick.bid

        request = {

            "action": mt5.TRADE_ACTION_DEAL,
            "symbol": ativo,
            "volume": lote,
            "type": mt5.ORDER_TYPE_SELL,
            "price": preco,
            "sl": preco + stop,
            "tp": preco - take,
            "deviation": 20,
            "magic": 20260528,
            "comment": "Trader IA",
            "type_time": mt5.ORDER_TIME_GTC,
            "type_filling": mt5.ORDER_FILLING_IOC

        }

        resultado = mt5.order_send(request)

        print(resultado)