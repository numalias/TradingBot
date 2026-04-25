import pytest
from datetime import datetime, timezone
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
    open_pos = Position("id1", "BUY", 59000.0, 300.0, 58000.0, 61000.0, datetime.now(tz=timezone.utc))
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

def test_hold_with_oversized_position_passes(rm):
    """HOLD should skip trade-level validation."""
    ok, reason = rm.validate(_decision(action="HOLD", size_pct=60.0), 1000.0, None)
    assert ok

def test_rejects_negative_balance(rm):
    ok, reason = rm.validate(_decision(), balance_usd=-100.0, open_position=None)
    assert not ok
    assert "balance" in reason.lower()

def test_rejects_buy_tp_below_entry(rm):
    ok, reason = rm.validate(_decision(tp=59000.0), 1000.0, None)
    assert not ok
    assert "take_profit" in reason.lower()
