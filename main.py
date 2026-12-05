#!/usr/bin/env python3
"""
Yubi Engineering Campus Challenge — Problem 5
Autonomous Portfolio Management System

Entry point. Runs the full 2-year simulation across 50 client accounts.
Usage:
    python main.py
    python main.py --seed 123 --clients 100
    make run
    docker run yubi-challenge-5
    docker run yubi-challenge-5 python main.py --seed 999 --clients 50
"""

import sys
import time
import argparse
from src.agents.orchestrator import Orchestrator


def main():
    parser = argparse.ArgumentParser(description="Autonomous Portfolio Management System")
    parser.add_argument("--seed", type=int, default=42, help="Random seed for reproducibility (default: 42)")
    parser.add_argument("--clients", type=int, default=50, help="Number of client portfolios to simulate (default: 50)")
    parser.add_argument("--output", type=str, default="results", help="Output directory for results (default: results)")
    args = parser.parse_args()

    print("=" * 60)
    print("Yubi Challenge — Problem 5: Autonomous Portfolio Manager")
    print("=" * 60)
    print(f"  Seed:    {args.seed}")
    print(f"  Clients: {args.clients}")
    print(f"  Output:  {args.output}/")
    print()

    start = time.time()
    orchestrator = Orchestrator(seed=args.seed, n_clients=args.clients)
    report = orchestrator.run()
    orchestrator.save_results(output_dir=args.output)

    elapsed = time.time() - start
    print(f"\nTotal runtime: {elapsed:.2f}s")

    # Exit with error code if invariant is broken
    if not report["compliance"]["invariant_zero_violations_held"]:
        print("\n❌ CRITICAL: Zero-unsuitable-trade invariant VIOLATED")
        sys.exit(1)

    print("\n✅ All invariants hold. Submission ready.")
    sys.exit(0)


if __name__ == "__main__":
    main()