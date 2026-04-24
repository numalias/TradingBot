from dataclasses import dataclass
from datetime import datetime
from typing import Literal

@dataclass
class Candle:
    timestamp: datetime
    open: float
    high: float
    low: float
    close: float
    volume: float

@dataclass
class TimeframeData:
    timeframe: str
    candles: list[Candle]

@dataclass
class MarketSnapshot:
    symbol: str
    current_price: float
    timeframes: dict[str, TimeframeData]
    timestamp: datetime

@dataclass
class Indicators:
    timeframe: str
    rsi_14: float
    ema_9: float
    ema_21: float
    macd_line: float
    macd_signal: float
    macd_histogram: float
    atr_14: float
    volume_ratio: float  # current bar volume / 20-bar average

@dataclass
class SRLevel:
    price: float
    level_type: Literal["support", "resistance"]
    strength: int     # number of times price tested this level

@dataclass
class SignalSummary:
    snapshot: MarketSnapshot
    indicators: dict[str, Indicators]
    sr_levels: list[SRLevel]
    trend: dict[str, str]        # timeframe -> "bullish"|"bearish"|"neutral"
    volume_spike: bool
    breakout: bool
    breakout_direction: Literal["up", "down"] | None

@dataclass
class Decision:
    action: Literal["BUY", "SELL", "HOLD"]
    confidence: float        # 0.0–1.0
    position_size_pct: float # 0–50
    entry_price: float
    stop_loss: float
    take_profit: float
    reasoning: str

@dataclass
class Position:
    order_id: str
    action: str
    entry_price: float
    size_usd: float
    stop_loss: float
    take_profit: float
    opened_at: datetime
    pattern_id: int | None = None
