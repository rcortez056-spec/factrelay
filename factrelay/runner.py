"""Call the agent that writes the handoff, many times."""

from __future__ import annotations

import importlib
import os
import shlex
import subprocess
import sys
from dataclasses import dataclass
from typing import Callable

from .cases import Suite
from .errors import FactRelayError


@dataclass(frozen=True)
class Reply:
    output: str
    error: str = ""


Agent = Callable[[str], str]


def command_agent(command: str, timeout: float) -> Agent:
    """The command gets the source on stdin and prints its handoff on stdout."""
    args = shlex.split(command, posix=os.name != "nt")
    if os.name == "nt":
        args = [a[1:-1] if len(a) > 1 and a[0] == a[-1] == '"' else a for a in args]
    if not args:
        raise FactRelayError("--cmd is empty")

    def call(source: str) -> str:
        done = subprocess.run(args, input=source, capture_output=True, text=True,
                              encoding="utf-8", errors="replace", timeout=timeout,
                              env={**os.environ, "PYTHONIOENCODING": "utf-8"})
        if done.returncode:
            tail = done.stderr.strip().splitlines()
            raise RuntimeError("exit code %d%s" % (done.returncode, ": " + tail[-1] if tail else ""))
        return done.stdout

    return call


def function_agent(spec: str) -> Agent:
    module_name, _, name = spec.partition(":")
    if not module_name or not name:
        raise FactRelayError("--agent must look like module:function")
    if os.getcwd() not in sys.path:
        sys.path.insert(0, os.getcwd())
    try:
        function = getattr(importlib.import_module(module_name), name)
    except Exception as error:
        raise FactRelayError("cannot load %s: %s" % (spec, error)) from None
    if not callable(function):
        raise FactRelayError("%s is not a function" % spec)
    return function


def call_once(agent: Agent, source: str) -> Reply:
    try:
        output = agent(source)
    except Exception as error:  # the agent's failure is a result, not a crash
        return Reply("", "%s: %s" % (type(error).__name__, str(error)[:300]))
    if not isinstance(output, str):
        return Reply("", "the agent returned %s, not text" % type(output).__name__)
    return Reply(output)


def run_suite(suite: Suite, agent: Agent, runs: int) -> dict[str, list[Reply]]:
    if runs < 1:
        raise FactRelayError("--runs must be at least 1")
    return {case.id: [call_once(agent, case.source) for _ in range(runs)] for case in suite.cases}
