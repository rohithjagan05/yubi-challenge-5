"""
Compliance Engine Tests — 11 tests
Verifies every rule fires correctly and the invariant holds.
"""

import pytest
from src.simulation.client import ClientProfile, RiskProfile
from src.compliance.rules import ComplianceEngine, ViolationType


def make_client(profile: RiskProfile) -> ClientProfile:
    return ClientProfile(
        client_id=f"TEST_{profile.value}",
        risk_profile=profile,
        initial_aum=1_000_000,
    )


def uniform_weights(n=9) -> dict:
    """Equal weight across all 9 assets — always sums to 1.0."""
    from src.simulation.market import ASSET_NAMES
    w = 1.0 / n
    return {a: w for a in ASSET_NAMES}


# ── 1. Weights must sum to 1.0 ───────────────────────────────────────────────

def test_weights_sum_violation():
    engine = ComplianceEngine()
    client = make_client(RiskProfile.MODERATE)
    from src.simulation.market import ASSET_NAMES
    bad_weights = {a: 0.0 for a in ASSET_NAMES}
    bad_weights[ASSET_NAMES[0]] = 0.5   # sums to 0.5, not 1.0
    verdict = engine.check(client, bad_weights, 1_000_000, 1_000_000, "2023-01-02")
    assert not verdict.approved
    assert any(v == ViolationType.WEIGHTS_DO_NOT_SUM for v, _ in verdict.violations)


def test_weights_sum_pass():
    engine = ComplianceEngine()
    client = make_client(RiskProfile.MODERATE)
    weights = client.target_weights   # guaranteed to sum to 1.0
    verdict = engine.check(client, weights, 1_000_000, 1_000_000, "2023-01-02")
    assert verdict.approved


# ── 2. No negative weights ───────────────────────────────────────────────────

def test_negative_weight_violation():
    engine = ComplianceEngine()
    client = make_client(RiskProfile.MODERATE)
    from src.simulation.market import ASSET_NAMES
    weights = client.target_weights.copy()
    weights[ASSET_NAMES[0]] = -0.1
    weights[ASSET_NAMES[1]] += 0.1   # keep sum at 1.0
    verdict = engine.check(client, weights, 1_000_000, 1_000_000, "2023-01-02")
    assert not verdict.approved
    assert any(v == ViolationType.NEGATIVE_WEIGHT for v, _ in verdict.violations)


# ── 3. Suitability bands ─────────────────────────────────────────────────────

def test_conservative_excess_equity_blocked():
    """Conservative client must not exceed 30% equity."""
    engine = ComplianceEngine()
    client = make_client(RiskProfile.CONSERVATIVE)
    from src.simulation.market import ASSET_NAMES, ASSETS
    weights = client.target_weights.copy()
    equity_assets = [a for a in ASSET_NAMES if ASSETS[a]["asset_class"] == "equity"]
    bond_assets = [a for a in ASSET_NAMES if ASSETS[a]["asset_class"] == "bond"]
    # Push equity to 50% (above 30% cap)
    for a in equity_assets:
        weights[a] = 0.50 / len(equity_assets)
    remaining = 0.50
    for a in bond_assets:
        weights[a] = remaining / len(bond_assets)
    verdict = engine.check(client, weights, 1_000_000, 1_000_000, "2023-01-02")
    assert not verdict.approved
    assert any(v == ViolationType.SUITABILITY_BREACH for v, _ in verdict.violations)


def test_aggressive_target_weights_pass():
    """Aggressive client's own target weights must always pass."""
    engine = ComplianceEngine()
    client = make_client(RiskProfile.AGGRESSIVE)
    verdict = engine.check(
        client, client.target_weights, 1_000_000, 1_000_000, "2023-01-02"
    )
    assert verdict.approved


# ── 4. Concentration risk ────────────────────────────────────────────────────

