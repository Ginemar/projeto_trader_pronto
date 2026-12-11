import math
from typing import Dict, Any, List
from domain.interfaces.broker import IBroker

class PositionManagerService:
    def __init__(self, broker: IBroker):
        self.broker = broker

    def manage_positions(self, symbol: str, config: Dict[str, Any]):
        positions = self.broker.get_positions(symbol=symbol)
        magic_number = config.get("magic_number", 123456)

        info = self.broker.get_symbol_info(symbol)
        if not info: return

        tick = self.broker.get_last_tick(symbol)
        if not tick: return

        for pos in positions:
            if pos.get('magic') != magic_number:
                continue

            self._process_protection(pos, info, tick, config)

    def _process_protection(self, pos: Dict[str, Any], info: Any, tick: Any, config: Dict[str, Any]):
        """
        Unified protection logic: Break Even + Trailing Stop.
        """
        ticket = pos['ticket']
        symbol = pos['symbol']
        pos_type = pos['type'] # 0 for Buy, 1 for Sell in MT5
        price_open = pos['price_open']
        sl_current = pos['sl']
        tp_current = pos['tp']

        tick_size = info.trade_tick_size

        # 1. Calculate Current PnL in Points
        if pos_type == 0: # BUY
            price_now = tick.bid
            pnl_pts = (price_now - price_open) / tick_size
        else: # SELL
            price_now = tick.ask
            pnl_pts = (price_open - price_now) / tick_size

        new_sl = sl_current

        # --- REQUISITO: Ativar em 150 pts (Break Even) e mover após 200 pts (Trailing) ---
        be_gatilho = 150
        be_offset = 10
        trail_start = 200
        trail_dist = config.get("trail_dist", 150) # Distância do trailing

        # Lógica de Break Even (Ativação)
        if pnl_pts >= be_gatilho:
            if pos_type == 0: # BUY
                target_be = self._round_to_tick(price_open + (be_offset * tick_size), tick_size)
                if sl_current < target_be:
                    new_sl = target_be
            else: # SELL
                target_be = self._round_to_tick(price_open - (be_offset * tick_size), tick_size)
                if sl_current == 0 or sl_current > target_be:
                    new_sl = target_be

        # Lógica de Trailing (Começa a se mover após 200 pts)
        if pnl_pts >= trail_start:
            if pos_type == 0: # BUY
                target_trail = self._round_to_tick(price_now - (trail_dist * tick_size), tick_size)
                if target_trail > new_sl: # Somente move para frente
                    # Filtro de sensibilidade (2 ticks) para evitar excesso de ordens
                    if target_trail > sl_current + (tick_size * 2):
                        new_sl = target_trail
            else: # SELL
                target_trail = self._round_to_tick(price_now + (trail_dist * tick_size), tick_size)
                if sl_current == 0 or target_trail < new_sl:
                    if sl_current == 0 or target_trail < sl_current - (tick_size * 2):
                        new_sl = target_trail

        # --- EXECUTE UPDATE ---
        if new_sl != sl_current:
            success = self.broker.update_sl_tp(ticket, new_sl, tp_current)
            if success:
                print(f"🛡️ [PROTECTION] {symbol} #{ticket}: SL moved to {new_sl} (PnL: {pnl_pts:.0f} pts)")

    def _round_to_tick(self, price: float, tick_size: float) -> float:
        return round(price / tick_size) * tick_size
