"""Guard rails for LLM-proposed trades.

The Autonomous Trader's design flaw was that the model's reply was parsed and
turned straight into orders. This module re-implements the guard that the
workflow's "Parse Trades" node now applies: a proposed trade is only forwarded
if it uses a verified ticker, avoids the blocked list, and stays within the
minimum, per-trade and cash budget limits.
"""

# Mirrors the "VERIFIED T212 TICKERS" allow-list built by the "Build Ollama
# Prompt" node in Trading212_AI_Autonomous_Trader_v2_CLEAN.json.
VERIFIED_TICKERS = frozenset(
    [
        # Growth stocks
        "PLTR_US_EQ",
        "AMD_US_EQ",
        "SOFI_US_EQ",
        "IONQ_US_EQ",
        "RKLB_US_EQ",
        "HOOD_US_EQ",
        "COIN_US_EQ",
        "AFRM_US_EQ",
        "TSLA_US_EQ",
        "NVDA_US_EQ",
        # ETFs
        "ISFl_EQ",
        "SWLDl_EQ",
        "VFEMl_EQ",
        "VERXl_EQ",
        "EQQQl_EQ",
        "VUAGl_EQ",
    ]
)

# Mirrors the "NEVER use" list in the same prompt.
BLOCKED_TICKERS = frozenset(["VUSAl_EQ", "SCHD", "IAU", "GLD", "QQQ", "IVV"])

MIN_TRADE = 5.0
MAX_PCT_PER_TRADE = 0.4


def _amount(raw):
    value = raw.get("amount")
    if value is None:
        value = raw.get("totalCost", raw.get("value"))
    try:
        return float(value)
    except (TypeError, ValueError):
        return 0.0


def validate_trades(raw_trades, cash, portfolio=None):
    """Validate a list of LLM-proposed trades against the allow-list and rules.

    ``raw_trades`` is a list of dicts using the shapes the LLM may emit
    (``ticker``/``symbol`` and ``amount``/``totalCost``/``value``). ``cash`` is
    the available free cash and ``portfolio`` an optional list of current
    positions (each with a ``ticker``).

    Returns ``(accepted, rejected)``. Rejected entries carry a ``reason``.
    """
    owned = {p.get("ticker") for p in (portfolio or []) if p and p.get("ticker")}
    total_cash = float(cash or 0.0)
    remaining = total_cash
    accepted = []
    rejected = []

    for raw in raw_trades:
        if not isinstance(raw, dict):
            rejected.append({"raw": raw, "reason": "not an object"})
            continue

        ticker = str(raw.get("ticker") or raw.get("symbol") or "").strip()
        amount = _amount(raw)

        if not ticker:
            rejected.append({"ticker": ticker, "reason": "missing ticker"})
        elif ticker in BLOCKED_TICKERS:
            rejected.append({"ticker": ticker, "reason": "blocked ticker"})
        elif ticker not in VERIFIED_TICKERS:
            rejected.append({"ticker": ticker, "reason": "not a verified ticker"})
        elif ticker in owned:
            rejected.append({"ticker": ticker, "reason": "already owned"})
        elif amount < MIN_TRADE:
            rejected.append({"ticker": ticker, "reason": "below minimum"})
        elif amount > total_cash * MAX_PCT_PER_TRADE:
            rejected.append({"ticker": ticker, "reason": "exceeds per-trade cap"})
        elif amount > remaining:
            rejected.append({"ticker": ticker, "reason": "exceeds available cash"})
        else:
            accepted.append({"ticker": ticker, "amount": amount})
            remaining -= amount

    return accepted, rejected
