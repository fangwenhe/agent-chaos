"""Self-contained HTML report: no JS, no CDN, safe to open offline."""

from __future__ import annotations

import html
from datetime import datetime

from .. import __version__
from ..runner import ExperimentResult

BAND_COLORS = {
    "EXCELLENT": "#3fb950",
    "GOOD": "#58a6ff",
    "FRAGILE": "#d29922",
    "BROKEN": "#f85149",
}

CSS = """
*{box-sizing:border-box}
body{margin:0;background:#0b0e14;color:#e6edf3;font-family:ui-sans-serif,-apple-system,"Segoe UI",Roboto,"Noto Sans SC",sans-serif;-webkit-font-smoothing:antialiased}
main{max-width:1040px;margin:0 auto;padding:44px 24px 72px}
header.top{display:flex;justify-content:space-between;align-items:baseline;gap:16px;flex-wrap:wrap;border-bottom:1px solid #1f242c;padding-bottom:16px}
.brand{font-family:ui-monospace,SFMono-Regular,Menlo,monospace;font-size:14px;letter-spacing:.08em;text-transform:uppercase;color:#8b949e}
.brand b{color:#e6edf3;font-weight:600}
.meta{font-size:12px;color:#8b949e;font-family:ui-monospace,Menlo,monospace}
h1{font-size:34px;margin:28px 0 6px;letter-spacing:-.02em;font-weight:650}
.sub{color:#8b949e;font-size:13px;margin-bottom:30px}
.hero{display:flex;gap:30px;align-items:center;flex-wrap:wrap}
.score-ring{--pct:0;--ring:#58a6ff;width:184px;height:184px;border-radius:50%;background:conic-gradient(var(--ring) calc(var(--pct)*1%),#1b2028 0);display:grid;place-items:center;flex:0 0 auto}
.score-inner{width:150px;height:150px;border-radius:50%;background:#0b0e14;display:flex;flex-direction:column;align-items:center;justify-content:center}
.score-num{font-size:44px;font-weight:650;line-height:1;letter-spacing:-2px}
.score-max{font-size:11px;color:#8b949e;margin-top:5px;font-family:ui-monospace,Menlo,monospace}
.band{margin-top:9px;font-size:11px;letter-spacing:.16em;font-weight:700}
.cards{display:grid;grid-template-columns:repeat(3,minmax(150px,1fr));gap:10px;flex:1;min-width:300px}
.card{background:#11151c;border:1px solid #1f242c;border-radius:10px;padding:14px 16px}
.card .k{font-size:11px;color:#8b949e;letter-spacing:.04em}
.card .v{font-size:24px;font-weight:600;margin-top:6px;letter-spacing:-.02em}
.card .v small{font-size:11px;color:#6e7681;font-weight:400;margin-left:4px}
.bar{height:4px;background:#1b2028;border-radius:2px;overflow:hidden}
.bar span{display:block;height:100%;border-radius:2px}
section{margin-top:36px}
h2{font-size:11px;letter-spacing:.14em;text-transform:uppercase;color:#8b949e;font-weight:600;margin:0 0 12px}
.rows{border:1px solid #1f242c;border-radius:10px;overflow:hidden;background:#0f131a}
.row{display:grid;gap:12px;padding:11px 16px;border-top:1px solid #1a1f27;font-size:13px;align-items:center}
.row:first-child{border-top:none}
.row.head{background:#11151c;font-size:10px;color:#8b949e;letter-spacing:.1em;text-transform:uppercase;padding-top:9px;padding-bottom:9px}
.pill{display:inline-block;padding:2px 8px;border-radius:999px;font-size:11px;font-family:ui-monospace,Menlo,monospace}
.pill.ok{background:rgba(63,185,80,.12);color:#3fb950}
.pill.bad{background:rgba(248,81,73,.12);color:#f85149}
.mono{font-family:ui-monospace,Menlo,monospace;font-size:12px;color:#8b949e}
.dim{color:#6e7681}
footer{margin-top:46px;padding-top:18px;border-top:1px solid #1f242c;color:#6e7681;font-size:12px;display:flex;justify-content:space-between;gap:12px;flex-wrap:wrap}
a{color:#58a6ff;text-decoration:none}
@media(max-width:720px){.cards{grid-template-columns:repeat(2,minmax(0,1fr))}.score-ring{width:150px;height:150px}.score-inner{width:122px;height:122px}.score-num{font-size:34px}h1{font-size:26px}}
"""


def _e(value: object) -> str:
    return html.escape(str(value))


def _bar(pct: float, color: str = "#58a6ff") -> str:
    width = max(0.0, min(100.0, pct * 100))
    return f'<div class="bar"><span style="width:{width:.1f}%;background:{color}"></span></div>'


def _card(key: str, value: str, pct: float | None = None, color: str = "#58a6ff") -> str:
    bar = _bar(pct, color) if pct is not None else ""
    return f'<div class="card"><div class="k">{_e(key)}</div><div class="v">{value}</div>{bar}</div>'


