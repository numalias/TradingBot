import ccxt
from datetime import datetime
from src.types import Candle, TimeframeData, MarketSnapshot
from src.config import TIMEFRAMES, CANDLES_PER_TIMEFRAME


def fetch_market_snapshot(symbol: str = "BTC/USDT") -> MarketSnapshot:
    exchange = ccxt.binance({"enableRateLimit": True})
    timeframes: dict[str, TimeframeData] = {}

    for tf in TIMEFRAMES:
        raw = exchange.fetch_ohlcv(symbol, tf, limit=CANDLES_PER_TIMEFRAME)
        candles = [
            Candle(
                timestamp=datetime.fromtimestamp(bar[0] / 1000),
                open=float(bar[1]),
                high=float(bar[2]),
                low=float(bar[3]),
                close=float(bar[4]),
                volume=float(bar[5]),
            )
            for bar in raw
        ]
        timeframes[tf] = TimeframeData(timeframe=tf, candles=candles)

    current_price = timeframes["1m"].candles[-1].close
    return MarketSnapshot(
        symbol=symbol,
        current_price=current_price,
        timeframes=timeframes,
        timestamp=datetime.utcnow(),
    )
