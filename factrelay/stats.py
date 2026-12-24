"""The Wilson score interval, and how many clean runs a target needs."""

from __future__ import annotations

from math import sqrt
from statistics import NormalDist


def wilson(passes: int, runs: int, confidence: float = 0.95) -> tuple[float, float]:
    if runs < 1 or not 0 <= passes <= runs:
        raise ValueError("need 0 <= passes <= runs and runs >= 1")
    if not 0 < confidence < 1:
        raise ValueError("confidence must be between 0 and 1")
    z = NormalDist().inv_cdf(0.5 + confidence / 2)
    p = passes / runs
    bottom = 1 + z * z / runs
    middle = p + z * z / (2 * runs)
    spread = z * sqrt(p * (1 - p) / runs + z * z / (4 * runs * runs))
    low, high = (middle - spread) / bottom, (middle + spread) / bottom
    return (0.0 if passes == 0 else max(0.0, low)), (1.0 if passes == runs else min(1.0, high))


def clean_runs_needed(target: float, confidence: float = 0.95) -> int:
    """The fewest runs, all passing, whose low end reaches the target."""
    if not 0 < target < 1:
        raise ValueError("target must be between 0 and 1")
    z = NormalDist().inv_cdf(0.5 + confidence / 2)
    n = max(1, int(target * z * z / (1 - target)) - 1)
    while wilson(n, n, confidence)[0] < target:
        n += 1
    return n
