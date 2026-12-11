from abc import ABC, abstractmethod
from typing import Any, Dict

class IKnowledgeBase(ABC):
    @abstractmethod
    def record_result(self, symbol: str, profit: float, opening_time: str):
        pass

    @abstractmethod
    def get_specialization_score(self, symbol: str, current_hour: int) -> float:
        pass

    @abstractmethod
    def get_performance_report(self) -> Any:
        pass
