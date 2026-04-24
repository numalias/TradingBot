import ccxt
from datetime import datetime, timezone
from src.types import Candle, TimeframeData, MarketSnapshot
from src.config import TIMEFRAMES, CANDLES_PER_TIMEFRAME

_exchange: ccxt.Exchange | None = None


def _get_exchange() -> ccxt.Exchange:
    global _exchange
    if _exchange is None:
        _exchange = ccxt.binance({"enableRateLimit": True})
    return _exchange


def fetch_market_snapshot(symbol: str = "BTC/USDT") -> MarketSnapshot:
    exchange = _get_exchange()
    timeframes: dict[str, TimeframeData] = {}

    try:
        for tf in TIMEFRAMES:
            raw = exchange.fetch_ohlcv(symbol, tf, limit=CANDLES_PER_TIMEFRAME)
            if not raw:
                raise ValueError(f"Empty OHLCV response for timeframe {tf}")
            candles = [
                Candle(
                    timestamp=datetime.fromtimestamp(bar[0] / 1000, tz=timezone.utc),
                    open=float(bar[1]),
                    high=float(bar[2]),
                    low=float(bar[3]),
                    close=float(bar[4]),
                    volume=float(bar[5]),
                )
                for bar in raw
            ]
            timeframes[tf] = TimeframeData(timeframe=tf, candles=candles)
    except ccxt.NetworkError as e:
        raise RuntimeError(f"Network error fetching market data: {e}") from e
    except ccxt.ExchangeError as e:
        raise RuntimeError(f"Exchange error fetching market data: {e}") from e

    current_price = timeframes["1m"].candles[-1].close
    return MarketSnapshot(
        symbol=symbol,
        current_price=current_price,
        timeframes=timeframes,
        timestamp=datetime.now(tz=timezone.utc),
    )