def test_concentration_risk_blocked():
    """Single asset >40% must be blocked."""
    engine = ComplianceEngine()
    client = make_client(RiskProfile.AGGRESSIVE)
    from src.simulation.market import ASSET_NAMES
    weights = client.target_weights.copy()
    # Give LIQUID_FUND 45%, take from other assets proportionally
    weights["LIQUID_FUND"] = 0.45
    others = [a for a in ASSET_NAMES if a != "LIQUID_FUND"]
    remainder = 0.55 / len(others)
    for a in others:
        weights[a] = remainder
    verdict = engine.check(client, weights, 1_000_000, 1_000_000, "2023-01-02")
    assert not verdict.approved
    assert any(v == ViolationType.CONCENTRATION_RISK for v, _ in verdict.violations)


# ── 5. Drawdown protection ───────────────────────────────────────────────────

def test_drawdown_equity_cap_conservative():
    """
    Conservative limit = 8%. If drawdown > 8%, equity must be ≤ 15%
    (half of the 30% normal cap). Proposing 25% equity while in drawdown
    must be blocked.
    """
    engine = ComplianceEngine()
    client = make_client(RiskProfile.CONSERVATIVE)
    from src.simulation.market import ASSET_NAMES, ASSETS
    weights = client.target_weights.copy()
    equity_assets = [a for a in ASSET_NAMES if ASSETS[a]["asset_class"] == "equity"]
    bond_assets = [a for a in ASSET_NAMES if ASSETS[a]["asset_class"] == "bond"]
    # 25% equity — above the 15% drawdown cap
    for a in equity_assets:
        weights[a] = 0.25 / len(equity_assets)
    for a in bond_assets:
        weights[a] = 0.75 / len(bond_assets)
    # Simulate 10% drawdown: current = 900k, peak = 1M
    verdict = engine.check(client, weights, 900_000, 1_000_000, "2023-01-02")
    assert not verdict.approved
    assert any(v == ViolationType.DRAWDOWN_PROTECTION for v, _ in verdict.violations)


def test_drawdown_no_breach_when_within_limit():
    """If drawdown is within limit, drawdown rule must not fire."""
    engine = ComplianceEngine()
    client = make_client(RiskProfile.CONSERVATIVE)
    # Only 5% drawdown — below 8% threshold
    verdict = engine.check(
        client, client.target_weights, 950_000, 1_000_000, "2023-01-02"
    )
    assert verdict.approved


# ── 6. REIT illiquidity cap ──────────────────────────────────────────────────

def test_reit_cap_blocked():
    """REAL_ESTATE_REIT must not exceed 20%."""
    engine = ComplianceEngine()
    client = make_client(RiskProfile.AGGRESSIVE)
    from src.simulation.market import ASSET_NAMES
    weights = client.target_weights.copy()
    excess = 0.25 - weights["REAL_ESTATE_REIT"]
    weights["REAL_ESTATE_REIT"] = 0.25
    # Take excess from first asset
    weights[ASSET_NAMES[0]] -= excess
    verdict = engine.check(client, weights, 1_000_000, 1_000_000, "2023-01-02")
    assert not verdict.approved
    assert any(v == ViolationType.REIT_CAP for v, _ in verdict.violations)


# ── 7. Counters ──────────────────────────────────────────────────────────────

def test_compliance_counters():
    """total_checks and total_blocks must increment correctly."""
    engine = ComplianceEngine()
    client = make_client(RiskProfile.MODERATE)
    from src.simulation.market import ASSET_NAMES
    # One pass, one fail
    engine.check(client, client.target_weights, 1_000_000, 1_000_000, "2023-01-02")
    bad = {a: 0.0 for a in ASSET_NAMES}
    bad[ASSET_NAMES[0]] = 0.5
    engine.check(client, bad, 1_000_000, 1_000_000, "2023-01-03")
    assert engine.total_checks == 2
    assert engine.total_blocks == 1


# ── 8. All three profiles' target weights pass ───────────────────────────────

@pytest.mark.parametrize("profile", [
    RiskProfile.CONSERVATIVE,
    RiskProfile.MODERATE,
    RiskProfile.AGGRESSIVE,
])
def test_all_target_weights_compliant(profile):
    """Every profile's own target weights must always pass compliance."""
    engine = ComplianceEngine()
    client = make_client(profile)
    verdict = engine.check(
        client, client.target_weights, 1_000_000, 1_000_000, "2023-01-02"
    )
    assert verdict.approved, (
        f"{profile.value} target weights failed: {verdict.violations}"
    )