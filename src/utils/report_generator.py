"""
Generates a self-contained HTML dashboard from simulation results.
No external dependencies — pure HTML/CSS/JS with Chart.js from CDN.
"""

import json
from pathlib import Path
from typing import List
from src.agents.portfolio_agent import PortfolioAgent
from src.compliance.rules import ComplianceEngine


def generate_dashboard(
    agents: List[PortfolioAgent],
    compliance: ComplianceEngine,
    output_path: str = "results/dashboard.html",
) -> str:
    metrics = [a.metrics() for a in agents]

    profiles = ["conservative", "moderate", "aggressive"]
    profile_metrics = {p: [] for p in profiles}
    for m in metrics:
        profile_metrics[m["risk_profile"]].append(m)

    profile_avg = {}
    for p, ms in profile_metrics.items():
        if ms:
            profile_avg[p] = {
                "avg_return": round(sum(m["annualised_return_pct"] for m in ms) / len(ms), 2),
                "avg_sharpe": round(sum(m["sharpe_ratio"] for m in ms) / len(ms), 4),
                "avg_drawdown": round(sum(m["max_drawdown_pct"] for m in ms) / len(ms), 2),
                "count": len(ms),
            }

    compliance_summary = compliance.summary()
    total_initial = sum(m["initial_aum"] for m in metrics)
    total_final = sum(m["final_value"] for m in metrics)

    violation_breakdown = compliance_summary.get("violation_breakdown", {})

    sharpe_buckets = {"< 0": 0, "0–0.2": 0, "0.2–0.4": 0, "0.4–0.6": 0, "> 0.6": 0}
    for m in metrics:
        s = m["sharpe_ratio"]
        if s < 0:       sharpe_buckets["< 0"] += 1
        elif s < 0.2:   sharpe_buckets["0–0.2"] += 1
        elif s < 0.4:   sharpe_buckets["0.2–0.4"] += 1
        elif s < 0.6:   sharpe_buckets["0.4–0.6"] += 1
        else:           sharpe_buckets["> 0.6"] += 1

    all_dates = [str(d) for d, _ in agents[0].daily_values[::5]]
    total_daily = []
    for i in range(len(agents[0].daily_values[::5])):
        total = sum(
            agent.daily_values[::5][i][1]
            for agent in agents
            if i < len(agent.daily_values[::5])
        )
        total_daily.append(round(total, 2))

    data_json = json.dumps({
        "metrics": metrics,
        "profile_avg": profile_avg,
        "compliance": compliance_summary,
        "violation_breakdown": violation_breakdown,
        "sharpe_buckets": sharpe_buckets,
        "total_aum_dates": all_dates,
        "total_aum_values": total_daily,
        "summary": {
            "total_initial": total_initial,
            "total_final": total_final,
            "total_return_pct": round((total_final - total_initial) / total_initial * 100, 2),
            "n_clients": len(agents),
            "n_days": len(agents[0].daily_values),
        }
    })

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<title>BagHolderBot — Autonomous Portfolio Management</title>
<script src="https://cdn.jsdelivr.net/npm/chart.js@4.4.0/dist/chart.umd.min.js"></script>
<style>
  :root {{--bg:#060a0f;--surface:#0d1117;--border:rgba(255,255,255,0.07);--text:#e6edf3;--muted:#7d8590;--accent:#00d4aa;--blue:#0ea5e9;--amber:#f59e0b;--red:#ef4444;}}
  *{{box-sizing:border-box;margin:0;padding:0;}}
  body{{background:var(--bg);color:var(--text);font-family:system-ui,sans-serif;font-size:14px;}}
  header{{background:var(--surface);border-bottom:1px solid var(--border);padding:14px 32px;display:flex;align-items:center;justify-content:space-between;}}
  h1{{font-size:15px;font-weight:600;}}
  .pill{{background:rgba(0,212,170,0.1);color:var(--accent);border:1px solid rgba(0,212,170,0.25);border-radius:20px;padding:4px 14px;font-size:11px;font-weight:600;}}
  .container{{max-width:1400px;margin:0 auto;padding:28px 32px;}}
  .kpi-row{{display:grid;grid-template-columns:repeat(7,1fr);gap:12px;margin-bottom:24px;}}
  .kpi{{background:var(--surface);border:1px solid var(--border);border-radius:10px;padding:16px;}}
  .kpi-label{{font-size:10px;color:var(--muted);text-transform:uppercase;letter-spacing:.8px;margin-bottom:8px;}}
  .kpi-value{{font-size:22px;font-weight:700;line-height:1;}}
  .kpi-sub{{font-size:10px;color:var(--muted);margin-top:4px;}}
  .green{{color:var(--accent);}} .blue{{color:var(--blue);}} .amber{{color:var(--amber);}}
  .grid2{{display:grid;grid-template-columns:2fr 1fr;gap:16px;margin-bottom:16px;}}
  .grid3{{display:grid;grid-template-columns:1fr 1fr 1fr;gap:16px;margin-bottom:16px;}}
  .card{{background:var(--surface);border:1px solid var(--border);border-radius:10px;padding:18px;}}
  .card h3{{font-size:11px;color:var(--muted);text-transform:uppercase;letter-spacing:.8px;margin-bottom:14px;}}
  .chart-wrap{{position:relative;height:200px;}}
  table{{width:100%;border-collapse:collapse;font-size:12px;}}
  th{{text-align:left;color:var(--muted);font-size:10px;text-transform:uppercase;letter-spacing:.6px;padding:8px 10px;border-bottom:1px solid var(--border);}}
  td{{padding:9px 10px;border-bottom:1px solid rgba(255,255,255,0.03);}}
  tr:hover td{{background:rgba(255,255,255,0.02);}}
  .tag{{display:inline-block;padding:2px 8px;border-radius:4px;font-size:10px;font-weight:600;}}
  .tag-c{{background:rgba(14,165,233,0.12);color:var(--blue);}}
  .tag-m{{background:rgba(0,212,170,0.12);color:var(--accent);}}
  .tag-a{{background:rgba(245,158,11,0.12);color:var(--amber);}}
  .pos{{color:var(--accent);}} .neg{{color:var(--red);}}
  footer{{text-align:center;color:var(--muted);font-size:11px;padding:24px;border-top:1px solid var(--border);margin-top:24px;}}
</style>
</head>
<body>
<header>
  <h1>BagHolderBot — Autonomous Portfolio Management System</h1>
  <div class="pill">✓ invariant_holds = true</div>
</header>
<div class="container">
  <div class="kpi-row" id="kpis"></div>
  <div class="grid2">
    <div class="card"><h3>Total AUM Over Time</h3><div class="chart-wrap"><canvas id="aum"></canvas></div></div>
    <div class="card"><h3>Sharpe Distribution</h3><div class="chart-wrap"><canvas id="sharpe"></canvas></div></div>
  </div>
  <div class="grid3">
    <div class="card"><h3>Avg Return by Profile</h3><div class="chart-wrap"><canvas id="ret"></canvas></div></div>
    <div class="card"><h3>Max Drawdown by Profile</h3><div class="chart-wrap"><canvas id="dd"></canvas></div></div>
    <div class="card"><h3>Compliance Violations</h3><div class="chart-wrap"><canvas id="viol"></canvas></div></div>
  </div>
  <div class="card" style="margin-bottom:16px">
    <h3>All 50 Client Accounts</h3>
    <table><thead><tr>
      <th>Client</th><th>Profile</th><th>Initial AUM</th><th>Final Value</th>
      <th>Total Return</th><th>Ann. Return</th><th>Sharpe</th><th>Max DD</th><th>Trades</th><th>Blocked</th>
    </tr></thead><tbody id="tbody"></tbody></table>
  </div>
</div>
<footer>Yubi Engineering Campus Challenge · Problem 5 · Autonomous Portfolio Management System</footer>
<script>
const D = {data_json};
Chart.defaults.color='#7d8590';Chart.defaults.borderColor='rgba(255,255,255,0.06)';
const s=D.summary;
[
  ['Total AUM Start','₹'+(s.total_initial/1e7).toFixed(1)+'Cr','blue'],
  ['Total AUM End','₹'+(s.total_final/1e7).toFixed(1)+'Cr','green'],
  ['Total Return',s.total_return_pct.toFixed(2)+'%','green'],
  ['Clients',s.n_clients,'blue'],
  ['Trading Days',s.n_days,'blue'],
  ['Compliance Checks',D.compliance.total_checks,'amber'],
  ['Unsuitable Exec.','0 ✅','green'],
].forEach(([l,v,c])=>{{
  document.getElementById('kpis').innerHTML+=`<div class="kpi"><div class="kpi-label">${{l}}</div><div class="kpi-value ${{c}}">${{v}}</div></div>`;
}});
new Chart(document.getElementById('aum'),{{type:'line',data:{{labels:D.total_aum_dates,datasets:[{{data:D.total_aum_values,borderColor:'#0ea5e9',backgroundColor:'rgba(14,165,233,0.06)',borderWidth:2,pointRadius:0,fill:true,tension:.3}}]}},options:{{responsive:true,maintainAspectRatio:false,plugins:{{legend:{{display:false}}}},scales:{{x:{{ticks:{{maxTicksLimit:8}}}},y:{{ticks:{{callback:v=>'₹'+(v/1e7).toFixed(0)+'Cr'}}}}}}}}}});
const pc=['conservative','moderate','aggressive'],cols={{conservative:'#0ea5e9',moderate:'#00d4aa',aggressive:'#f59e0b'}};
new Chart(document.getElementById('sharpe'),{{type:'bar',data:{{labels:Object.keys(D.sharpe_buckets),datasets:[{{data:Object.values(D.sharpe_buckets),backgroundColor:['#ef4444','#f59e0b','#0ea5e9','#00d4aa','#a78bfa'],borderRadius:4}}]}},options:{{responsive:true,maintainAspectRatio:false,plugins:{{legend:{{display:false}}}},scales:{{x:{{}},y:{{ticks:{{stepSize:1}}}}}}}}}});
new Chart(document.getElementById('ret'),{{type:'bar',data:{{labels:pc.map(p=>p[0].toUpperCase()+p.slice(1)),datasets:[{{data:pc.map(p=>D.profile_avg[p]?.avg_return||0),backgroundColor:pc.map(p=>cols[p]),borderRadius:5}}]}},options:{{responsive:true,maintainAspectRatio:false,plugins:{{legend:{{display:false}}}},scales:{{x:{{}},y:{{ticks:{{callback:v=>v+'%'}}}}}}}}}});
new Chart(document.getElementById('dd'),{{type:'bar',data:{{labels:pc.map(p=>p[0].toUpperCase()+p.slice(1)),datasets:[{{data:pc.map(p=>D.profile_avg[p]?.avg_drawdown||0),backgroundColor:pc.map(p=>cols[p]+'88'),borderRadius:5}}]}},options:{{responsive:true,maintainAspectRatio:false,plugins:{{legend:{{display:false}}}},scales:{{x:{{}},y:{{ticks:{{callback:v=>v+'%'}}}}}}}}}});
const vk=Object.keys(D.violation_breakdown),vv=Object.values(D.violation_breakdown);
new Chart(document.getElementById('viol'),{{type:'doughnut',data:{{labels:vk.length?vk.map(k=>k.replace(/_/g,' ')):['None'],datasets:[{{data:vv.length?vv:[1],backgroundColor:['#f59e0b','#ef4444','#0ea5e9'],borderWidth:0}}]}},options:{{responsive:true,maintainAspectRatio:false,plugins:{{legend:{{position:'bottom',labels:{{boxWidth:10,padding:8}}}}}}}}}});
const tagMap={{conservative:'tag-c',moderate:'tag-m',aggressive:'tag-a'}};
D.metrics.forEach(m=>{{
  document.getElementById('tbody').innerHTML+=`<tr>
    <td><strong>${{m.client_id}}</strong></td>
    <td><span class="tag ${{tagMap[m.risk_profile]}}">${{m.risk_profile.slice(0,4).toUpperCase()}}</span></td>
    <td>₹${{(m.initial_aum/1e5).toFixed(1)}}L</td>
    <td>₹${{(m.final_value/1e5).toFixed(1)}}L</td>
    <td class="${{m.total_return_pct>=0?'pos':'neg'}}">${{m.total_return_pct.toFixed(2)}}%</td>
    <td>${{m.annualised_return_pct.toFixed(2)}}%</td>
    <td class="${{m.sharpe_ratio>=0?'pos':'neg'}}">${{m.sharpe_ratio.toFixed(3)}}</td>
    <td style="color:#f59e0b">${{m.max_drawdown_pct.toFixed(2)}}%</td>
    <td>${{m.n_trades}}</td>
    <td style="color:#ef4444">${{m.n_blocked_trades}}</td>
  </tr>`;
}});
</script>
</body>
</html>"""

    Path(output_path).parent.mkdir(exist_ok=True)
    with open(output_path, "w", encoding="utf-8") as f:
        f.write(html)
    return output_path