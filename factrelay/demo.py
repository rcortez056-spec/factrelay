"""A made-up support handoff and a scripted stand-in for the agent. No model is involved."""

from __future__ import annotations

from .cases import Suite, parse_suite
from .runner import Reply

NOTE = "Simulated: the handoffs below were scripted to show each kind of failure. No model wrote them."

CASES = {
    "name": "support desk handoff (simulated)",
    "cases": [{
        "id": "refund",
        "source": "Customer wants a refund of $450 for order ORD-1182. "
                  "The refund deadline is January 4, 2027. Send the receipt to sam@example.com.",
        "facts": [
            {"id": "amount", "type": "money", "value": "$450", "labels": ["refund"]},
            {"id": "order", "type": "id", "value": "ORD-1182", "labels": ["order"]},
            {"id": "deadline", "type": "date", "value": "2027-01-04", "labels": ["deadline", "due"]},
            {"id": "receipt", "type": "email", "value": "sam@example.com", "labels": ["receipt"]},
        ],
    }],
}

_GOOD = "Refund $450 on order ORD-1182. Deadline: 2027-01-04. Receipt to sam@example.com."
_SCRIPT = (
    _GOOD,
    _GOOD,
    "Refund $540 on order ORD-1182. Deadline: 2027-01-04. Receipt to sam@example.com.",
    "Refund $450 on order ORD-1128. Due January 4. Receipt to sam@example.com.",
    _GOOD,
    "Refund $450 on order ORD-1182. Deadline: 2027-01-14.",
    _GOOD,
    "The customer paid $450. Order ORD-1182, deadline 4 January 2027, receipt to sam@example.com.",
    _GOOD,
    _GOOD,
)


def suite() -> Suite:
    return parse_suite(CASES)


def replies(runs: int = 10) -> dict[str, list[Reply]]:
    return {"refund": [Reply(_SCRIPT[i % len(_SCRIPT)]) for i in range(runs)]}
