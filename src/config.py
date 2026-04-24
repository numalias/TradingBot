import os
from dataclasses import dataclass
from dotenv import load_dotenv

TIMEFRAMES = ["1m", "15m", "1h", "4h"]
CANDLES_PER_TIMEFRAME = 100
SIGNAL_INTERVAL_SECONDS = 300
MONITOR_INTERVAL_SECONDS = 60
ATR_STOP_MULTIPLIER = 1.5
MIN_RR_RATIO = 2.0
CONFIDENCE_THRESHOLD_DEFAULT = 0.70


@dataclass
class Config:
    anthropic_api_key: str = ""
    coinbase_api_key: str = ""
    coinbase_api_secret: str = ""
    telegram_bot_token: str = ""
    telegram_chat_id: str = ""
    confidence_threshold: float = CONFIDENCE_THRESHOLD_DEFAULT
    max_position_size_pct: float = 50.0
    db_path: str = "data/tradingbot.db"
    claude_model: str = "claude-sonnet-4-6"

    def __post_init__(self):
        load_dotenv(override=False)
        if not self.anthropic_api_key:
            self.anthropic_api_key = os.environ.get("ANTHROPIC_API_KEY", "")
        if not self.coinbase_api_key:
            self.coinbase_api_key = os.environ.get("COINBASE_API_KEY", "")
        if not self.coinbase_api_secret:
            self.coinbase_api_secret = os.environ.get("COINBASE_API_SECRET", "")
        if not self.telegram_bot_token:
            self.telegram_bot_token = os.environ.get("TELEGRAM_BOT_TOKEN", "")
        if not self.telegram_chat_id:
            self.telegram_chat_id = os.environ.get("TELEGRAM_CHAT_ID", "")
        if self.confidence_threshold == CONFIDENCE_THRESHOLD_DEFAULT:
            self.confidence_threshold = float(
                os.environ.get("CONFIDENCE_THRESHOLD", str(CONFIDENCE_THRESHOLD_DEFAULT))
            )
        if self.max_position_size_pct == 50.0:
            self.max_position_size_pct = float(
                os.environ.get("MAX_POSITION_SIZE_PCT", "50")
            )
        if self.db_path == "data/tradingbot.db":
            self.db_path = os.environ.get("DB_PATH", "data/tradingbot.db")
        if self.claude_model == "claude-sonnet-4-6":
            self.claude_model = os.environ.get("CLAUDE_MODEL", "claude-sonnet-4-6")

        missing = [
            k for k, v in {
                "ANTHROPIC_API_KEY": self.anthropic_api_key,
                "COINBASE_API_KEY": self.coinbase_api_key,
                "COINBASE_API_SECRET": self.coinbase_api_secret,
                "TELEGRAM_BOT_TOKEN": self.telegram_bot_token,
                "TELEGRAM_CHAT_ID": self.telegram_chat_id,
            }.items()
            if not v
        ]
        if missing:
            raise ValueError(f"Missing required env vars: {', '.join(missing)}")

        # Range validation
        if not 0.0 < self.confidence_threshold <= 1.0:
            raise ValueError("CONFIDENCE_THRESHOLD must be between 0 and 1")
        if not 0.0 < self.max_position_size_pct <= 50.0:
            raise ValueError("MAX_POSITION_SIZE_PCT must be between 0 and 50")
