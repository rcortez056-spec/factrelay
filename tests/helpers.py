import contextlib
import io
import json
import os
import tempfile
import unittest

from factrelay.cli import main
from factrelay.grade import Fact
from factrelay.values import parse_one


def fact(kind, value, *labels, fid="f"):
    return Fact(fid, kind, value, parse_one(kind, value), labels)


def cli(*argv):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = main(list(argv))
    return code, out.getvalue(), err.getvalue()


def case_data(source="Refund $450 on order ORD-1182.", facts=None, cid="c"):
    facts = facts or [{"id": "amount", "type": "money", "value": "$450", "labels": ["refund"]},
                      {"id": "order", "type": "id", "value": "ORD-1182", "labels": ["order"]}]
    return {"id": cid, "source": source, "facts": facts}


class TempCase(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.dir = folder.name

    def path(self, name):
        return os.path.join(self.dir, name)

    def write(self, name, content):
        path = self.path(name)
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(content if isinstance(content, str) else json.dumps(content))
        return path

    def read(self, name):
        with open(self.path(name), encoding="utf-8") as handle:
            return handle.read()
