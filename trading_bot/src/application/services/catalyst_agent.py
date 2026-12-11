import time
import pandas as pd
from typing import Dict, Any, List, Optional
from domain.interfaces.agent import IAgent

class CatalystAgent(IAgent):
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.explosion_threshold_pts = config.get('catalyst_threshold', 300)
        self.window_minutes = 10
        self.missed_explosions: List[Dict[str, Any]] = []
        self.sensitivity_factor = 1.0
        self.min_sensitivity = 0.6

    def evaluate(self, market_data: Any) -> Dict[str, Any]:
        bonus = self.get_probability_bonus()
        return {'bonus_points': bonus, 'sensitivity': self.sensitivity_factor, 'status': 'TURBO' if self.sensitivity_factor < 1.0 else 'NORMAL'}

    def monitor_missed_opportunity(self, symbol: str, df: pd.DataFrame, has_position: bool, last_decision: Dict[str, Any]):
        if df is None or df.empty or has_position: return
        prices = df['close'].tail(self.window_minutes)
        variation = float(prices.max() - prices.min())
        symbol_threshold = self.explosion_threshold_pts if 'WIN' in symbol.upper() else (self.explosion_threshold_pts / 10)
        if variation >= symbol_threshold:
            reason = self._analyze_miss_cause(last_decision)
            if reason != 'IA_WEAK_IGNORE':
                self.missed_explosions.append({'timestamp': time.time(), 'symbol': symbol, 'variation': variation, 'direction': 'UP' if prices.iloc[-1] > prices.iloc[0] else 'DOWN', 'reason': reason})
                self._recalibrate()

    def _analyze_miss_cause(self, last_decision: Optional[Dict[str, Any]]) -> str:
        if not last_decision: return 'NO_ANALYSIS'
        prob = last_decision.get('prob', 0)
        if prob < 35: return 'IA_WEAK_IGNORE'
        return 'FILTERED'

    def _recalibrate(self):
        now = time.time(); recent_misses = [e for e in self.missed_explosions if now - e['timestamp'] < 3600]
        if len(recent_misses) >= 1: self.sensitivity_factor = max(self.min_sensitivity, 1.0 - (0.10 * len(recent_misses)))

    def get_probability_bonus(self) -> float:
        return (1.0 - self.sensitivity_factor) * 50 if self.sensitivity_factor < 1.0 else 0.0

    def on_trade_event(self, event: Dict[str, Any]): pass
