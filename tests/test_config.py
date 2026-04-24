import os, pytest
from unittest.mock import patch

VALID_ENV = {
    "ANTHROPIC_API_KEY": "ak",
    "COINBASE_API_KEY": "ck",
    "COINBASE_API_SECRET": "cs",
    "TELEGRAM_BOT_TOKEN": "tt",
    "TELEGRAM_CHAT_ID": "99",
}

def test_config_loads_env_vars():
    with patch.dict(os.environ, VALID_ENV, clear=True):
        import importlib, sys
        sys.modules.pop('src.config', None)
        from src.config import Config
        cfg = Config()
        assert cfg.anthropic_api_key == "ak"
        assert cfg.coinbase_api_key == "ck"
        assert cfg.confidence_threshold == 0.70
        assert cfg.max_position_size_pct == 50.0

def test_config_raises_on_missing_vars():
    with patch.dict(os.environ, {}, clear=True):
        import importlib, sys
        sys.modules.pop('src.config', None)
        from src.config import Config
        with pytest.raises(ValueError, match="ANTHROPIC_API_KEY"):
            Config()
