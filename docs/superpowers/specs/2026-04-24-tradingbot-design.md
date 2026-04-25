# TradingBot Design Spec
Date: 2026-04-24

## Overview

Autonomous Bitcoin trading agent. Runs on a 5-minute loop, reads market data from TradingView MCP, reasons with Claude API, executes trades on Coinbase Advanced, and communicates via Telegram.

## Stack

- **Data:** TradingView MCP (OHLCV + indicators)
- **Brain:** Claude API (claude-sonnet-4-6)
- **Execution:** Coinbase Advanced Trade REST API
- **Notifications/UI:** Telegram MCP (already configured)
- **Storage:** SQLite (positions, trade history, pattern store)
- **Runtime:** Python, runs on local Windows machine

## Timeframes

- Short: 1m, 15m (scalping/day trading)
- Medium: 1h, 4h (swing trading)
- All four pulled each cycle for multi-timeframe confluence

## Signal Layer

**Technical indicators (signal_engine.py):**
- RSI: oversold (<30) / overbought (>70) on 1h/4h
- EMA crossover: 9/21 EMA cross on 15m/1h
- MACD: histogram crossover + divergence
- ATR: used for dynamic stop-loss sizing
- Volume: spike detection for breakout confirmation

**Price action:**
- Support/resistance levels (swing highs/lows over last 50 candles)
- Breakout detection (close above/below S/R with volume)
- Trend direction per timeframe (higher highs/lows)

## Claude Brain

Receives structured JSON snapshot:
- Current price + OHLCV for each timeframe
- Computed indicator values
- Active S/R levels
- Open position (if any)
- Last 5 similar historical setups + their outcomes (from pattern_store)

Outputs structured JSON decision:
```json
{
  "action": "BUY | SELL | HOLD",
  "confidence": 0.0–1.0,
  "position_size_pct": 0–50,
  "entry_price": float,
  "stop_loss": float,
  "take_profit": float,
  "reasoning": "string"
}
```

Threshold: only execute if confidence >= 0.70.

## Risk Management

- Max position size: 50% of available capital
- Stop-loss: ATR-based (1.5× ATR from entry)
- Take-profit: 2:1 R/R minimum
- Max 1 open position at a time (MVP)
- Position monitor loop: every 1 minute, checks SL/TP hits

## Execution

Coinbase Advanced Trade API:
- Spot BTC-USD market/limit orders
- API key stored in `.env`
- Handles: place order, get open orders, cancel order, get balance

## Telegram Interface

**Outbound (bot → you):**
- Trade opened: action, price, size, SL/TP, reasoning
- Trade closed: outcome, P&L
- Error alerts

**Inbound commands (you → bot):**
- `/status` — open positions + unrealised P&L
- `/balance` — current portfolio balance
- `/pause` / `/resume` — halt/resume trading
- `/history` — last 10 trades

## Components

| File | Responsibility |
|------|---------------|
| `scheduler.py` | Main loop, orchestrates 5-min cycle + 1-min position monitor |
| `market_data.py` | TradingView MCP wrapper — fetches OHLCV + indicators |
| `signal_engine.py` | Computes RSI, EMA, MACD, ATR, S/R levels |
| `pattern_store.py` | SQLite store: saves snapshots + outcomes, queries similar setups |
| `claude_brain.py` | Calls Claude API, builds prompt, parses decision |
| `coinbase_client.py` | Coinbase Advanced REST API wrapper |
| `risk_manager.py` | Validates trade size, SL/TP, exposure limits |
| `telegram_handler.py` | Sends notifications, listens for commands |
| `config.py` | Loads `.env`, constants (thresholds, timeframes) |

## Data Flow

1. Scheduler triggers (every 5 min)
2. `market_data.py` fetches BTC data for 1m/15m/1h/4h via TradingView MCP
3. `signal_engine.py` computes all indicators + S/R levels
4. `pattern_store.py` returns top 5 similar historical setups
5. `claude_brain.py` assembles context → calls Claude API → gets decision
6. If action != HOLD and confidence >= 0.70:
   - `risk_manager.py` validates trade
   - `coinbase_client.py` executes order
   - `pattern_store.py` saves snapshot for future learning
   - `telegram_handler.py` sends trade alert
7. Position monitor (every 1 min): checks SL/TP, closes if hit, sends Telegram update

## Error Handling

- TradingView MCP failure: skip cycle, log, Telegram alert after 3 consecutive failures
- Coinbase API error: do not retry automatically, send Telegram alert, keep position as-is
- Claude API error: skip cycle, log
- All errors caught at scheduler level — bot never crashes silently

## MVP Scope (Phase 1)

- Single BTC-USD pair
- 1 open position max
- Spot trading only (no leverage/futures)
- Local execution (no server needed)
