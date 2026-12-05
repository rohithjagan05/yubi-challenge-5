# Submission Header

**Problem 5 – Autonomous Portfolio Management System**
**Candidate Name:** Rohith J
**Institution & Roll Identifier:** VIT Chennai | 23BDS1125
**GitHub Repository Link:** https://github.com/rohithjagan05/yubi-challenge-5
**Target Commit Hash:** ea1ff4cffc799176b59f5b442f20ea4c23bce6ce

---

## 1. Problem Definition

The objective is to build a multi-agent system that autonomously manages 50 distinct client portfolios over a simulated two-year trading horizon. The system must enforce zero compliance breaches and zero unsuitable trades — meaning every trade must be appropriate for the client's declared risk profile, investment horizon, and suitability constraints. The challenge combines quantitative portfolio theory, autonomous agent design, and financial compliance engineering.

---

## 2. Solution Approach

**From the user/client perspective:**

- Each of 50 clients is onboarded with a risk profile (conservative / moderate / aggressive), an initial AUM, and an investment horizon.
- The system autonomously manages their portfolio every trading day — no human intervention.
- Every proposed trade is reviewed by a compliance engine before execution. If it fails any rule, the trade is blocked and logged; the portfolio remains unchanged.
- At the end of 2 years, every client receives a performance report: return, Sharpe ratio, max drawdown, and trade history.

**Decision trade-offs:**

| Trade-off | Decision | Rationale |
|---|---|---|
| Rule-based vs ML-based compliance | Rule-based | Deterministic, fully auditable, zero false negatives on hard constraints |
| One agent vs per-client agents | Per-client agents | Encapsulates state cleanly, no cross-client interference, scales linearly |
| Real data vs synthetic simulation | Synthetic (GBM) | Fully reproducible, controllable stress scenarios, no API dependencies |
| Rebalance daily vs threshold-based | Threshold (5% drift) | Reduces transaction costs, only acts when necessary |

---

## 3. User Interface Design

The system produces a self-contained HTML dashboard (`results/dashboard.html`) written by `src/utils/report_generator.py` on every simulation run. No server required — open it directly in any browser.

**Dashboard sections:**

- **KPI strip** — Total AUM start/end, total return, compliance checks, unsuitable trades executed (always 0)
- **AUM trajectory chart** — Total portfolio value across all 504 trading days, showing the crash dip at Day 252 and recovery
- **Sharpe distribution** — Bar chart bucketing all 50 clients by Sharpe ratio range
- **Profile comparison** — Avg annualised return and avg max drawdown side-by-side for conservative / moderate / aggressive
- **Compliance violations** — Doughnut chart of blocked trade types (concentration risk vs suitability breach)
- **Client table** — All 50 accounts with initial AUM, final value, total return, Sharpe, max drawdown, trades proposed and blocked

A live hosted version of the dashboard (built from real simulation output) is available at:
**https://statuesque-fenglisu-626db1.netlify.app/**

---

## 4. System Architecture & Technical Approach

**Mathematical formulation:**

Asset prices follow correlated Geometric Brownian Motion:

```
dS_i = μ_i S_i dt + σ_i S_i dW_i
```

where `dW` is generated via Cholesky decomposition of the correlation matrix, producing realistic co-movement across 9 asset classes (3 equity tiers, 3 bond tiers, gold, REITs, liquid fund).

**Agent hierarchy:**

```
Orchestrator (top-level coordinator)
  └── PortfolioAgent × 50 (one per client)
        └── ComplianceEngine (shared, stateless rule validator)
```

**Data structures:**
- `PortfolioState`: weights dict + units dict + running peak value (O(1) drawdown calculation)
- `ComplianceVerdict`: structured result with violation type enum + human-readable reason
- `TradeRecord`: immutable log entry per trade decision (executed or blocked)

