import math
from typing import Dict, Any, Optional

class RiskManagementService:
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.daily_loss_limit = config.get('risco', {}).get('drawdown_maximo', 500.0)
        self.daily_profit_target = config.get('risco', {}).get('meta_diaria', 1000.0)
        self.current_daily_pnl = 0.0
        self.trades_today = 0
        self.max_trades_per_day = config.get('risco', {}).get('max_trades_dia', 20)

    def can_open_trade(self, symbol: str, balance: float) -> Dict[str, Any]:
        if self.current_daily_pnl <= -self.daily_loss_limit: return {'allowed': False, 'reason': 'Daily loss limit reached'}
        if self.trades_today >= self.max_trades_per_day: return {'allowed': False, 'reason': 'Max daily trades reached'}
        return {'allowed': True}

    def calculate_lot(self, symbol: str, balance: float) -> float:
        if 'WIN' in symbol.upper():
            lot = max(1.0, math.floor(balance / 1000.0))
            max_lot = self.config.get('parametros_ativos', {}).get('WIN', {}).get('max_lote', 5.0)
            return float(min(lot, max_lot))
        return 0.1

    def update_daily_pnl(self, pnl: float):
        self.current_daily_pnl += pnl
        self.trades_today += 1
