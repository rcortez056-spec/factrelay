from factrelay.cases import load_suite, parse_suite
from factrelay.errors import FactRelayError

from .helpers import TempCase, case_data


class Valid(TempCase):
    def test_loads(self):
        suite = load_suite(self.write("c.json", {"name": "n", "cases": [case_data()]}))
        self.assertEqual((suite.name, len(suite.cases[0].facts)), ("n", 2))

    def test_byte_order_mark_is_accepted(self):
        import json
        path = self.write("c.json", "\ufeff" + json.dumps({"cases": [case_data()]}))
        self.assertEqual(load_suite(path).name, "handoff")

    def test_round_trip(self):
        suite = parse_suite({"cases": [case_data()]})
        again = parse_suite({"cases": [c.as_dict() for c in suite.cases]})
        self.assertEqual(suite.cases, again.cases)


class Refused(TempCase):
    def refuse(self, data, part):
        with self.assertRaises(FactRelayError) as caught:
            parse_suite(data)
        self.assertIn(part, str(caught.exception))

    def one(self, **change):
        item = {"id": "a", "type": "money", "value": "$450"}
        item.update(change)
        return {"cases": [case_data(facts=[item])]}

    def test_not_an_object(self):
        self.refuse([], "JSON object")

    def test_no_cases(self):
        self.refuse({"cases": []}, "non-empty")

    def test_case_not_an_object(self):
        self.refuse({"cases": [1]}, "object")

    def test_no_source(self):
        self.refuse({"cases": [case_data(source=" ")]}, "source")

    def test_no_facts(self):
        self.refuse({"cases": [{"id": "c", "source": "x", "facts": []}]}, "at least one fact")

    def test_fact_not_an_object(self):
        self.refuse({"cases": [case_data(facts=["x"])]}, "object")

    def test_unknown_key(self):
        self.refuse(self.one(lables=["refund"]), "unknown fact key")

    def test_unknown_type(self):
        self.refuse(self.one(type="cash"), "type must be")

    def test_unreadable_value(self):
        self.refuse(self.one(value="lots"), "not a readable")

    def test_labels_not_a_list(self):
        self.refuse(self.one(labels="refund"), "labels")

    def test_value_not_in_source(self):
        self.refuse(self.one(value="$999"), "in its own source")

    def test_label_not_near_value_in_source(self):
        self.refuse(self.one(labels=["deadline"]), "UNLINKED")

    def test_duplicate_fact_id(self):
        item = {"id": "a", "type": "money", "value": "$450"}
        self.refuse({"cases": [case_data(facts=[item, item])]}, "same id")

    def test_duplicate_case_id(self):
        self.refuse({"cases": [case_data(), case_data()]}, "same id")

    def test_missing_file(self):
        with self.assertRaises(FactRelayError):
            load_suite(self.path("none.json"))

    def test_bad_json(self):
        with self.assertRaises(FactRelayError):
            load_suite(self.write("c.json", "{"))

    def test_not_utf8(self):
        with open(self.path("c.json"), "wb") as handle:
            handle.write(b"\xff\xfe\x00")
        with self.assertRaises(FactRelayError):
            load_suite(self.path("c.json"))
