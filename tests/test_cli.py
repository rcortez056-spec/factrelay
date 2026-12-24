import json
import sys

from .helpers import TempCase, case_data, cli

PY = '"%s"' % sys.executable.replace("\\", "/")


class Cli(TempCase):
    def cases(self):
        return self.write("c.json", {"cases": [case_data()]})

    def echo(self):
        return PY + ' -c "import sys; print(sys.stdin.read())"'

    def test_check_pass_and_fail(self):
        good = self.write("good.txt", "Refund $450 on order ORD-1182.")
        bad = self.write("bad.txt", "Refund $540 on order ORD-1182.")
        self.assertEqual(cli("check", good, "--cases", self.cases())[0], 0)
        code, out, _ = cli("check", bad, "--cases", self.cases())
        self.assertEqual(code, 1)
        self.assertIn("$540", out)

    def test_check_allow_unlinked(self):
        path = self.write("h.txt", "Paid $450. Order ORD-1182.")
        self.assertEqual(cli("check", path, "--cases", self.cases())[0], 1)
        self.assertEqual(cli("check", path, "--cases", self.cases(), "--allow-unlinked")[0], 0)

    def test_check_needs_a_case_when_there_are_two(self):
        cases = self.write("two.json", {"cases": [case_data(cid="a"), case_data(cid="b")]})
        path = self.write("h.txt", "x")
        self.assertEqual(cli("check", path, "--cases", cases)[0], 2)
        self.assertEqual(cli("check", path, "--cases", cases, "--case", "b")[0], 1)

    def test_check_missing_handoff(self):
        self.assertEqual(cli("check", self.path("no"), "--cases", self.cases())[0], 2)

    def test_run_saves_a_proof_and_replay_agrees(self):
        cases, out = self.cases(), self.path("p.json")
        self.assertEqual(cli("run", cases, "--cmd", self.echo(), "--runs", "3", "--proof", out)[0], 0)
        self.assertEqual(cli("replay", out, "--cases", cases)[0], 0)
        self.assertEqual(cli("replay", out, "--target", "0.9")[0], 1)

    def test_run_needs_a_source(self):
        with self.assertRaises(SystemExit):
            cli("run", self.cases())

    def test_json_output(self):
        code, out, _ = cli("demo", "--json")
        self.assertEqual((code, json.loads(out)["verdict"]), (1, "FAIL"))

    def test_markdown_output_escapes_pipes(self):
        path = self.write("h.txt", "x")
        cases = self.write("p.json", {"cases": [case_data(cid="a|b")]})
        self.assertIn("a\\|b", cli("check", path, "--cases", cases, "--markdown")[1])

    def test_demo_says_it_is_simulated(self):
        self.assertIn("Simulated", cli("demo")[1])

    def test_control_characters_are_removed_from_the_table(self):
        path = self.write("h.txt", "x")
        cases = self.write("k.json", {"cases": [case_data(cid="a\x1b[31m")]})
        self.assertNotIn("\x1b", cli("check", path, "--cases", cases)[1])

    def test_need(self):
        self.assertIn("35 runs", cli("need", "--target", "0.9")[1])

    def test_need_bad_target(self):
        self.assertEqual(cli("need", "--target", "1")[0], 2)

    def test_export(self):
        out = self.path("t.json")
        self.assertEqual(cli("export", self.cases(), "--out", out)[0], 0)
        self.assertEqual(len(json.loads(self.read("t.json"))["cases"]), 1)

    def test_page(self):
        cli("demo", "--proof", self.path("p.json"))
        self.assertEqual(cli("page", self.path("p.json"), "--out", self.path("x.html"))[0], 0)
        self.assertIn("ORD-1182", self.read("x.html"))

    def test_diff(self):
        a, b = self.path("a.json"), self.path("b.json")
        cli("run", self.cases(), "--cmd", self.echo(), "--runs", "2", "--proof", a)
        cli("run", self.cases(), "--cmd", PY + ' -c "print(1)"', "--runs", "2", "--proof", b)
        self.assertEqual(cli("diff", a, a)[0], 0)
        self.assertEqual(cli("diff", a, b)[0], 1)

    def test_bad_file_is_exit_2_with_one_line(self):
        code, _, err = cli("replay", self.path("nope"))
        self.assertEqual(code, 2)
        self.assertEqual(len(err.strip().splitlines()), 1)

    def test_version(self):
        with self.assertRaises(SystemExit) as caught:
            cli("--version")
        self.assertEqual(caught.exception.code, 0)
