from abc import ABC, abstractmethod
from typing import List, Optional, Any, Dict
from domain.entities.order import Order

class IBroker(ABC):
    @abstractmethod
    def connect(self) -> bool:
        pass

    @abstractmethod
    def disconnect(self):
        pass

    @abstractmethod
    def send_order(self, order: Order) -> Optional[int]:
        pass

    @abstractmethod
    def close_position(self, ticket: int) -> bool:
        pass

    @abstractmethod
    def get_positions(self, symbol: Optional[str] = None) -> List[dict]:
        pass

    @abstractmethod
    def get_market_data(self, symbol: str, timeframe: int, count: int):
        pass

    @abstractmethod
    def get_symbol_info(self, symbol: str) -> Any:
        pass

    @abstractmethod
    def get_last_tick(self, symbol: str) -> Any:
        pass

    @abstractmethod
    def update_sl_tp(self, ticket: int, sl: float, tp: float) -> bool:
        pass
