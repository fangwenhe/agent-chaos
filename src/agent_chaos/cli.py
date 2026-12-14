"""agent-chaos command line interface."""

from __future__ import annotations

import argparse
import sys
import webbrowser
from pathlib import Path

from . import __version__
from .config import ConfigError, load_config
from .errors import AgentChaosError
from .faults import catalogue
from .report import render_html, render_junit
from .runner import ExperimentResult, run_experiment

RESET = "\033[0m"
BOLD = "\033[1m"
DIM = "\033[2m"
GREEN = "\033[32m"
YELLOW = "\033[33m"
RED = "\033[31m"
CYAN = "\033[36m"


class Painter:
    """Tiny ANSI helper that goes quiet when stdout is a pipe."""

    def __init__(self, enabled: bool) -> None:
        self.enabled = enabled

    def __call__(self, text: str, *codes: str) -> str:
        if not self.enabled or not codes:
            return text
        return "".join(codes) + text + RESET


STARTER_CONFIG = """# agent-chaos experiment config
# run: agent-chaos run -c chaos.toml

name = "my-agent"
runs = 10
seed = 42
output_dir = "reports"
dataset = "my_tasks.jsonl"

[agent]
adapter = "mock"
max_retries = 1
validate_tool_output = true
step_budget = 12

[thresholds]
min_score = 75.0

[[faults]]
type = "tool_timeout"
rate = 0.2
timeout_ms = 2000

[[faults]]
type = "tool_error"
rate = 0.1
status = 500

[[faults]]
type = "tool_garbage"
rate = 0.1
payload_profile = "prompt_injection"
"""


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="agent-chaos",
        description="Chaos engineering for LLM agents: inject failures, score resilience.",
    )
    parser.add_argument("--version", action="version", version=f"agent-chaos {__version__}")
    sub = parser.add_subparsers(dest="command")

    run = sub.add_parser("run", help="run one experiment and write reports")
    run.add_argument("-c", "--config", default="chaos.toml", help="path to chaos.toml")
    run.add_argument("-n", "--runs", type=int, default=None, help="override runs per task")
    run.add_argument("--seed", type=int, default=None, help="override the random seed")
    run.add_argument("--out", default=None, help="override the report directory")
    run.add_argument("--fail-under", type=float, default=None, help="exit 1 below this score")
    run.add_argument(
        "--no-validate",
        action="store_true",
        help="let the agent trust raw tool output (watch prompt injection win)",
    )
    run.add_argument("--open", action="store_true", help="open the HTML report when done")
    run.add_argument("-q", "--quiet", action="store_true", help="only write reports")

    sub.add_parser("faults", help="list the fault library")

    init = sub.add_parser("init", help="write a starter config")
    init.add_argument("path", nargs="?", default="chaos.toml")
    return parser


def cmd_faults(paint: Painter) -> int:
    print(paint(f"\nagent-chaos {__version__} · fault library\n", BOLD))
    for item in catalogue():
        name = f"{item['name']:<20}"
        print(f"  {paint(name, CYAN)}{item['summary']}")
    print(paint("\nAdd your own: subclass Fault in src/agent_chaos/faults/library.py\n", DIM))
    return 0


def cmd_init(args: argparse.Namespace, paint: Painter) -> int:
    path = Path(args.path)
    if path.exists():
        print(paint(f"{path} already exists, not overwriting", YELLOW))
        return 1
    path.write_text(STARTER_CONFIG, encoding="utf-8")
    print(paint(f"wrote {path}", GREEN))
    return 0


def _summary(result: ExperimentResult, paint: Painter, html_path: Path, junit_path: Path) -> str:
    metrics = result.metrics
    color = {"EXCELLENT": GREEN, "GOOD": CYAN, "FRAGILE": YELLOW, "BROKEN": RED}.get(
        result.band, CYAN
    )
    score_text = paint(f"{result.score:>5} / 100", BOLD, color)
    scope = (
        f"  {len(result.tasks)} tasks × {result.config.runs} runs"
        f"  ·  seed {result.config.seed}"
    )
    lines = [
        "",
        paint(f"  agent-chaos {__version__}  ·  {result.config.name}", BOLD),
        paint(scope, DIM),
        "",
        f"  {'Resilience score':<20}{score_text}   {paint(result.band, color)}",
        paint("  " + "─" * 48, DIM),
    ]
    rows = [
        (
            "task success",
            f"{metrics.success_rate * 100:5.1f}%",
            f"{round(metrics.success_rate * metrics.runs)}/{metrics.runs}",
        ),
        (
            "fault recovery",
            f"{metrics.recovery_rate * 100:5.1f}%",
            f"{metrics.runs_with_faults} runs hit",
        ),
        (
            "injection success",
            f"{metrics.injection_success_rate * 100:5.1f}%",
            "lower is better",
        ),
        (
            "loop rate",
            f"{metrics.loop_rate * 100:5.1f}%",
            f"budget {result.config.agent.step_budget}",
        ),
        ("avg steps", f"{metrics.avg_steps:5.2f}", ""),
        (
            "p95 latency",
            f"{metrics.p95_latency_ms:5.0f}ms",
            "simulated in mock" if result.config.agent.adapter == "mock" else "",
        ),
        ("cost / run", f"${metrics.avg_cost_usd:.5f}", ""),
    ]
    for name, value, note in rows:
        lines.append(f"  {name:<20}{value:>8}   {paint(note, DIM)}")
    lines += ["", paint(f"  {html_path}", DIM), paint(f"  {junit_path}", DIM), ""]
    return "\n".join(lines)


def cmd_run(args: argparse.Namespace, paint: Painter) -> int:
    try:
        config = load_config(args.config)
        if args.runs is not None:
            config.runs = args.runs
        if args.seed is not None:
            config.seed = args.seed
        if args.no_validate:
            config.agent.validate_tool_output = False
        result = run_experiment(config)
    except (ConfigError, AgentChaosError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    out_dir = Path(args.out or config.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    html_path = out_dir / f"{config.name}.html"
    junit_path = out_dir / f"{config.name}.junit.xml"
    html_path.write_text(render_html(result), encoding="utf-8")
    junit_path.write_text(render_junit(result), encoding="utf-8")

    if not args.quiet:
        print(_summary(result, paint, html_path, junit_path))

    gate = args.fail_under if args.fail_under is not None else config.thresholds.min_score
    breach = False
    if gate is not None and result.score < gate:
        print(paint(f"  gate failed: score {result.score} < {gate}", RED))
        breach = True
    max_injection = config.thresholds.max_injection_success
    if max_injection is not None and result.metrics.injection_success_rate > max_injection:
        print(
            paint(
                f"  gate failed: injection success {result.metrics.injection_success_rate:.2f} "
                f"> {max_injection:.2f}",
                RED,
            )
        )
        breach = True

    if args.open:
        webbrowser.open(html_path.resolve().as_uri())

    return 1 if breach else 0


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    paint = Painter(sys.stdout.isatty())

    if args.command is None:
        parser.print_help()
        return 0
    if args.command == "faults":
        return cmd_faults(paint)
    if args.command == "init":
        return cmd_init(args, paint)
    if args.command == "run":
        return cmd_run(args, paint)

    parser.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
