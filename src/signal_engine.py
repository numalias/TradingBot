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
