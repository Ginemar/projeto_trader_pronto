from abc import ABC, abstractmethod
from typing import Any, Dict, Optional
import pandas as pd
import numpy as np

class IMLModel(ABC):
    @abstractmethod
    def predict(self, df: pd.DataFrame) -> Dict[str, Any]:
        pass
    @abstractmethod
    def load(self, model_dir: str) -> bool:
        pass
    @abstractmethod
    def train(self, df: pd.DataFrame):
        pass
