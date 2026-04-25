# TradingBot Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build an autonomous BTC trading agent that fetches market data, reasons with Claude API, executes trades on Coinbase Advanced, and communicates via Telegram.

**Architecture:** A Python APScheduler loop runs every 5 minutes — fetching BTC OHLCV data via ccxt (Binance public API), computing technical indicators and price action signals, passing a structured snapshot to Claude API for a BUY/SELL/HOLD decision, then executing on Coinbase Advanced and notifying via Telegram Bot API. A 1-minute position monitor checks stop-loss/take-profit levels automatically.

**Tech Stack:** Python 3.11+, ccxt (market data), ta (technical indicators), anthropic SDK, requests (Coinbase REST + Telegram API), APScheduler, SQLite, python-dotenv

---

## File Map

| File | Responsibility |
|------|---------------|
| `src/types.py` | Shared dataclasses: Candle, MarketSnapshot, Indicators, SignalSummary, Decision, Position |
| `src/config.py` | Loads .env, exposes Config dataclass + module constants |
| `src/market_data.py` | Fetches BTC OHLCV for 1m/15m/1h/4h via ccxt (Binance public API) |
| `src/signal_engine.py` | Computes RSI, EMA, MACD, ATR, volume ratio, S/R levels, trend, breakout |
| `src/pattern_store.py` | SQLite CRUD — saves trade snapshots + outcomes, queries similar setups |
| `src/claude_brain.py` | Builds prompt, calls Claude API, parses JSON Decision |
| `src/coinbase_client.py` | Coinbase Advanced Trade REST API — place/cancel orders, get balance |
| `src/risk_manager.py` | Validates Decision: size ≤ 50%, SL/TP ratios, single open position |
| `src/telegram_handler.py` | Sends alerts via Telegram Bot API; handles /status /balance /pause /resume /history |
| `src/scheduler.py` | Main entry point — APScheduler 5-min trade loop + 1-min position monitor |
| `tests/test_*.py` | Unit tests per module |

---

## Task 0: Project Setup

**Files:**
- Create: `requirements.txt`
- Create: `.env.example`
- Create: `.gitignore`
- Create: `src/__init__.py`, `tests/__init__.py`

- [ ] **Step 1: Create requirements.txt**

```
ccxt==4.3.85
ta==0.11.0
anthropic==0.34.0
requests==2.32.3
APScheduler==3.10.4
python-dotenv==1.0.1
pandas==2.2.2
numpy==1.26.4
pytest==8.3.2
```

- [ ] **Step 2: Create .env.example**

```
ANTHROPIC_API_KEY=your_anthropic_api_key
COINBASE_API_KEY=your_coinbase_api_key
COINBASE_API_SECRET=your_coinbase_api_secret
TELEGRAM_BOT_TOKEN=your_telegram_bot_token
TELEGRAM_CHAT_ID=your_telegram_chat_id
CONFIDENCE_THRESHOLD=0.70
MAX_POSITION_SIZE_PCT=50
DB_PATH=data/tradingbot.db
```

- [ ] **Step 3: Create .gitignore**

```
.env
data/
__pycache__/
*.pyc
.pytest_cache/
```

- [ ] **Step 4: Create empty init files**

```bash
touch src/__init__.py tests/__init__.py
```

- [ ] **Step 5: Install dependencies**

```bash
cd C:/Users/Numa/Documents/Proyectos/Projects/TradingBot
pip install -r requirements.txt
```

Expected: All packages install without error.

- [ ] **Step 6: Commit**

```bash
git init
git add requirements.txt .env.example .gitignore src/__init__.py tests/__init__.py
git commit -m "chore: project setup"
```

---

## Task 1: Types & Config

**Files:**
- Create: `src/types.py`
- Create: `src/config.py`
- Create: `tests/test_config.py`

- [ ] **Step 1: Write failing test**

Create `tests/test_config.py`:

```python
import os, pytest
from unittest.mock import patch

VALID_ENV = {
    "ANTHROPIC_API_KEY": "ak",
    "COINBASE_API_KEY": "ck",
    "COINBASE_API_SECRET": "cs",
    "TELEGRAM_BOT_TOKEN": "tt",
    "TELEGRAM_CHAT_ID": "99",
}

def test_config_loads_env_vars():
    with patch.dict(os.environ, VALID_ENV, clear=True):
        from src.config import Config
        cfg = Config()
        assert cfg.anthropic_api_key == "ak"
        assert cfg.coinbase_api_key == "ck"
        assert cfg.confidence_threshold == 0.70
        assert cfg.max_position_size_pct == 50.0

def test_config_raises_on_missing_vars():
    with patch.dict(os.environ, {}, clear=True):
        from src.config import Config
        with pytest.raises(ValueError, match="ANTHROPIC_API_KEY"):
            Config()
```

- [ ] **Step 2: Run to verify fail**

```bash
pytest tests/test_config.py -v
```

Expected: FAIL — `ModuleNotFoundError: No module named 'src.config'`

- [ ] **Step 3: Create src/types.py**

```python
from dataclasses import dataclass, field
from datetime import datetime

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
    level_type: str   # "support" | "resistance"
    strength: int     # number of times price tested this level

@dataclass
class SignalSummary:
    snapshot: MarketSnapshot
    indicators: dict[str, Indicators]
    sr_levels: list[SRLevel]
    trend: dict[str, str]        # timeframe -> "bullish"|"bearish"|"neutral"
    volume_spike: bool
    breakout: bool
    breakout_direction: str | None

@dataclass
class Decision:
    action: str              # "BUY" | "SELL" | "HOLD"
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
```

- [ ] **Step 4: Create src/config.py**

