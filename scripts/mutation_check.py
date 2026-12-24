"""Break the code on purpose, one change at a time. The tests must fail every time."""

import pathlib
import shutil
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parent.parent

MUTANTS = [
    ("values.py", "number *= 1000 if", "number *= 100 if"),
    ("values.py", "number = -number", "pass"),
    ("values.py", "if any(taken[start:end]):", "if False:"),
    ("values.py", 'if m.group(1) == "may" and not m.group(3):', "if False:"),
    ("values.py", "datetime.date(int(year) if year else 2000, month, day)", "pass"),
    ("values.py", '_CURRENCY[m.group(2)], _decimal', '"USD", _decimal'),
    ("grade.py", "if clash:", "if False:"),
    ("grade.py", "if denied:", "if False:"),
    ("grade.py", "return Grade(UNLINKED,", "return Grade(KEPT,"),
    ("grade.py", "return Grade(CHANGED, scope[0].raw)", "return Grade(KEPT, scope[0].raw)"),
    ("grade.py", 'return "the year was dropped"', 'return ""'),
    ("grade.py", 'return "the currency was dropped"', 'return ""'),
    ("grade.py", "if all(negated):", "if False:"),
    ("grade.py", "verdict == KEPT or (allow_unlinked", "verdict != CHANGED or (allow_unlinked"),
    ("cases.py", "_require(result.verdict == KEPT,", "_require(True,"),
    ("analysis.py", "verdict = SOLID if kept == len(column)", "verdict = SOLID if kept"),
    ("analysis.py", "if any(r.high < settings.target", "if any(r.low < settings.target"),
    ("analysis.py", "if all(r.low >= settings.target", "if all(r.high >= settings.target"),
    ("stats.py", "(1.0 if passes == runs else min(1.0, high))", "1.0"),
    ("stats.py", "while wilson(n, n, confidence)[0] < target:", "while False:"),
    ("proof.py", 'if data.get("digest") != _digest(body):', "if False:"),
    ("proof.py", "if again != rows:", "if False:"),
    ("comparison.py", '"worse" if now.high < was.low else "lower"', '"worse"'),
    ("page.py", "escape(reply.error or reply.output)", "reply.error or reply.output"),
    ("report.py", 'c if c.isprintable() else " "', "c"),
    ("runner.py", "if done.returncode:", "if False:"),
    ("cli.py", "return 2\n    except KeyboardInterrupt", "return 0\n    except KeyboardInterrupt"),
]


def main() -> int:
    survivors = []
    with tempfile.TemporaryDirectory() as folder:
        work = pathlib.Path(folder)
        for part in ("factrelay", "tests"):
            shutil.copytree(ROOT / part, work / part, ignore=shutil.ignore_patterns("__pycache__"))
        for number, (name, old, new) in enumerate(MUTANTS, 1):
            path = work / "factrelay" / name
            original = path.read_text(encoding="utf-8")
            if original.count(old) != 1:
                print("mutant %d no longer applies: %s %r" % (number, name, old))
                return 1
            path.write_text(original.replace(old, new), encoding="utf-8")
            done = subprocess.run([sys.executable, "-B", "-m", "unittest", "discover", "-s", "tests", "-t", "."],
                                  cwd=work, capture_output=True, timeout=300)
            path.write_text(original, encoding="utf-8")
            if done.returncode == 0:
                survivors.append("%s: %r -> %r" % (name, old, new))
        clean = subprocess.run([sys.executable, "-B", "-m", "unittest", "discover", "-s", "tests", "-t", "."],
                               cwd=work, capture_output=True, timeout=300)
    if clean.returncode:
        print("the tests fail on the unchanged code")
        return 1
    for line in survivors:
        print("survived:", line)
    print("%d/%d mutants caught" % (len(MUTANTS) - len(survivors), len(MUTANTS)))
    return 1 if survivors else 0


if __name__ == "__main__":
    sys.exit(main())
