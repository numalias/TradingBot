import pytest
from unittest.mock import patch, MagicMock
from datetime import datetime, timezone
from src.types import Decision, SignalSummary, MarketSnapshot, TimeframeData, Indicators, SRLevel
from src.claude_brain import build_prompt, parse_decision, get_decision

def _fake_summary():
    snap = MarketSnapshot(
        "BTC/USDT", 60000.0,
        {"1h": TimeframeData("1h", [])},
        datetime.now(tz=timezone.utc)
    )
    ind = {"1h": Indicators("1h", 35.0, 59800.0, 59500.0, 0.1, 0.05, 0.05, 500.0, 1.2)}
    return SignalSummary(snap, ind, [], {"1h": "bullish"}, False, False, None)

def test_build_prompt_contains_key_data():
    summary = _fake_summary()
    prompt = build_prompt(summary, historical_patterns=[])
    assert "60000" in prompt
    assert "RSI" in prompt

def test_parse_decision_valid_json():
    raw = '{"action":"BUY","confidence":0.82,"position_size_pct":30,"entry_price":60000,"stop_loss":59250,"take_profit":61500,"reasoning":"RSI oversold, EMA crossover bullish"}'
    decision = parse_decision(raw)
    assert isinstance(decision, Decision)
    assert decision.action == "BUY"
    assert decision.confidence == 0.82
    assert decision.stop_loss == 59250.0

def test_parse_decision_extracts_json_from_markdown():
    raw = 'Sure:\n```json\n{"action":"HOLD","confidence":0.4,"position_size_pct":0,"entry_price":60000,"stop_loss":59000,"take_profit":62000,"reasoning":"unclear"}\n```'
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

def test_parse_decision_raises_on_invalid_json():
    with pytest.raises(ValueError, match="non-JSON"):
        parse_decision("Sorry, I cannot help with that.")

def test_parse_decision_normalizes_action_case():
    raw = '{"action":"buy","confidence":0.8,"position_size_pct":25,"entry_price":60000,"stop_loss":59000,"take_profit":62000,"reasoning":"test"}'
    decision = parse_decision(raw)
    assert decision.action == "BUY"

def test_parse_decision_raises_on_invalid_action():
    raw = '{"action":"MAYBE","confidence":0.8,"position_size_pct":25,"entry_price":60000,"stop_loss":59000,"take_profit":62000,"reasoning":"test"}'
    with pytest.raises(ValueError, match="Invalid action"):
        parse_decision(raw)
