import pytest
from datetime import datetime, timezone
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
