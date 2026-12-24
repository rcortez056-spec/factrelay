import json

from factrelay import demo, page, proof
from factrelay.analysis import Settings, analyse
from factrelay.cases import parse_suite
from factrelay.comparison import compare
from factrelay.errors import FactRelayError
from factrelay.export import repeatproof_tasks
from factrelay.runner import Reply

from .helpers import TempCase, case_data

GOOD = "Refund $450 on order ORD-1182."


def made(outputs, settings=Settings()):
    suite = parse_suite({"cases": [case_data()]})
    replies = {"c": [Reply(o) for o in outputs]}
    return suite, replies, analyse(suite.cases, replies, settings)


class Analysis(TempCase):
    def test_all_kept_passes(self):
        result = made([GOOD] * 3)[2]
        self.assertEqual((result.verdict, result.exit_code), ("PASS", 0))

    def test_one_change_is_flaky(self):
        result = made([GOOD, GOOD.replace("450", "540")])[2]
        self.assertEqual((result.facts[0].verdict, result.verdict), ("FLAKY", "FAIL"))

    def test_never_kept_is_broken(self):
        self.assertEqual(made(["nothing"] * 2)[2].facts[0].verdict, "BROKEN")

    def test_error_runs_count_against(self):
        suite, _, _ = made([GOOD])
        result = analyse(suite.cases, {"c": [Reply("", "boom")]}, Settings())
        self.assertEqual(result.facts[0].outcomes, (("ERROR", 1),))

    def test_target_proven(self):
        self.assertEqual(made([GOOD] * 40, Settings(target=0.9))[2].verdict, "PROVEN")

    def test_target_not_settled(self):
        self.assertEqual(made([GOOD] * 5, Settings(target=0.9))[2].verdict, "NOT SETTLED")

    def test_target_failed(self):
        self.assertEqual(made(["no"] * 20, Settings(target=0.9))[2].verdict, "FAILED")

    def test_bad_target(self):
        with self.assertRaises(FactRelayError):
            Settings(target=2)

    def test_bad_confidence(self):
        with self.assertRaises(FactRelayError):
            Settings(confidence=0)

    def test_no_runs(self):
        suite, _, _ = made([GOOD])
        with self.assertRaises(FactRelayError):
            analyse(suite.cases, {"c": []}, Settings())


class Proofs(TempCase):
    def saved(self, outputs, name="p.json"):
        suite, replies, result = made(outputs)
        proof.save(self.path(name), proof.build(suite, replies, result, Settings()))
        return self.path(name)

    def test_replay_gives_the_same_report(self):
        outputs = [GOOD, "Refund $540 on order ORD-1182."]
        self.assertEqual(proof.replay(self.saved(outputs))[2].facts, made(outputs)[2].facts)

    def test_edit_is_detected(self):
        path = self.saved([GOOD])
        self.write("p.json", self.read("p.json").replace("$450 on", "$451 on"))
        with self.assertRaisesRegex(FactRelayError, "edited"):
            proof.replay(path)

    def test_resealed_verdict_is_detected(self):
        path = self.saved(["Refund $540 on order ORD-1182."])
        data = json.loads(self.read("p.json"))
        data.pop("digest")
        data["cases"][0]["runs"][0]["verdicts"]["amount"] = "KEPT"
        data["digest"] = proof._digest(data)
        self.write("p.json", data)
        with self.assertRaisesRegex(FactRelayError, "differently"):
            proof.replay(path)

    def test_missing_parts(self):
        data = {"factrelay_proof": 1}
        data["digest"] = proof._digest({"factrelay_proof": 1})
        with self.assertRaisesRegex(FactRelayError, "missing parts"):
            proof.replay(self.write("p.json", data))

    def test_not_a_proof(self):
        with self.assertRaisesRegex(FactRelayError, "not a factrelay"):
            proof.replay(self.write("p.json", {"a": 1}))

    def test_changed_case_file(self):
        path = self.saved([GOOD])
        other = parse_suite({"cases": [case_data(cid="other")]})
        with self.assertRaisesRegex(FactRelayError, "changed"):
            proof.replay(path, suite=other)

    def test_odd_characters_survive(self):
        path = self.saved([GOOD + " \ud800 € \x1b"])
        self.assertEqual(proof.replay(path)[2].verdict, "PASS")

    def test_cannot_write(self):
        with self.assertRaises(FactRelayError):
            proof.save(self.dir, {})


class Comparing(TempCase):
    def test_statuses(self):
        good, bad = made([GOOD] * 30)[2], made(["no"] * 30)[2]
        self.assertEqual({c.status for c in compare(good, bad)}, {"worse"})
        self.assertEqual({c.status for c in compare(bad, good)}, {"better"})
        self.assertEqual({c.status for c in compare(good, good)}, {"same"})

    def test_small_drop_is_only_lower(self):
        old = made([GOOD] * 10)[2]
        new = made([GOOD] * 9 + ["no"])[2]
        self.assertEqual({c.status for c in compare(old, new)}, {"lower"})

    def test_missing_fact_is_refused(self):
        suite = parse_suite({"cases": [case_data(cid="z")]})
        other = analyse(suite.cases, {"z": [Reply(GOOD)]}, Settings())
        with self.assertRaisesRegex(FactRelayError, "missing facts"):
            compare(made([GOOD])[2], other)


class PageAndExport(TempCase):
    def test_page_escapes_agent_output(self):
        suite, replies, result = made(["<script>alert(1)</script>"])
        html = page.render(suite, replies, result)
        self.assertNotIn("<script", html)
        self.assertIn("&lt;script&gt;", html)

    def test_page_shows_note_and_every_run(self):
        suite, replies = demo.suite(), demo.replies()
        html = page.render(suite, replies, analyse(suite.cases, replies, Settings()), note=demo.NOTE)
        self.assertIn("Simulated", html)
        self.assertEqual(html.count("<details>"), 10)

    def test_export_has_one_check_per_fact(self):
        tasks = repeatproof_tasks(demo.suite())
        self.assertEqual(len(tasks["cases"][0]["checks"]), 4)
        self.assertEqual(tasks["cases"][0]["prompt"], demo.suite().cases[0].source)


    def test_export_uses_the_spelling_in_the_source(self):
        case = demo.suite().cases[0]
        for check in repeatproof_tasks(demo.suite())["cases"][0]["checks"]:
            self.assertIn(check["value"], case.source)


class Demo(TempCase):
    def test_demo_counts(self):
        result = analyse(demo.suite().cases, demo.replies(), Settings())
        self.assertEqual([r.kept for r in result.facts], [8, 9, 8, 9])
        self.assertIn(("PARTIAL", 1), result.facts[2].outcomes)
