"""
Portfolio Agent
One agent per client. Decides when to rebalance, seeks compliance
approval before every trade, and logs every decision with rationale.
"""

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple
from datetime import date

from src.simulation.client import (
    ClientProfile, RiskProfile, REBALANCE_THRESHOLD, MAX_TRADE_FRACTION
)
from src.simulation.market import ASSET_NAMES, ASSETS, MarketState
from src.compliance.rules import ComplianceEngine, ComplianceVerdict


@dataclass
class TradeRecord:
    date: str
    client_id: str
    action: str
    old_weights: Dict[str, float]
    new_weights: Dict[str, float]
    portfolio_value: float
    rationale: str
    compliance_verdict: str
    executed: bool


@dataclass
class PortfolioState:
    weights: Dict[str, float]
    units: Dict[str, float]
    portfolio_value: float
    peak_value: float
    cash: float = 0.0


class PortfolioAgent:

    def __init__(self, client: ClientProfile, compliance_engine: ComplianceEngine):
        self.client = client
        self.compliance = compliance_engine
        self.state: Optional[PortfolioState] = None
        self.trade_log: List[TradeRecord] = []
        self.daily_values: List[Tuple[date, float]] = []

    def initialize(self, market_state: MarketState) -> None:
        prices = market_state.prices
        aum = self.client.initial_aum
        weights = self.client.target_weights

        units = {
            asset: (weights[asset] * aum) / prices[asset]
            for asset in ASSET_NAMES
        }
        self.state = PortfolioState(
            weights=weights.copy(),
            units=units,
            portfolio_value=aum,
            peak_value=aum,
        )
        self.daily_values.append((market_state.date, aum))

    def step(self, market_state: MarketState) -> None:
        self._update_valuation(market_state)
        action = self._decide_action(market_state)
        self._execute_action(action, market_state)

    def _update_valuation(self, market_state: MarketState) -> None:
        prices = market_state.prices
        total_value = sum(
            self.state.units[a] * prices[a] for a in ASSET_NAMES
        )
        self.state.weights = {
            a: (self.state.units[a] * prices[a]) / total_value
            for a in ASSET_NAMES
        }
        self.state.portfolio_value = total_value
        self.state.peak_value = max(self.state.peak_value, total_value)
        self.daily_values.append((market_state.date, total_value))

    def _decide_action(self, market_state: MarketState) -> str:
        drawdown = (
            (self.state.peak_value - self.state.portfolio_value)
            / self.state.peak_value
        )
        if drawdown > self.client.max_drawdown_limit:
            return "DRAWDOWN_PROTECT"

        target = self.client.target_weights
        max_drift = max(
            abs(self.state.weights[a] - target[a]) for a in ASSET_NAMES
        )
        if max_drift > REBALANCE_THRESHOLD:
            return "REBALANCE"

        return "HOLD"

    def _compute_target_weights(self, action: str, market_state: MarketState) -> Dict[str, float]:
        if action == "REBALANCE":
            return self.client.target_weights.copy()

        if action == "DRAWDOWN_PROTECT":
            base = self.client.target_weights.copy()
            equity_assets = [a for a in ASSET_NAMES if ASSETS[a]["asset_class"] == "equity"]
            bond_assets = [a for a in ASSET_NAMES if ASSETS[a]["asset_class"] == "bond"]

            freed = 0.0
            for a in equity_assets:
                cut = base[a] * 0.50
                base[a] -= cut
                freed += cut

            safe_assets = bond_assets + ["LIQUID_FUND"]
            per_safe = freed / len(safe_assets)
            for a in safe_assets:
                base[a] += per_safe

            total = sum(base.values())
            return {a: w / total for a, w in base.items()}

        return self.state.weights.copy()

    def _execute_action(self, action: str, market_state: MarketState) -> None:
        if action == "HOLD":
            return

        proposed_weights = self._compute_target_weights(action, market_state)
        drawdown = (self.state.peak_value - self.state.portfolio_value) / self.state.peak_value

        rationale = (
            f"Action={action}, "
            f"drawdown={drawdown:.2%}, "
            f"portfolio_value=₹{self.state.portfolio_value:,.0f}"
        )

        verdict: ComplianceVerdict = self.compliance.check(
            client=self.client,
            proposed_weights=proposed_weights,
            current_portfolio_value=self.state.portfolio_value,
            peak_portfolio_value=self.state.peak_value,
            trade_date=str(market_state.date),
        )

        if verdict.approved:
            prices = market_state.prices
            self.state.units = {
                a: (proposed_weights[a] * self.state.portfolio_value) / prices[a]
                for a in ASSET_NAMES
            }
            self.state.weights = proposed_weights.copy()
            executed = True
        else:
            executed = False
            rationale += f" | BLOCKED: {'; '.join(r for _, r in verdict.violations)}"

        self.trade_log.append(TradeRecord(
            date=str(market_state.date),
            client_id=self.client.client_id,
            action=action,
            old_weights={a: round(self.state.weights[a], 6) for a in ASSET_NAMES},
            new_weights={a: round(proposed_weights[a], 6) for a in ASSET_NAMES},
            portfolio_value=self.state.portfolio_value,
            rationale=rationale,
            compliance_verdict=str(verdict),
            executed=executed,
        ))

    def metrics(self) -> Dict:
        if len(self.daily_values) < 2:
            return {}

        values = [v for _, v in self.daily_values]
        initial = values[0]
        final = values[-1]
        n_days = len(values)

        daily_returns = [
            (values[i] - values[i-1]) / values[i-1]
            for i in range(1, n_days)
        ]

        import math
        mean_daily = sum(daily_returns) / len(daily_returns)
        variance = sum((r - mean_daily)**2 for r in daily_returns) / len(daily_returns)
        std_daily = math.sqrt(variance)

        ann_return = (final / initial) ** (252 / n_days) - 1
        ann_vol = std_daily * math.sqrt(252)
        risk_free = 0.065 / 252
        sharpe = (mean_daily - risk_free) / std_daily * math.sqrt(252) if std_daily > 0 else 0

        peak = values[0]
        max_dd = 0.0
        for v in values:
            peak = max(peak, v)
            dd = (peak - v) / peak
            max_dd = max(max_dd, dd)

        return {
            "client_id": self.client.client_id,
            "risk_profile": self.client.risk_profile.value,
            "initial_aum": initial,
            "final_value": final,
            "total_return_pct": (final - initial) / initial * 100,
            "annualised_return_pct": ann_return * 100,
            "annualised_volatility_pct": ann_vol * 100,
            "sharpe_ratio": round(sharpe, 4),
            "max_drawdown_pct": max_dd * 100,
            "n_trades": len(self.trade_log),
            "n_blocked_trades": sum(1 for t in self.trade_log if not t.executed),
        }