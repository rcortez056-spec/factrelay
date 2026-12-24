import sys
import unittest

from factrelay.cases import parse_suite
from factrelay.errors import FactRelayError
from factrelay.runner import call_once, command_agent, function_agent, run_suite
from factrelay.stats import clean_runs_needed, wilson

from .helpers import case_data

PY = '"%s"' % sys.executable.replace("\\", "/")


class Runner(unittest.TestCase):
    def test_command_gets_source_on_stdin(self):
        agent = command_agent(PY + ' -c "import sys; print(sys.stdin.read().upper())"', 30)
        self.assertEqual(agent("abc €").strip(), "ABC €")

    def test_command_failure_is_an_error_reply(self):
        agent = command_agent(PY + ' -c "import sys; sys.exit(3)"', 30)
        self.assertIn("exit code 3", call_once(agent, "x").error)

    def test_timeout_is_an_error_reply(self):
        agent = command_agent(PY + ' -c "import time; time.sleep(5)"', 0.3)
        self.assertIn("Timeout", call_once(agent, "x").error)

    def test_missing_program_is_an_error_reply(self):
        self.assertTrue(call_once(command_agent("no-such-program-xyz", 5), "x").error)

    def test_empty_command(self):
        with self.assertRaises(FactRelayError):
            command_agent("  ", 5)

    def test_function_agent(self):
        self.assertEqual(function_agent("builtins:str")("hi"), "hi")

    def test_function_spec_without_colon(self):
        with self.assertRaises(FactRelayError):
            function_agent("builtins")

    def test_function_that_does_not_exist(self):
        with self.assertRaises(FactRelayError):
            function_agent("builtins:nope")

    def test_not_callable(self):
        with self.assertRaises(FactRelayError):
            function_agent("sys:version")

    def test_non_text_return_is_an_error(self):
        self.assertIn("int", call_once(lambda s: 4, "x").error)

    def test_exception_is_an_error(self):
        def bad(source):
            raise ValueError("boom")
        self.assertIn("boom", call_once(bad, "x").error)

    def test_runs_each_case_n_times(self):
        suite = parse_suite({"cases": [case_data(cid="a"), case_data(cid="b")]})
        replies = run_suite(suite, lambda s: s, 3)
        self.assertEqual([len(v) for v in replies.values()], [3, 3])

    def test_zero_runs(self):
        with self.assertRaises(FactRelayError):
            run_suite(parse_suite({"cases": [case_data()]}), str, 0)


class Stats(unittest.TestCase):
    def test_all_passing(self):
        low, high = wilson(160, 160)
        self.assertAlmostEqual(low, 0.9766, places=3)
        self.assertEqual(high, 1.0)

    def test_none_passing(self):
        self.assertEqual(wilson(0, 10)[0], 0.0)

    def test_known_value(self):
        low, high = wilson(8, 10)
        self.assertAlmostEqual(low, 0.4902, places=3)
        self.assertAlmostEqual(high, 0.9433, places=3)

    def test_more_confidence_is_wider(self):
        self.assertLess(wilson(8, 10, 0.99)[0], wilson(8, 10, 0.9)[0])

    def test_bad_counts(self):
        for args in ((1, 0), (2, 1), (-1, 3)):
            with self.assertRaises(ValueError):
                wilson(*args)

    def test_bad_confidence(self):
        with self.assertRaises(ValueError):
            wilson(1, 1, 1.0)

    def test_clean_runs_is_the_smallest(self):
        for target in (0.5, 0.9, 0.95, 0.99):
            n = clean_runs_needed(target)
            self.assertGreaterEqual(wilson(n, n)[0], target)
            self.assertLess(wilson(n - 1, n - 1)[0], target)

    def test_bad_target(self):
        with self.assertRaises(ValueError):
            clean_runs_needed(1.0)
