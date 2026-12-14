"""JUnit XML output, so any CI can render resilience as pass/fail."""

from __future__ import annotations

import xml.etree.ElementTree as ET

from .. import __version__
from ..runner import ExperimentResult


def render_junit(result: ExperimentResult, min_success_rate: float = 0.8) -> str:
    per_task = result.metrics.per_task
    failures = sum(1 for stats in per_task.values() if stats["success_rate"] < min_success_rate)

    suite = ET.Element("testsuite")
    suite.set("name", f"agent-chaos:{result.config.name}")
    suite.set("tests", str(len(per_task)))
    suite.set("failures", str(failures))
    suite.set("errors", "0")
    suite.set("skipped", "0")
    suite.set("time", f"{sum(run.latency_ms for run in result.runs) / 1000:.3f}")

    properties = ET.SubElement(suite, "properties")
    for key, value in (
        ("resilience_score", str(result.score)),
        ("band", result.band),
        ("seed", str(result.config.seed)),
        ("runs", str(result.metrics.runs)),
        ("generator", f"agent-chaos {__version__}"),
    ):
        prop = ET.SubElement(properties, "property")
        prop.set("name", key)
        prop.set("value", value)

    for task in result.tasks:
        stats = per_task.get(task.id, {"success_rate": 0.0})
        case = ET.SubElement(suite, "testcase")
        case.set("classname", "agent_chaos.task")
        case.set("name", task.id)
        case.set("time", "0")
        if stats["success_rate"] < min_success_rate:
            failure = ET.SubElement(case, "failure")
            failure.set(
                "message",
                f"task success rate {stats['success_rate'] * 100:.0f}% "
                f"is below the {min_success_rate * 100:.0f}% gate",
            )
            failure.text = task.goal

    ET.indent(suite, space="  ")
    return ET.tostring(suite, encoding="unicode")
