# TradingBot

An autonomous Bitcoin trading bot that uses Claude AI (claude-sonnet-4-6) as its decision-making brain. It pulls multi-timeframe market data via ccxt/Binance, executes trades through the Coinbase Advanced Trade API, and delivers real-time control and notifications over Telegram.

## Requirements

- Python 3.11+
- All dependencies listed in `requirements.txt`

## Setup

### 1. Install dependencies

```bash
pip install -r requirements.txt
```

### 2. Configure environment variables

Copy `.env.example` to `.env`:

```bash
cp .env.example .env
```

Then fill in the following values:

| Variable | How to obtain |
|---|---|
| `ANTHROPIC_API_KEY` | Create a key at [console.anthropic.com](https://console.anthropic.com) |
| `COINBASE_API_KEY` | Coinbase Advanced → API Keys → New API Key (enable **View** + **Trade** permissions) |
| `COINBASE_API_SECRET` | Generated alongside `COINBASE_API_KEY` |
| `TELEGRAM_BOT_TOKEN` | Message [@BotFather](https://t.me/BotFather) and run `/newbot` |
| `TELEGRAM_CHAT_ID` | Send your bot any message, then open `https://api.telegram.org/bot<TOKEN>/getUpdates` and copy the `chat.id` field |

### 3. Optional tuning

- `CONFIDENCE_THRESHOLD` — minimum Claude confidence score to execute a trade (default: `0.70`)
- `MAX_POSITION_SIZE_PCT` — maximum percentage of available balance per trade (default: `50`)

## Run

**Manual (any terminal):**

```bash
python -m src.scheduler
```

**Windows double-click:**

```
start_bot.bat
```

## Windows Auto-Start (Task Scheduler)

Run the following in **PowerShell as Administrator** to launch the bot automatically at logon:

```powershell
$action = New-ScheduledTaskAction -Execute "C:\Users\Numa\Documents\Proyectos\Projects\TradingBot\start_bot.bat"
$trigger = New-ScheduledTaskTrigger -AtLogon
Register-ScheduledTask -TaskName "TradingBot" -Action $action -Trigger $trigger -RunLevel Highest
```

## Telegram Commands

| Command | Description |
|---|---|
| `/status` | Show current bot state and open position |
| `/balance` | Display Coinbase account balance |
| `/pause` | Suspend trading (monitoring continues) |
| `/resume` | Resume trading after a pause |
| `/history` | Show recent trade history |

## Tests

```bash
python -m pytest -v
```

## Architecture

| Module | Responsibility |
|---|---|
| `src/market_data.py` | Fetches OHLCV data via ccxt/Binance across 4 timeframes (1m, 15m, 1h, 4h) |
| `src/signal_engine.py` | Computes RSI, EMA, MACD, ATR, support/resistance levels, and trend direction |
| `src/claude_brain.py` | Sends market context to Claude claude-sonnet-4-6 and parses BUY/SELL/HOLD decisions |
| `src/coinbase_client.py` | Executes orders via Coinbase Advanced Trade REST API with HMAC request signing |
| `src/risk_manager.py` | Validates position size, stop-loss/take-profit direction, and minimum risk/reward ratio |
| `src/telegram_handler.py` | Sends trade alerts and listens for user commands via Telegram Bot API |
| `src/pattern_store.py` | Persists trade history in SQLite for pattern matching and performance review |
| `src/scheduler.py` | APScheduler orchestrator: 5-min analysis cycle, 1-min position monitor, 10s Telegram poll |
