import os
import pytest
from unittest.mock import patch
from src.config import Config

VALID_ENV = {
    "ANTHROPIC_API_KEY": "ak",
    "COINBASE_API_KEY": "ck",
    "COINBASE_API_SECRET": "cs",
    "TELEGRAM_BOT_TOKEN": "tt",
    "TELEGRAM_CHAT_ID": "99",
}


def test_config_loads_env_vars():
    with patch.dict(os.environ, VALID_ENV, clear=True):
        cfg = Config()
        assert cfg.anthropic_api_key == "ak"
        assert cfg.coinbase_api_key == "ck"
        assert cfg.confidence_threshold == 0.70
        assert cfg.max_position_size_pct == 50.0


def test_config_raises_on_missing_vars():
    with patch.dict(os.environ, {}, clear=True):
        with pytest.raises(ValueError, match="ANTHROPIC_API_KEY"):
            Config()


def test_config_constructor_args_take_precedence():
    with patch.dict(os.environ, VALID_ENV, clear=True):
        cfg = Config(anthropic_api_key="override")
        assert cfg.anthropic_api_key == "override"


def test_config_range_validation_confidence():
    env = {**VALID_ENV, "CONFIDENCE_THRESHOLD": "1.5"}
    with patch.dict(os.environ, env, clear=True):
        with pytest.raises(ValueError, match="CONFIDENCE_THRESHOLD"):
            Config()


def test_config_range_validation_position_size():
    env = {**VALID_ENV, "MAX_POSITION_SIZE_PCT": "75"}
    with patch.dict(os.environ, env, clear=True):
        with pytest.raises(ValueError, match="MAX_POSITION_SIZE_PCT"):
            Config()
