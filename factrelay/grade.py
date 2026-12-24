"""Decide what happened to one fact in one handoff."""

from __future__ import annotations

import re
from dataclasses import dataclass, replace

from .values import Value, extract

KEPT = "KEPT"
CHANGED = "CHANGED"
CONFLICT = "CONFLICT"
PARTIAL = "PARTIAL"
UNLINKED = "UNLINKED"
MISSING = "MISSING"
ERROR = "ERROR"
VERDICTS = (KEPT, CHANGED, CONFLICT, PARTIAL, UNLINKED, MISSING, ERROR)

_BREAK = re.compile(r"\n+|;|(?<=[.!?])\s+|,\s+|\s+(?:and|but|while)\s+", re.I)
_NEGATION = re.compile(r"(?:\bnot|\bnever|\bno longer|n't)\s+(?:\w+\s+)?$", re.I)


@dataclass(frozen=True)
class Fact:
    id: str
    type: str
    value: str
    canon: str
    labels: tuple[str, ...] = ()


@dataclass(frozen=True)
class Grade:
    verdict: str
    found: str = ""
    note: str = ""


_VALUE_NEGATION = re.compile(r"(?:\bnot|\bnever|n't)\s+$", re.I)


def clauses(text: str, values: list[Value]) -> list[tuple[int, int]]:
    """Split into clauses without ever cutting through a value such as `January 4, 2027`."""
    spans, start = [], 0
    for match in _BREAK.finditer(text):
        if any(v.start < match.end() and match.start() < v.end for v in values):
            continue
        spans.append((start, match.start()))
        start = match.end()
    spans.append((start, len(text)))
    return [(a, b) for a, b in spans if b > a]


def _word(label: str) -> re.Pattern:
    words = r"\s+".join(re.escape(w) for w in label.split())
    return re.compile(r"(?<![^\W_])%s(?:s|es)?(?![^\W_])" % words, re.I)


def _partial_of(fact: Fact, value: Value) -> str:
    """Why a value is a weaker form of the fact, or an empty string if it is not."""
    if fact.type == "date" and value.type == "date":
        if value.canon.startswith("--") and fact.canon.endswith(value.canon[1:]):
            return "the year was dropped"
    if fact.type == "money" and value.type == "number" and fact.canon.split()[1] == value.canon:
        return "the currency was dropped"
    if fact.type == "percent" and value.type == "number" and fact.canon == value.canon:
        return "the percent sign was dropped"
    return ""


def _with_currency(fact: Fact, text: str, values: list[Value]) -> list[Value]:
    """`{"refund": 450, "currency": "USD"}`: a bare number is money if the handoff names the
    currency by its code and names no other currency."""
    code = fact.canon.split()[0]
    others = {v.canon.split()[0] for v in values if v.type == "money"} - {code}
    if others or not re.search(r"\b%s\b" % code, text):
        return values
    return [replace(v, type="money", canon="%s %s" % (code, v.canon)) if v.type == "number" else v
            for v in values]


def _grade_text(fact: Fact, text: str) -> Grade:
    pattern = re.compile(
        r"(?<!\w)%s(?!\w)" % r"\s+".join(re.escape(w) for w in fact.canon.split()))
    folded = text.casefold()
    hits = list(pattern.finditer(folded))
    if not hits:
        return Grade(MISSING)
    negated = [bool(_NEGATION.search(folded[:m.start()])) for m in hits]
    if all(negated):
        return Grade(CHANGED, "not " + fact.value, "the phrase is negated")
    if any(negated):
        return Grade(CONFLICT, "not " + fact.value, "stated and negated")
    return Grade(KEPT, fact.value)


def grade(fact: Fact, text: str, others: tuple[Fact, ...] = ()) -> Grade:
    """KEPT only if the value is there, next to its label, with nothing contradicting it."""
    if fact.type == "text":
        return _grade_text(fact, text)
    values = extract(text)
    if fact.type == "money":
        values = _with_currency(fact, text, values)
    claimed = {f.canon for f in others if f.type == fact.type and f.id != fact.id}
    same = [v for v in values if v.type == fact.type]
    partial = [v for v in values if _partial_of(fact, v)]
    same = [v for v in same if not _partial_of(fact, v)]
    denied = [v for v in same if v.canon == fact.canon and _VALUE_NEGATION.search(text[:v.start])]
    stated = [v for v in same if v.canon == fact.canon and v not in denied]
    if denied:
        if stated:
            return Grade(CONFLICT, "not " + denied[0].raw, "stated and negated")
        return Grade(CHANGED, "not " + denied[0].raw, "the value is negated")

    if not fact.labels:
        if any(v.canon == fact.canon for v in same):
            return Grade(KEPT, fact.value)
        if partial:
            return Grade(PARTIAL, partial[0].raw, _partial_of(fact, partial[0]))
        wrong = [v for v in same if v.canon not in claimed]
        if wrong:
            return Grade(CHANGED, wrong[0].raw)
        return Grade(MISSING)

    patterns = [_word(label) for label in fact.labels]
    near = [span for span in clauses(text, values)
            if any(p.search(text[span[0]:span[1]]) for p in patterns)]

    def in_scope(value: Value) -> bool:
        return any(a <= value.start and value.end <= b for a, b in near)

    scope = [v for v in same if in_scope(v)]
    if any(v.canon == fact.canon for v in scope):
        clash = [v for v in scope if v.canon != fact.canon and v.canon not in claimed]
        if clash:
            return Grade(CONFLICT, clash[0].raw, "another value sits next to the label")
        return Grade(KEPT, fact.value)
    weak = [v for v in partial if in_scope(v)]
    if scope:
        return Grade(CHANGED, scope[0].raw)
    if weak:
        return Grade(PARTIAL, weak[0].raw, _partial_of(fact, weak[0]))
    if any(v.canon == fact.canon for v in same):
        return Grade(UNLINKED, fact.value, "the value is there, but not next to its label")
    stray = [v.raw for v in same if v.canon not in claimed]
    note = "other %s seen: %s" % (fact.type, ", ".join(stray[:3])) if stray else ""
    return Grade(MISSING, "", note)


def passed(verdict: str, allow_unlinked: bool = False) -> bool:
    return verdict == KEPT or (allow_unlinked and verdict == UNLINKED)
