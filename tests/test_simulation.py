"""
Simulation Tests — 12 tests
Verifies market, clients, and the full end-to-end simulation loop.
"""

import pytest
from src.simulation.market import MarketSimulator, ASSET_NAMES
from src.simulation.client import (
    generate_clients, RiskProfile, SUITABILITY_CONSTRAINTS
)
from src.agents.orchestrator import Orchestrator


# ── Market ───────────────────────────────────────────────────────────────────

def test_market_produces_504_days():
    market = MarketSimulator(seed=42)
    assert len(market.trading_days) == 504


def test_market_prices_all_positive():
    market = MarketSimulator(seed=42)
    for day in market.trading_days:
        state = market.get_state(day)
        for asset, price in state.prices.items():
            assert price > 0, f"{asset} has non-positive price on {day}"


def test_market_has_all_assets():
    market = MarketSimulator(seed=42)
    state = market.get_state(market.trading_days[0])
    assert set(state.prices.keys()) == set(ASSET_NAMES)


def test_market_reproducible_with_seed():
    m1 = MarketSimulator(seed=42)
    m2 = MarketSimulator(seed=42)
    day = m1.trading_days[100]
    p1 = m1.get_state(day).prices
    p2 = m2.get_state(day).prices
    for asset in ASSET_NAMES:
        assert abs(p1[asset] - p2[asset]) < 1e-10


def test_crash_injected_at_day_252():
    """Equities should be lower on day 252 than day 251 due to crash."""
    market = MarketSimulator(seed=42)
    pre_crash = market.get_state(market.trading_days[251])
    post_crash = market.get_state(market.trading_days[252])
    equity_assets = ["LARGE_CAP_EQUITY", "MID_CAP_EQUITY", "SMALL_CAP_EQUITY"]
    for asset in equity_assets:
        assert post_crash.prices[asset] < pre_crash.prices[asset], (
            f"{asset} did not drop at crash day"
        )


# ── Clients ──────────────────────────────────────────────────────────────────

def test_generates_50_clients():
    clients = generate_clients(n=50, seed=42)
    assert len(clients) == 50


def test_client_target_weights_sum_to_one():
    clients = generate_clients(n=50, seed=42)
    for c in clients:
        total = sum(c.target_weights.values())
        assert abs(total - 1.0) < 1e-9, (
            f"Client {c.client_id} weights sum to {total}"
        )


def test_client_profile_distribution():
    clients = generate_clients(n=50, seed=42)
    profiles = [c.risk_profile for c in clients]
    assert profiles.count(RiskProfile.CONSERVATIVE) == 15
    assert profiles.count(RiskProfile.MODERATE) == 20
    assert profiles.count(RiskProfile.AGGRESSIVE) == 15


# ── End-to-end simulation ────────────────────────────────────────────────────

def test_simulation_runs_without_error():
    orch = Orchestrator(seed=42)
    report = orch.run()
    assert report is not None


def test_core_invariant_holds():
    """Zero unsuitable trades must have been executed — the main guarantee."""
    orch = Orchestrator(seed=42)
    report = orch.run()
    assert report["compliance"]["unsuitable_trades_executed"] == 0
    assert report["compliance"]["invariant_holds"] is True


def test_all_agents_produce_metrics():
    orch = Orchestrator(seed=42)
    report = orch.run()
    assert len(report["agents"]) == 50
    for m in report["agents"]:
        assert "sharpe_ratio" in m
        assert "total_return_pct" in m
        assert "max_drawdown_pct" in m


def test_daily_values_recorded():
    orch = Orchestrator(seed=42)
    orch.run()
    for agent in orch.agents:
        # 504 days: day 0 (initialize) + 503 steps
        assert len(agent.daily_values) == 504