**Rebalancing logic:**
1. Mark portfolio to market (update weights from price drift)
2. Compute drawdown from running peak
3. If drawdown > client limit → `DRAWDOWN_PROTECT` action (halve equity, shift to bonds/cash)
4. Else if max asset drift > 5% → `REBALANCE` action (return to target weights)
5. Else → `HOLD`
6. Submit proposed weights to ComplianceEngine → execute only if approved

---

## 5. Invariants, Concurrency & Edge Conditions

**System invariants guaranteed:**

| Invariant | Mechanism |
|---|---|
| Zero unsuitable trades executed | Pre-trade compliance gate blocks before execution |
| Portfolio weights always sum to 1 | Normalization step in weight computation + compliance check |
| No negative weights (no short selling) | Explicit compliance rule |
| No single asset > 40% | Concentration risk rule |
| Asset class allocation within suitability bands | Per-profile suitability constraints |
| REIT exposure ≤ 20% (illiquidity cap) | Illiquid exposure rule |
| Drawdown-triggered de-risking | Drawdown rule forces equity reduction during breach |

**Edge cases explicitly tested:**
- Market crash at trading day 252 (8% single-day equity drop) — drawdown protection triggers for affected clients
- Conservative client offered high-equity weights — blocked by suitability breach
- Weights summing to ≠ 1 — blocked before any asset class check
- All 50 clients' target weights validated on initialization

---

## 6. Empirical Benchmarks & Performance Metrics

Environment: Python 3.11, single-threaded, commodity hardware.

| Metric | Value |
|---|---|
| Total simulation runtime | < 0.25 seconds |
| Trading days simulated | 504 (2 years) |
| Client accounts managed | 50 |
| Total compliance checks | 650 |
| Unsuitable trades executed | **0** |
| Avg annualised return | ~9.75% |
| Avg Sharpe ratio | ~0.22 |
| Avg max drawdown | ~15.86% |
| Total AUM growth | ₹1.16Cr → ₹1.41Cr (+21.88%) |

All numbers are deterministic across runs (seed=42).

---

## 7. Trade-Off Analysis & Scalability Limits

**Architectural trade-offs:**

- **GBM vs empirical returns**: GBM is analytically clean but underestimates fat tails. At production scale, replace with regime-switching models or historical bootstrap.
- **Shared ComplianceEngine**: Stateless and thread-safe by design. Scales to parallel agents without modification.
- **In-memory storage**: Trade logs and daily values held in-process. At 10× scale (500 clients, 5-year horizon), move to append-only database (SQLite or Postgres).

**Bottlenecks at 10× scale:**
- Price simulation: still O(n_days × n_assets) — fast. No bottleneck.
- Agent loop: O(n_clients × n_days) — parallelisable with `concurrent.futures.ProcessPoolExecutor`. Each agent is fully independent.
- Results aggregation: O(n_clients) — trivial.

**Proposed 10× remediation**: Parallelize the agent loop across CPU cores. Expected speedup: linear with core count.

---

## 8. AI Assistance Audit Log

**LLM tools used:** Claude (Anthropic) for code generation and architecture scaffolding.

**Instance of AI-generated flaw and fix:**

The initial AI-generated drawdown protection logic used a fixed equity cap of 15% regardless of risk profile. This was incorrect — a conservative client with an 8% drawdown limit should de-risk more aggressively than an aggressive client hitting 25%. The flaw: a single hardcoded threshold was applied universally.

**Diagnosis:** The compliance rule checked `drawdown > 0.15` (hardcoded), which would have let conservative clients stay in equity during mild drawdowns that already exceeded their personal 8% limit.

**Fix:** Replaced with `drawdown > client.max_drawdown_limit` where `max_drawdown_limit` is a per-profile field on `ClientProfile` (8% / 15% / 25% for conservative / moderate / aggressive). The compliance rule now references the client object directly, making it profile-aware. Test `test_drawdown_protection_triggers` explicitly validates this with a moderate client at 20% drawdown.
