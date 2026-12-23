"""Is the split between the arms the one that was planned? If not, users are missing and no effect can be trusted.

Known as the sample ratio mismatch (SRM) test.
"""
import numpy as np
from scipy import special

ALPHA = 0.001  # strict on purpose: a false alarm throws away a whole experiment
PRIOR_USERS = 2500  # spreads the alternative about one percentage point around a 50% split


def split_p_value(n_control, n_treatment, treatment_share: float = 0.5):
    """Chi-square test, for ONE look."""
    n = np.asarray(n_control) + np.asarray(n_treatment)
    expected = n * treatment_share
    statistic = (n_treatment - expected) ** 2 / (n * treatment_share * (1 - treatment_share))
    return special.chdtrc(1, statistic)


def split_evidence(n_control, n_treatment, treatment_share: float = 0.5):
    """Evidence against the planned split, as a likelihood ratio. Valid at every look.

    If the split is right, the chance that this EVER reaches 1 / ALPHA is at most ALPHA (Ville's inequality).
    """
    a, b = PRIOR_USERS * treatment_share, PRIOR_USERS * (1 - treatment_share)
    log_ratio = (special.betaln(a + n_treatment, b + n_control) - special.betaln(a, b)
                 - n_treatment * np.log(treatment_share) - n_control * np.log(1 - treatment_share))
    return np.exp(np.minimum(log_ratio, 700))


def split_is_broken(n_control, n_treatment, treatment_share: float = 0.5):
    """True from the first look at which the evidence was strong enough. Last axis: looks in time order."""
    evidence = split_evidence(n_control, n_treatment, treatment_share)
    return np.maximum.accumulate(evidence, axis=-1) >= 1 / ALPHA
