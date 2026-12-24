import unittest

from factrelay.values import extract, parse_one


class Extract(unittest.TestCase):
    pass


class Nothing(unittest.TestCase):
    pass


def _finds(text, kind, canon):
    def test(self):
        self.assertIn((kind, canon), [(v.type, v.canon) for v in extract(text)])
    return test


def _finds_no(text, kind):
    def test(self):
        self.assertNotIn(kind, [v.type for v in extract(text)])
    return test


FOUND = {
    "dollar": ("pay $450 now", "money", "USD 450"),
    "cents": ("$450.00", "money", "USD 450"),
    "comma": ("$1,200.50", "money", "USD 1200.5"),
    "k_suffix": ("a $4.5k deal", "money", "USD 4500"),
    "m_suffix": ("$2M", "money", "USD 2000000"),
    "minutes_not_millions": ("$5 min", "money", "USD 5"),
    "euro": ("€30", "money", "EUR 30"),
    "pound": ("£9.99", "money", "GBP 9.99"),
    "word_dollars": ("450 dollars", "money", "USD 450"),
    "code_usd": ("450 USD", "money", "USD 450"),
    "word_euros": ("12 euros", "money", "EUR 12"),
    "minus_before_symbol": ("-$20", "money", "USD -20"),
    "minus_after_symbol": ("$-20", "money", "USD -20"),
    "iso_date": ("on 2027-01-04.", "date", "2027-01-04"),
    "slash_date": ("1/4/2027", "date", "2027-01-04"),
    "month_first": ("January 4, 2027", "date", "2027-01-04"),
    "short_month": ("Jan 4th 2027", "date", "2027-01-04"),
    "day_first": ("4 January 2027", "date", "2027-01-04"),
    "no_year": ("due January 4.", "date", "--01-04"),
    "leap_day": ("February 29", "date", "--02-29"),
    "may_with_year": ("May 5, 2027", "date", "2027-05-05"),
    "percent_sign": ("12.5%", "percent", "12.5"),
    "percent_word": ("12 percent", "percent", "12"),
    "order_id": ("order ORD-1182.", "id", "ORD-1182"),
    "hash_id": ("ticket #77", "id", "#77"),
    "compound_id": ("INV-2027-004", "id", "INV-2027-004"),
    "plain_id": ("case A7", "id", "A7"),
    "email": ("to Sam@Example.com.", "email", "sam@example.com"),
    "number": ("ship 3 boxes", "number", "3"),
    "number_comma": ("12,000 users", "number", "12000"),
    "negative_number": ("delta -4", "number", "-4"),
    "number_end_of_sentence": ("we have 7.", "number", "7"),
}

ABSENT = {
    "impossible_date": ("2027-02-30", "date"),
    "month_13": ("13/13/2027", "date"),
    "may_as_verb": ("you may 5 times", "date"),
    "number_inside_money": ("$450", "number"),
    "number_inside_date": ("2027-01-04", "number"),
    "number_inside_id": ("ORD-1182", "number"),
    "number_inside_email": ("a1@b.com", "number"),
    "version_is_not_a_number": ("version 1.2.3", "number"),
    "word_is_not_id": ("COVID rules", "id"),
}

for name, args in FOUND.items():
    setattr(Extract, "test_" + name, _finds(*args))
for name, args in ABSENT.items():
    setattr(Nothing, "test_" + name, _finds_no(*args))


class Shape(unittest.TestCase):
    def test_values_come_back_in_reading_order(self):
        kinds = [v.type for v in extract("ORD-1 owes $5 by 2027-01-04")]
        self.assertEqual(kinds, ["id", "money", "date"])

    def test_no_two_values_overlap(self):
        found = extract("Jan 4, 2027: $1,200 (10%) for ORD-9 and 3 more")
        for a, b in zip(found, found[1:]):
            self.assertLessEqual(a.end, b.start)

    def test_raw_matches_the_span(self):
        text = "pay  $ 450 by 4 January 2027"
        for v in extract(text):
            self.assertEqual(text[v.start:v.end], v.raw)

    def test_huge_number_does_not_crash(self):
        extract("$" + "9" * 5000 + "M")

    def test_empty_text(self):
        self.assertEqual(extract(""), [])


class ParseOne(unittest.TestCase):
    def test_money(self):
        self.assertEqual(parse_one("money", " $450 "), "USD 450")

    def test_text_is_folded(self):
        self.assertEqual(parse_one("text", "Do  NOT ship"), "do not ship")

    def test_bare_numeric_id_is_allowed(self):
        self.assertEqual(parse_one("id", "1042"), "1042")

    def test_wrong_type_is_refused(self):
        with self.assertRaises(ValueError):
            parse_one("money", "450")

    def test_extra_words_are_refused(self):
        with self.assertRaises(ValueError):
            parse_one("money", "about $450")

    def test_two_values_are_refused(self):
        with self.assertRaises(ValueError):
            parse_one("number", "3 4")

    def test_empty_text_is_refused(self):
        with self.assertRaises(ValueError):
            parse_one("text", "  ")
