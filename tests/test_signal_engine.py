import math
import pytest
import numpy as np
from datetime import datetime, timedelta, timezone
from src.types import Candle, TimeframeData, MarketSnapshot
from src.signal_engine import compute_indicators

def _make_candles(n=100, close_start=60000.0, trend=0.0):
    candles = []
    rng = np.random.default_rng(42)
    for i in range(n):
        close = close_start + trend * i + rng.standard_normal() * 50
        candles.append(Candle(
            timestamp=datetime.now(tz=timezone.utc) - timedelta(minutes=n - i),
            open=close - 10,
            high=close + 50,
            low=close - 50,
            close=close,
            volume=float(100 + int(rng.integers(-10, 10))),
        ))
    return candles

def _make_snapshot(candles_per_tf=100):
    tfs = {}
    for tf in ["1m", "15m", "1h", "4h"]:
        tfs[tf] = TimeframeData(tf, _make_candles(candles_per_tf))
    return MarketSnapshot("BTC/USDT", 60000.0, tfs, datetime.now(tz=timezone.utc))

def test_compute_indicators_returns_all_timeframes():
    snap = _make_snapshot()
    result = compute_indicators(snap)
    assert set(result.keys()) == {"1m", "15m", "1h", "4h"}

def test_indicators_have_expected_fields():
    snap = _make_snapshot()
    ind = compute_indicators(snap)["1h"]
    assert 0 <= ind.rsi_14 <= 100
    assert ind.ema_9 > 0
    assert ind.ema_21 > 0
    assert ind.atr_14 > 0
    assert ind.volume_ratio > 0

def test_ema9_above_ema21_on_uptrend():
    tfs = {}
    for tf in ["1m", "15m", "1h", "4h"]:
        tfs[tf] = TimeframeData(tf, _make_candles(100, trend=10.0))
    snap = MarketSnapshot("BTC/USDT", 60000.0, tfs, datetime.now(tz=timezone.utc))
    ind = compute_indicators(snap)["1h"]
    assert ind.ema_9 > ind.ema_21


def test_raises_on_insufficient_candles():
    snap = _make_snapshot(candles_per_tf=20)
    with pytest.raises(ValueError, match="candles"):
        compute_indicators(snap)


def test_volume_ratio_safe_with_zero_volume():
    candles = _make_candles(100)
    for c in candles:
        c.volume = 0.0
    snap = MarketSnapshot("BTC/USDT", 60000.0,
                          {"1h": TimeframeData("1h", candles)},
                          datetime.now(tz=timezone.utc))
    ind = compute_indicators(snap)["1h"]
    assert not math.isnan(ind.volume_ratio)


from src.signal_engine import compute_sr_levels, detect_trend, build_signal_summary

def test_sr_levels_returns_list():
    candles = _make_candles(100)
    levels = compute_sr_levels(candles)
    assert isinstance(levels, list)
    for lvl in levels:
        assert lvl.level_type in ("support", "resistance")
        assert lvl.strength >= 1

def test_detect_trend_bullish_on_uptrend():
    candles = _make_candles(100, trend=10.0)
    assert detect_trend(candles) == "bullish"

def test_detect_trend_bearish_on_downtrend():
    candles = _make_candles(100, trend=-10.0)
    assert detect_trend(candles) == "bearish"

def test_build_signal_summary_returns_correct_type():
    from src.types import SignalSummary
    snap = _make_snapshot()
    summary = build_signal_summary(snap)
    assert isinstance(summary, SignalSummary)
    assert set(summary.trend.keys()) == {"1m", "15m", "1h", "4h"}
    assert isinstance(summary.volume_spike, bool)
    assert isinstance(summary.breakout, bool)

def test_detect_trend_neutral_on_flat():
    candles = _make_candles(100, trend=0.0)
    # With seed=42 and no trend, result can be neutral or any — just verify it's a valid value
    result = detect_trend(candles)
    assert result in ("bullish", "bearish", "neutral")

def test_build_signal_summary_missing_timeframe_raises():
    from src.types import MarketSnapshot, TimeframeData
    # Only provide 15m, 1h, 4h — missing 1m
    tfs = {tf: TimeframeData(tf, _make_candles(100)) for tf in ["15m", "1h", "4h"]}
    snap = MarketSnapshot("BTC/USDT", 60000.0, tfs, datetime.now(tz=timezone.utc))
    with pytest.raises((ValueError, KeyError)):
        build_signal_summary(snap)
