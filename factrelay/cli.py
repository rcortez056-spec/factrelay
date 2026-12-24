"""Command line. Exit codes: 0 pass, 1 facts not kept, 2 usage or file problem."""

from __future__ import annotations

import argparse
import json
import sys

from . import __version__, demo, export, page, proof, report
from .analysis import Settings, analyse
from .cases import load_suite
from .comparison import compare
from .errors import FactRelayError
from .runner import Reply, command_agent, function_agent, run_suite
from .stats import clean_runs_needed


def _output_flags(parser):
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--json", action="store_true")
    group.add_argument("--markdown", action="store_true")


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="factrelay", description="Check that facts survive a handoff between agents.")
    parser.add_argument("--version", action="version", version="factrelay " + __version__)
    sub = parser.add_subparsers(dest="command", required=True)

    check = sub.add_parser("check", help="grade one handoff you already have")
    check.add_argument("handoff", help="text file, or - for stdin")
    check.add_argument("--cases", required=True)
    check.add_argument("--case", help="case id (needed if the file has more than one)")

    run = sub.add_parser("run", help="run the agent many times and grade every handoff")
    run.add_argument("cases")
    source = run.add_mutually_exclusive_group(required=True)
    source.add_argument("--cmd", help="command that reads the source on stdin")
    source.add_argument("--agent", help="Python function as module:function")
    run.add_argument("--runs", type=int, default=30)
    run.add_argument("--timeout", type=float, default=120)
    run.add_argument("--proof", help="save every handoff to this file")

    replay = sub.add_parser("replay", help="grade a saved proof again, with no model")
    replay.add_argument("proof")
    replay.add_argument("--cases", help="fail if the case file changed since the proof")

    for command in (check, run):
        command.add_argument("--allow-unlinked", action="store_true",
                             help="count a value that is not next to its label as kept")
    for command in (check, run, replay):
        command.add_argument("--confidence", type=float, default=0.95) if command is run else None
        _output_flags(command)
    for command in (run, replay):
        command.add_argument("--target", type=float, help="kept rate to prove, such as 0.9")

    diff = sub.add_parser("diff", help="compare two proofs")
    diff.add_argument("old")
    diff.add_argument("new")

    html = sub.add_parser("page", help="write an HTML replay page from a proof")
    html.add_argument("proof")
    html.add_argument("--out", required=True)
    html.add_argument("--note", default="")

    need = sub.add_parser("need", help="clean runs needed to prove a target")
    need.add_argument("--target", type=float, required=True)
    need.add_argument("--confidence", type=float, default=0.95)

    tasks = sub.add_parser("export", help="write a repeatproof task file")
    tasks.add_argument("cases")
    tasks.add_argument("--out", required=True)

    show = sub.add_parser("demo", help="a simulated example, no model needed")
    show.add_argument("--proof")
    _output_flags(show)
    return parser


def _show(args, result) -> None:
    if args.json:
        print(report.as_json(result))
    elif args.markdown:
        print(report.markdown(result))
    else:
        print(report.text(result))


def _write(path: str, content: str) -> None:
    try:
        with open(path, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(content)
    except OSError as error:
        raise FactRelayError("cannot write %s: %s" % (path, error.strerror)) from None


def _read_handoff(path: str) -> str:
    try:
        if path == "-":
            return sys.stdin.read()
        with open(path, encoding="utf-8-sig") as handle:
            return handle.read()
    except OSError as error:
        raise FactRelayError("cannot read %s: %s" % (path, error.strerror)) from None
    except UnicodeDecodeError:
        raise FactRelayError("%s is not UTF-8 text" % path) from None


def _check(args) -> int:
    suite = load_suite(args.cases)
    matches = [c for c in suite.cases if args.case in (None, c.id)]
    if len(matches) != 1:
        raise FactRelayError("pick one case with --case: %s" % ", ".join(c.id for c in suite.cases))
    case = matches[0]
    result = analyse((case,), {case.id: [Reply(_read_handoff(args.handoff))]},
                     Settings(allow_unlinked=args.allow_unlinked))
    _show(args, result)
    return result.exit_code


def _run(args) -> int:
    suite = load_suite(args.cases)
    settings = Settings(args.confidence, args.allow_unlinked, args.target)
    agent = command_agent(args.cmd, args.timeout) if args.cmd else function_agent(args.agent)
    replies = run_suite(suite, agent, args.runs)
    result = analyse(suite.cases, replies, settings)
    if args.proof:
        proof.save(args.proof, proof.build(suite, replies, result, settings))
    _show(args, result)
    return result.exit_code


def _dispatch(args) -> int:
    if args.command == "check":
        return _check(args)
    if args.command == "run":
        return _run(args)
    if args.command == "replay":
        cases = load_suite(args.cases) if args.cases else None
        _, _, result, _ = proof.replay(args.proof, args.target, cases)
        _show(args, result)
        return result.exit_code
    if args.command == "diff":
        changes = compare(proof.replay(args.old)[2], proof.replay(args.new)[2])
        for c in changes:
            print("%-6s %s/%s  %.1f%% -> %.1f%%"
                  % (c.status, c.case, c.fact, c.before * 100, c.after * 100))
        return 1 if any(c.status in ("worse", "lower") for c in changes) else 0
    if args.command == "page":
        suite, replies, result, settings = proof.replay(args.proof)
        _write(args.out, page.render(suite, replies, result, settings.allow_unlinked, args.note))
        print("wrote %s" % args.out)
        return 0
    if args.command == "need":
        try:
            runs = clean_runs_needed(args.target, args.confidence)
        except ValueError as error:
            raise FactRelayError(str(error)) from None
        print("%d runs in a row with the fact kept prove %g%%" % (runs, args.target * 100))
        return 0
    if args.command == "export":
        _write(args.out, json.dumps(export.repeatproof_tasks(load_suite(args.cases)), indent=1) + "\n")
        print("wrote %s" % args.out)
        return 0
    suite, replies, settings = demo.suite(), demo.replies(), Settings()
    result = analyse(suite.cases, replies, settings)
    if args.proof:
        proof.save(args.proof, proof.build(suite, replies, result, settings))
    if not (args.json or args.markdown):
        print(demo.NOTE + "\n")
    _show(args, result)
    return result.exit_code


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="replace")
    args = _parser().parse_args(argv)
    try:
        return _dispatch(args)
    except FactRelayError as error:
        print("factrelay: %s" % error, file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        return 2
