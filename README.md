# BagHolderBot — Autonomous Portfolio Management System

> Yubi Engineering Campus Challenge · Problem 5  
> Rohith J · 23BDS1125 · VIT Chennai

**Live Dashboard → https://statuesque-fenglisu-626db1.netlify.app/**

---

## What it does

BagHolderBot autonomously manages 50 client portfolios over a simulated 2-year trading horizon. Every trade proposal passes through a 6-rule pre-trade compliance gate before touching any portfolio. The core invariant: **zero unsuitable trades executed**, guaranteed mathematically, not probabilistically.

---

## Results

| Metric | Value |
|---|---|
| Clients managed | 50 (15 conservative, 20 moderate, 15 aggressive) |
| Trading days | 504 (2 years, seed=42) |
| AUM growth | Rs.116.1 Cr → Rs.141.5 Cr (+21.88%) |
| Avg annualised return | 9.75% |
| Avg Sharpe ratio | 0.22 |
| Compliance checks | 650 |
| Unsuitable trades executed | **0** |
| Runtime | < 0.31 seconds |

---

## Project Structure

```
yubi-challenge-5/
├── main.py                        # Entry point — runs simulation, verifies invariant
├── src/
│   ├── simulation/
│   │   ├── market.py              # GBM price simulator with Cholesky correlation
│   │   └── client.py             # Risk profiles, suitability constraints, client generation
│   ├── agents/
│   │   ├── portfolio_agent.py    # Per-client autonomous agent (hold/rebalance/de-risk)
│   │   └── orchestrator.py      # Top-level coordinator, runs all 50 agents, saves results
│   ├── compliance/
│   │   └── rules.py              # 6-rule pre-trade compliance engine
│   └── utils/
│       └── report_generator.py  # Generates HTML dashboard from simulation output
├── tests/
│   ├── test_compliance.py        # 11 compliance unit tests
│   └── test_simulation.py        # 12 simulation tests incl. core invariant proof
├── results/
│   └── dashboard.html            # Self-contained HTML dashboard (auto-generated)
├── SUBMISSION.md                  # Full submission writeup
└── README.md                      # This file
```

---

## Quickstart

```bash
# Install dependencies
pip install numpy pandas

# Run the simulation
python main.py

# Run all tests
python -m pytest tests/ -v
```

Output files are written to `results/`:
- `simulation_report.json` — full simulation summary
- `client_metrics.csv` — per-client performance
- `trade_log.csv` — every trade decision (executed or blocked)
- `compliance_violations.csv` — blocked trade detail
- `dashboard.html` — open in browser for the full visual report

---

## Architecture

```
Orchestrator
  └── PortfolioAgent × 50  (one per client, fully independent)
        └── ComplianceEngine  (shared, stateless, 6 rules)
```

**Market simulation** — 9 assets across 4 classes (equity, bond, gold, REIT, liquid fund) follow correlated Geometric Brownian Motion via Cholesky decomposition. A synthetic market crash fires at Day 252: equities −8%, gold +5%.

**Agent logic** — each day: mark-to-market → compute drawdown → decide (HOLD / REBALANCE / DRAWDOWN_PROTECT) → propose weights → compliance gate → execute only if approved.

**Compliance rules:**
1. Weights must sum to 1.0
2. No negative weights (no shorting)
3. SEBI suitability bands per risk profile
4. Single asset concentration cap at 40%
5. Equity cap halved when drawdown limit breached
6. REIT illiquidity cap at 20%

---

## Why every trade was blocked post-crash

After the Day 252 crash, all agents triggered `DRAWDOWN_PROTECT` — proposing to shift AUM into `GOVT_BOND_10Y`. Every one of those 650 proposals was blocked by Rule 4: the shift would have pushed `GOVT_BOND_10Y` above the 40% concentration limit. The compliance engine refused to create a new concentration risk while protecting against drawdown. Portfolios held. Markets partially recovered. Final AUM: +21.88%.

---

## Tests

```
tests/test_compliance.py    11 tests — weight validation, suitability, concentration, drawdown
tests/test_simulation.py    12 tests — GBM paths, crash injection, core invariant
```

All 23 tests pass. `test_core_invariant_holds` is the proof: runs the full simulation and asserts `unsuitable_trades_executed == 0`.
