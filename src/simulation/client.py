"""
Client Profile Generator
Each of the 50 clients has a unique risk profile, investment horizon,
and suitability constraints that drive compliance rules.
"""

import numpy as np
from dataclasses import dataclass, field
from typing import Dict, List
from enum import Enum


class RiskProfile(Enum):
    CONSERVATIVE = "conservative"
    MODERATE = "moderate"
    AGGRESSIVE = "aggressive"


# Target allocation ranges per risk profile
# (min%, max%) for each asset class
SUITABILITY_CONSTRAINTS = {
    RiskProfile.CONSERVATIVE: {
        "equity":          (0.00, 0.30),
        "bond":            (0.50, 0.80),
        "commodity":       (0.00, 0.10),
        "real_estate":     (0.00, 0.10),
        "cash_equivalent": (0.05, 0.30),
    },
    RiskProfile.MODERATE: {
        "equity":          (0.20, 0.60),
        "bond":            (0.20, 0.50),
        "commodity":       (0.00, 0.15),
        "real_estate":     (0.00, 0.20),
        "cash_equivalent": (0.02, 0.15),
    },
    RiskProfile.AGGRESSIVE: {
        "equity":          (0.50, 0.90),
        "bond":            (0.00, 0.30),
        "commodity":       (0.00, 0.20),
        "real_estate":     (0.00, 0.25),
        "cash_equivalent": (0.00, 0.10),
    },
}

# Target weights (ideal allocation) per risk profile
TARGET_WEIGHTS = {
    RiskProfile.CONSERVATIVE: {
        "LARGE_CAP_EQUITY": 0.10,
        "MID_CAP_EQUITY":   0.05,
        "SMALL_CAP_EQUITY": 0.00,
        "GOVT_BOND_10Y":    0.40,
        "CORP_BOND_AAA":    0.25,
        "CORP_BOND_BBB":    0.05,
        "GOLD":             0.05,
        "REAL_ESTATE_REIT": 0.05,
        "LIQUID_FUND":      0.05,
    },
    RiskProfile.MODERATE: {
        "LARGE_CAP_EQUITY": 0.25,
        "MID_CAP_EQUITY":   0.15,
        "SMALL_CAP_EQUITY": 0.05,
        "GOVT_BOND_10Y":    0.20,
        "CORP_BOND_AAA":    0.15,
        "CORP_BOND_BBB":    0.05,
        "GOLD":             0.07,
        "REAL_ESTATE_REIT": 0.05,
        "LIQUID_FUND":      0.03,
    },
    RiskProfile.AGGRESSIVE: {
        "LARGE_CAP_EQUITY": 0.30,
        "MID_CAP_EQUITY":   0.25,
        "SMALL_CAP_EQUITY": 0.15,
        "GOVT_BOND_10Y":    0.05,
        "CORP_BOND_AAA":    0.08,
        "CORP_BOND_BBB":    0.05,
        "GOLD":             0.07,
        "REAL_ESTATE_REIT": 0.03,
        "LIQUID_FUND":      0.02,
    },
}

# Rebalance threshold: if any asset drifts more than X% from target, rebalance
REBALANCE_THRESHOLD = 0.05  # 5%

# Max single-trade size as fraction of portfolio (position sizing guardrail)
MAX_TRADE_FRACTION = 0.15

# Max drawdown before forced de-risking
MAX_DRAWDOWN_LIMIT = {
    RiskProfile.CONSERVATIVE: 0.08,   # 8%
    RiskProfile.MODERATE:     0.15,   # 15%
    RiskProfile.AGGRESSIVE:   0.25,   # 25%
}


@dataclass
class ClientProfile:
    client_id: str
    name: str
    risk_profile: RiskProfile
    initial_aum: float          # Assets Under Management in ₹
    investment_horizon_years: int
    target_weights: Dict[str, float] = field(default_factory=dict)
    suitability: Dict[str, tuple] = field(default_factory=dict)
    max_drawdown_limit: float = 0.15

    def __post_init__(self):
        self.target_weights = TARGET_WEIGHTS[self.risk_profile].copy()
        self.suitability = SUITABILITY_CONSTRAINTS[self.risk_profile].copy()
        self.max_drawdown_limit = MAX_DRAWDOWN_LIMIT[self.risk_profile]


def generate_clients(n: int = 50, seed: int = 42) -> List[ClientProfile]:
    rng = np.random.default_rng(seed)

    # Distribute across risk profiles: 30% conservative, 40% moderate, 30% aggressive
    # Scales to any n, not hardcoded to 50
    n_cons = max(1, round(n * 0.30))
    n_mod  = max(1, round(n * 0.40))
    n_agg  = max(1, n - n_cons - n_mod)
    profiles = (
        [RiskProfile.CONSERVATIVE] * n_cons
        + [RiskProfile.MODERATE] * n_mod
        + [RiskProfile.AGGRESSIVE] * n_agg
    )
    rng.shuffle(profiles)

    clients = []
    for i in range(n):
        aum = rng.integers(500_000, 50_000_000)  # ₹5L to ₹5Cr
        horizon = int(rng.integers(3, 15))
        clients.append(ClientProfile(
            client_id=f"C{i+1:03d}",
            name=f"Client_{i+1:03d}",
            risk_profile=profiles[i],
            initial_aum=float(aum),
            investment_horizon_years=horizon,
        ))
    return clients