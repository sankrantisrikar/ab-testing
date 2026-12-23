"""Invented users with a known true effect. Every number that comes from here is simulated."""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

import numpy as np
from numpy.random import Generator


@dataclass(frozen=True)
class Metric:
    """draw(rng, shape, lift) gives one value per user. lift is relative: 0.1 means 10% more than control."""
    title: str
    mean: float
    sd: float
    skewness: float
    draw: Callable[[Generator, tuple, np.ndarray | float], np.ndarray]


def _minutes(rng, shape, lift):
    return rng.normal(30, 8, shape) + 30 * lift


def _purchase(rng, shape, lift):
    return (rng.random(shape) < 0.10 * (1 + lift)).astype(float)


def _basket(rng, shape, lift):
    return np.exp(rng.normal(3, 1, shape)) * (1 + lift)


def _spend(rng, shape, lift):
    return (rng.random(shape) < 0.05 * (1 + lift)) * np.exp(rng.normal(3, 1, shape))


def _spend_moments() -> tuple[float, float, float]:
    """5% of users buy; the amount is lognormal(3, 1)."""
    m1, m2, m3 = (0.05 * np.exp(3 * k + k * k / 2) for k in (1, 2, 3))
    sd = np.sqrt(m2 - m1**2)
    return float(m1), float(sd), float((m3 - 3 * m1 * m2 + 2 * m1**3) / sd**3)


_E = float(np.e)
METRICS = {
    "minutes": Metric("Minutes watched (bell-shaped)", 30, 8, 0, _minutes),
    "purchase": Metric("Purchased, yes or no (10%)", 0.1, 0.3, 0.8 / 0.3, _purchase),
    "basket": Metric("Basket value (skewed)", float(np.exp(3.5)), float(np.exp(3.5) * np.sqrt(_E - 1)),
                     float((_E + 2) * np.sqrt(_E - 1)), _basket),
    "spend": Metric("Spend per visitor (95% zeros, skewed)", *_spend_moments(), _spend),
}


def arms(rng: Generator, shape: tuple, treatment_share: float) -> np.ndarray:
    """True for treatment. Each user is assigned independently, so arm sizes vary as in a real test."""
    return rng.random(shape) < treatment_share


def before_and_after(rng: Generator, shape: tuple, correlation: float) -> tuple[np.ndarray, np.ndarray]:
    """Standard normal behaviour before and during the experiment."""
    before = rng.normal(size=shape)
    return before, correlation * before + np.sqrt(1 - correlation**2) * rng.normal(size=shape)


# Clicks per session. One user in five is heavy: more sessions, and more clicks in each.
HEAVY_SHARE = 0.2
SESSIONS = (3, 20)  # mean sessions per user: light, heavy
CLICK_RATE = (0.05, 0.10)
CLICK_RATE_USERS = 20  # beta prior strength: how alike users of one type are
TRUE_RATIO = ((1 - HEAVY_SHARE) * SESSIONS[0] * CLICK_RATE[0] + HEAVY_SHARE * SESSIONS[1] * CLICK_RATE[1]) / (
    (1 - HEAVY_SHARE) * SESSIONS[0] + HEAVY_SHARE * SESSIONS[1])


def sessions_and_clicks(rng: Generator, shape: tuple, lift: np.ndarray | float = 0.0):
    heavy = (rng.random(shape) < HEAVY_SHARE).astype(int)
    sessions = 1 + rng.poisson(np.array(SESSIONS)[heavy] - 1)
    mean = np.array(CLICK_RATE)[heavy]
    rate = rng.beta(CLICK_RATE_USERS * mean, CLICK_RATE_USERS * (1 - mean)) * (1 + lift)
    return sessions, rng.binomial(sessions, np.minimum(rate, 1))
