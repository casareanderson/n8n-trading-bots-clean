import json
import pathlib

import trade_guard


def _rejected_tickers(rejected):
    return [r.get("ticker") for r in rejected]


def test_accepts_verified_ticker():
    accepted, rejected = trade_guard.validate_trades(
        [{"ticker": "PLTR_US_EQ", "amount": 20.0}], cash=100.0
    )
    assert accepted == [{"ticker": "PLTR_US_EQ", "amount": 20.0}]
    assert rejected == []


def test_rejects_unverified_ticker_old_suffix_would_have_passed():
    accepted, rejected = trade_guard.validate_trades(
        [{"ticker": "FOOBAR_US_EQ", "amount": 20.0}], cash=100.0
    )
    assert accepted == []
    assert _rejected_tickers(rejected) == ["FOOBAR_US_EQ"]


def test_rejects_blocked_ticker():
    accepted, rejected = trade_guard.validate_trades(
        [{"ticker": "VUSAl_EQ", "amount": 20.0}], cash=100.0
    )
    assert accepted == []
    assert "VUSAl_EQ" in _rejected_tickers(rejected)


def test_rejects_below_minimum():
    accepted, rejected = trade_guard.validate_trades(
        [{"ticker": "ISFl_EQ", "amount": 1.50}], cash=100.0
    )
    assert accepted == []
    assert "below minimum" in rejected[0]["reason"]


def test_rejects_above_per_trade_cap():
    accepted, rejected = trade_guard.validate_trades(
        [{"ticker": "ISFl_EQ", "amount": 50.0}], cash=100.0
    )
    assert accepted == []
    assert "per-trade cap" in rejected[0]["reason"]


def test_rejects_total_above_cash():
    accepted, rejected = trade_guard.validate_trades(
        [
            {"ticker": "PLTR_US_EQ", "amount": 40.0},
            {"ticker": "AMD_US_EQ", "amount": 40.0},
            {"ticker": "NVDA_US_EQ", "amount": 40.0},
        ],
        cash=100.0,
    )
    assert [t["ticker"] for t in accepted] == ["PLTR_US_EQ", "AMD_US_EQ"]
    assert rejected[0]["reason"] == "exceeds available cash"


def test_rejects_already_owned_ticker():
    accepted, rejected = trade_guard.validate_trades(
        [{"ticker": "PLTR_US_EQ", "amount": 20.0}],
        cash=100.0,
        portfolio=[{"ticker": "PLTR_US_EQ"}],
    )
    assert accepted == []
    assert "already owned" in rejected[0]["reason"]


def test_symbol_and_totalcost_aliases():
    accepted, rejected = trade_guard.validate_trades(
        [{"symbol": "VUAGl_EQ", "totalCost": 10.0}], cash=100.0
    )
    assert accepted == [{"ticker": "VUAGl_EQ", "amount": 10.0}]
    assert rejected == []


def test_workflow_parse_trades_embeds_the_guard():
    path = pathlib.Path(__file__).parent / "Trading212_AI_Autonomous_Trader_v2_CLEAN.json"
    data = json.loads(path.read_text())
    node = next(n for n in data["nodes"] if n["name"] == "Parse Trades")
    code = node["parameters"]["jsCode"]

    assert "VERIFIED_TICKERS" in code
    assert "BLOCKED_TICKERS" in code
    for ticker in trade_guard.VERIFIED_TICKERS:
        assert ticker in code
    for ticker in trade_guard.BLOCKED_TICKERS:
        assert ticker in code
    assert "MIN_TRADE" in code
    assert "MAX_PCT_PER_TRADE" in code
    assert ".includes(t.ticker)" in code
