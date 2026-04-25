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
    call_args = mock_post.call_args
    assert "sendMessage" in call_args[0][0]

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
