from __future__ import annotations

from pathlib import Path

from agent_chaos.cli import main

ROOT = Path(__file__).resolve().parents[1]


def test_cli_writes_html_and_junit(tmp_path: Path) -> None:
    code = main(["run", "-c", str(ROOT / "chaos.toml"), "--out", str(tmp_path), "-q"])

    assert code == 0
    html = (tmp_path / "demo-baseline.html").read_text(encoding="utf-8")
    junit = (tmp_path / "demo-baseline.junit.xml").read_text(encoding="utf-8")
    assert "agent-chaos" in html
    assert "<testsuite" in junit


def test_cli_gate_fails_loudly(tmp_path: Path) -> None:
    code = main(
        [
            "run",
            "-c",
            str(ROOT / "chaos.toml"),
            "--out",
            str(tmp_path),
            "--fail-under",
            "101",
            "-q",
        ]
    )
    assert code == 1


def test_cli_reports_missing_config(tmp_path: Path) -> None:
    code = main(["run", "-c", str(tmp_path / "nope.toml"), "-q"])
    assert code == 2