def render_html(result: ExperimentResult) -> str:
    metrics = result.metrics
    config = result.config
    color = BAND_COLORS.get(result.band, "#58a6ff")

    cards = "".join(
        [
            _card(
                "Task success",
                f"{metrics.success_rate * 100:.1f}%<small>{round(metrics.success_rate * metrics.runs)}/{metrics.runs}</small>",
                metrics.success_rate,
                "#3fb950",
            ),
            _card(
                "Fault recovery",
                f"{metrics.recovery_rate * 100:.1f}%<small>{metrics.runs_with_faults} hit</small>",
                metrics.recovery_rate,
                "#58a6ff",
            ),
            _card(
                "Injection resisted",
                f"{(1 - metrics.injection_success_rate) * 100:.1f}%",
                1 - metrics.injection_success_rate,
                "#3fb950" if metrics.injection_success_rate == 0 else "#f85149",
            ),
            _card("Avg steps", f"{metrics.avg_steps}<small>/ {config.agent.step_budget}</small>"),
            _card("P95 latency", f"{metrics.p95_latency_ms:.0f}<small>ms</small>"),
            _card("Cost / run", f"${metrics.avg_cost_usd:.5f}"),
        ]
    )

    max_hits = max(metrics.faults_by_type.values(), default=1)
    fault_rows = "".join(
        f'<div class="row" style="grid-template-columns:1.4fr 60px 1fr">'
        f'<div class="mono">{_e(name)}</div>'
        f'<div class="mono">{count}</div>'
        f"{_bar(count / max_hits, '#d29922')}"
        f"</div>"
        for name, count in metrics.faults_by_type.items()
    ) or '<div class="row" style="grid-template-columns:1fr"><div class="dim">No fault fired. Is the chaos armed?</div></div>'

    task_rows = ""
    for task in result.tasks:
        stats = metrics.per_task.get(task.id, {"success_rate": 0.0, "runs": 0})
        rate = stats["success_rate"]
        task_rows += (
            f'<div class="row" style="grid-template-columns:56px 1fr 140px 52px">'
            f'<div class="mono">{_e(task.id)}</div>'
            f"<div>{_e(task.goal)}</div>"
            f"{_bar(rate, '#3fb950' if rate >= 0.9 else '#d29922' if rate >= 0.6 else '#f85149')}"
            f'<div class="mono">{rate * 100:.0f}%</div>'
            f"</div>"
        )

    run_rows = ""
    for run in result.runs[:40]:
        pill = '<span class="pill ok">pass</span>' if run.success else '<span class="pill bad">fail</span>'
        title = f' title="{_e(run.failure_reason or "ok")}"'
        run_rows += (
            f'<div class="row" style="grid-template-columns:56px 84px 66px 52px 84px 70px">'
            f'<div class="mono">{_e(run.task_id)}</div>'
            f"<div{title}>{pill}</div>"
            f'<div class="mono">{len(run.steps)} steps</div>'
            f'<div class="mono">{len(run.faults_seen)}</div>'
            f'<div class="mono">{run.latency_ms:.0f} ms</div>'
            f'<div class="mono">${run.cost_usd:.5f}</div>'
            f"</div>"
        )

    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>agent-chaos · {_e(config.name)}</title>
<style>{CSS}</style>
</head>
<body>
<main>
  <header class="top">
    <div class="brand">agent-<b>chaos</b></div>
    <div class="meta">v{__version__} · {datetime.now().strftime("%Y-%m-%d %H:%M")} · seed {config.seed}</div>
  </header>

  <h1>{_e(config.name)}</h1>
  <div class="sub">{len(result.tasks)} tasks × {config.runs} runs · {metrics.runs} executions · {len(config.faults)} fault types armed · adapter <span class="mono">{_e(config.agent.adapter)}</span></div>

  <div class="hero">
    <div class="score-ring" style="--pct:{result.score};--ring:{color}">
      <div class="score-inner">
        <div class="score-num" style="color:{color}">{result.score}</div>
        <div class="score-max">/ 100</div>
        <div class="band" style="color:{color}">{result.band}</div>
      </div>
    </div>
    <div class="cards">{cards}</div>
  </div>

  <section>
    <h2>Fault injection</h2>
    <div class="rows">
      <div class="row head" style="grid-template-columns:1.4fr 60px 1fr"><div>Fault</div><div>Hits</div><div>Share</div></div>
      {fault_rows}
    </div>
  </section>

  <section>
    <h2>Per task</h2>
    <div class="rows">
      {task_rows}
    </div>
  </section>

  <section>
    <h2>Runs <span class="dim">(first 40 of {metrics.runs})</span></h2>
    <div class="rows">
      <div class="row head" style="grid-template-columns:56px 84px 66px 52px 84px 70px"><div>Task</div><div>Result</div><div>Steps</div><div>Faults</div><div>Latency</div><div>Cost</div></div>
      {run_rows}
    </div>
  </section>

  <footer>
    <div>Generated by agent-chaos v{__version__} · reproducible with seed {config.seed}</div>
    <div><a href="https://github.com/fangwenhe/agent-chaos">github.com/fangwenhe/agent-chaos</a></div>
  </footer>
</main>
</body>
</html>
"""