```python
import os
from dataclasses import dataclass
from dotenv import load_dotenv

load_dotenv()

TIMEFRAMES = ["1m", "15m", "1h", "4h"]
CANDLES_PER_TIMEFRAME = 100
SIGNAL_INTERVAL_SECONDS = 300
MONITOR_INTERVAL_SECONDS = 60
ATR_STOP_MULTIPLIER = 1.5
MIN_RR_RATIO = 2.0
CONFIDENCE_THRESHOLD_DEFAULT = 0.70


@dataclass
class Config:
    anthropic_api_key: str = ""
    coinbase_api_key: str = ""
    coinbase_api_secret: str = ""
    telegram_bot_token: str = ""
    telegram_chat_id: str = ""
    confidence_threshold: float = CONFIDENCE_THRESHOLD_DEFAULT
    max_position_size_pct: float = 50.0
    db_path: str = "data/tradingbot.db"

    def __post_init__(self):
        self.anthropic_api_key = os.environ.get("ANTHROPIC_API_KEY", "")
        self.coinbase_api_key = os.environ.get("COINBASE_API_KEY", "")
        self.coinbase_api_secret = os.environ.get("COINBASE_API_SECRET", "")
        self.telegram_bot_token = os.environ.get("TELEGRAM_BOT_TOKEN", "")
        self.telegram_chat_id = os.environ.get("TELEGRAM_CHAT_ID", "")
        self.confidence_threshold = float(
            os.environ.get("CONFIDENCE_THRESHOLD", str(CONFIDENCE_THRESHOLD_DEFAULT))
        )
        self.max_position_size_pct = float(
            os.environ.get("MAX_POSITION_SIZE_PCT", "50")
        )
        self.db_path = os.environ.get("DB_PATH", "data/tradingbot.db")

        missing = [
            k for k, v in {
                "ANTHROPIC_API_KEY": self.anthropic_api_key,
                "COINBASE_API_KEY": self.coinbase_api_key,
                "COINBASE_API_SECRET": self.coinbase_api_secret,
                "TELEGRAM_BOT_TOKEN": self.telegram_bot_token,
                "TELEGRAM_CHAT_ID": self.telegram_chat_id,
            }.items()
            if not v
        ]
        if missing:
            raise ValueError(f"Missing required env vars: {', '.join(missing)}")
```

- [ ] **Step 5: Run tests**

```bash
pytest tests/test_config.py -v
```

Expected: 2 passed.

- [ ] **Step 6: Commit**

```bash
git add src/types.py src/config.py tests/test_config.py
git commit -m "feat: types and config"
```

---

## Task 2: Market Data

**Files:**
- Create: `src/market_data.py`
- Create: `tests/test_market_data.py`

- [ ] **Step 1: Write failing test**

Create `tests/test_market_data.py`:

```python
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
```

- [ ] **Step 2: Run to verify fail**

```bash
pytest tests/test_market_data.py -v
```

Expected: FAIL — `ModuleNotFoundError: No module named 'src.market_data'`

- [ ] **Step 3: Implement src/market_data.py**

```python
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
```

- [ ] **Step 4: Run tests**

```bash
pytest tests/test_market_data.py -v
```

Expected: 2 passed.

- [ ] **Step 5: Commit**

```bash
git add src/market_data.py tests/test_market_data.py
git commit -m "feat: market data via ccxt"
```

---

## Task 3: Signal Engine — Indicators

**Files:**
- Create: `src/signal_engine.py` (indicators section)
- Create: `tests/test_signal_engine.py`

- [ ] **Step 1: Write failing tests for indicators**

Create `tests/test_signal_engine.py`:

```python
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from src.types import Candle, TimeframeData, MarketSnapshot
from src.signal_engine import compute_indicators

def _make_candles(n=100, close_start=60000.0, trend=0.0):
    candles = []
    for i in range(n):
        close = close_start + trend * i + np.random.normal(0, 50)
        candles.append(Candle(
            timestamp=datetime.utcnow() - timedelta(minutes=n - i),
            open=close - 10,
            high=close + 50,
            low=close - 50,
            close=close,
            volume=float(100 + np.random.randint(-10, 10)),
        ))
    return candles

def _make_snapshot(candles_per_tf=100):
    tfs = {}
    for tf in ["1m", "15m", "1h", "4h"]:
        tfs[tf] = TimeframeData(tf, _make_candles(candles_per_tf))
    return MarketSnapshot("BTC/USDT", 60000.0, tfs, datetime.utcnow())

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
    snap = MarketSnapshot("BTC/USDT", 60000.0, tfs, datetime.utcnow())
    ind = compute_indicators(snap)["1h"]
    assert ind.ema_9 > ind.ema_21
```

- [ ] **Step 2: Run to verify fail**

```bash
pytest tests/test_signal_engine.py -v
```

Expected: FAIL — `ModuleNotFoundError`

- [ ] **Step 3: Implement compute_indicators in src/signal_engine.py**

```python
import pandas as pd
import numpy as np
import ta
from src.types import (
    Candle, MarketSnapshot, Indicators, SRLevel,
    SignalSummary, TimeframeData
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
```

- [ ] **Step 4: Run tests**

```bash
pytest tests/test_signal_engine.py::test_compute_indicators_returns_all_timeframes tests/test_signal_engine.py::test_indicators_have_expected_fields tests/test_signal_engine.py::test_ema9_above_ema21_on_uptrend -v
```

Expected: 3 passed.

- [ ] **Step 5: Commit**

```bash
git add src/signal_engine.py tests/test_signal_engine.py
git commit -m "feat: signal engine - technical indicators"
```

---

## Task 4: Signal Engine — Price Action

**Files:**
- Modify: `src/signal_engine.py` (add S/R, trend, breakout, build_signal_summary)
- Modify: `tests/test_signal_engine.py` (add price action tests)

- [ ] **Step 1: Add failing tests**

Append to `tests/test_signal_engine.py`:

```python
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
    assert summary.trend.keys() == {"1m", "15m", "1h", "4h"}
    assert isinstance(summary.volume_spike, bool)
    assert isinstance(summary.breakout, bool)
```

- [ ] **Step 2: Run to verify fail**

```bash
pytest tests/test_signal_engine.py -k "sr_levels or trend or signal_summary" -v
```

Expected: FAIL — `ImportError`

- [ ] **Step 3: Add price action functions to src/signal_engine.py**

Append to the existing file:

```python
def compute_sr_levels(candles: list[Candle], lookback: int = 50, tolerance: float = 0.002) -> list[SRLevel]:
    prices = [c.close for c in candles[-lookback:]]
    highs = [c.high for c in candles[-lookback:]]
    lows = [c.low for c in candles[-lookback:]]
    levels: list[SRLevel] = []

    for i in range(2, len(highs) - 2):
        # swing high
        if highs[i] > highs[i-1] and highs[i] > highs[i-2] and highs[i] > highs[i+1] and highs[i] > highs[i+2]:
            price = highs[i]
            touches = sum(1 for p in prices if abs(p - price) / price < tolerance)
            levels.append(SRLevel(price=price, level_type="resistance", strength=max(touches, 1)))
        # swing low
        if lows[i] < lows[i-1] and lows[i] < lows[i-2] and lows[i] < lows[i+1] and lows[i] < lows[i+2]:
            price = lows[i]
            touches = sum(1 for p in prices if abs(p - price) / price < tolerance)
            levels.append(SRLevel(price=price, level_type="support", strength=max(touches, 1)))

    # Merge nearby levels (within tolerance)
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
    if highs[mid:] > highs[:mid] and lows[mid:] > lows[:mid]:
        return "bullish"
    if highs[mid:] < highs[:mid] and lows[mid:] < lows[:mid]:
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
    sr_levels = compute_sr_levels(snapshot.timeframes["1h"].candles)
    trend = {tf: detect_trend(td.candles) for tf, td in snapshot.timeframes.items()}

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
```

