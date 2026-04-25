# TradingBot

> Status: 🟢 Done
> Started: 2026-04-24
> Last session: 2026-04-25 (Tasks 6–11 complete — project ready for live credentials)

## Overview

Autonomous Bitcoin trading bot that uses Claude claude-sonnet-4-6 as its decision brain. Fetches multi-timeframe BTC market data via ccxt/Binance (1m, 15m, 1h, 4h), computes RSI/EMA/MACD/ATR indicators and price action signals, asks Claude for a BUY/SELL/HOLD decision with confidence score, validates risk parameters, executes market orders on Coinbase Advanced Trade, and notifies via Telegram. Trade outcomes are stored in SQLite and fed back to Claude as historical context.

## Stack / Tools

- Python 3.14 on Windows 11
- `ccxt` — Binance OHLCV market data (100 candles × 4 timeframes)
- `ta` — RSI-14, EMA-9/21, MACD, ATR-14 indicators
- `anthropic` SDK — Claude claude-sonnet-4-6 as trading brain
- Coinbase Advanced Trade REST API with HMAC-SHA256 signing
- Telegram Bot API — alerts and `/status /balance /pause /resume /history` commands
- `APScheduler` BlockingScheduler — 5-min trade cycle, 1-min position monitor, 10-s Telegram poll
- SQLite (WAL mode) — pattern store for trade history / similarity search
- `pytest` — 58 tests, TDD throughout

## Goals

- [x] Design architecture and signal logic
- [x] Implement multi-timeframe BTC data fetching (ccxt/Binance)
- [x] Build technical indicator layer (RSI, EMA, MACD, ATR)
- [x] Build price action layer (S/R levels, breakouts, trend detection)
- [x] Implement historical pattern store (SQLite, similarity scoring)
- [x] Wire Claude claude-sonnet-4-6 as decision engine (BUY/SELL/HOLD + confidence)
- [x] Implement Coinbase Advanced Trade client (market orders, balance, price)
- [x] Build risk manager (position size, SL/TP direction, R/R ratio)
- [x] Wire up Telegram notifications and commands
- [x] Build APScheduler orchestrator with thread-safe shared state
- [x] E2E setup — start_bot.bat, README.md, Task Scheduler snippet

## Sessions Log

### 2026-04-25 (Tasks 6–11)

- **Task 6 — claude_brain.py**: `get_decision()` calls Claude claude-sonnet-4-6 with multi-timeframe signal summary + historical patterns; `parse_decision()` extracts JSON from markdown fences, normalises action to uppercase, validates against `{BUY, SELL, HOLD}`
- **Task 7 — coinbase_client.py**: HMAC-SHA256 signed REST client; `place_market_order` checks `data["success"]` and raises RuntimeError on rejection; body sent as raw string (`data=`) so HMAC covers the serialised payload; `get_btc_price` guards empty pricebook with ValueError
- **Task 8 — risk_manager.py**: validates open-position guard → HOLD early-return → balance > 0 → size > 0 → size ≤ max% → SL direction → TP direction → R/R ≥ 1.5 → min trade USD in strict order
- **Task 9 — telegram_handler.py**: `send()` checks `{"ok": true}` after raise_for_status; `get_updates` uses Telegram long-poll timeout=30 + socket timeout=35; `parse_command("")` safe
- **Task 10 — scheduler.py**: TradingBot orchestrator with `threading.Lock` on `open_position`, `paused`, `_consecutive_errors`, `_last_update_id`; monitor_position uses atomic lock-and-claim (clears `open_position` inside the initial lock before any exchange call, restores only if no new position was opened); `/status` SELL P&L sign inverted correctly; 3-consecutive-error Telegram alert
- **Task 11 — E2E**: `start_bot.bat` for double-click launch; `README.md` with full setup/credential/Task Scheduler instructions
- **58/58 tests passing**

### 2026-04-24 (session 4 — Task 5: pattern_store quality fixes)

- Fixed HIGH 1: `init_db` now calls `os.makedirs(parent, exist_ok=True)` before opening the DB
- Fixed HIGH 2: All `sqlite3.connect()` calls pass `check_same_thread=False`; WAL mode via `PRAGMA journal_mode=WAL`
- Fixed MEDIUM: `get_similar` scoring uses symmetric denominator `(|v| + |stored[k]|) / 2 + 1e-9`
- All 23 tests pass; committed `8e7523d`

### 2026-04-24 (session 3 — Task 4: signal engine price action)

- Added `compute_sr_levels()`, `detect_trend()`, `_detect_breakout()`, `build_signal_summary()`
- 9 signal engine tests pass; committed `6ae3bda`

### 2026-04-24 (session 2 — code quality)

- Fixed timezone-naive datetimes → UTC-aware throughout market_data
- Added empty OHLCV guard and ccxt error wrapping as RuntimeError
- Module-level `_exchange` singleton
- All 4 tests pass; committed `d93fe38`

### 2026-04-24 (session 1 — kickoff)

- Brainstormed architecture, decided on Claude + ccxt + Coinbase + Telegram stack
- Chose multi-timeframe (1m–4h) + RSI/EMA/MACD + price action + pattern learning

## Key Decisions

| Decision | Reason | Date |
|----------|--------|------|
| Claude claude-sonnet-4-6 as trading brain | AI reasoning over price action; adapts without rule-tuning | 2026-04-24 |
| Multi-timeframe (1m–4h) | Cover both scalping and swing opportunities | 2026-04-24 |
| ccxt/Binance for data, Coinbase for execution | Binance has deeper history; Coinbase is Numa's actual broker | 2026-04-24 |
| Module-level exchange singleton | Avoid re-creating ccxt exchange (and its rate-limit state) on every call | 2026-04-24 |
| WAL journal mode in PatternStore | Safe concurrent APScheduler reader/writer threads | 2026-04-24 |
| Coinbase body as `data=` (raw string) | HMAC must be computed over the serialised string, not re-serialised by requests | 2026-04-25 |
| Atomic lock-and-claim in monitor_position | Prevents TOCTOU double-close: open_position cleared inside initial lock before exchange call; restored only if no new position was opened concurrently | 2026-04-25 |
| max_tokens=1024 for Claude | 512 was too tight for JSON + reasoning field | 2026-04-25 |
| Validation order in RiskManager | HOLD early-return must precede size checks to allow HOLD with open positions | 2026-04-25 |

## Resources & Links

- Coinbase Advanced Trade API: `https://api.coinbase.com/api/v3/brokerage/`
- Anthropic API: `console.anthropic.com`
- Telegram Bot setup: @BotFather → `/newbot`; chat_id via `getUpdates`

## Next Steps

- [ ] Fill in `.env` with real credentials (Anthropic, Coinbase, Telegram)
- [ ] Run smoke test: `python -m src.scheduler` → confirm Telegram "🤖 TradingBot started"
- [ ] Register Windows Task Scheduler entry (`start_bot.bat` at logon) for auto-start
- [ ] Monitor first live cycles; tune `CONFIDENCE_THRESHOLD` (default 0.70) if needed
- [ ] Consider retry logic for transient ccxt `NetworkError` in market_data
- [ ] Add Binance testnet integration test (optional)
