from unittest.mock import patch, MagicMock
from datetime import datetime
from src.market_data import fetch_market_snapshot
from src.types import MarketSnapshot

FAKE_OHLCV = [
    [1714000000000, 60000.0, 61000.0, 59500.0, 60500.0, 100.0]
    for _ in range(100)
]

def _mock_exchange():
    ex = MagicMock()
    ex.fetch_ohlcv.return_value = FAKE_OHLCV
    return ex

def test_fetch_returns_market_snapshot():
    with patch("src.market_data.ccxt.binance", return_value=_mock_exchange()):
        snap = fetch_market_snapshot()
    assert isinstance(snap, MarketSnapshot)
    assert snap.symbol == "BTC/USDT"
    assert snap.current_price == 60500.0
    assert set(snap.timeframes.keys()) == {"1m", "15m", "1h", "4h"}
    assert len(snap.timeframes["1h"].candles) == 100

def test_candles_have_correct_fields():
    with patch("src.market_data.ccxt.binance", return_value=_mock_exchange()):
        snap = fetch_market_snapshot()
    c = snap.timeframes["1m"].candles[0]
    assert c.open == 60000.0
    assert c.high == 61000.0
    assert c.low == 59500.0
    assert c.close == 60500.0
    assert c.volume == 100.0
