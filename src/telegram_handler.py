import requests

TELEGRAM_API = "https://api.telegram.org/bot{token}/{method}"
COMMANDS = {"status", "balance", "pause", "resume", "history"}


class TelegramHandler:
    def __init__(self, bot_token: str, chat_id: str):
        self.bot_token = bot_token
        self.chat_id = chat_id

    def _url(self, method: str) -> str:
        return TELEGRAM_API.format(token=self.bot_token, method=method)

    def send(self, text: str) -> None:
        resp = requests.post(
            self._url("sendMessage"),
            json={"chat_id": self.chat_id, "text": text, "parse_mode": "Markdown"},
        )
        resp.raise_for_status()
        data = resp.json()
        if not data.get("ok"):
            raise RuntimeError(f"Telegram error: {data.get('description', data)}")

    def send_trade_opened(
        self,
        action: str,
        price: float,
        size_usd: float,
        stop_loss: float,
        take_profit: float,
        reasoning: str,
    ) -> None:
        emoji = "🟢" if action == "BUY" else "🔴"
        self.send(
            f"{emoji} *{action} OPENED*\n"
            f"Price: `${price:,.2f}`\n"
            f"Size: `${size_usd:.2f}`\n"
            f"Stop-Loss: `${stop_loss:.2f}`\n"
            f"Take-Profit: `${take_profit:.2f}`\n"
            f"Reason: {reasoning}"
        )

    def send_trade_closed(
        self,
        action: str,
        entry: float,
        exit_price: float,
        pnl_usd: float,
        pnl_pct: float,
    ) -> None:
        emoji = "✅" if pnl_usd >= 0 else "❌"
        self.send(
            f"{emoji} *{action} CLOSED*\n"
            f"Entry: `${entry:,.2f}` → Exit: `${exit_price:,.2f}`\n"
            f"P&L: `${pnl_usd:+.2f}` ({pnl_pct:+.2f}%)"
        )

    def send_error(self, message: str) -> None:
        self.send(f"⚠️ *ERROR*\n{message}")

    def get_updates(self, offset: int = 0) -> list[dict]:
        resp = requests.get(
            self._url("getUpdates"),
            params={"offset": offset, "timeout": 30},
            timeout=35,
        )
        resp.raise_for_status()
        data = resp.json()
        if not data.get("ok"):
            raise RuntimeError(f"Telegram getUpdates error: {data.get('description', data)}")
        return data.get("result", [])

    def parse_command(self, text: str) -> str | None:
        parts = text.strip().lstrip("/").split()
        if not parts:
            return None
        cmd = parts[0].lower()
        return cmd if cmd in COMMANDS else None
