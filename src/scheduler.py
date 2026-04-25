import logging
import os
import threading
from datetime import datetime, timezone

from apscheduler.schedulers.blocking import BlockingScheduler

from src.config import Config, SIGNAL_INTERVAL_SECONDS, MONITOR_INTERVAL_SECONDS
from src.types import Position, Decision
from src.market_data import fetch_market_snapshot
from src.signal_engine import build_signal_summary
from src.pattern_store import PatternStore
from src.claude_brain import get_decision
from src.coinbase_client import CoinbaseClient
from src.risk_manager import RiskManager
from src.telegram_handler import TelegramHandler

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger(__name__)


class TradingBot:
    def __init__(self, config: Config):
        self.config = config
        self.coinbase = CoinbaseClient(config.coinbase_api_key, config.coinbase_api_secret)
        self.telegram = TelegramHandler(config.telegram_bot_token, config.telegram_chat_id)
        self.pattern_store = PatternStore(config.db_path)
        self.risk = RiskManager(config.max_position_size_pct)
        self._lock = threading.Lock()
        self.open_position: Position | None = None
        self.paused: bool = False
        self._consecutive_errors: int = 0
        self._last_update_id: int = 0

    def _fetch_signal_summary(self):
        snap = fetch_market_snapshot()
        return build_signal_summary(snap)

    def _get_decision(self, summary) -> Decision:
        ind_1h = summary.indicators.get("1h")
        setup = {"rsi_1h": ind_1h.rsi_14 if ind_1h else 50.0}
        patterns = self.pattern_store.get_similar(setup, limit=5)
        return get_decision(
            summary, patterns,
            api_key=self.config.anthropic_api_key,
            model=self.config.claude_model,
        )

    def run_cycle(self) -> None:
        with self._lock:
            if self.paused:
                log.info("Bot is paused — skipping cycle")
                return

        try:
            summary = self._fetch_signal_summary()
            decision = self._get_decision(summary)
            log.info(f"Decision: {decision.action} confidence={decision.confidence:.2f}")

            if decision.action == "HOLD" or decision.confidence < self.config.confidence_threshold:
                with self._lock:
                    self._consecutive_errors = 0
                return

            with self._lock:
                open_pos = self.open_position
            balance = self.coinbase.get_usd_balance()
            ok, reason = self.risk.validate(decision, balance, open_pos)
            if not ok:
                log.warning(f"Trade rejected: {reason}")
                return

            size_usd = balance * decision.position_size_pct / 100
            order_id = self.coinbase.place_market_order(decision.action, "BTC-USD", size_usd)

            ind_1h = summary.indicators.get("1h")
            try:
                rsi_1h = float(ind_1h.rsi_14) if ind_1h else 50.0
            except (TypeError, ValueError):
                rsi_1h = 50.0
            pattern_id = self.pattern_store.save_snapshot(
                {"rsi_1h": rsi_1h},
                decision.action,
                decision.entry_price,
            )

            with self._lock:
                self.open_position = Position(
                    order_id=order_id,
                    action=decision.action,
                    entry_price=decision.entry_price,
                    size_usd=size_usd,
                    stop_loss=decision.stop_loss,
                    take_profit=decision.take_profit,
                    opened_at=datetime.now(tz=timezone.utc),
                    pattern_id=pattern_id,
                )

            self.telegram.send_trade_opened(
                decision.action,
                decision.entry_price,
                size_usd,
                decision.stop_loss,
                decision.take_profit,
                decision.reasoning,
            )
            with self._lock:
                self._consecutive_errors = 0

        except Exception as e:
            with self._lock:
                self._consecutive_errors += 1
                errors = self._consecutive_errors
            log.error(f"Cycle error: {e}")
            if errors >= 3:
                self.telegram.send_error(f"3 consecutive failures: {e}")
                with self._lock:
                    self._consecutive_errors = 0

    def monitor_position(self) -> None:
        with self._lock:
            pos = self.open_position
            if pos is None:
                return
            self.open_position = None  # claim the position atomically
        try:
            price = self.coinbase.get_btc_price()
            hit_sl = (pos.action == "BUY" and price <= pos.stop_loss) or \
                     (pos.action == "SELL" and price >= pos.stop_loss)
            hit_tp = (pos.action == "BUY" and price >= pos.take_profit) or \
                     (pos.action == "SELL" and price <= pos.take_profit)

            if not (hit_sl or hit_tp):
                with self._lock:
                    if self.open_position is None:  # only restore if run_cycle hasn't opened a new position
                        self.open_position = pos
                return

            close_side = "SELL" if pos.action == "BUY" else "BUY"
            self.coinbase.place_market_order(close_side, "BTC-USD", pos.size_usd)

            pnl_pct = ((price - pos.entry_price) / pos.entry_price) * 100
            if pos.action == "SELL":
                pnl_pct = -pnl_pct
            pnl_usd = pos.size_usd * pnl_pct / 100

            if pos.pattern_id is not None:
                self.pattern_store.close_pattern(pos.pattern_id, price)

            self.telegram.send_trade_closed(
                pos.action, pos.entry_price, price, pnl_usd, pnl_pct
            )
            label = "TP" if hit_tp else "SL"
            log.info(f"Position closed at {label}: {pnl_pct:+.2f}%")

        except Exception as e:
            log.error(f"Monitor error: {e}")
            # open_position stays None — operator must reconcile if order was sent

    def handle_telegram_commands(self) -> None:
        try:
            with self._lock:
                offset = self._last_update_id + 1
            updates = self.telegram.get_updates(offset=offset)
            for update in updates:
                with self._lock:
                    self._last_update_id = update["update_id"]
                text = update.get("message", {}).get("text", "")
                cmd = self.telegram.parse_command(text)
                if cmd == "status":
                    with self._lock:
                        pos = self.open_position
                    if pos:
                        price = self.coinbase.get_btc_price()
                        pnl = ((price - pos.entry_price) / pos.entry_price) * 100
                        if pos.action == "SELL":
                            pnl = -pnl
                        self.telegram.send(
                            f"📊 *Open {pos.action}*\n"
                            f"Entry: `${pos.entry_price:,.2f}`\n"
                            f"Current: `${price:,.2f}`\n"
                            f"Unrealised P&L: `{pnl:+.2f}%`"
                        )
                    else:
                        self.telegram.send("📭 No open position.")
                elif cmd == "balance":
                    bal = self.coinbase.get_usd_balance()
                    self.telegram.send(f"💰 Balance: `${bal:,.2f} USD`")
                elif cmd == "pause":
                    with self._lock:
                        self.paused = True
                    self.telegram.send("⏸ Trading paused.")
                elif cmd == "resume":
                    with self._lock:
                        self.paused = False
                    self.telegram.send("▶️ Trading resumed.")
                elif cmd == "history":
                    rows = self.pattern_store.get_similar({}, limit=10)
                    if not rows:
                        self.telegram.send("No trade history yet.")
                    else:
                        lines = [
                            f"{r['action']} entry={r['entry_price']:.0f} "
                            f"outcome={r.get('outcome', 'open')} pnl={r.get('pnl_pct', 0):.1f}%"
                            for r in rows
                        ]
                        self.telegram.send("📋 *Last trades:*\n" + "\n".join(lines))
        except Exception as e:
            log.error(f"Telegram command error: {e}")


def main() -> None:
    os.makedirs("data", exist_ok=True)
    cfg = Config()
    bot = TradingBot(cfg)
    bot.pattern_store.init_db()
    bot.telegram.send("🤖 TradingBot started. Type /status to check.")

    scheduler = BlockingScheduler()
    scheduler.add_job(bot.run_cycle, "interval", seconds=SIGNAL_INTERVAL_SECONDS, id="trade_cycle")
    scheduler.add_job(bot.monitor_position, "interval", seconds=MONITOR_INTERVAL_SECONDS, id="position_monitor")
    scheduler.add_job(bot.handle_telegram_commands, "interval", seconds=10, id="telegram_commands")

    log.info("Scheduler started. Press Ctrl+C to stop.")
    try:
        scheduler.start()
    except (KeyboardInterrupt, SystemExit):
        bot.telegram.send("🛑 TradingBot stopped.")


if __name__ == "__main__":
    main()
