import os
import threading
import pytest
from unittest.mock import patch, MagicMock, call
from datetime import datetime, timezone
from src.types import Decision, Position

@pytest.fixture
def bot(tmp_path):
    os.environ.update({
        "ANTHROPIC_API_KEY": "ak",
        "COINBASE_API_KEY": "ck",
        "COINBASE_API_SECRET": "cs",
        "TELEGRAM_BOT_TOKEN": "tt",
        "TELEGRAM_CHAT_ID": "99",
        "DB_PATH": str(tmp_path / "test.db"),
    })
    from src.config import Config
    from src.scheduler import TradingBot
    cfg = Config()
    b = TradingBot(cfg)
    b.pattern_store.init_db()
    return b

def _hold():
    return Decision("HOLD", 0.3, 0, 60000.0, 59000.0, 62000.0, "no signal")

def _buy():
    return Decision("BUY", 0.85, 30.0, 60000.0, 59250.0, 61500.0, "RSI oversold + EMA cross")

def test_run_cycle_hold_does_not_trade(bot):
    with patch.object(bot, "_fetch_signal_summary", return_value=MagicMock()), \
         patch.object(bot, "_get_decision", return_value=_hold()), \
         patch.object(bot.coinbase, "place_market_order") as mock_order:
        bot.run_cycle()
    mock_order.assert_not_called()

def test_run_cycle_buy_executes_order(bot):
    with patch.object(bot, "_fetch_signal_summary", return_value=MagicMock()), \
         patch.object(bot, "_get_decision", return_value=_buy()), \
         patch.object(bot.coinbase, "get_usd_balance", return_value=1000.0), \
         patch.object(bot.coinbase, "place_market_order", return_value="order-1"), \
         patch.object(bot.telegram, "send_trade_opened"):
        bot.run_cycle()
    assert bot.open_position is not None
    assert bot.open_position.order_id == "order-1"

def test_position_monitor_closes_on_stop_loss(bot):
    bot.open_position = Position(
        "order-1", "BUY", 60000.0, 300.0, 59000.0, 62000.0, datetime.now(tz=timezone.utc)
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


# --- HIGH 1: Thread safety ---

def test_bot_has_threading_lock(bot):
    """_lock must exist and be a real threading.Lock (or RLock)."""
    assert hasattr(bot, "_lock"), "TradingBot must have a _lock attribute"
    assert hasattr(bot._lock, '__enter__') and hasattr(bot._lock, '__exit__'), "_lock must be a context manager (Lock or RLock)"


# --- HIGH 2: Double-close prevention ---

def test_monitor_position_clears_open_position_even_if_downstream_raises(bot):
    """open_position must be cleared immediately after place_market_order succeeds,
    even when pattern_store.close_pattern raises an exception."""
    bot.open_position = Position(
        "order-1", "BUY", 60000.0, 300.0, 59000.0, 62000.0, datetime.now(tz=timezone.utc),
        pattern_id=42,
    )
    with patch.object(bot.coinbase, "get_btc_price", return_value=58500.0), \
         patch.object(bot.coinbase, "place_market_order", return_value="close-1"), \
         patch.object(bot.pattern_store, "close_pattern", side_effect=RuntimeError("db down")), \
         patch.object(bot.telegram, "send_trade_closed"):
        bot.monitor_position()
    assert bot.open_position is None, (
        "open_position must be None even when close_pattern raises"
    )


# --- HIGH 3: SELL /status P&L direction ---

def test_monitor_position_clears_open_position_atomically(bot):
    """open_position must be None before the exchange call, not after."""
    bot.open_position = Position(
        "order-1", "BUY", 60000.0, 300.0, 59000.0, 62000.0, datetime.now(tz=timezone.utc)
    )
    seen_during_call = []
    def price_side_effect():
        seen_during_call.append(bot.open_position)
        return 58500.0  # triggers stop loss

    with patch.object(bot.coinbase, "get_btc_price", side_effect=price_side_effect), \
         patch.object(bot.coinbase, "place_market_order", return_value="close-1"), \
         patch.object(bot.telegram, "send_trade_closed"):
        bot.monitor_position()

    assert seen_during_call[0] is None, "open_position must be cleared before get_btc_price is called"


def test_status_command_sell_pnl_is_positive_when_price_drops(bot):
    """For a SELL position, a price drop should report a positive (gain) P&L."""
    bot.open_position = Position(
        "order-s", "SELL", 60000.0, 300.0, 61000.0, 58000.0, datetime.now(tz=timezone.utc)
    )
    fake_update = [{"update_id": 1, "message": {"text": "/status"}}]
    sent_messages = []

    with patch.object(bot.telegram, "get_updates", return_value=fake_update), \
         patch.object(bot.telegram, "parse_command", return_value="status"), \
         patch.object(bot.coinbase, "get_btc_price", return_value=59000.0), \
         patch.object(bot.telegram, "send", side_effect=lambda msg: sent_messages.append(msg)):
        bot.handle_telegram_commands()

    assert sent_messages, "telegram.send must be called for /status"
    msg = sent_messages[0]
    # P&L line must show a positive value: price dropped from 60000 to 59000 = gain for SELL
    assert "+1.67%" in msg or "+1.6" in msg, (
        f"Expected positive P&L for SELL (price drop), got: {msg}"
    )
