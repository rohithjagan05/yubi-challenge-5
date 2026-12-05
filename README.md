# Yubi Challenge — Problem 5: Autonomous Portfolio Management System

## Quick Start

```bash
make run
```

This builds the Docker image and runs the full 2-year simulation across 50 client accounts + all tests. Completes in under 3 minutes.

Or run directly with Docker:

```bash
docker build -t yubi-challenge-5 .
docker run --rm yubi-challenge-5
```

### Without Docker

```bash
pip install numpy==1.26.4 pandas==2.2.2 pytest==8.2.0
pytest tests/ -v
python main.py
```

---

## What It Does

Simulates 2 years (504 trading days) of autonomous portfolio management across 50 distinct client accounts, with:

- **Zero unsuitable trades executed** (guaranteed by pre-trade compliance gate)
- **Zero compliance breaches** across the full simulation horizon
- **Drift-based rebalancing** with drawdown protection triggers
- **Correlated market simulation** including a mid-year crash stress event

---

## Repository Structure

```
yubi-challenge-5/
├── README.md               ← this file
├── SUBMISSION.md           ← technical write-up
├── Dockerfile              ← production container
├── Makefile                ← make run / make test
├── pyproject.toml          ← pinned dependencies
├── main.py                 ← entry point
├── src/
│   ├── simulation/
│   │   ├── market.py       ← GBM price engine, 9 assets, correlated
│   │   └── client.py       ← 50 client profiles, risk tiers, constraints
│   ├── agents/
│   │   ├── portfolio_agent.py  ← per-client autonomous agent
│   │   └── orchestrator.py    ← top-level coordinator
│   └── compliance/
│       └── rules.py        ← 6-rule pre-trade validation engine
└── tests/
    ├── test_compliance.py  ← 11 invariant tests
    └── test_simulation.py  ← 12 integration tests
```

---

## Output

Results are written to `results/`:
- `simulation_report.json` — full metrics and compliance summary
- `client_metrics.csv` — per-client Sharpe, return, drawdown
- `trade_log.csv` — every rebalance event with rationale
- `compliance_violations.csv` — blocked trades log
