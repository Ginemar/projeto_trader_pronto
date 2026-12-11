from abc import ABC, abstractmethod
from typing import Dict, Any

class IAgent(ABC):
    @abstractmethod
    def evaluate(self, market_data: Any) -> Dict[str, Any]:
        pass

    @abstractmethod
    def on_trade_event(self, event: Dict[str, Any]):
        pass
