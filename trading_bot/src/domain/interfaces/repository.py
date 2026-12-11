from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional

class IRepository(ABC):
    @abstractmethod
    def save_trade(self, trade_data: Dict[str, Any]):
        pass

    @abstractmethod
    def update_trade_result(self, ticket: int, profit: float):
        pass

    @abstractmethod
    def get_setup_performance(self, setup_name: str) -> float:
        pass

    @abstractmethod
    def save_missed_opportunity(self, data: Dict[str, Any]):
        pass

    @abstractmethod
    def save_news_reaction(self, news_data: Dict[str, Any]):
        pass
