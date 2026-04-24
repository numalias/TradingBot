import os
from dataclasses import dataclass
from dotenv import load_dotenv

load_dotenv()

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

    def __post_init__(self):
        self.anthropic_api_key = os.environ.get("ANTHROPIC_API_KEY", "")
        self.coinbase_api_key = os.environ.get("COINBASE_API_KEY", "")
        self.coinbase_api_secret = os.environ.get("COINBASE_API_SECRET", "")
        self.telegram_bot_token = os.environ.get("TELEGRAM_BOT_TOKEN", "")
        self.telegram_chat_id = os.environ.get("TELEGRAM_CHAT_ID", "")
        self.confidence_threshold = float(
            os.environ.get("CONFIDENCE_THRESHOLD", str(CONFIDENCE_THRESHOLD_DEFAULT))
        )
        self.max_position_size_pct = float(
            os.environ.get("MAX_POSITION_SIZE_PCT", "50")
        )
        self.db_path = os.environ.get("DB_PATH", "data/tradingbot.db")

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
