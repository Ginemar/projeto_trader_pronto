from dataclasses import dataclass
from enum import Enum, auto
from datetime import datetime

class PositionType(Enum):
    BUY = auto()
    SELL = auto()

@dataclass
class Position:
    ticket: int
    symbol: str
    position_type: PositionType
    volume: float
    price_open: float
    sl: float
    tp: float
    magic: int
    profit: float
    timestamp: datetime = datetime.now()
