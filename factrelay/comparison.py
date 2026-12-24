"""Compare two proofs fact by fact."""

from __future__ import annotations

from dataclasses import dataclass

from .analysis import Report
from .errors import FactRelayError


@dataclass(frozen=True)
class Change:
    case: str
    fact: str
    before: float
    after: float
    status: str  # "worse", "lower", "same", "better"


def compare(old: Report, new: Report) -> list[Change]:
    """`worse` means the two ranges do not overlap. `lower` is a drop that could be chance."""
    before = {(r.case, r.fact): r for r in old.facts}
    after = {(r.case, r.fact): r for r in new.facts}
    gone = sorted(set(before) - set(after))
    if gone:
        raise FactRelayError("the new proof is missing facts: %s"
                             % ", ".join("%s/%s" % key for key in gone))
    changes = []
    for key, now in after.items():
        was = before.get(key)
        if was is None:
            continue
        if now.value != was.value:
            raise FactRelayError("%s/%s expects a different value in the two proofs" % key)
        a, b = was.kept / was.runs, now.kept / now.runs
        status = "same" if a == b else "better" if b > a else "worse" if now.high < was.low else "lower"
        changes.append(Change(key[0], key[1], a, b, status))
    return changes
