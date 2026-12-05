"""
Compliance Rule Engine
Pre-trade and post-trade validation. Every trade must pass ALL rules
before execution. This is the system invariant guardian.
"""

from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple
from enum import Enum

from src.simulation.client import ClientProfile, RiskProfile, SUITABILITY_CONSTRAINTS
from src.simulation.market import ASSETS, ASSET_NAMES


class ViolationType(Enum):
    SUITABILITY_BREACH    = "suitability_breach"
    DRAWDOWN_LIMIT        = "drawdown_limit_exceeded"
    POSITION_SIZE         = "position_size_too_large"
    WEIGHTS_DONT_SUM      = "portfolio_weights_dont_sum_to_1"
    NEGATIVE_WEIGHT       = "negative_weight_disallowed"
    CONCENTRATION_RISK    = "single_asset_concentration"
    ILLIQUID_OVEREXPOSURE = "illiquid_asset_overexposure"


@dataclass
class ComplianceVerdict:
    approved: bool
    violations: List[Tuple[ViolationType, str]]
    client_id: str
    trade_date: str

    def __str__(self):
        if self.approved:
            return f"[APPROVED] {self.client_id} @ {self.trade_date}"
        reasons = "; ".join(r for _, r in self.violations)
        return f"[BLOCKED] {self.client_id} @ {self.trade_date} — {reasons}"


class ComplianceEngine:

    def __init__(self):
        self.total_checks = 0
        self.total_blocks = 0
        self.violation_log: List[ComplianceVerdict] = []

    def check(
        self,
        client: ClientProfile,
        proposed_weights: Dict[str, float],
        current_portfolio_value: float,
        peak_portfolio_value: float,
        trade_date: str,
    ) -> ComplianceVerdict:

        self.total_checks += 1
        violations = []

        # Rule 1: Weights must sum to 1
        total = sum(proposed_weights.values())
        if abs(total - 1.0) > 1e-6:
            violations.append((
                ViolationType.WEIGHTS_DONT_SUM,
                f"Weights sum to {total:.6f}, must be 1.0"
            ))

        # Rule 2: No negative weights
        for asset, w in proposed_weights.items():
            if w < -1e-9:
                violations.append((
                    ViolationType.NEGATIVE_WEIGHT,
                    f"Negative weight {w:.4f} for {asset}"
                ))

        # Rule 3: Suitability — asset class allocation within allowed bands
        asset_class_weights: Dict[str, float] = {}
        for asset, w in proposed_weights.items():
            ac = ASSETS[asset]["asset_class"]
            asset_class_weights[ac] = asset_class_weights.get(ac, 0.0) + w

        for ac, (min_w, max_w) in client.suitability.items():
            actual = asset_class_weights.get(ac, 0.0)
            if actual < min_w - 1e-6 or actual > max_w + 1e-6:
                violations.append((
                    ViolationType.SUITABILITY_BREACH,
                    f"{ac} allocation {actual:.2%} outside allowed [{min_w:.0%}, {max_w:.0%}] "
                    f"for {client.risk_profile.value} profile"
                ))

        # Rule 4: Single asset concentration limit
        for asset, w in proposed_weights.items():
            if w > 0.40 + 1e-6:
                violations.append((
                    ViolationType.CONCENTRATION_RISK,
                    f"{asset} weight {w:.2%} exceeds 40% single-asset limit"
                ))

        # Rule 5: Max drawdown breach
        if peak_portfolio_value > 0:
            drawdown = (peak_portfolio_value - current_portfolio_value) / peak_portfolio_value
            if drawdown > client.max_drawdown_limit:
                equity_weight = sum(
                    w for a, w in proposed_weights.items()
                    if ASSETS[a]["asset_class"] == "equity"
                )
                max_allowed_equity = client.suitability["equity"][1] * 0.5
                if equity_weight > max_allowed_equity + 1e-6:
                    violations.append((
                        ViolationType.DRAWDOWN_LIMIT,
                        f"Drawdown {drawdown:.2%} exceeds limit {client.max_drawdown_limit:.0%}; "
                        f"equity {equity_weight:.2%} must be <= {max_allowed_equity:.2%}"
                    ))

        # Rule 6: REIT cap
        reit_weight = proposed_weights.get("REAL_ESTATE_REIT", 0.0)
        if reit_weight > 0.20 + 1e-6:
            violations.append((
                ViolationType.ILLIQUID_OVEREXPOSURE,
                f"REIT weight {reit_weight:.2%} exceeds 20% illiquid cap"
            ))

        approved = len(violations) == 0
        verdict = ComplianceVerdict(
            approved=approved,
            violations=violations,
            client_id=client.client_id,
            trade_date=trade_date,
        )

        if not approved:
            self.total_blocks += 1
            self.violation_log.append(verdict)

        return verdict

    def summary(self) -> Dict:
        return {
            "total_checks": self.total_checks,
            "total_blocks": self.total_blocks,
            "block_rate": self.total_blocks / max(self.total_checks, 1),
            "violation_breakdown": self._violation_breakdown(),
        }

    def _violation_breakdown(self) -> Dict[str, int]:
        counts: Dict[str, int] = {}
        for verdict in self.violation_log:
            for vtype, _ in verdict.violations:
                counts[vtype.value] = counts.get(vtype.value, 0) + 1
        return counts