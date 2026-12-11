import MetaTrader5 as mt5
from domain.interfaces.broker import IBroker
from domain.entities.order import Order, OrderType
from typing import List, Optional, Dict, Any

class MT5Broker(IBroker):
    def connect(self) -> bool:
        if not mt5.initialize():
            return False
        return True

    def disconnect(self):
        mt5.shutdown()

    def send_order(self, order: Order) -> Optional[int]:
        order_type_mt5 = mt5.ORDER_TYPE_BUY if order.order_type == OrderType.BUY else mt5.ORDER_TYPE_SELL
        request = {
            "action": mt5.TRADE_ACTION_DEAL,
            "symbol": order.symbol,
            "volume": order.volume,
            "type": order_type_mt5,
            "price": order.price,
            "sl": order.stop_loss,
            "tp": order.take_profit,
            "magic": order.magic_number,
            "comment": order.comment,
            "type_time": mt5.ORDER_TIME_GTC,
            "type_filling": mt5.ORDER_FILLING_IOC,
        }
        result = mt5.order_send(request)
        if result.retcode != mt5.TRADE_RETCODE_DONE:
            return None
        return result.order

    def get_positions(self, symbol: Optional[str] = None) -> List[Dict[str, Any]]:
        if symbol:
            positions = mt5.positions_get(symbol=symbol)
        else:
            positions = mt5.positions_get()
        if positions is None: return []
        return [p._asdict() for p in positions]

    def close_position(self, ticket: int) -> bool:
        positions = mt5.positions_get(ticket=ticket)
        if not positions: return False
        pos = positions[0]
        request = {
            "action": mt5.TRADE_ACTION_DEAL,
            "symbol": pos.symbol,
            "volume": pos.volume,
            "type": mt5.ORDER_TYPE_SELL if pos.type == mt5.ORDER_TYPE_BUY else mt5.ORDER_TYPE_BUY,
            "position": ticket,
            "price": mt5.symbol_info_tick(pos.symbol).bid if pos.type == mt5.ORDER_TYPE_BUY else mt5.symbol_info_tick(pos.symbol).ask,
            "magic": pos.magic,
            "type_time": mt5.ORDER_TIME_GTC,
            "type_filling": mt5.ORDER_FILLING_IOC,
        }
        result = mt5.order_send(request)
        return result.retcode == mt5.TRADE_RETCODE_DONE

    def get_market_data(self, symbol: str, timeframe: int, count: int):
        return mt5.copy_rates_from_pos(symbol, timeframe, 0, count)

    def get_symbol_info(self, symbol: str) -> Any:
        return mt5.symbol_info(symbol)

    def get_last_tick(self, symbol: str) -> Any:
        return mt5.symbol_info_tick(symbol)

    def update_sl_tp(self, ticket: int, sl: float, tp: float) -> bool:
        positions = mt5.positions_get(ticket=ticket)
        if not positions: return False
        pos = positions[0]
        request = {
            "action": mt5.TRADE_ACTION_SLTP,
            "symbol": pos.symbol,
            "position": ticket,
            "sl": float(sl),
            "tp": float(tp)
        }
        result = mt5.order_send(request)
        return result.retcode == mt5.TRADE_RETCODE_DONE
