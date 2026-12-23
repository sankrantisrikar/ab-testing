"""Decide which arm a user sees. The same user and salt always give the same answer, with nothing stored."""
import hashlib


def position(user: str, salt: str) -> float:
    """A fixed point in [0, 1) for this user. A different salt gives an unrelated point."""
    digest = hashlib.sha256(f"{salt}:{user}".encode()).digest()
    # Rounding a 64-bit integer to a float can give exactly 1.0, so keep the top 53 bits.
    return (int.from_bytes(digest[:8]) >> 11) / 2**53


def assign(user: str, experiment: str, treatment_share: float = 0.5, exposure: float = 1.0) -> str | None:
    """Return "treatment", "control", or None if the user is not in the experiment.

    Exposure and arm use different salts. So raising the exposure adds users without moving anyone between arms.
    """
    if not (0 < treatment_share < 1 and 0 <= exposure <= 1):
        raise ValueError("treatment_share must be between 0 and 1, and exposure from 0 to 1.")
    if position(user, f"{experiment}/exposure") >= exposure:
        return None
    return "treatment" if position(user, f"{experiment}/arm") < treatment_share else "control"