- [ ] **Step 4: Run all signal engine tests**

```bash
pytest tests/test_signal_engine.py -v
```

Expected: All tests pass.

- [ ] **Step 5: Commit**

```bash
git add src/signal_engine.py tests/test_signal_engine.py
git commit -m "feat: signal engine - price action and summary builder"
```

---

## Task 5: Pattern Store

**Files:**
- Create: `src/pattern_store.py`
- Create: `tests/test_pattern_store.py`

- [ ] **Step 1: Write failing tests**

Create `tests/test_pattern_store.py`:

```python
import os, json, pytest
from datetime import datetime
from src.pattern_store import PatternStore

@pytest.fixture
def store(tmp_path):
    db = str(tmp_path / "test.db")
    s = PatternStore(db)
    s.init_db()
    return s

def test_save_and_query_pattern(store):
    setup = {"price": 60000, "rsi_1h": 35.0, "trend_1h": "bullish"}
    pid = store.save_snapshot(setup, action="BUY", entry_price=60000.0)
    assert pid > 0

def test_close_pattern_updates_outcome(store):
    setup = {"price": 60000, "rsi_1h": 35.0}
    pid = store.save_snapshot(setup, action="BUY", entry_price=60000.0)
    store.close_pattern(pid, exit_price=63000.0)
    patterns = store.get_similar({"rsi_1h": 35.0}, limit=5)
    assert len(patterns) == 1
    assert patterns[0]["outcome"] == "win"
    assert abs(patterns[0]["pnl_pct"] - 5.0) < 0.01

def test_get_similar_returns_closed_only(store):
    s1 = {"rsi_1h": 30.0}
    s2 = {"rsi_1h": 72.0}
    p1 = store.save_snapshot(s1, "BUY", 60000.0)
    store.save_snapshot(s2, "SELL", 60000.0)  # not closed
    store.close_pattern(p1, 62000.0)
    results = store.get_similar({"rsi_1h": 31.0}, limit=5)
    assert len(results) == 1  # only the closed one
```

- [ ] **Step 2: Run to verify fail**

```bash
pytest tests/test_pattern_store.py -v
```

Expected: FAIL — `ModuleNotFoundError`

- [ ] **Step 3: Implement src/pattern_store.py**

```python
import sqlite3
import json
from datetime import datetime


class PatternStore:
    def __init__(self, db_path: str):
        self.db_path = db_path

    def init_db(self) -> None:
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS patterns (
                    id          INTEGER PRIMARY KEY AUTOINCREMENT,
                    setup_json  TEXT NOT NULL,
                    action      TEXT NOT NULL,
                    entry_price REAL NOT NULL,
                    exit_price  REAL,
                    outcome     TEXT,
                    pnl_pct     REAL,
                    created_at  TEXT NOT NULL,
                    closed_at   TEXT
                )
            """)
            conn.commit()

    def save_snapshot(self, setup: dict, action: str, entry_price: float) -> int:
        with sqlite3.connect(self.db_path) as conn:
            cur = conn.execute(
                """INSERT INTO patterns (setup_json, action, entry_price, created_at)
                   VALUES (?, ?, ?, ?)""",
                (json.dumps(setup), action, entry_price, datetime.utcnow().isoformat()),
            )
            conn.commit()
            return cur.lastrowid

    def close_pattern(self, pattern_id: int, exit_price: float) -> None:
        with sqlite3.connect(self.db_path) as conn:
            row = conn.execute(
                "SELECT action, entry_price FROM patterns WHERE id = ?", (pattern_id,)
            ).fetchone()
            if not row:
                return
            action, entry_price = row
            pnl_pct = ((exit_price - entry_price) / entry_price) * 100
            if action == "SELL":
                pnl_pct = -pnl_pct
            outcome = "win" if pnl_pct > 0 else "loss"
            conn.execute(
                """UPDATE patterns SET exit_price=?, outcome=?, pnl_pct=?, closed_at=?
                   WHERE id=?""",
                (exit_price, outcome, pnl_pct, datetime.utcnow().isoformat(), pattern_id),
            )
            conn.commit()

    def get_similar(self, setup: dict, limit: int = 5) -> list[dict]:
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            rows = conn.execute(
                """SELECT * FROM patterns WHERE outcome IS NOT NULL
                   ORDER BY created_at DESC LIMIT ?""",
                (limit * 4,),
            ).fetchall()

        results = []
        for row in rows:
            stored = json.loads(row["setup_json"])
            score = sum(
                1 for k, v in setup.items()
                if k in stored and abs(float(stored[k]) - float(v)) / (abs(float(v)) + 1e-9) < 0.1
            )
            results.append((score, dict(row)))

        results.sort(key=lambda x: x[0], reverse=True)
        return [r for _, r in results[:limit]]
```

- [ ] **Step 4: Run tests**

```bash
pytest tests/test_pattern_store.py -v
```

Expected: 3 passed.

- [ ] **Step 5: Commit**

```bash
git add src/pattern_store.py tests/test_pattern_store.py
git commit -m "feat: pattern store with SQLite"
```

---

## Task 6: Claude Brain

**Files:**
- Create: `src/claude_brain.py`
- Create: `tests/test_claude_brain.py`

- [ ] **Step 1: Write failing tests**

Create `tests/test_claude_brain.py`:

