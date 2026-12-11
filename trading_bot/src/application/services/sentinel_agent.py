from typing import Dict, Any, Optional
import pandas as pd
from domain.interfaces.agent import IAgent

class SentinelAgent(IAgent):
    def __init__(self):
        self.profit_peaks: Dict[int, float] = {}

    def evaluate(self, market_data: Any) -> Dict[str, Any]:
        return {'action': 'MONITOR'}

    def monitor_position(self, pos: Dict[str, Any], tick: Any, df: pd.DataFrame) -> Dict[str, Any]:
        ticket = pos['ticket']; direction = 'COMPRA' if pos['type'] == 0 else 'VENDA'
        entry_price = pos['price_open']
        price_now = tick.bid if direction == 'COMPRA' else tick.ask
        pnl = (price_now - entry_price) if direction == 'COMPRA' else (entry_price - price_now)
        if ticket not in self.profit_peaks: self.profit_peaks[ticket] = 0.0
        self.profit_peaks[ticket] = max(self.profit_peaks[ticket], pnl)
        peak = self.profit_peaks[ticket]
        if peak >= 400 and pnl < (peak * 0.5): return {'exit': True, 'reason': f'TREND PROTECTION (Peak {peak:.0f} pts)'}
        if pnl < -400: return {'exit': True, 'reason': 'EMERGENCY STOP (MAX DRAWDOWN)'}
        return {'exit': False}

    def on_trade_event(self, event: Dict[str, Any]):
        if event.get('type') == 'TRADE_CLOSED':
            ticket = event.get('ticket')
            if ticket in self.profit_peaks: del self.profit_peaks[ticket]
