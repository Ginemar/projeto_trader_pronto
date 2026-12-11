import MetaTrader5 as mt5
import time

class ExecutorInteligente:

    def __init__(self):

        self.max_slippage = 20

        self.max_spread = 30

    # ===================================
    # VERIFICAR MERCADO
    # ===================================

    def mercado_ok(self, ativo):

        tick = mt5.symbol_info_tick(ativo)

        spread = tick.ask - tick.bid

        if spread > self.max_spread:

            print("Spread alto - operação bloqueada")

            return False

        return True

    # ===================================
    # EXECUÇÃO MELHORADA COMPRA
    # ===================================

    def comprar(self, ativo, lote, stop, take):

        if not self.mercado_ok(ativo):

            return None

        symbol_info = mt5.symbol_info(ativo)
        tick_size = symbol_info.trade_tick_size if symbol_info else 1.0

        tick = mt5.symbol_info_tick(ativo)

        preco_base = tick.ask

        # pequena espera para evitar pico institucional

        time.sleep(0.2)

        tick = mt5.symbol_info_tick(ativo)

        preco_final = tick.ask

        slippage = abs(preco_final - preco_base)

        if slippage > self.max_slippage:

            print("Slippage alto - cancelando entrada")

            return None

        # Normalização
        sl = round((preco_final - stop) / tick_size) * tick_size
        tp = round((preco_final + take) / tick_size) * tick_size

        request = {

            "action": mt5.TRADE_ACTION_DEAL,

            "symbol": ativo,

            "volume": float(lote),

            "type": mt5.ORDER_TYPE_BUY,

            "price": preco_final,

            "sl": float(sl),

            "tp": float(tp),

            "deviation": self.max_slippage,

            "magic": 20260528,

            "comment": "Execução Institucional",

            "type_time": mt5.ORDER_TIME_GTC,

            "type_filling": mt5.ORDER_FILLING_IOC

        }

        resultado = mt5.order_send(request)

        return resultado

    # ===================================
    # EXECUÇÃO VENDA
    # ===================================

    def vender(self, ativo, lote, stop, take):

        if not self.mercado_ok(ativo):

            return None

        symbol_info = mt5.symbol_info(ativo)
        tick_size = symbol_info.trade_tick_size if symbol_info else 1.0

        tick = mt5.symbol_info_tick(ativo)

        preco_base = tick.bid

        time.sleep(0.2)

        tick = mt5.symbol_info_tick(ativo)

        preco_final = tick.bid

        slippage = abs(preco_final - preco_base)

        if slippage > self.max_slippage:

            print("Slippage alto - cancelando venda")

            return None

        # Normalização
        sl = round((preco_final + stop) / tick_size) * tick_size
        tp = round((preco_final - take) / tick_size) * tick_size

        request = {

            "action": mt5.TRADE_ACTION_DEAL,

            "symbol": ativo,

            "volume": float(lote),

            "type": mt5.ORDER_TYPE_SELL,

            "price": preco_final,

            "sl": float(sl),

            "tp": float(tp),

            "deviation": self.max_slippage,

            "magic": 20260528,

            "comment": "Execução Institucional",

            "type_time": mt5.ORDER_TIME_GTC,

            "type_filling": mt5.ORDER_FILLING_IOC

        }

        resultado = mt5.order_send(request)

        return resultado
