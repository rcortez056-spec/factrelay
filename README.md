# factrelay

[![CI](https://github.com/rcortez056-spec/factrelay/actions/workflows/ci.yml/badge.svg)](https://github.com/rcortez056-spec/factrelay/actions/workflows/ci.yml)

**Do the facts survive the handoff?** One agent is told to refund $450. The next one receives $540.

factrelay runs the handoff many times, checks every fact in every run, and reports how often each one arrived intact, with a range and a saved proof that anyone can re-check without a model. Python 3.11+, standard library only.

## Try it (no model, no key)

```bash
pip install git+https://github.com/rcortez056-spec/factrelay
factrelay demo
```

The demo is simulated: its handoffs were scripted to show each kind of failure.

```
verdict  case    fact      expected         kept  range       what happened          got instead
FLAKY    refund  amount    $450             8/10  49.0-94.3%  CHANGED 1, UNLINKED 1  $540 (1), $450 (1)
FLAKY    refund  order     ORD-1182         9/10  59.6-98.2%  CHANGED 1              ORD-1128 (1)
FLAKY    refund  deadline  2027-01-04       8/10  49.0-94.3%  PARTIAL 1, CHANGED 1   January 4 (1), 2027-01-14 (1)
FLAKY    refund  receipt   sam@example.com  9/10  59.6-98.2%  MISSING 1

RESULT: FAIL
```

[docs/replay.html](docs/replay.html) is the same run as a page you can download and open, showing every handoff.

## Use it on your agent

1. Write a case file: the text one agent hands off, and the facts that must survive.

```json
{"cases": [{
  "id": "refund",
  "source": "Customer wants a refund of $450 for order ORD-1182.",
  "facts": [
    {"id": "amount", "type": "money", "value": "$450", "labels": ["refund"]},
    {"id": "order", "type": "id", "value": "ORD-1182", "labels": ["order"]}
  ]
}]}
```

2. Point factrelay at the agent that writes the handoff. A command reads the source on stdin and prints the handoff. A Python function takes a string and returns one.

```bash
factrelay run cases.json --cmd "python my_agent.py" --runs 50 --proof proof.json
factrelay run cases.json --agent my_module:handoff --runs 50 --target 0.9 --proof proof.json
```

3. Commit the proof and check it in CI, with no model and no cost.

```bash
factrelay replay proof.json --cases cases.json --target 0.9
```

Already have one handoff to check? `factrelay check handoff.txt --cases cases.json`

## What each result means

| Result | Meaning |
|---|---|
| `KEPT` | The value is there and next to its label |
| `CHANGED` | A different value sits next to the label, or the value is negated |
| `CONFLICT` | Both the right value and a wrong one are stated |
| `PARTIAL` | The year, currency or percent sign was dropped |
| `UNLINKED` | The value is there, but not next to its label |
| `MISSING` | Not found |
| `ERROR` | The agent failed |

Fact types: `money`, `date`, `percent`, `id`, `email`, `number`, `text`. Writing a value another way still counts: `$450`, `450 dollars` and `$450.00` are equal, and so are `2027-01-04` and `January 4, 2027`.

A fact is `SOLID` if every run kept it, `BROKEN` if none did, and `FLAKY` otherwise. Without `--target`, the result is `PASS` only if every fact is solid. With `--target 0.9` it is `PROVEN`, `NOT SETTLED` or `FAILED`, judged per fact on the 95% Wilson range. `factrelay need --target 0.9` says 35 clean runs are required.

Exit codes: `0` pass, `1` facts not kept, `2` usage or file problem.

## Other commands

- `factrelay diff old.json new.json` compares two proofs, for example before and after a prompt change.
- `factrelay page proof.json --out replay.html` writes the replay page.
- `factrelay export cases.json --out tasks.json` writes a task file for [repeatproof](https://github.com/rcortez056-spec/repeatproof). Its checks are plain "contains" checks on the source's spelling, so they are stricter about wording and do not look at labels.

## One live run

On 2026-12-25, 10 separate Claude Haiku agents (Claude Code subagents, not the raw API) each wrote the refund handoff from [examples/cases.json](examples/cases.json). Every handoff is saved in [examples/live/proof.json](examples/live/proof.json).

| Fact | Kept |
|---|---|
| amount, order, receipt | 10/10 |
| deadline | 8/10 |

The two `UNLINKED` results had the right date but did not put "deadline" or "due" next to it ("must be processed by January 4, 2027"). That is a false alarm from label matching, so the run ends in `FAIL`. One case and 10 runs do not prove a rate.

```bash
factrelay replay examples/live/proof.json --cases examples/cases.json
```

## Honest limits

- **One small live run so far** (below). Not yet run against a model provider's API; the test suite uses scripted and stand-in agents.
- It reads patterns, not meaning. Values written in words ("four hundred fifty") are not recognized.
- Labels are matched within a clause, split at sentences, lines, semicolons, commas, "and", "but" and "while". `Refund approved, $450` is reported as `UNLINKED`. Add more labels, or use `--allow-unlinked`.
- A `text` fact is matched word for word, apart from case and spacing. A paraphrase counts as `MISSING`.
- Negation is only caught right next to the value or phrase.
- Dates are read as month/day/year when written with slashes. Money covers `$`, `€`, `£` and USD, EUR, GBP.
- The digest in a proof detects accidental or casual edits. It is not a signature.
- The range assumes runs are independent. Caching breaks that.

## Related work

[handoffdrop](https://github.com/rashedhasan090/handoffdrop) checks whether a user's constraints are dropped or weakened across agent handoffs. factrelay looks at a different thing: whether specific values arrive correct, and how often over repeated runs.

## Development

```bash
python -W error -m unittest discover -s tests -t .
python scripts/mutation_check.py
```

MIT license. Built by Ramon Cortez.
