import time
import pandas as pd
from typing import List, Dict, Any, Optional
from domain.interfaces.broker import IBroker
from domain.interfaces.agent import IAgent
from domain.interfaces.analysis import IMarketRegimeService, ILiquidityService
from domain.interfaces.ml_model import IMLModel
from domain.interfaces.repository import IRepository
from application.services.decision_service import DecisionService
from application.services.adaptive_market_learner import AdaptiveMarketLearner
from application.services.position_manager import PositionManagerService
from application.services.sentinel_agent import SentinelAgent
from application.services.catalyst_agent import CatalystAgent
from application.services.risk_management_service import RiskManagementService
from domain.entities.order import Order, OrderType

class TradingEngine:
    def __init__(self, 
                 broker: IBroker, 
                 repository: IRepository,
                 regime_service: IMarketRegimeService,
                 liquidity_service: ILiquidityService,
                 trading_model: IMLModel,
                 decision_service: DecisionService,
                 position_manager: PositionManagerService,
                 risk_manager: RiskManagementService,
                 sentinel: SentinelAgent,
                 catalyst: CatalystAgent,
                 config: Dict[str, Any]):
        self.broker = broker
        self.repository = repository
        self.regime_service = regime_service
        self.liquidity_service = liquidity_service
        self.trading_model = trading_model
        self.decision_service = decision_service
        # Um único cérebro adaptativo compartilhado: o broker não altera as decisões.
        self.adaptive_learner = AdaptiveMarketLearner(repository, config.get('aprendizado_ia', {}))
        self.position_manager = position_manager
        self.risk_manager = risk_manager
        self.sentinel = sentinel
        self.catalyst = catalyst
        self.config = config
        self.running = False
        self.symbols = config.get("ativos", ["WIN"])
        self.last_trade_candle_time = {} # {symbol: timestamp}

    def start(self):
        print("🚀 [ENGINE] Starting Professional Trading Engine...")
        if not self.broker.connect():
            print("❌ [ENGINE] Could not connect to broker.")
            return
        self.running = True
        self.run_loop()

    def stop(self):
        self.running = False
        self.broker.disconnect()
        print("🛑 [ENGINE] Stopped.")

    def run_loop(self):
        while self.running:
            try:
                for symbol in self.symbols:
                    self._process_symbol(symbol)
                time.sleep(1)
            except Exception as e:
                print(f"💥 [CRITICAL ERROR] Loop: {e}")
                time.sleep(5)

    def _process_symbol(self, symbol: str):
        df = self._get_dataframe(symbol)
        if df is None: return

        # Update Management
        self.position_manager.manage_positions(symbol, self.config)
        self._run_sentinel(symbol, df)

        positions = self.broker.get_positions(symbol=symbol)
        has_position = len(positions) > 0
        
        # --- REQUISITO: Esperar o fechamento da vela seguinte após um trade ---
        current_candle_time = df['time'].iloc[-1]
        last_time = self.last_trade_candle_time.get(symbol)
        
        # Se houve um trade no candle atual ou anterior, bloqueia novas entradas
        if last_time and current_candle_time <= last_time:
             return

        # Analysis
        regime = self.regime_service.detect_regime(df)
        liquidity = self.liquidity_service.detect_pools(df)
        stop_hunt = self.liquidity_service.detect_stop_hunt(df)
        ia_res = self.trading_model.predict(df)
        
        bonus = self.catalyst.get_probability_bonus()

        # O modo de execução é guardado apenas para auditoria. Ele não entra
        # no vetor de atributos, no treinamento nem na lógica de decisão.
        execution_mode = getattr(self.broker, "execution_mode", "unknown")
        learned_prediction = self.adaptive_learner.evaluate(
            df, symbol, execution_mode=execution_mode
        )
        decision = self.decision_service.evaluate_learned_prediction(learned_prediction)

        print(
            f"[GRB AI] {symbol} | alta={learned_prediction.get('prob_up', 0.5):.1%} "
            f"| baixa={learned_prediction.get('prob_down', 0.5):.1%} "
            f"| amostras={learned_prediction.get('samples', 0)} "
            f"| decisão={decision.get('direction')} "
            f"| motivo={decision.get('reason')}"
        )

        if not has_position and decision.get("execute"):
            risk_check = self.risk_manager.can_open_trade(symbol, 10000.0)
            if risk_check["allowed"]:
                success = self._execute_trade(symbol, decision)
                if success:
                    # Registra o tempo do candle atual para bloquear novas entradas até a próxima vela
                    self.last_trade_candle_time[symbol] = current_candle_time
            else:
                print(f"⚠️ [RISK] Trade blocked: {risk_check['reason']}")
        else:
            self.catalyst.monitor_missed_opportunity(symbol, df, has_position, ia_res)

    def _get_dataframe(self, symbol: str) -> pd.DataFrame:
        rates = self.broker.get_market_data(symbol, 1, 500)
        if rates is None or len(rates) == 0: return None
        df = pd.DataFrame(rates)
        df['time'] = pd.to_datetime(df['time'], unit='s')
        return df

    def _run_sentinel(self, symbol: str, df: pd.DataFrame):
        positions = self.broker.get_positions(symbol=symbol)
        tick = self.broker.get_last_tick(symbol)
        for pos in positions:
            if pos.get('magic') != self.config.get("magic_number"): continue
            res = self.sentinel.monitor_position(pos, tick, df)
            if res.get("exit"):
                self.broker.close_position(pos['ticket'])

    def _execute_trade(self, symbol: str, decision: Dict[str, Any]) -> bool:
        direction = decision.get("direction")
        volume = self.risk_manager.calculate_lot(symbol, 10000.0)
        tick = self.broker.get_last_tick(symbol)
        
        order = Order(
            symbol=symbol,
            order_type=OrderType.BUY if direction == "COMPRA" else OrderType.SELL,
            volume=volume,
            price=tick.ask if direction == "COMPRA" else tick.bid,
            magic_number=self.config.get("magic_number", 123456),
            comment="Refactored Bot"
        )
        
        ticket = self.broker.send_order(order)
        return ticket is not None
