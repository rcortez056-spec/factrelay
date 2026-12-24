"""Find the values in a piece of text and put each one in a single canonical form."""

from __future__ import annotations

import datetime
import re
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation

TYPES = ("money", "date", "percent", "id", "email", "number", "text")

_MONTHS = {name: i for i, name in enumerate(
    "january february march april may june july august september october november december".split(), 1)}
_MONTHS.update({name[:3]: i for name, i in list(_MONTHS.items())})
_MONTHS["sept"] = 9
_MONTH = "(?:%s)" % "|".join(sorted(_MONTHS, key=len, reverse=True))

_WEEKDAY = r"(?:(?:mon|tues|wednes|thurs|fri|satur|sun)day,?\s+)?"
_CURRENCY = {"$": "USD", "€": "EUR", "£": "GBP", "usd": "USD", "eur": "EUR", "gbp": "GBP",
             "dollar": "USD", "dollars": "USD", "euro": "EUR", "euros": "EUR",
             "pound": "GBP", "pounds": "GBP"}
_NUM = r"\d+(?:,\d{3})*(?:\.\d+)?"

_EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
_ISO = re.compile(r"(?<![\w-])(\d{4})-(\d{2})-(\d{2})(?!\w|-\d)")
_MDY = re.compile(r"(?<![\w/])(\d{1,2})/(\d{1,2})/(\d{4})(?![\w/])")
_MONTH_FIRST = re.compile(
    r"\b" + _WEEKDAY + r"(%s)\b\.?\s+(\d{1,2})(?:st|nd|rd|th)?(?!\d)(?:,?\s+(\d{4})(?!\d))?" % _MONTH, re.I)
_DAY_FIRST = re.compile(
    r"(?<![\w.])" + _WEEKDAY + r"(\d{1,2})(?:st|nd|rd|th)?\s+(?:of\s+)?(%s)\b\.?(?:,?\s+(\d{4})(?!\d))?" % _MONTH, re.I)
_SYMBOL_MONEY = re.compile(r"(-\s?)?([$€£])\s?(-)?(%s)(?:\s?([kKmM])(?![a-zA-Z]))?" % _NUM)
_WORD_MONEY = re.compile(
    r"(?<![\w.,])(-)?(%s)(?:\s?([kKmM]))?\s?(usd|eur|gbp|dollars?|euros?|pounds?)\b" % _NUM, re.I)
_PERCENT = re.compile(r"(?<![\w.,])(-)?(%s)\s?(?:%%|percent\b)" % _NUM, re.I)
_ID = re.compile(
    r"(?<![\w-])(?:[A-Z]+[-_#]?\d+(?:[-_][A-Z0-9]+)*|[a-z]{2,}-\d{2,}(?:-\d+)*|#\d+)(?![\w-])")
_NUMBER = re.compile(r"(?<![\w.,])(-)?(%s)(?!\w|[.,]\d)" % _NUM)


@dataclass(frozen=True)
class Value:
    type: str
    canon: str
    raw: str
    start: int
    end: int


def _decimal(digits: str, negative: bool, suffix: str | None = None) -> str:
    number = Decimal(digits.replace(",", ""))
    if suffix:
        number *= 1000 if suffix.lower() == "k" else 1_000_000
    if negative and number:
        number = -number
    text = format(number, "f")
    return text.rstrip("0").rstrip(".") if "." in text else text


def _date(year: str | None, month: int, day: int) -> str | None:
    try:
        datetime.date(int(year) if year else 2000, month, day)
    except ValueError:
        return None
    return "%s-%02d-%02d" % (year or "-", month, day)


def _emails(m):
    return m.group(0).lower()


def _iso(m):
    return _date(m.group(1), int(m.group(2)), int(m.group(3)))


def _mdy(m):
    return _date(m.group(3), int(m.group(1)), int(m.group(2)))


def _month_first(m):
    # "may 5 items ship" is a verb, not the month
    if m.group(1) == "may" and not m.group(3):
        return None
    return _date(m.group(3), _MONTHS[m.group(1).lower()], int(m.group(2)))


def _day_first(m):
    if m.group(2) == "may" and not m.group(3):
        return None
    return _date(m.group(3), _MONTHS[m.group(2).lower()], int(m.group(1)))


def _symbol_money(m):
    negative = bool(m.group(1) or m.group(3))
    return "%s %s" % (_CURRENCY[m.group(2)], _decimal(m.group(4), negative, m.group(5)))


def _word_money(m):
    return "%s %s" % (_CURRENCY[m.group(4).lower()], _decimal(m.group(2), bool(m.group(1)), m.group(3)))


def _percent(m):
    return _decimal(m.group(2), bool(m.group(1)))


def _ids(m):
    return m.group(0).upper()


def _number(m):
    return _decimal(m.group(2), bool(m.group(1)))


# Order matters: once a span is taken, later patterns cannot read inside it.
_PATTERNS = (
    ("email", _EMAIL, _emails),
    ("date", _ISO, _iso),
    ("date", _MDY, _mdy),
    ("date", _MONTH_FIRST, _month_first),
    ("date", _DAY_FIRST, _day_first),
    ("money", _SYMBOL_MONEY, _symbol_money),
    ("money", _WORD_MONEY, _word_money),
    ("percent", _PERCENT, _percent),
    ("id", _ID, _ids),
    ("number", _NUMBER, _number),
)


def extract(text: str) -> list[Value]:
    """Every value in the text, in reading order. No two overlap."""
    taken = bytearray(len(text))
    found = []
    for kind, pattern, canonical in _PATTERNS:
        for match in pattern.finditer(text):
            start, end = match.span()
            if any(taken[start:end]):
                continue
            try:
                canon = canonical(match)
            except InvalidOperation:
                canon = None
            if canon is None:
                continue
            taken[start:end] = b"\x01" * (end - start)
            found.append(Value(kind, canon, match.group(0), start, end))
    return sorted(found, key=lambda v: v.start)


def parse_one(kind: str, text: str) -> str:
    """The canonical form of a value written in a case file. Raises ValueError if it is not one."""
    text = text.strip()
    if kind == "text":
        if not text:
            raise ValueError("a text fact cannot be empty")
        return " ".join(text.split()).casefold()
    found = extract(text)
    if len(found) == 1 and found[0].type == kind and found[0].raw == text:
        return found[0].canon
    if kind == "id" and re.fullmatch(r"[\w#-]*\d[\w#-]*", text):
        return text.upper()
    raise ValueError("%r is not a readable %s" % (text, kind))
