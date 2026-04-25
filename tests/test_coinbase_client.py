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
    fake = {"success": True, "success_response": {"order_id": "abc-123"}}
    with patch("src.coinbase_client.requests.post", return_value=_mock_response(fake)):
        order_id = client.place_market_order("BUY", "BTC-USD", size_usd=500.0)
    assert order_id == "abc-123"

def test_cancel_order(client):
    fake = {"results": [{"success": True, "order_id": "abc-123"}]}
    with patch("src.coinbase_client.requests.post", return_value=_mock_response(fake)):
        result = client.cancel_order("abc-123")
    assert result is True

def test_place_market_order_raises_on_rejection(client):
    fake = {"success": False, "error_response": {"message": "Insufficient funds"}}
    with patch("src.coinbase_client.requests.post", return_value=_mock_response(fake)):
        with pytest.raises(RuntimeError, match="Insufficient funds"):
            client.place_market_order("BUY", "BTC-USD", 500.0)

def test_get_btc_price_raises_on_empty_pricebooks(client):
    fake = {"pricebooks": []}
    with patch("src.coinbase_client.requests.get", return_value=_mock_response(fake)):
        with pytest.raises(ValueError, match="No ask prices"):
            client.get_btc_price()
