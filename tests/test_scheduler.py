import os
import pytest
from unittest.mock import patch, MagicMock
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
