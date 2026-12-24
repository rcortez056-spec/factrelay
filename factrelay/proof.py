"""Save every handoff, so the grading can be repeated later with no model."""

from __future__ import annotations

import hashlib
import json

from .analysis import Report, Settings, analyse
from .cases import Case, Suite, parse_case, read_json
from .errors import FactRelayError
from .runner import Reply

FORMAT = 1


def _digest(body: dict) -> str:
    text = json.dumps(body, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(text.encode("utf-8", "surrogatepass")).hexdigest()


def build(suite: Suite, replies: dict[str, list[Reply]], report: Report, settings: Settings) -> dict:
    cases = []
    for case in suite.cases:
        runs = []
        for reply, row in zip(replies[case.id], report.grades[case.id]):
            item = {"output": reply.output, "verdicts": {k: g.verdict for k, g in row.items()}}
            if reply.error:
                item["error"] = reply.error
            runs.append(item)
        cases.append({**case.as_dict(), "runs": runs})
    body = {"factrelay_proof": FORMAT, "name": suite.name,
            "settings": {"confidence": settings.confidence,
                         "allow_unlinked": settings.allow_unlinked},
            "cases": cases}
    return {**body, "digest": _digest(body)}


def save(path: str, proof: dict) -> None:
    try:
        with open(path, "w", encoding="utf-8", newline="\n") as handle:
            json.dump(proof, handle, indent=1, ensure_ascii=True)
            handle.write("\n")
    except OSError as error:
        raise FactRelayError("cannot write %s: %s" % (path, error.strerror)) from None


def load(path: str) -> tuple[Suite, dict[str, list[Reply]], dict, list]:
    """Returns the suite, the saved replies, the saved settings and the saved verdicts."""
    data = read_json(path)
    if not isinstance(data, dict) or data.get("factrelay_proof") != FORMAT:
        raise FactRelayError("%s is not a factrelay proof file" % path)
    body = {k: v for k, v in data.items() if k != "digest"}
    if data.get("digest") != _digest(body):
        raise FactRelayError("%s was edited after it was written (digest mismatch)" % path)
    try:
        cases: list[Case] = []
        replies, verdicts = {}, []
        for item in data["cases"]:
            case = parse_case(item, check_source=False)
            cases.append(case)
            replies[case.id] = [Reply(r["output"], r.get("error", "")) for r in item["runs"]]
            verdicts.append([r["verdicts"] for r in item["runs"]])
        return Suite(data["name"], tuple(cases)), replies, data["settings"], verdicts
    except (KeyError, TypeError, AttributeError):
        raise FactRelayError("%s is missing parts of a proof" % path) from None


def replay(path: str, target: float | None = None, suite: Suite | None = None):
    """Grade the saved handoffs again. Stops if the grading no longer matches the file."""
    saved, replies, settings, verdicts = load(path)
    if suite is not None and [c.as_dict() for c in suite.cases] != [c.as_dict() for c in saved.cases]:
        raise FactRelayError("the case file has changed since this proof was made; run it again")
    chosen = Settings(settings["confidence"], settings["allow_unlinked"], target)
    report = analyse(saved.cases, replies, chosen)
    for case, rows in zip(saved.cases, verdicts):
        again = [{k: g.verdict for k, g in row.items()} for row in report.grades[case.id]]
        if again != rows:
            raise FactRelayError(
                "case %s grades differently now than when the proof was written" % case.id)
    return saved, replies, report, chosen
