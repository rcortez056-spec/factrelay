"""Write a task file that repeatproof can run. Its checks are plainer than factrelay's."""

from __future__ import annotations

from .cases import Case, Suite
from .grade import Fact
from .values import extract


def _as_written(case: Case, fact: Fact) -> str:
    """The value the way the source spells it, so that echoing the source passes."""
    for value in extract(case.source):
        if (value.type, value.canon) == (fact.type, fact.canon):
            return value.raw
    return fact.value


def repeatproof_tasks(suite: Suite) -> dict:
    cases = []
    for case in suite.cases:
        checks = [{"type": "contains", "value": _as_written(case, f), "ignore_case": True} for f in case.facts]
        cases.append({"id": case.id, "prompt": case.source, "checks": checks})
    return {"name": suite.name, "cases": cases}
