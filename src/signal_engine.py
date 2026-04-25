import math

import pandas as pd
import ta
from src.types import (
    Candle, MarketSnapshot, Indicators, SRLevel, SignalSummary
)

MIN_CANDLES = 40  # MACD needs 35 (26 slow + 9 signal), 40 gives margin


def _safe(val: float, name: str) -> float:
    if math.isnan(val):
        raise ValueError(f"Indicator '{name}' is NaN — insufficient candle history")
    return float(val)


def _candles_to_df(candles: list[Candle]) -> pd.DataFrame:
    return pd.DataFrame([{
        "open": c.open, "high": c.high, "low": c.low,
        "close": c.close, "volume": c.volume,
    } for c in candles])


def compute_indicators(snapshot: MarketSnapshot) -> dict[str, Indicators]:
    result = {}
    for tf, tf_data in snapshot.timeframes.items():
        if len(tf_data.candles) < MIN_CANDLES:
            raise ValueError(f"Timeframe {tf}: need {MIN_CANDLES} candles, got {len(tf_data.candles)}")
        df = _candles_to_df(tf_data.candles)

        rsi = ta.momentum.RSIIndicator(df["close"], window=14).rsi().iloc[-1]
        ema9 = ta.trend.EMAIndicator(df["close"], window=9).ema_indicator().iloc[-1]
        ema21 = ta.trend.EMAIndicator(df["close"], window=21).ema_indicator().iloc[-1]

        macd_obj = ta.trend.MACD(df["close"], window_slow=26, window_fast=12, window_sign=9)
        macd_line = macd_obj.macd().iloc[-1]
        macd_signal = macd_obj.macd_signal().iloc[-1]
        macd_hist = macd_obj.macd_diff().iloc[-1]

        atr = ta.volatility.AverageTrueRange(
            df["high"], df["low"], df["close"], window=14
        ).average_true_range().iloc[-1]

        vol_avg = df["volume"].rolling(20).mean().iloc[-1]
        if math.isnan(vol_avg) or vol_avg == 0.0:
            vol_ratio = 1.0
        else:
            vol_ratio = float(df["volume"].iloc[-1]) / float(vol_avg)

        result[tf] = Indicators(
            timeframe=tf,
            rsi_14=_safe(float(rsi), "rsi_14"),
            ema_9=_safe(float(ema9), "ema_9"),
            ema_21=_safe(float(ema21), "ema_21"),
            macd_line=_safe(float(macd_line), "macd_line"),
            macd_signal=_safe(float(macd_signal), "macd_signal"),
            macd_histogram=_safe(float(macd_hist), "macd_histogram"),
            atr_14=_safe(float(atr), "atr_14"),
            volume_ratio=vol_ratio,
        )
    return result


def compute_sr_levels(candles: list[Candle], lookback: int = 50, tolerance: float = 0.002) -> list[SRLevel]:
    prices = [c.close for c in candles[-lookback:]]
    highs = [c.high for c in candles[-lookback:]]
    lows = [c.low for c in candles[-lookback:]]
    levels: list[SRLevel] = []

    for i in range(2, len(highs) - 2):
        # swing high → resistance
        if highs[i] > highs[i-1] and highs[i] > highs[i-2] and highs[i] > highs[i+1] and highs[i] > highs[i+2]:
            price = highs[i]
            touches = sum(1 for p in prices if abs(p - price) / price < tolerance)
            levels.append(SRLevel(price=price, level_type="resistance", strength=max(touches, 1)))
        # swing low → support
        if lows[i] < lows[i-1] and lows[i] < lows[i-2] and lows[i] < lows[i+1] and lows[i] < lows[i+2]:
            price = lows[i]
            touches = sum(1 for p in prices if abs(p - price) / price < tolerance)
            levels.append(SRLevel(price=price, level_type="support", strength=max(touches, 1)))

    # Merge nearby levels (within 2× tolerance)
    merged: list[SRLevel] = []
    for lvl in sorted(levels, key=lambda x: x.price):
        if merged and abs(lvl.price - merged[-1].price) / merged[-1].price < tolerance * 2:
            merged[-1].strength += lvl.strength
        else:
            merged.append(lvl)
    return merged


def detect_trend(candles: list[Candle], lookback: int = 20) -> str:
    recent = candles[-lookback:]
    highs = [c.high for c in recent]
    lows = [c.low for c in recent]
    mid = len(recent) // 2
    if max(highs[mid:]) > max(highs[:mid]) and min(lows[mid:]) > min(lows[:mid]):
        return "bullish"
    if max(highs[mid:]) < max(highs[:mid]) and min(lows[mid:]) < min(lows[:mid]):
        return "bearish"
    return "neutral"


def _detect_breakout(
    snapshot: MarketSnapshot,
    sr_levels: list[SRLevel],
    indicators: dict[str, Indicators],
) -> tuple[bool, str | None]:
    price = snapshot.current_price
    ind_1h = indicators.get("1h")
    if not ind_1h or not sr_levels:
        return False, None

    for lvl in sr_levels:
        tol = lvl.price * 0.003
        if lvl.level_type == "resistance" and price > lvl.price + tol and ind_1h.volume_ratio > 1.5:
            return True, "up"
        if lvl.level_type == "support" and price < lvl.price - tol and ind_1h.volume_ratio > 1.5:
            return True, "down"
    return False, None


def build_signal_summary(snapshot: MarketSnapshot) -> SignalSummary:
    indicators = compute_indicators(snapshot)
    if "1h" not in snapshot.timeframes:
        raise ValueError("build_signal_summary requires '1h' timeframe in snapshot")
    sr_levels = compute_sr_levels(snapshot.timeframes["1h"].candles)
    trend = {tf: detect_trend(td.candles) for tf, td in snapshot.timeframes.items()}

    if "1m" not in indicators:
        raise ValueError("build_signal_summary requires '1m' indicators")
    ind_1m = indicators["1m"]
    volume_spike = ind_1m.volume_ratio > 2.0

    breakout, breakout_direction = _detect_breakout(snapshot, sr_levels, indicators)

    return SignalSummary(
        snapshot=snapshot,
        indicators=indicators,
        sr_levels=sr_levels,
        trend=trend,
        volume_spike=volume_spike,
        breakout=breakout,
        breakout_direction=breakout_direction,
    )
