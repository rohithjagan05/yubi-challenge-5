"""
BagHolderBot — Autonomous Portfolio Management System
Entry point.
"""

import sys
from src.agents.orchestrator import Orchestrator


def main() -> int:
    print("=" * 60)
    print("  BagHolderBot — Autonomous Portfolio Management System")
    print("  Yubi Engineering Campus Challenge — Problem 5")
    print("=" * 60)

    print("\n⚙️  Initialising simulation (50 clients, 504 trading days)...")
    orchestrator = Orchestrator(seed=42)

    print("🚀  Running simulation...")
    report = orchestrator.run()

    print("\n💾  Saving results...")
    orchestrator.save_results(output_dir="results")

    if not report["compliance"]["invariant_zero_violations_held"]:
        print("\n❌  INVARIANT VIOLATED — unsuitable trades were executed!")
        return 1

    print("\n✅  All invariants hold. Simulation complete.")
    print("    Open results/dashboard.html in your browser.")
    return 0


if __name__ == "__main__":
    sys.exit(main())