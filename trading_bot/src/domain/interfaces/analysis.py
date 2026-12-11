from abc import ABC, abstractmethod
from typing import Dict, Any, List
import pandas as pd

class IMarketRegimeService(ABC):
    @abstractmethod
    def detect_regime(self, df: pd.DataFrame) -> Dict[str, Any]:
        pass
    @abstractmethod
    def calculate_volatility(self, df: pd.DataFrame) -> float:
        pass

class ILiquidityService(ABC):
    @abstractmethod
    def detect_pools(self, df: pd.DataFrame) -> Dict[str, int]:
        pass
    @abstractmethod
    def detect_stop_hunt(self, df: pd.DataFrame) -> Any:
        pass
    @abstractmethod
    def detect_fvg(self, df: pd.DataFrame) -> List[Dict[str, Any]]:
        pass
    @abstractmethod
    def detect_order_blocks(self, df: pd.DataFrame) -> List[Dict[str, Any]]:
        pass
