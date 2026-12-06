import json
from pathlib import Path

ROOT = Path(__file__).parent


def load(name):
    return json.loads((ROOT / name).read_text())


def upstream_sources(workflow):
    sources = {}
    for src, outputs in workflow.get("connections", {}).items():
        for branch in outputs.get("main", []):
            for dest in branch:
                sources.setdefault(dest["node"], set()).add(src)
    return sources


def test_autonomous_trader_notify_trades_has_input():
    wf = load("Trading212_AI_Autonomous_Trader_v2_CLEAN.json")
    sources = upstream_sources(wf)
    assert "Discord: Notify Trades" in sources
    assert "Parse Trades" in sources["Discord: Notify Trades"]


def test_swing_bot_unsloth_nodes_connected():
    wf = load("Swing_Bot_v2___T212_Demo___20_day_target__CLEAN.json")
    sources = upstream_sources(wf)
    assert "Unsloth Setup" in sources
    assert "Nightly Unsloth Fine-tune" in sources["Unsloth Setup"]