```python
import pytest
from unittest.mock import patch, MagicMock
from datetime import datetime
from src.types import Decision, SignalSummary, MarketSnapshot, TimeframeData, Indicators, SRLevel
from src.claude_brain import build_prompt, parse_decision, get_decision

def _fake_summary():
    snap = MarketSnapshot(
        "BTC/USDT", 60000.0,
        {"1h": TimeframeData("1h", [])},
        datetime.utcnow()
    )
    ind = {"1h": Indicators("1h", 35.0, 59800.0, 59500.0, 0.1, 0.05, 0.05, 500.0, 1.2)}
    return SignalSummary(snap, ind, [], {"1h": "bullish"}, False, False, None)

def test_build_prompt_contains_key_data():
    summary = _fake_summary()
    prompt = build_prompt(summary, historical_patterns=[])
    assert "60000" in prompt
    assert "RSI" in prompt
    assert "BUY" in prompt or "SELL" in prompt or "HOLD" in prompt

def test_parse_decision_valid_json():
    raw = '{"action":"BUY","confidence":0.82,"position_size_pct":30,"entry_price":60000,"stop_loss":59250,"take_profit":61500,"reasoning":"RSI oversold, EMA crossover bullish"}'
    decision = parse_decision(raw)
    assert isinstance(decision, Decision)
    assert decision.action == "BUY"
    assert decision.confidence == 0.82
    assert decision.stop_loss == 59250.0

def test_parse_decision_extracts_json_from_text():
    raw = 'Sure, here is my decision:\n```json\n{"action":"HOLD","confidence":0.4,"position_size_pct":0,"entry_price":60000,"stop_loss":59000,"take_profit":62000,"reasoning":"unclear trend"}\n```'
    decision = parse_decision(raw)
    assert decision.action == "HOLD"

def test_get_decision_calls_claude_api():
    summary = _fake_summary()
    mock_response = MagicMock()
    mock_response.content = [MagicMock(text='{"action":"BUY","confidence":0.75,"position_size_pct":25,"entry_price":60000,"stop_loss":59250,"take_profit":61500,"reasoning":"test"}')]

    with patch("src.claude_brain.anthropic.Anthropic") as MockAnthropic:
        MockAnthropic.return_value.messages.create.return_value = mock_response
        decision = get_decision(summary, [], api_key="test-key")

    assert decision.action == "BUY"
    assert decision.confidence == 0.75
```

- [ ] **Step 2: Run to verify fail**

```bash
pytest tests/test_claude_brain.py -v
```

Expected: FAIL — `ModuleNotFoundError`

- [ ] **Step 3: Implement src/claude_brain.py**

```python
import json
import re
import anthropic
from src.types import SignalSummary, Decision


SYSTEM_PROMPT = """You are an expert Bitcoin trading analyst. You analyze market data and output a structured trading decision.

Rules:
- Only output a single JSON object — no extra text before or after
- action must be exactly "BUY", "SELL", or "HOLD"
- confidence is 0.0 to 1.0 (only recommend BUY/SELL when confidence >= 0.70)
- position_size_pct is 0 to 50 (% of available capital)
- stop_loss and take_profit must always be set, even for HOLD
- reasoning must explain the key signals that drove the decision"""


def build_prompt(summary: SignalSummary, historical_patterns: list[dict]) -> str:
    ind_lines = []
    for tf, ind in summary.indicators.items():
        ind_lines.append(
            f"  {tf}: RSI={ind.rsi_14:.1f}, EMA9={ind.ema_9:.0f}, EMA21={ind.ema_21:.0f}, "
            f"MACD_hist={ind.macd_histogram:.4f}, ATR={ind.atr_14:.0f}, VolRatio={ind.volume_ratio:.2f}"
        )

    sr_lines = [
        f"  {lvl.level_type.upper()} @ {lvl.price:.0f} (strength={lvl.strength})"
        for lvl in sorted(summary.sr_levels, key=lambda x: x.price)
    ]

    trend_lines = [f"  {tf}: {direction}" for tf, direction in summary.trend.items()]

    hist_lines = []
    for p in historical_patterns:
        hist_lines.append(
            f"  [{p.get('action')}] entry={p.get('entry_price')} "
            f"outcome={p.get('outcome')} pnl={p.get('pnl_pct', 0):.1f}%"
        )

    atr_1h = summary.indicators.get("1h")
    suggested_sl = (
        f"{summary.snapshot.current_price - 1.5 * atr_1h.atr_14:.0f}"
        if atr_1h else "N/A"
    )
    suggested_tp = (
        f"{summary.snapshot.current_price + 3.0 * atr_1h.atr_14:.0f}"
        if atr_1h else "N/A"
    )

    return f"""Current BTC price: {summary.snapshot.current_price:.2f} USDT
Timestamp: {summary.snapshot.timestamp.isoformat()}
Volume spike: {summary.volume_spike}
Breakout: {summary.breakout} ({summary.breakout_direction})

Indicators by timeframe:
{chr(10).join(ind_lines)}

Trend by timeframe:
{chr(10).join(trend_lines)}

Support/Resistance levels:
{chr(10).join(sr_lines) if sr_lines else "  None identified"}

Suggested SL (1.5× ATR): {suggested_sl}
Suggested TP (3× ATR): {suggested_tp}

Recent similar historical setups:
{chr(10).join(hist_lines) if hist_lines else "  No history yet"}

Respond with a single JSON object:
{{"action":"BUY|SELL|HOLD","confidence":0.0,"position_size_pct":0,"entry_price":0,"stop_loss":0,"take_profit":0,"reasoning":"..."}}"""


def parse_decision(raw: str) -> Decision:
    # Extract JSON from markdown code block if present
    match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", raw, re.DOTALL)
    if match:
        raw = match.group(1)
    else:
        # Find the first { ... } block
        match = re.search(r"\{.*\}", raw, re.DOTALL)
        if match:
            raw = match.group(0)

    data = json.loads(raw)
    return Decision(
        action=data["action"],
        confidence=float(data["confidence"]),
        position_size_pct=float(data["position_size_pct"]),
        entry_price=float(data["entry_price"]),
        stop_loss=float(data["stop_loss"]),
        take_profit=float(data["take_profit"]),
        reasoning=data["reasoning"],
    )


def get_decision(
    summary: SignalSummary,
    historical_patterns: list[dict],
    api_key: str,
) -> Decision:
    client = anthropic.Anthropic(api_key=api_key)
    prompt = build_prompt(summary, historical_patterns)

    response = client.messages.create(
        model="claude-sonnet-4-6",
        max_tokens=512,
        system=SYSTEM_PROMPT,
        messages=[{"role": "user", "content": prompt}],
    )
    return parse_decision(response.content[0].text)
```

- [ ] **Step 4: Run tests**

```bash
pytest tests/test_claude_brain.py -v
```

Expected: 4 passed.

- [ ] **Step 5: Commit**

```bash
git add src/claude_brain.py tests/test_claude_brain.py
git commit -m "feat: claude brain - prompt builder and decision parser"
```

---

## Task 7: Coinbase Client

**Files:**
- Create: `src/coinbase_client.py`
- Create: `tests/test_coinbase_client.py`

- [ ] **Step 1: Write failing tests**

Create `tests/test_coinbase_client.py`:

