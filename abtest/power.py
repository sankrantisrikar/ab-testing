"""How many users does a fixed-size test need? Normal approximation, checked by simulation in bench/."""
import math

from scipy.stats import norm


def _variance_per_user(sd: float, treatment_share: float, sd_treatment: float | None) -> float:
    """Variance of the estimated effect, times the total number of users."""
    if not 0 < treatment_share < 1:
        raise ValueError("treatment_share must be between 0 and 1.")
    sd_treatment = sd if sd_treatment is None else sd_treatment
    return sd**2 / (1 - treatment_share) + sd_treatment**2 / treatment_share


def users_needed(effect: float, sd: float, treatment_share=0.5, alpha=0.05, power=0.8, sd_treatment=None) -> int:
    """Total users in both arms. For CUPED, pass sd * sqrt(1 - correlation**2)."""
    if effect == 0:
        raise ValueError("No sample size can detect an effect of zero.")
    z = norm.ppf(1 - alpha / 2) + norm.ppf(power)
    return math.ceil(z**2 * _variance_per_user(sd, treatment_share, sd_treatment) / effect**2)


def power(users: int, effect: float, sd: float, treatment_share=0.5, alpha=0.05, sd_treatment=None) -> float:
    shift = abs(effect) / math.sqrt(_variance_per_user(sd, treatment_share, sd_treatment) / users)
    limit = norm.ppf(1 - alpha / 2)
    return float(norm.cdf(shift - limit) + norm.cdf(-shift - limit))


def smallest_effect(users: int, sd: float, treatment_share=0.5, alpha=0.05, power=0.8, sd_treatment=None) -> float:
    """The effect this many users can detect with the given power."""
    z = norm.ppf(1 - alpha / 2) + norm.ppf(power)
    return z * math.sqrt(_variance_per_user(sd, treatment_share, sd_treatment) / users)
