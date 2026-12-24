"""Plain text, Markdown and JSON views of a report."""

from __future__ import annotations

import json
from dataclasses import asdict

from .analysis import Report


def _clean(text: str, limit: int = 40) -> str:
    """One line, no control characters: agent output must not drive the terminal."""
    text = "".join(c if c.isprintable() else " " for c in text)
    text = " ".join(text.split())
    return text if len(text) <= limit else text[: limit - 3] + "..."


def _row(result) -> tuple[str, ...]:
    failures = ", ".join("%s %d" % (name, n) for name, n in result.outcomes if name != "KEPT")
    wrong = ", ".join("%s (%d)" % (_clean(found), n) for found, n in result.wrong)
    return (result.verdict, _clean(result.case), _clean(result.fact), _clean(result.value),
            "%d/%d" % (result.kept, result.runs),
            "%.1f-%.1f%%" % (result.low * 100, result.high * 100), failures, wrong)


_HEAD = ("verdict", "case", "fact", "expected", "kept", "range", "what happened", "got instead")


def text(report: Report) -> str:
    rows = [_HEAD] + [_row(r) for r in report.facts]
    widths = [max(len(row[i]) for row in rows) for i in range(len(_HEAD))]
    lines = ["  ".join(cell.ljust(w) for cell, w in zip(row, widths)).rstrip() for row in rows]
    return "\n".join(lines + ["", "RESULT: %s" % report.verdict])


def markdown(report: Report) -> str:
    def cell(value: str) -> str:
        for mark in ("\\", "|", "`", "[", "]", "<", "*", "_"):
            value = value.replace(mark, "\\" + mark)
        return value or "-"

    lines = ["| %s |" % " | ".join(_HEAD), "|" + "---|" * len(_HEAD)]
    lines += ["| %s |" % " | ".join(cell(c) for c in _row(r)) for r in report.facts]
    return "\n".join(lines + ["", "**Result: %s**" % report.verdict])


def as_json(report: Report) -> str:
    return json.dumps({"verdict": report.verdict, "facts": [asdict(r) for r in report.facts]}, indent=1)