```python
import pytest
from unittest.mock import patch, MagicMock
from src.coinbase_client import CoinbaseClient

@pytest.fixture
def client():
    return CoinbaseClient(api_key="test-key", api_secret="test-secret")

def _mock_response(data: dict, status=200):
    r = MagicMock()
    r.status_code = status
    r.json.return_value = data
    r.raise_for_status = MagicMock()
    return r

def test_get_usd_balance_returns_float(client):
    fake = {"accounts": [{"currency": "USD", "available_balance": {"value": "1500.00"}}]}
    with patch("src.coinbase_client.requests.get", return_value=_mock_response(fake)):
        balance = client.get_usd_balance()
    assert balance == 1500.0

def test_place_market_order_returns_order_id(client):
    fake = {"success": True, "order_id": "abc-123", "success_response": {"order_id": "abc-123"}}
    with patch("src.coinbase_client.requests.post", return_value=_mock_response(fake)):
        order_id = client.place_market_order("BUY", "BTC-USD", size_usd=500.0)
    assert order_id == "abc-123"

def test_cancel_order(client):
    fake = {"results": [{"success": True, "order_id": "abc-123"}]}
    with patch("src.coinbase_client.requests.post", return_value=_mock_response(fake)):
        result = client.cancel_order("abc-123")
    assert result is True
```

- [ ] **Step 2: Run to verify fail**

```bash
pytest tests/test_coinbase_client.py -v
```

Expected: FAIL — `ModuleNotFoundError`

- [ ] **Step 3: Implement src/coinbase_client.py**

```python
import hashlib
import hmac
import time
import requests


BASE_URL = "https://api.coinbase.com"


class CoinbaseClient:
    def __init__(self, api_key: str, api_secret: str):
        self.api_key = api_key
        self.api_secret = api_secret

    def _headers(self, method: str, path: str, body: str = "") -> dict:
        timestamp = str(int(time.time()))
        message = timestamp + method.upper() + path + body
        signature = hmac.new(
            self.api_secret.encode("utf-8"),
            message.encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()
        return {
            "CB-ACCESS-KEY": self.api_key,
            "CB-ACCESS-SIGN": signature,
            "CB-ACCESS-TIMESTAMP": timestamp,
            "Content-Type": "application/json",
        }

    def get_usd_balance(self) -> float:
        path = "/api/v3/brokerage/accounts"
        resp = requests.get(
            BASE_URL + path,
            headers=self._headers("GET", path),
        )
        resp.raise_for_status()
        for account in resp.json().get("accounts", []):
            if account.get("currency") == "USD":
                return float(account["available_balance"]["value"])
        return 0.0

    def place_market_order(self, side: str, product_id: str, size_usd: float) -> str:
        import json, uuid
        path = "/api/v3/brokerage/orders"
        body = json.dumps({
            "client_order_id": str(uuid.uuid4()),
            "product_id": product_id,
            "side": side,
            "order_configuration": {
                "market_market_ioc": {"quote_size": str(round(size_usd, 2))}
            },
        })
        resp = requests.post(
            BASE_URL + path,
            headers=self._headers("POST", path, body),
            data=body,
        )
        resp.raise_for_status()
        data = resp.json()
        return data.get("success_response", {}).get("order_id", "")

    def cancel_order(self, order_id: str) -> bool:
        import json
        path = "/api/v3/brokerage/orders/batch_cancel"
        body = json.dumps({"order_ids": [order_id]})
        resp = requests.post(
            BASE_URL + path,
            headers=self._headers("POST", path, body),
            data=body,
        )
        resp.raise_for_status()
        results = resp.json().get("results", [])
        return any(r.get("success") for r in results)

    def get_btc_price(self) -> float:
        path = "/api/v3/brokerage/best_bid_ask?product_ids=BTC-USD"
        resp = requests.get(BASE_URL + path, headers=self._headers("GET", path))
        resp.raise_for_status()
        pricelevel = resp.json()["pricebooks"][0]
        return float(pricelevel["asks"][0]["price"])
```

- [ ] **Step 4: Run tests**

```bash
pytest tests/test_coinbase_client.py -v
```

Expected: 3 passed.

- [ ] **Step 5: Commit**

```bash
git add src/coinbase_client.py tests/test_coinbase_client.py
git commit -m "feat: coinbase advanced trade client"
```

---

## Task 8: Risk Manager

**Files:**
- Create: `src/risk_manager.py`
- Create: `tests/test_risk_manager.py`

- [ ] **Step 1: Write failing tests**

Create `tests/test_risk_manager.py`:

```python
import pytest
from datetime import datetime
from src.types import Decision, Position
from src.risk_manager import RiskManager

@pytest.fixture
def rm():
    return RiskManager(max_position_size_pct=50.0, min_rr_ratio=2.0)

def _decision(action="BUY", confidence=0.80, size_pct=30.0, entry=60000.0, sl=59250.0, tp=61500.0):
    return Decision(action, confidence, size_pct, entry, sl, tp, "test reasoning")

def test_valid_buy_passes(rm):
    ok, reason = rm.validate(_decision(), balance_usd=1000.0, open_position=None)
    assert ok

def test_rejects_size_over_50pct(rm):
    ok, reason = rm.validate(_decision(size_pct=60.0), 1000.0, None)
    assert not ok
    assert "size" in reason.lower()

def test_rejects_when_position_open(rm):
    open_pos = Position("id1", "BUY", 59000.0, 300.0, 58000.0, 61000.0, datetime.utcnow())
    ok, reason = rm.validate(_decision(), 1000.0, open_pos)
    assert not ok
    assert "position" in reason.lower()

def test_rejects_bad_rr_ratio(rm):
    # SL distance = 750, TP distance = 500 → R/R = 0.67 (< 2.0)
    ok, reason = rm.validate(_decision(sl=59250.0, tp=60500.0), 1000.0, None)
    assert not ok
    assert "r/r" in reason.lower()

def test_rejects_buy_sl_above_entry(rm):
    ok, reason = rm.validate(_decision(sl=61000.0, tp=63000.0), 1000.0, None)
    assert not ok
```

- [ ] **Step 2: Run to verify fail**

```bash
pytest tests/test_risk_manager.py -v
```

Expected: FAIL — `ModuleNotFoundError`

- [ ] **Step 3: Implement src/risk_manager.py**

