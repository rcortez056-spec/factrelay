"""Turn graded runs into a verdict for each fact and for the whole suite."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass

from .cases import Case
from .errors import FactRelayError
from .grade import ERROR, Grade, grade, passed
from .runner import Reply
from .stats import wilson

SOLID, FLAKY, BROKEN = "SOLID", "FLAKY", "BROKEN"
PASS, FAIL = "PASS", "FAIL"
PROVEN, NOT_SETTLED, FAILED = "PROVEN", "NOT SETTLED", "FAILED"


@dataclass(frozen=True)
class Settings:
    confidence: float = 0.95
    allow_unlinked: bool = False
    target: float | None = None

    def __post_init__(self):
        if not 0 < self.confidence < 1:
            raise FactRelayError("confidence must be between 0 and 1")
        if self.target is not None and not 0 < self.target < 1:
            raise FactRelayError("target must be between 0 and 1")


@dataclass(frozen=True)
class FactResult:
    case: str
    fact: str
    value: str
    kept: int
    runs: int
    low: float
    high: float
    verdict: str
    outcomes: tuple[tuple[str, int], ...]
    wrong: tuple[tuple[str, int], ...]


@dataclass(frozen=True)
class Report:
    facts: tuple[FactResult, ...]
    verdict: str
    grades: dict[str, list[dict[str, Grade]]]

    @property
    def exit_code(self) -> int:
        return 0 if self.verdict in (PASS, PROVEN) else 1


def grade_reply(case: Case, reply: Reply) -> dict[str, Grade]:
    if reply.error:
        return {f.id: Grade(ERROR, "", reply.error) for f in case.facts}
    return {f.id: grade(f, reply.output, case.facts) for f in case.facts}


def analyse(cases: tuple[Case, ...], replies: dict[str, list[Reply]], settings: Settings) -> Report:
    results, grades = [], {}
    for case in cases:
        rows = [grade_reply(case, reply) for reply in replies[case.id]]
        if not rows:
            raise FactRelayError("case %s has no runs" % case.id)
        grades[case.id] = rows
        for fact in case.facts:
            column = [row[fact.id] for row in rows]
            kept = sum(passed(g.verdict, settings.allow_unlinked) for g in column)
            low, high = wilson(kept, len(column), settings.confidence)
            verdict = SOLID if kept == len(column) else BROKEN if kept == 0 else FLAKY
            wrong = Counter(g.found for g in column
                            if g.found and not passed(g.verdict, settings.allow_unlinked))
            results.append(FactResult(
                case.id, fact.id, fact.value, kept, len(column), low, high, verdict,
                tuple(Counter(g.verdict for g in column).most_common()),
                tuple(wrong.most_common(3))))
    return Report(tuple(results), _judge(results, settings), grades)


def _judge(results: list[FactResult], settings: Settings) -> str:
    if settings.target is None:
        return PASS if all(r.verdict == SOLID for r in results) else FAIL
    if any(r.high < settings.target for r in results):
        return FAILED
    if all(r.low >= settings.target for r in results):
        return PROVEN
    return NOT_SETTLED
