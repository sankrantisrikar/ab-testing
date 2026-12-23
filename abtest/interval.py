"""Turn an estimate into an interval: one for a single look, one that stays valid at every look."""
import numpy as np
from scipy import special

from .estimate import Estimate


def fixed_width(estimate: Estimate, alpha: float = 0.05):
    """Half-width for ONE look at a sample size chosen in advance (Welch's t)."""
    return special.stdtrit(estimate.df, 1 - alpha / 2) * estimate.se


def fixed_p_value(estimate: Estimate):
    return 2 * special.stdtr(estimate.df, -np.abs(estimate.effect) / estimate.se)


def tuning(alpha: float) -> float:
    """Makes the always-valid interval narrowest near the planned size (Waudby-Smith and others, appendix B.2)."""
    return -2 * np.log(alpha) + np.log(-2 * np.log(alpha)) + 1


def always_valid_multiplier(n, planned: int, alpha: float = 0.05):
    """How many standard errors wide the interval must be so that looking at every n is safe."""
    r = tuning(alpha) * np.asarray(n, dtype=float) / planned
    with np.errstate(divide="ignore", invalid="ignore"):
        return np.where(r > 0, np.sqrt(2 * (1 + r) / r * (0.5 * np.log1p(r) - np.log(alpha))), np.inf)


def always_valid_width(estimate: Estimate, planned: int, alpha: float = 0.05):
    """Half-width that holds at every look at once. planned must be fixed before seeing data."""
    return always_valid_multiplier(estimate.n, planned, alpha) * estimate.se


def always_valid_p_value(estimate: Estimate, planned: int, alpha: float = 0.05):
    """Smallest value so far along the last axis (days). alpha only sets the tuning, as in the interval."""
    r = tuning(alpha) * np.asarray(estimate.n, dtype=float) / planned
    z = estimate.effect / estimate.se
    log_evidence = 0.5 * (z**2 * r / (1 + r) - np.log1p(r))
    return np.minimum(1, np.exp(-np.maximum.accumulate(log_evidence, axis=-1)))
