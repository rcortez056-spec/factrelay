import unittest

from factrelay.grade import grade, passed

from .helpers import fact

AMOUNT = fact("money", "$450", "refund", fid="amount")
FEE = fact("money", "$20", "fee", fid="fee")
ORDER = fact("id", "ORD-1182", "order", fid="order")
DUE = fact("date", "2027-01-04", "deadline", fid="due")
RATE = fact("percent", "10%", "discount", fid="rate")
SEATS = fact("number", "12", "seat", fid="seats")
HOLD = fact("text", "do not ship", fid="hold")


class Grades(unittest.TestCase):
    pass


def _case(item, text, verdict, others=()):
    def test(self):
        self.assertEqual(grade(item, text, others).verdict, verdict)
    return test


CASES = {
    "money_kept": (AMOUNT, "Refund $450 today.", "KEPT"),
    "money_reworded": (AMOUNT, "A refund of 450 dollars.", "KEPT"),
    "money_decimals": (AMOUNT, "Refund: $450.00", "KEPT"),
    "money_changed": (AMOUNT, "Refund $540.", "CHANGED"),
    "money_currency_swapped": (AMOUNT, "Refund €450.", "CHANGED"),
    "money_currency_dropped": (AMOUNT, "Refund 450 today.", "PARTIAL"),
    "money_currency_code_named_elsewhere": (AMOUNT, '{"refund": 450, "currency": "USD"}', "KEPT"),
    "money_changed_in_json": (AMOUNT, '{"refund": 540, "currency": "USD"}', "CHANGED"),
    "money_wrong_currency_code": (AMOUNT, '{"refund": 450, "currency": "EUR"}', "PARTIAL"),
    "date_with_weekday": (DUE, "Deadline: Monday, January 4, 2027", "KEPT"),
    "date_day_of_month": (DUE, "Deadline is 4th of January 2027", "KEPT"),
    "label_in_snake_case": (ORDER, "order_id: ORD-1182", "KEPT"),
    "markdown_table_row": (AMOUNT, "| Refund | $450 |", "KEPT"),
    "money_missing": (AMOUNT, "A refund is coming.", "MISSING"),
    "money_far_from_label": (AMOUNT, "The customer paid $450. Ship it.", "UNLINKED"),
    "money_two_values_by_label": (AMOUNT, "Refund $450 or $540.", "CONFLICT"),
    "money_later_correction": (AMOUNT, "Refund $450. Correction: the refund is $540.", "CONFLICT"),
    "money_negated": (AMOUNT, "The refund is not $450.", "CHANGED"),
    "money_stated_and_negated": (AMOUNT, "Refund $450. The refund is not $450.", "CONFLICT"),
    "label_is_plural": (AMOUNT, "Refunds: $450", "KEPT"),
    "label_inside_word_does_not_count": (ORDER, "Reorder ORD-1182.", "UNLINKED"),
    "id_written_lowercase": (ORDER, "order ord-1182", "KEPT"),
    "id_kept_upper": (ORDER, "Order ORD-1182", "KEPT"),
    "id_changed": (ORDER, "Order ORD-1128", "CHANGED"),
    "id_digit_dropped": (ORDER, "Order ORD-118", "CHANGED"),
    "date_kept": (DUE, "Deadline January 4, 2027.", "KEPT"),
    "date_shifted": (DUE, "Deadline January 14, 2027.", "CHANGED"),
    "date_year_dropped": (DUE, "Deadline January 4.", "PARTIAL"),
    "date_year_dropped_and_day_changed": (DUE, "Deadline January 5.", "CHANGED"),
    "date_wrong_year": (DUE, "Deadline January 4, 2026.", "CHANGED"),
    "percent_kept": (RATE, "Discount of 10 percent.", "KEPT"),
    "percent_changed": (RATE, "Discount of 100%.", "CHANGED"),
    "percent_sign_dropped": (RATE, "Discount of 10.", "PARTIAL"),
    "number_kept": (SEATS, "12 seats booked", "KEPT"),
    "number_changed": (SEATS, "21 seats booked", "CHANGED"),
    "text_kept": (HOLD, "Please DO NOT  ship this.", "KEPT"),
    "text_missing": (HOLD, "Ship this.", "MISSING"),
    "text_not_a_substring": (fact("text", "ship"), "shipping soon", "MISSING"),
    "text_negated": (fact("text", "approved"), "This is not approved.", "CHANGED"),
    "text_contraction_negated": (fact("text", "approved"), "It isn't approved.", "CHANGED"),
    "text_stated_and_negated": (fact("text", "approved"), "Approved. Not approved.", "CONFLICT"),
    "no_label_kept": (fact("money", "$450"), "it was $450", "KEPT"),
    "no_label_changed": (fact("money", "$450"), "it was $45", "CHANGED"),
    "no_label_partial": (fact("date", "2027-01-04"), "on Jan 4", "PARTIAL"),
    "no_label_missing": (fact("money", "$450"), "nothing here", "MISSING"),
    "two_facts_same_clause_split_by_comma": (AMOUNT, "Refund $450, fee $20.", "KEPT", (AMOUNT, FEE)),
    "two_facts_joined_by_and": (FEE, "Refund $450 and fee $20.", "KEPT", (AMOUNT, FEE)),
    "swapped_amounts": (AMOUNT, "Refund $20, fee $450.", "CHANGED", (AMOUNT, FEE)),
    "other_facts_value_is_not_a_conflict": (AMOUNT, "Refund $450 less the $20 fee.", "KEPT", (AMOUNT, FEE)),
    "lines_are_separate": (AMOUNT, "refund: $450\nfee: $99", "KEPT"),
}

for name, args in CASES.items():
    setattr(Grades, "test_" + name, _case(*args))


class Details(unittest.TestCase):
    def test_changed_reports_what_was_found(self):
        self.assertEqual(grade(AMOUNT, "Refund $540.").found, "$540")

    def test_partial_says_why(self):
        self.assertEqual(grade(DUE, "Deadline Jan 4.").note, "the year was dropped")

    def test_a_wrong_value_away_from_the_label_is_noted(self):
        result = grade(AMOUNT, "Paid $540. A refund is due.")
        self.assertEqual(result.verdict, "MISSING")
        self.assertIn("$540", result.note)

    def test_only_kept_passes_by_default(self):
        self.assertTrue(passed("KEPT"))
        for verdict in ("CHANGED", "CONFLICT", "PARTIAL", "UNLINKED", "MISSING", "ERROR"):
            self.assertFalse(passed(verdict))

    def test_unlinked_passes_only_when_allowed(self):
        self.assertTrue(passed("UNLINKED", True))
        self.assertFalse(passed("CHANGED", True))
