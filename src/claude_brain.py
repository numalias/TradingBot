import json
import re
import anthropic
from src.types import SignalSummary, Decision

SYSTEM_PROMPT = """You are an expert Bitcoin trading analyst. You analyze market data and output a structured trading decision.

Rules:
- Only output a single JSON object — no extra text before or after
- action must be exactly "BUY", "SELL", or "HOLD"
- confidence is 0.0 to 1.0 (only recommend BUY/SELL when confidence >= 0.70)
- position_size_pct is 0 to 50 (% of available capital)
- stop_loss and take_profit must always be set, even for HOLD
- reasoning must explain the key signals that drove the decision"""


def build_prompt(summary: SignalSummary, historical_patterns: list[dict]) -> str:
    ind_lines = []
    for tf, ind in summary.indicators.items():
        ind_lines.append(
            f"  {tf}: RSI={ind.rsi_14:.1f}, EMA9={ind.ema_9:.0f}, EMA21={ind.ema_21:.0f}, "
            f"MACD_hist={ind.macd_histogram:.4f}, ATR={ind.atr_14:.0f}, VolRatio={ind.volume_ratio:.2f}"
        )

    sr_lines = [
        f"  {lvl.level_type.upper()} @ {lvl.price:.0f} (strength={lvl.strength})"
        for lvl in sorted(summary.sr_levels, key=lambda x: x.price)
    ]

    trend_lines = [f"  {tf}: {direction}" for tf, direction in summary.trend.items()]

    hist_lines = []
    for p in historical_patterns:
        hist_lines.append(
            f"  [{p.get('action')}] entry={p.get('entry_price')} "
            f"outcome={p.get('outcome')} pnl={p.get('pnl_pct', 0):.1f}%"
        )

    atr_1h = summary.indicators.get("1h")
    suggested_sl = (
        f"{summary.snapshot.current_price - 1.5 * atr_1h.atr_14:.0f}"
        if atr_1h else "N/A"
    )
    suggested_tp = (
        f"{summary.snapshot.current_price + 3.0 * atr_1h.atr_14:.0f}"
        if atr_1h else "N/A"
    )

    return f"""Current BTC price: {summary.snapshot.current_price:.2f} USDT
Timestamp: {summary.snapshot.timestamp.isoformat()}
Volume spike: {summary.volume_spike}
Breakout: {summary.breakout} ({summary.breakout_direction})

Indicators by timeframe:
{chr(10).join(ind_lines)}

Trend by timeframe:
{chr(10).join(trend_lines)}

Support/Resistance levels:
{chr(10).join(sr_lines) if sr_lines else "  None identified"}

Suggested SL (1.5× ATR): {suggested_sl}
Suggested TP (3× ATR): {suggested_tp}

Recent similar historical setups:
{chr(10).join(hist_lines) if hist_lines else "  No history yet"}

Respond with a single JSON object:
{{"action":"BUY|SELL|HOLD","confidence":0.0,"position_size_pct":0,"entry_price":0,"stop_loss":0,"take_profit":0,"reasoning":"..."}}"""


def parse_decision(raw: str) -> Decision:
    # Try to extract JSON from markdown code block
    match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", raw, re.DOTALL)
    if match:
        raw = match.group(1)
    else:
        # Find the first { ... } block
        match = re.search(r"\{.*\}", raw, re.DOTALL)
        if match:
            raw = match.group(0)

    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise ValueError(f"Claude returned non-JSON output: {raw!r}") from exc

    VALID_ACTIONS = {"BUY", "SELL", "HOLD"}
    action = data["action"].strip().upper()
    if action not in VALID_ACTIONS:
        raise ValueError(f"Invalid action from Claude: {data['action']!r}")

    return Decision(
        action=action,
        confidence=float(data["confidence"]),
        position_size_pct=float(data["position_size_pct"]),
        entry_price=float(data["entry_price"]),
        stop_loss=float(data["stop_loss"]),
        take_profit=float(data["take_profit"]),
        reasoning=data["reasoning"],
    )


def get_decision(
    summary: SignalSummary,
    historical_patterns: list[dict],
    api_key: str,
    model: str = "claude-sonnet-4-6",
) -> Decision:
    client = anthropic.Anthropic(api_key=api_key)
    prompt = build_prompt(summary, historical_patterns)

    response = client.messages.create(
        model=model,
        max_tokens=1024,
        system=SYSTEM_PROMPT,
        messages=[{"role": "user", "content": prompt}],
    )
    return parse_decision(response.content[0].text)
