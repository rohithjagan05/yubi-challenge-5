"""
Market Simulation Engine
Generates synthetic but realistic price paths for a universe of assets
using Geometric Brownian Motion with correlated returns.
"""

import numpy as np
import pandas as pd
from dataclasses import dataclass, field
from typing import Dict, List, Tuple
from datetime import date, timedelta


ASSETS = {
    "LARGE_CAP_EQUITY": {"mu": 0.12, "sigma": 0.18, "asset_class": "equity"},
    "MID_CAP_EQUITY":   {"mu": 0.15, "sigma": 0.24, "asset_class": "equity"},
    "SMALL_CAP_EQUITY": {"mu": 0.18, "sigma": 0.30, "asset_class": "equity"},
    "GOVT_BOND_10Y":    {"mu": 0.07, "sigma": 0.05, "asset_class": "bond"},
    "CORP_BOND_AAA":    {"mu": 0.08, "sigma": 0.07, "asset_class": "bond"},
    "CORP_BOND_BBB":    {"mu": 0.10, "sigma": 0.10, "asset_class": "bond"},
    "GOLD":             {"mu": 0.08, "sigma": 0.15, "asset_class": "commodity"},
    "REAL_ESTATE_REIT": {"mu": 0.10, "sigma": 0.20, "asset_class": "real_estate"},
    "LIQUID_FUND":      {"mu": 0.055,"sigma": 0.01, "asset_class": "cash_equivalent"},
}

ASSET_NAMES = list(ASSETS.keys())
N_ASSETS = len(ASSET_NAMES)

_CORR = np.array([
    # LCE   MCE   SCE   GB10  CAAA  CBBB  GOLD  REIT  LIQ
    [1.00,  0.85,  0.75, -0.20, -0.10, -0.05,  0.10,  0.60,  0.00],
    [0.85,  1.00,  0.88, -0.18, -0.08, -0.02,  0.08,  0.55,  0.00],
    [0.75,  0.88,  1.00, -0.15, -0.05,  0.00,  0.05,  0.45,  0.00],
    [-0.20,-0.18, -0.15,  1.00,  0.80,  0.60,  0.20, -0.10,  0.05],
    [-0.10,-0.08, -0.05,  0.80,  1.00,  0.75,  0.15, -0.05,  0.05],
    [-0.05,-0.02,  0.00,  0.60,  0.75,  1.00,  0.10,  0.00,  0.03],
    [0.10,  0.08,  0.05,  0.20,  0.15,  0.10,  1.00,  0.20,  0.00],
    [0.60,  0.55,  0.45, -0.10, -0.05,  0.00,  0.20,  1.00,  0.00],
    [0.00,  0.00,  0.00,  0.05,  0.05,  0.03,  0.00,  0.00,  1.00],
])


@dataclass
class MarketState:
    date: date
    prices: Dict[str, float]
    returns: Dict[str, float]


class MarketSimulator:

    def __init__(self, seed: int = 42):
        self.seed = seed
        self.rng = np.random.default_rng(seed)
        self.trading_days: List[date] = self._generate_trading_days()
        self.prices_df: pd.DataFrame = self._simulate_prices()

    def _generate_trading_days(self) -> List[date]:
        start = date(2023, 1, 2)
        days = []
        d = start
        while len(days) < 504:
            if d.weekday() < 5:
                days.append(d)
            d += timedelta(days=1)
        return days

    def _simulate_prices(self) -> pd.DataFrame:
        n_days = len(self.trading_days)
        dt = 1 / 252

        sigmas = np.array([ASSETS[a]["sigma"] for a in ASSET_NAMES])
        mus = np.array([ASSETS[a]["mu"] for a in ASSET_NAMES])

        cov = np.outer(sigmas, sigmas) * _CORR
        L = np.linalg.cholesky(cov)

        Z = self.rng.standard_normal((n_days, N_ASSETS))
        correlated_Z = Z @ L.T

        drift = (mus - 0.5 * sigmas**2) * dt
        diffusion = correlated_Z * np.sqrt(dt)
        log_returns = drift + diffusion

        crash_day = 252
        log_returns[crash_day, :6] -= 0.08
        log_returns[crash_day, 6] += 0.05

        prices = 100 * np.exp(np.cumsum(log_returns, axis=0))
        prices = np.vstack([np.ones(N_ASSETS) * 100, prices])

        df = pd.DataFrame(
            prices[1:],
            index=self.trading_days,
            columns=ASSET_NAMES,
        )
        return df

    def get_state(self, trading_date: date) -> MarketState:
        prices = self.prices_df.loc[trading_date]
        idx = self.trading_days.index(trading_date)
        if idx == 0:
            returns = {a: 0.0 for a in ASSET_NAMES}
        else:
            prev_prices = self.prices_df.iloc[idx - 1]
            returns = {
                a: (prices[a] - prev_prices[a]) / prev_prices[a]
                for a in ASSET_NAMES
            }
        return MarketState(
            date=trading_date,
            prices=dict(prices),
            returns=returns,
        )

    def get_all_states(self) -> List[MarketState]:
        return [self.get_state(d) for d in self.trading_days]