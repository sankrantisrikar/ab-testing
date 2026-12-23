"""Estimate the effect of the treatment and its standard error.

Everything here is computed from six sums per arm. Each field may be a number, or an array holding many
experiments or many days at once.
"""
from __future__ import annotations

from dataclasses import dataclass, fields

import numpy as np


@dataclass(frozen=True)
class Sums:
    """Totals over the users of one arm. y is the metric.

    x is a second number per user: behaviour before the experiment (CUPED), or the denominator (ratio metrics).
    """
    n: np.ndarray
    y: np.ndarray
    yy: np.ndarray
    x: np.ndarray
    xx: np.ndarray
    xy: np.ndarray

    @classmethod
    def of(cls, y, x=None, member=None, day_starts=(0,)) -> Sums:
        """Running totals along the last axis: one entry per day, each covering all users up to that day.

        member marks the users who belong to this arm. day_starts holds the position of each day's first user.
        """
        y = np.asarray(y, dtype=float)
        x = np.zeros_like(y) if x is None else np.asarray(x, dtype=float)
        member = np.ones_like(y) if member is None else np.asarray(member, dtype=float)

        def running(values):
            return np.add.reduceat(values * member, day_starts, axis=-1).cumsum(axis=-1)

        return cls(running(np.ones_like(y)), running(y), running(y * y), running(x), running(x * x), running(x * y))

    def __add__(self, other: Sums) -> Sums:
        return Sums(*(getattr(self, f.name) + getattr(other, f.name) for f in fields(self)))

    def at(self, day: int) -> Sums:
        return Sums(*(getattr(self, f.name)[..., day] for f in fields(self)))


@dataclass(frozen=True)
class Estimate:
    effect: np.ndarray  # treatment minus control
    se: np.ndarray      # its standard error; infinite while an arm has fewer than two users or no variation
    df: np.ndarray      # degrees of freedom for the t distribution
    n: np.ndarray       # users in both arms


def _combine(control: Sums, treatment: Sums, effect, spread_control, spread_treatment) -> Estimate:
    """spread_* is the sum of squared deviations of the per-user values in one arm."""
    with np.errstate(divide="ignore", invalid="ignore"):
        a = spread_control / (control.n - 1) / control.n
        b = spread_treatment / (treatment.n - 1) / treatment.n
        df = (a + b) ** 2 / (a**2 / (control.n - 1) + b**2 / (treatment.n - 1))
        se = np.sqrt(a + b)
    usable = (control.n > 1) & (treatment.n > 1) & (se > 0)
    return Estimate(np.where(usable, effect, 0.0), np.where(usable, se, np.inf), np.where(usable, df, 1.0),
                    control.n + treatment.n)


def _centred(s: Sums):
    """Sums of squares and products around the arm's own means: yy, xx, xy."""
    n = np.maximum(s.n, 1)
    return s.yy - s.y**2 / n, s.xx - s.x**2 / n, s.xy - s.x * s.y / n


def difference(control: Sums, treatment: Sums) -> Estimate:
    """Plain difference in means with Welch's standard error. The arms may differ in size and variance."""
    with np.errstate(divide="ignore", invalid="ignore"):
        effect = treatment.y / treatment.n - control.y / control.n
    return _combine(control, treatment, effect, _centred(control)[0], _centred(treatment)[0])


def cuped_slope(control: Sums, treatment: Sums):
    """How much y moves with x inside an arm. Comparing across arms instead would mix in the effect itself."""
    (_, xx0, xy0), (_, xx1, xy1) = _centred(control), _centred(treatment)
    spread = xx0 + xx1
    return np.divide(xy0 + xy1, spread, out=np.zeros_like(spread, dtype=float), where=spread > 0)


def cuped(control: Sums, treatment: Sums) -> Estimate:
    """Difference in means after removing what x already predicted. x must be measured before the treatment."""
    slope = cuped_slope(control, treatment)

    def leftover(s: Sums):
        yy, xx, xy = _centred(s)
        return yy - 2 * slope * xy + slope**2 * xx

    with np.errstate(divide="ignore", invalid="ignore"):
        effect = (treatment.y / treatment.n - control.y / control.n
                  - slope * (treatment.x / treatment.n - control.x / control.n))
    return _combine(control, treatment, effect, leftover(control), leftover(treatment))


def ratio(control: Sums, treatment: Sums) -> Estimate:
    """Difference in sum(y) / sum(x), such as clicks per session, when users were assigned and not sessions.

    Delta method: near the true ratio r, a user moves the arm's ratio by (y - r x) / mean(x).
    """
    def arm(s: Sums):
        with np.errstate(divide="ignore", invalid="ignore"):
            r = s.y / s.x
            return r, (s.yy - 2 * r * s.xy + r**2 * s.xx) / (s.x / s.n) ** 2

    (r0, spread0), (r1, spread1) = arm(control), arm(treatment)
    return _combine(control, treatment, r1 - r0, spread0, spread1)


def ratio_ignoring_users(control: Sums, treatment: Sums) -> Estimate:
    """The common mistake, kept as a baseline: treat every session as independent. For yes/no outcomes only."""
    def arm(s: Sums):
        with np.errstate(divide="ignore", invalid="ignore"):
            r = s.y / s.x
            return r, r * (1 - r) / s.x

    (r0, variance0), (r1, variance1) = arm(control), arm(treatment)
    sessions = control.x + treatment.x
    se = np.sqrt(variance0 + variance1)
    usable = se > 0
    return Estimate(np.where(usable, r1 - r0, 0.0), np.where(usable, se, np.inf), np.maximum(sessions - 2, 1),
                    control.n + treatment.n)


def covariate_difference(control: Sums, treatment: Sums) -> Estimate:
    """The difference in x itself. If x was really measured before the treatment, the true value is zero."""
    def swap(s: Sums) -> Sums:
        return Sums(s.n, s.x, s.xx, s.y, s.yy, s.xy)

    return difference(swap(control), swap(treatment))