```python
from src.types import Decision, Position


class RiskManager:
    def __init__(self, max_position_size_pct: float = 50.0, min_rr_ratio: float = 2.0):
        self.max_position_size_pct = max_position_size_pct
        self.min_rr_ratio = min_rr_ratio

    def validate(
        self,
        decision: Decision,
        balance_usd: float,
        open_position: Position | None,
    ) -> tuple[bool, str]:
        if open_position is not None:
            return False, "Already have an open position — max 1 at a time"

        if decision.position_size_pct > self.max_position_size_pct:
            return False, f"Position size {decision.position_size_pct}% exceeds max {self.max_position_size_pct}%"

        entry = decision.entry_price
        sl = decision.stop_loss
        tp = decision.take_profit

        if decision.action == "BUY":
            if sl >= entry:
                return False, "BUY stop_loss must be below entry price"
            sl_distance = entry - sl
            tp_distance = tp - entry
        elif decision.action == "SELL":
            if sl <= entry:
                return False, "SELL stop_loss must be above entry price"
            sl_distance = sl - entry
            tp_distance = entry - tp
        else:
            return True, ""

        if sl_distance <= 0:
            return False, "Stop-loss distance is zero"

        rr = tp_distance / sl_distance
        if rr < self.min_rr_ratio:
            return False, f"R/R ratio {rr:.2f} is below minimum {self.min_rr_ratio}"

        trade_usd = balance_usd * decision.position_size_pct / 100
        if trade_usd < 10:
            return False, f"Trade size ${trade_usd:.2f} is too small (min $10)"

        return True, ""
```

- [ ] **Step 4: Run tests**

```bash
pytest tests/test_risk_manager.py -v
```

Expected: 5 passed.

- [ ] **Step 5: Commit**

```bash
git add src/risk_manager.py tests/test_risk_manager.py
git commit -m "feat: risk manager"
```

---

## Task 9: Telegram Handler

**Files:**
- Create: `src/telegram_handler.py`
- Create: `tests/test_telegram_handler.py`

- [ ] **Step 1: Write failing tests**

Create `tests/test_telegram_handler.py`:

```python
import pytest
from unittest.mock import patch, MagicMock
from src.telegram_handler import TelegramHandler

@pytest.fixture
def handler():
    return TelegramHandler(bot_token="test-token", chat_id="12345")

def _mock_post(ok=True):
    r = MagicMock()
    r.json.return_value = {"ok": ok}
    r.raise_for_status = MagicMock()
    return r

def test_send_message_calls_telegram_api(handler):
    with patch("src.telegram_handler.requests.post", return_value=_mock_post()) as mock_post:
        handler.send("Hello!")
    mock_post.assert_called_once()
    call_kwargs = mock_post.call_args
    assert "sendMessage" in call_kwargs[0][0]

def test_send_trade_opened_formats_message(handler):
    with patch("src.telegram_handler.requests.post", return_value=_mock_post()) as mock_post:
        handler.send_trade_opened("BUY", 60000.0, 300.0, 59250.0, 61500.0, "RSI oversold")
    text = mock_post.call_args[1]["json"]["text"]
    assert "BUY" in text
    assert "60000" in text
    assert "59250" in text

def test_parse_command_status(handler):
    assert handler.parse_command("/status") == "status"

def test_parse_command_unknown(handler):
    assert handler.parse_command("hello world") is None
```

- [ ] **Step 2: Run to verify fail**

```bash
pytest tests/test_telegram_handler.py -v
```

Expected: FAIL — `ModuleNotFoundError`

- [ ] **Step 3: Implement src/telegram_handler.py**

```python
import requests

TELEGRAM_API = "https://api.telegram.org/bot{token}/{method}"
COMMANDS = {"status", "balance", "pause", "resume", "history"}


class TelegramHandler:
    def __init__(self, bot_token: str, chat_id: str):
        self.bot_token = bot_token
        self.chat_id = chat_id

    def _url(self, method: str) -> str:
        return TELEGRAM_API.format(token=self.bot_token, method=method)

    def send(self, text: str) -> None:
        requests.post(
            self._url("sendMessage"),
            json={"chat_id": self.chat_id, "text": text, "parse_mode": "Markdown"},
        ).raise_for_status()

    def send_trade_opened(
        self,
        action: str,
        price: float,
        size_usd: float,
        stop_loss: float,
        take_profit: float,
        reasoning: str,
    ) -> None:
        emoji = "🟢" if action == "BUY" else "🔴"
        self.send(
            f"{emoji} *{action} OPENED*\n"
            f"Price: `${price:,.2f}`\n"
            f"Size: `${size_usd:,.2f}`\n"
            f"Stop-Loss: `${stop_loss:,.2f}`\n"
            f"Take-Profit: `${take_profit:,.2f}`\n"
            f"Reason: {reasoning}"
        )

    def send_trade_closed(
        self,
        action: str,
        entry: float,
        exit_price: float,
        pnl_usd: float,
        pnl_pct: float,
    ) -> None:
        emoji = "✅" if pnl_usd >= 0 else "❌"
        self.send(
            f"{emoji} *{action} CLOSED*\n"
            f"Entry: `${entry:,.2f}` → Exit: `${exit_price:,.2f}`\n"
            f"P&L: `${pnl_usd:+.2f}` ({pnl_pct:+.2f}%)"
        )

    def send_error(self, message: str) -> None:
        self.send(f"⚠️ *ERROR*\n{message}")

    def get_updates(self, offset: int = 0) -> list[dict]:
        resp = requests.get(
            self._url("getUpdates"),
            params={"offset": offset, "timeout": 5},
        )
        resp.raise_for_status()
        return resp.json().get("result", [])

    def parse_command(self, text: str) -> str | None:
        text = text.strip().lstrip("/").split()[0].lower()
        return text if text in COMMANDS else None
```

- [ ] **Step 4: Run tests**

```bash
pytest tests/test_telegram_handler.py -v
```

Expected: 4 passed.

- [ ] **Step 5: Commit**

```bash
git add src/telegram_handler.py tests/test_telegram_handler.py
git commit -m "feat: telegram handler"
```

---

## Task 10: Scheduler — Main Loop

**Files:**
- Create: `src/scheduler.py`
- Create: `tests/test_scheduler.py`

- [ ] **Step 1: Write failing tests**

Create `tests/test_scheduler.py`:

