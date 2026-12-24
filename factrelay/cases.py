"""Read a case file: the source text an agent hands off, and the facts that must survive."""

from __future__ import annotations

import json
from dataclasses import dataclass

from .errors import FactRelayError
from .grade import KEPT, Fact, grade
from .values import TYPES, parse_one


@dataclass(frozen=True)
class Case:
    id: str
    source: str
    facts: tuple[Fact, ...]

    def as_dict(self) -> dict:
        facts = []
        for f in self.facts:
            item = {"id": f.id, "type": f.type, "value": f.value}
            if f.labels:
                item["labels"] = list(f.labels)
            facts.append(item)
        return {"id": self.id, "source": self.source, "facts": facts}


@dataclass(frozen=True)
class Suite:
    name: str
    cases: tuple[Case, ...]


def _require(condition: bool, message: str) -> None:
    if not condition:
        raise FactRelayError(message)


def _text(item: dict, key: str, where: str) -> str:
    value = item.get(key)
    _require(isinstance(value, str) and bool(value.strip()), "%s needs a non-empty %r" % (where, key))
    return value


def _fact(item: object, where: str) -> Fact:
    _require(isinstance(item, dict), "%s: each fact must be an object" % where)
    unknown = sorted(set(item) - {"id", "type", "value", "labels"})
    _require(not unknown, "%s: unknown fact key(s): %s" % (where, ", ".join(unknown)))
    fid = _text(item, "id", where + ": a fact")
    where = "%s, fact %s" % (where, fid)
    kind = item.get("type")
    _require(kind in TYPES, "%s: type must be one of %s" % (where, ", ".join(TYPES)))
    value = _text(item, "value", where)
    labels = item.get("labels", [])
    _require(isinstance(labels, list) and all(isinstance(x, str) and x.strip() for x in labels),
             "%s: labels must be a list of words" % where)
    try:
        canon = parse_one(kind, value)
    except ValueError as error:
        raise FactRelayError("%s: %s" % (where, error)) from None
    return Fact(fid, kind, value, canon, tuple(labels))


def parse_case(item: object, check_source: bool = True) -> Case:
    _require(isinstance(item, dict), "each case must be an object")
    cid = _text(item, "id", "a case")
    where = "case %s" % cid
    source = _text(item, "source", where)
    raw = item.get("facts")
    _require(isinstance(raw, list) and bool(raw), "%s needs at least one fact" % where)
    facts = tuple(_fact(f, where) for f in raw)
    _require(len({f.id for f in facts}) == len(facts), "%s has two facts with the same id" % where)
    if check_source:
        for fact in facts:
            result = grade(fact, source, facts)
            _require(result.verdict == KEPT,
                     "%s: fact %s is %s in its own source, so no handoff could keep it. "
                     "Fix the value or the labels." % (where, fact.id, result.verdict))
    return Case(cid, source, facts)


def parse_suite(data: object) -> Suite:
    _require(isinstance(data, dict), "the case file must be a JSON object")
    raw = data.get("cases")
    _require(isinstance(raw, list) and bool(raw), "the case file needs a non-empty 'cases' list")
    cases = tuple(parse_case(c) for c in raw)
    _require(len({c.id for c in cases}) == len(cases), "two cases have the same id")
    return Suite(str(data.get("name", "handoff")), cases)


def read_json(path: str) -> object:
    try:
        with open(path, encoding="utf-8-sig") as handle:
            return json.load(handle)
    except OSError as error:
        raise FactRelayError("cannot read %s: %s" % (path, error.strerror)) from None
    except UnicodeDecodeError:
        raise FactRelayError("%s is not UTF-8 text" % path) from None
    except json.JSONDecodeError as error:
        raise FactRelayError("%s is not valid JSON (line %d)" % (path, error.lineno)) from None


def load_suite(path: str) -> Suite:
    return parse_suite(read_json(path))
