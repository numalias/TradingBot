import os

# Ensure tests can run without a real .env by providing stub values
os.environ.setdefault("ANTHROPIC_API_KEY", "test-key")
os.environ.setdefault("COINBASE_API_KEY", "test-key")
os.environ.setdefault("COINBASE_API_SECRET", "test-secret")
os.environ.setdefault("TELEGRAM_BOT_TOKEN", "test-token")
os.environ.setdefault("TELEGRAM_CHAT_ID", "12345")
