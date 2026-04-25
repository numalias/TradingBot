from src.types import Decision, Position


class RiskManager:
    def __init__(
        self,
        max_position_size_pct: float = 50.0,
        min_rr_ratio: float = 2.0,
        min_trade_usd: float = 10.0,
    ):
        self.max_position_size_pct = max_position_size_pct
        self.min_rr_ratio = min_rr_ratio
        self.min_trade_usd = min_trade_usd

    def validate(
        self,
        decision: Decision,
        balance_usd: float,
        open_position: Position | None,
    ) -> tuple[bool, str]:
        if open_position is not None:
            return False, "Already have an open position — max 1 at a time"

        if decision.action == "HOLD":
            return True, ""

        if balance_usd <= 0:
            return False, f"Invalid balance ${balance_usd:.2f}"

        if decision.position_size_pct <= 0:
            return False, "Position size must be greater than 0%"

        if decision.position_size_pct > self.max_position_size_pct:
            return False, f"Position size {decision.position_size_pct}% exceeds max {self.max_position_size_pct}%"

        entry = decision.entry_price
        sl = decision.stop_loss
        tp = decision.take_profit

        if decision.action == "BUY":
            if sl >= entry:
                return False, "BUY stop_loss must be below entry price"
            sl_distance = entry - sl
            if tp <= entry:
                return False, "BUY take_profit must be above entry price"
            tp_distance = tp - entry
        elif decision.action == "SELL":
            if sl <= entry:
                return False, "SELL stop_loss must be above entry price"
            sl_distance = sl - entry
            if tp >= entry:
                return False, "SELL take_profit must be below entry price"
            tp_distance = entry - tp
        else:
            return False, f"Unknown action: {decision.action}"

        rr = tp_distance / sl_distance
        if rr < self.min_rr_ratio:
            return False, f"R/R ratio {rr:.2f} is below minimum {self.min_rr_ratio}"

        trade_usd = balance_usd * decision.position_size_pct / 100
        if trade_usd < self.min_trade_usd:
            return False, f"Trade size ${trade_usd:.2f} is too small (min ${self.min_trade_usd:.0f})"

        return True, ""