```python
import pytest
from unittest.mock import patch, MagicMock, call
from datetime import datetime
from src.types import Decision, Position, SignalSummary, MarketSnapshot, TimeframeData, Indicators
from src.scheduler import TradingBot

@pytest.fixture
def bot(tmp_path):
    from src.config import Config
    import os
    os.environ.update({
        "ANTHROPIC_API_KEY": "ak",
        "COINBASE_API_KEY": "ck",
        "COINBASE_API_SECRET": "cs",
        "TELEGRAM_BOT_TOKEN": "tt",
        "TELEGRAM_CHAT_ID": "99",
        "DB_PATH": str(tmp_path / "test.db"),
    })
    cfg = Config()
    b = TradingBot(cfg)
    b.pattern_store.init_db()
    return b

def _hold_decision():
    return Decision("HOLD", 0.3, 0, 60000.0, 59000.0, 62000.0, "no signal")

def _buy_decision():
    return Decision("BUY", 0.85, 30.0, 60000.0, 59250.0, 61500.0, "RSI oversold + EMA cross")

def test_run_cycle_hold_does_not_trade(bot):
    with patch.object(bot, "_fetch_signal_summary") as mock_summary, \
         patch.object(bot, "_get_decision", return_value=_hold_decision()), \
         patch.object(bot.coinbase, "place_market_order") as mock_order:
        mock_summary.return_value = MagicMock()
        bot.run_cycle()
    mock_order.assert_not_called()

def test_run_cycle_buy_executes_order(bot):
    with patch.object(bot, "_fetch_signal_summary", return_value=MagicMock()), \
         patch.object(bot, "_get_decision", return_value=_buy_decision()), \
         patch.object(bot.coinbase, "get_usd_balance", return_value=1000.0), \
         patch.object(bot.coinbase, "place_market_order", return_value="order-1"), \
         patch.object(bot.telegram, "send_trade_opened"):
        bot.run_cycle()
    assert bot.open_position is not None
    assert bot.open_position.order_id == "order-1"

def test_position_monitor_closes_on_stop_loss(bot):
    bot.open_position = Position(
        "order-1", "BUY", 60000.0, 300.0, 59000.0, 62000.0, datetime.utcnow()
    )
    with patch.object(bot.coinbase, "get_btc_price", return_value=58500.0), \
         patch.object(bot.coinbase, "place_market_order", return_value="close-1"), \
         patch.object(bot.telegram, "send_trade_closed"):
        bot.monitor_position()
    assert bot.open_position is None

def test_paused_bot_skips_trade(bot):
    bot.paused = True
    with patch.object(bot.coinbase, "place_market_order") as mock_order:
        bot.run_cycle()
    mock_order.assert_not_called()
```

- [ ] **Step 2: Run to verify fail**

```bash
pytest tests/test_scheduler.py -v
```

Expected: FAIL — `ModuleNotFoundError`

- [ ] **Step 3: Implement src/scheduler.py**

```python
import logging
import os
from datetime import datetime

from apscheduler.schedulers.blocking import BlockingScheduler

from src.config import Config, SIGNAL_INTERVAL_SECONDS, MONITOR_INTERVAL_SECONDS
from src.types import Position, Decision
from src.market_data import fetch_market_snapshot
from src.signal_engine import build_signal_summary
from src.pattern_store import PatternStore
from src.claude_brain import get_decision
from src.coinbase_client import CoinbaseClient
from src.risk_manager import RiskManager
from src.telegram_handler import TelegramHandler

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger(__name__)


class TradingBot:
    def __init__(self, config: Config):
        self.config = config
        self.coinbase = CoinbaseClient(config.coinbase_api_key, config.coinbase_api_secret)
        self.telegram = TelegramHandler(config.telegram_bot_token, config.telegram_chat_id)
        self.pattern_store = PatternStore(config.db_path)
        self.risk = RiskManager(config.max_position_size_pct)
        self.open_position: Position | None = None
        self.paused: bool = False
        self._consecutive_errors: int = 0
        self._last_update_id: int = 0

    def _fetch_signal_summary(self):
        snap = fetch_market_snapshot()
        return build_signal_summary(snap)

    def _get_decision(self, summary) -> Decision:
        setup = {
            "rsi_1h": summary.indicators.get("1h", {}).rsi_14 if hasattr(summary.indicators.get("1h"), "rsi_14") else 50,
        }
        patterns = self.pattern_store.get_similar(setup, limit=5)
        return get_decision(summary, patterns, api_key=self.config.anthropic_api_key)

    def run_cycle(self) -> None:
        if self.paused:
            log.info("Bot is paused — skipping cycle")
            return

        try:
            summary = self._fetch_signal_summary()
            decision = self._get_decision(summary)
            log.info(f"Decision: {decision.action} confidence={decision.confidence:.2f}")

            if decision.action == "HOLD" or decision.confidence < self.config.confidence_threshold:
                self._consecutive_errors = 0
                return

            balance = self.coinbase.get_usd_balance()
            ok, reason = self.risk.validate(decision, balance, self.open_position)
            if not ok:
                log.warning(f"Trade rejected: {reason}")
                return

            size_usd = balance * decision.position_size_pct / 100
            order_id = self.coinbase.place_market_order(
                decision.action, "BTC-USD", size_usd
            )

            pattern_id = self.pattern_store.save_snapshot(
                {"rsi_1h": summary.indicators.get("1h").rsi_14 if summary.indicators.get("1h") else 50},
                decision.action,
                decision.entry_price,
            )

            self.open_position = Position(
                order_id=order_id,
                action=decision.action,
                entry_price=decision.entry_price,
                size_usd=size_usd,
                stop_loss=decision.stop_loss,
                take_profit=decision.take_profit,
                opened_at=datetime.utcnow(),
                pattern_id=pattern_id,
            )

            self.telegram.send_trade_opened(
                decision.action,
                decision.entry_price,
                size_usd,
                decision.stop_loss,
                decision.take_profit,
                decision.reasoning,
            )
            self._consecutive_errors = 0

        except Exception as e:
            self._consecutive_errors += 1
            log.error(f"Cycle error: {e}")
            if self._consecutive_errors >= 3:
                self.telegram.send_error(f"3 consecutive failures: {e}")
                self._consecutive_errors = 0

    def monitor_position(self) -> None:
        if self.open_position is None:
            return
        try:
            pos = self.open_position
            price = self.coinbase.get_btc_price()
            hit_sl = (pos.action == "BUY" and price <= pos.stop_loss) or \
                     (pos.action == "SELL" and price >= pos.stop_loss)
            hit_tp = (pos.action == "BUY" and price >= pos.take_profit) or \
                     (pos.action == "SELL" and price <= pos.take_profit)

            if hit_sl or hit_tp:
                close_side = "SELL" if pos.action == "BUY" else "BUY"
                self.coinbase.place_market_order(close_side, "BTC-USD", pos.size_usd)

                pnl_pct = ((price - pos.entry_price) / pos.entry_price) * 100
                if pos.action == "SELL":
                    pnl_pct = -pnl_pct
                pnl_usd = pos.size_usd * pnl_pct / 100

                if pos.pattern_id:
                    self.pattern_store.close_pattern(pos.pattern_id, price)

                self.telegram.send_trade_closed(pos.action, pos.entry_price, price, pnl_usd, pnl_pct)
                label = "TP" if hit_tp else "SL"
                log.info(f"Position closed at {label}: {pnl_pct:+.2f}%")
                self.open_position = None

        except Exception as e:
            log.error(f"Monitor error: {e}")

    def handle_telegram_commands(self) -> None:
        try:
            updates = self.telegram.get_updates(offset=self._last_update_id + 1)
            for update in updates:
                self._last_update_id = update["update_id"]
                text = update.get("message", {}).get("text", "")
                cmd = self.telegram.parse_command(text)
                if cmd == "status":
                    if self.open_position:
                        pos = self.open_position
                        price = self.coinbase.get_btc_price()
                        pnl = ((price - pos.entry_price) / pos.entry_price) * 100
                        self.telegram.send(
                            f"📊 *Open {pos.action}*\nEntry: `${pos.entry_price:,.2f}`\n"
                            f"Current: `${price:,.2f}`\nUnrealised P&L: `{pnl:+.2f}%`"
                        )
                    else:
                        self.telegram.send("📭 No open position.")
                elif cmd == "balance":
                    bal = self.coinbase.get_usd_balance()
                    self.telegram.send(f"💰 Balance: `${bal:,.2f} USD`")
                elif cmd == "pause":
                    self.paused = True
                    self.telegram.send("⏸ Trading paused.")
                elif cmd == "resume":
                    self.paused = False
                    self.telegram.send("▶️ Trading resumed.")
                elif cmd == "history":
                    rows = self.pattern_store.get_similar({}, limit=10)
                    if not rows:
                        self.telegram.send("No trade history yet.")
                    else:
                        lines = [
                            f"{r['action']} entry={r['entry_price']:.0f} "
                            f"outcome={r.get('outcome','open')} pnl={r.get('pnl_pct',0):.1f}%"
                            for r in rows
                        ]
                        self.telegram.send("📋 *Last trades:*\n" + "\n".join(lines))
        except Exception as e:
            log.error(f"Telegram command error: {e}")


def main():
    os.makedirs("data", exist_ok=True)
    cfg = Config()
    bot = TradingBot(cfg)
    bot.pattern_store.init_db()
    bot.telegram.send("🤖 TradingBot started. Type /status to check.")

    scheduler = BlockingScheduler()
    scheduler.add_job(bot.run_cycle, "interval", seconds=SIGNAL_INTERVAL_SECONDS, id="trade_cycle")
    scheduler.add_job(bot.monitor_position, "interval", seconds=MONITOR_INTERVAL_SECONDS, id="position_monitor")
    scheduler.add_job(bot.handle_telegram_commands, "interval", seconds=10, id="telegram_commands")

    log.info("Scheduler started. Press Ctrl+C to stop.")
    try:
        scheduler.start()
    except (KeyboardInterrupt, SystemExit):
        bot.telegram.send("🛑 TradingBot stopped.")


if __name__ == "__main__":
    main()
```

