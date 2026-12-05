"""
Orchestrator Agent
Top-level coordinator. Manages all 50 portfolio agents,
runs the simulation loop, aggregates results, and produces reports.
"""

import json
import csv
from pathlib import Path
from typing import List, Dict

from src.simulation.market import MarketSimulator
from src.simulation.client import generate_clients, ClientProfile
from src.compliance.rules import ComplianceEngine
from src.agents.portfolio_agent import PortfolioAgent


class Orchestrator:

    def __init__(self, seed: int = 42, n_clients: int = 50):
        self.market = MarketSimulator(seed=seed)
        self.clients: List[ClientProfile] = generate_clients(n=n_clients, seed=seed)
        self.compliance = ComplianceEngine()
        self.agents: List[PortfolioAgent] = [
            PortfolioAgent(client=c, compliance_engine=self.compliance)
            for c in self.clients
        ]

    def run(self) -> Dict:
        trading_days = self.market.trading_days
        print(f"Starting simulation: {len(self.clients)} clients, {len(trading_days)} trading days")
        print(f"Period: {trading_days[0]} → {trading_days[-1]}\n")

        day0_state = self.market.get_state(trading_days[0])
        for agent in self.agents:
            agent.initialize(day0_state)

        for i, trading_date in enumerate(trading_days[1:], 1):
            market_state = self.market.get_state(trading_date)
            for agent in self.agents:
                agent.step(market_state)
            if i % 63 == 0:
                q = i // 63
                print(f"  Quarter {q} complete ({trading_date})")

        print("\nSimulation complete. Computing metrics...\n")
        return self._compile_report()

    def _compile_report(self) -> Dict:
        metrics = [agent.metrics() for agent in self.agents]
        compliance_summary = self.compliance.summary()

        total_initial = sum(m["initial_aum"] for m in metrics)
        total_final = sum(m["final_value"] for m in metrics)
        avg_sharpe = sum(m["sharpe_ratio"] for m in metrics) / len(metrics)
        avg_return = sum(m["annualised_return_pct"] for m in metrics) / len(metrics)
        avg_drawdown = sum(m["max_drawdown_pct"] for m in metrics) / len(metrics)
        total_trades = sum(m["n_trades"] for m in metrics)
        total_blocked = sum(m["n_blocked_trades"] for m in metrics)

        unsuitable_executed = sum(
            1 for agent in self.agents
            for trade in agent.trade_log
            if trade.executed and "BLOCKED" in trade.compliance_verdict
        )

        return {
            "simulation": {
                "n_clients": len(self.clients),
                "n_trading_days": len(self.market.trading_days),
                "period": f"{self.market.trading_days[0]} to {self.market.trading_days[-1]}",
            },
            "portfolio_performance": {
                "total_initial_aum": round(total_initial, 2),
                "total_final_aum": round(total_final, 2),
                "total_return_pct": round((total_final - total_initial) / total_initial * 100, 4),
                "avg_annualised_return_pct": round(avg_return, 4),
                "avg_sharpe_ratio": round(avg_sharpe, 4),
                "avg_max_drawdown_pct": round(avg_drawdown, 4),
            },
            "compliance": {
                **compliance_summary,
                "unsuitable_trades_executed": unsuitable_executed,
                "invariant_zero_violations_held": unsuitable_executed == 0,
            },
            "trading_activity": {
                "total_rebalance_events": total_trades,
                "total_blocked_trades": total_blocked,
            },
            "per_client_metrics": metrics,
        }

    def save_results(self, output_dir: str = "results") -> None:
        out = Path(output_dir)
        out.mkdir(exist_ok=True)

        report = self._compile_report()

        with open(out / "simulation_report.json", "w") as f:
            json.dump(report, f, indent=2, default=str)

        with open(out / "client_metrics.csv", "w", newline="") as f:
            if report["per_client_metrics"]:
                writer = csv.DictWriter(f, fieldnames=report["per_client_metrics"][0].keys())
                writer.writeheader()
                writer.writerows(report["per_client_metrics"])

        all_trades = []
        for agent in self.agents:
            for trade in agent.trade_log:
                all_trades.append({
                    "date": trade.date,
                    "client_id": trade.client_id,
                    "action": trade.action,
                    "portfolio_value": round(trade.portfolio_value, 2),
                    "executed": trade.executed,
                    "rationale": trade.rationale,
                    "compliance": trade.compliance_verdict,
                })
        with open(out / "trade_log.csv", "w", newline="", encoding="utf-8") as f:
            if all_trades:
                writer = csv.DictWriter(f, fieldnames=all_trades[0].keys())
                writer.writeheader()
                writer.writerows(all_trades)

        violations = []
        for v in self.compliance.violation_log:
            for vtype, reason in v.violations:
                violations.append({
                    "date": v.trade_date,
                    "client_id": v.client_id,
                    "violation_type": vtype.value,
                    "reason": reason,
                })
        with open(out / "compliance_violations.csv", "w", newline="") as f:
            if violations:
                writer = csv.DictWriter(f, fieldnames=violations[0].keys())
                writer.writeheader()
                writer.writerows(violations)
            else:
                f.write("date,client_id,violation_type,reason\n")

        from src.utils.report_generator import generate_dashboard
        dashboard_path = generate_dashboard(
            agents=self.agents,
            compliance=self.compliance,
            output_path=str(out / "dashboard.html"),
        )
        print(f"Dashboard:    {Path(dashboard_path).resolve()}")
        print(f"Results saved to {out.resolve()}/")
        self._print_summary(report)

    def _print_summary(self, report: Dict) -> None:
        p = report["portfolio_performance"]
        c = report["compliance"]
        print("=" * 60)
        print("SIMULATION SUMMARY")
        print("=" * 60)
        print(f"Clients managed:         {report['simulation']['n_clients']}")
        print(f"Simulation period:       {report['simulation']['period']}")
        print(f"Total AUM start:         ₹{p['total_initial_aum']:>15,.2f}")
        print(f"Total AUM end:           ₹{p['total_final_aum']:>15,.2f}")
        print(f"Total return:            {p['total_return_pct']:>10.2f}%")
        print(f"Avg annualised return:   {p['avg_annualised_return_pct']:>10.2f}%")
        print(f"Avg Sharpe ratio:        {p['avg_sharpe_ratio']:>10.4f}")
        print(f"Avg max drawdown:        {p['avg_max_drawdown_pct']:>10.2f}%")
        print("-" * 60)
        print(f"Total compliance checks: {c['total_checks']}")
        print(f"Trades blocked:          {c['total_blocks']}")
        print(f"Unsuitable trades exec:  {c['unsuitable_trades_executed']}  ← must be 0")
        print(f"Zero-violation invariant: {'✅ HOLDS' if c['invariant_zero_violations_held'] else '❌ BROKEN'}")
        print("=" * 60)