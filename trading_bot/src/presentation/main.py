import sys
import os

# Base directory for the new structure
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(BASE_DIR)

from infrastructure.adapters.mt5_broker import MT5Broker
from infrastructure.adapters.sqlite_repository import SQLiteRepository
from infrastructure.adapters.sqlite_knowledge_base import SQLiteKnowledgeBase
from infrastructure.ml.ensemble_model import EnsembleTradingModel
from infrastructure.ml.regime_model import RegimeClassifierModel
from application.services.analysis.market_regime_service import MarketRegimeService
from application.services.analysis.liquidity_service import LiquidityService
from application.services.decision_service import DecisionService
from application.services.position_manager import PositionManagerService
from application.services.risk_management_service import RiskManagementService
from application.services.sentinel_agent import SentinelAgent
from application.services.catalyst_agent import CatalystAgent
from application.services.trading_engine import TradingEngine
from infrastructure.config.config_manager import ConfigManager

def main():
    print("Initializing Professional Trading Bot v3.0 (Clean Architecture)...")
    
    # 1. Load Config
    config_path = os.path.join(BASE_DIR, '../configs/configuracoes.json')
    config_manager = ConfigManager(config_path)
    config = config_manager.config
    
    # 2. Infrastructure Layer
    broker = MT5Broker()
    
    db_path = os.path.join(BASE_DIR, '../../trader_ia.db')
    repository = SQLiteRepository(db_path)
    
    kb_path = os.path.join(BASE_DIR, '../../knowledge_base.db')
    kb = SQLiteKnowledgeBase(kb_path)
    
    model_dir = os.path.join(BASE_DIR, '../../machine_learning')
    trading_model = EnsembleTradingModel(model_dir)
    
    regime_model_path = os.path.join(model_dir, 'modelo_regime.joblib')
    regime_model = RegimeClassifierModel(regime_model_path)
    
    # 3. Application Services
    regime_service = MarketRegimeService()
    liquidity_service = LiquidityService()
    decision_service = DecisionService(config)
    position_manager = PositionManagerService(broker)
    risk_manager = RiskManagementService(config)
    
    sentinel = SentinelAgent()
    catalyst = CatalystAgent(config)
    
    # 4. Trading Engine (Orchestrator)
    engine = TradingEngine(
        broker=broker,
        repository=repository,
        regime_service=regime_service,
        liquidity_service=liquidity_service,
        trading_model=trading_model,
        decision_service=decision_service,
        position_manager=position_manager,
        risk_manager=risk_manager,
        sentinel=sentinel,
        catalyst=catalyst,
        config=config
    )
    
    try:
        engine.start()
    except KeyboardInterrupt:
        engine.stop()
        print("\nProcess terminated by user.")
    except Exception as e:
        print(f"CRITICAL ERROR: {e}")
        engine.stop()

if __name__ == "__main__":
    main()