- [ ] **Step 4: Run tests**

```bash
pytest tests/test_scheduler.py -v
```

Expected: 4 passed.

- [ ] **Step 5: Run full test suite**

```bash
pytest tests/ -v
```

Expected: All tests pass.

- [ ] **Step 6: Commit**

```bash
git add src/scheduler.py tests/test_scheduler.py
git commit -m "feat: main scheduler and trading bot orchestrator"
```

---

## Task 11: End-to-End Setup & Windows Auto-Start

**Files:**
- Create: `start_bot.bat`
- Create: `README.md`

- [ ] **Step 1: Copy .env.example and fill in credentials**

```bash
cp .env.example .env
```

Edit `.env` and fill in:
- `ANTHROPIC_API_KEY` — from console.anthropic.com
- `COINBASE_API_KEY` / `COINBASE_API_SECRET` — from Coinbase Advanced → API → New API Key (enable "View" + "Trade" permissions)
- `TELEGRAM_BOT_TOKEN` — from @BotFather on Telegram (`/newbot`)
- `TELEGRAM_CHAT_ID` — send a message to your bot, then visit `https://api.telegram.org/bot<TOKEN>/getUpdates` and copy the `chat.id`

- [ ] **Step 2: Create start_bot.bat**

```batch
@echo off
cd /d C:\Users\Numa\Documents\Proyectos\Projects\TradingBot
python -m src.scheduler
pause
```

- [ ] **Step 3: Smoke test — run the bot manually**

```bash
cd C:/Users/Numa/Documents/Proyectos/Projects/TradingBot
python -m src.scheduler
```

Expected:
- Bot logs "Scheduler started"
- Telegram receives "🤖 TradingBot started. Type /status to check."
- First trade cycle runs within 5 minutes
- `/status` command returns a response on Telegram

- [ ] **Step 4: Add Windows Task Scheduler entry for auto-start**

```powershell
$action = New-ScheduledTaskAction -Execute "C:\Users\Numa\Documents\Proyectos\Projects\TradingBot\start_bot.bat"
$trigger = New-ScheduledTaskTrigger -AtLogon
Register-ScheduledTask -TaskName "TradingBot" -Action $action -Trigger $trigger -RunLevel Highest
```

- [ ] **Step 5: Final commit**

```bash
git add start_bot.bat
git commit -m "chore: windows autostart and setup instructions"
```

---

## Self-Review

**Spec coverage check:**
- ✅ 5-min trade cycle (Task 10 — `run_cycle`)
- ✅ 1-min position monitor (Task 10 — `monitor_position`)
- ✅ RSI, EMA, MACD, ATR (Task 3)
- ✅ S/R levels, breakout, trend (Task 4)
- ✅ Historical pattern learning (Task 5 — PatternStore)
- ✅ Claude API reasoning (Task 6)
- ✅ Coinbase Advanced execution (Task 7)
- ✅ Risk manager: 50% max, ATR stop, 2:1 R/R (Task 8)
- ✅ Telegram alerts + commands: /status /balance /pause /resume /history (Task 9 + 10)
- ✅ Error handling: 3-strike alert, silent crash prevention (Task 10)
- ✅ Single open position max (Task 8 — risk manager)
- ✅ Pattern store records outcomes for future learning (Task 10 — close saves outcome)

**Type consistency check:**
- `Decision`, `Position`, `SignalSummary`, `Indicators`, `SRLevel` defined in Task 1 and used consistently throughout
- `PatternStore.save_snapshot` / `close_pattern` / `get_similar` signatures match across Task 5 and Task 10
- `CoinbaseClient.place_market_order(side, product_id, size_usd)` signature matches usage in Task 10
- `TelegramHandler.send_trade_opened` / `send_trade_closed` signatures match usage in Task 10
