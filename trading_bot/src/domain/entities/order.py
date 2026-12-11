from dataclasses import dataclass
from enum import Enum, auto
from datetime import datetime

class OrderType(Enum):
    BUY = auto()
    SELL = auto()

@dataclass
class Order:
    symbol: str
    order_type: OrderType
    volume: float
    price: float
    stop_loss: float = 0.0
    take_profit: float = 0.0
    magic_number: int = 0
    comment: str = ""
    ticket: int = None
    timestamp: datetime = datetime.now()
