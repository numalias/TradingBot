import pandas as pd
import ta
from src.types import (
    Candle, MarketSnapshot, Indicators, SRLevel, SignalSummary
)


def _candles_to_df(candles: list[Candle]) -> pd.DataFrame:
    return pd.DataFrame([{
        "open": c.open, "high": c.high, "low": c.low,
        "close": c.close, "volume": c.volume,
    } for c in candles])


def compute_indicators(snapshot: MarketSnapshot) -> dict[str, Indicators]:
    result = {}
    for tf, tf_data in snapshot.timeframes.items():
        df = _candles_to_df(tf_data.candles)

        rsi = ta.momentum.RSIIndicator(df["close"], window=14).rsi().iloc[-1]
        ema9 = ta.trend.EMAIndicator(df["close"], window=9).ema_indicator().iloc[-1]
        ema21 = ta.trend.EMAIndicator(df["close"], window=21).ema_indicator().iloc[-1]

        macd_obj = ta.trend.MACD(df["close"])
        macd_line = macd_obj.macd().iloc[-1]
        macd_signal = macd_obj.macd_signal().iloc[-1]
        macd_hist = macd_obj.macd_diff().iloc[-1]

        atr = ta.volatility.AverageTrueRange(
            df["high"], df["low"], df["close"], window=14
        ).average_true_range().iloc[-1]

        vol_avg = df["volume"].rolling(20).mean().iloc[-1]
        vol_ratio = float(df["volume"].iloc[-1]) / float(vol_avg) if vol_avg else 1.0

        result[tf] = Indicators(
            timeframe=tf,
            rsi_14=float(rsi),
            ema_9=float(ema9),
            ema_21=float(ema21),
            macd_line=float(macd_line),
            macd_signal=float(macd_signal),
            macd_histogram=float(macd_hist),
            atr_14=float(atr),
            volume_ratio=float(vol_ratio),
        )
    return result
