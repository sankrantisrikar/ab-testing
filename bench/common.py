"""Shared by the simulations: batches, rates with their own error, and the record of where they ran."""
from __future__ import annotations

import json
import os
import platform
import subprocess
import time
from datetime import UTC, datetime
from importlib.metadata import version
from pathlib import Path

import numpy as np
from joblib import Parallel, delayed
from scipy.stats import norm

ROOT = Path(__file__).resolve().parent.parent
RESULTS = ROOT / "results"
WORKERS = 3
SIMULATIONS = 10_000
SEED = 2026
USERS_AT_ONCE = 5_000_000  # keeps memory low


def wilson(hits: int, total: int, confidence: float = 0.95) -> tuple[float, float]:
    z = norm.ppf(0.5 + confidence / 2)
    p = hits / total
    middle, half = p + z**2 / (2 * total), z * np.sqrt(p * (1 - p) / total + z**2 / (4 * total**2))
    return max(0.0, (middle - half) / (1 + z**2 / total)), min(1.0, (middle + half) / (1 + z**2 / total))


def rate(flags, at_most: float | None = None, at_least: float | None = None) -> dict:
    """Share of simulations where something happened, its 95% error, and whether the claim about it holds.

    A claim fails only if a 99.9% interval lies wholly on the wrong side (rule fixed in docs/decisions.md).
    """
    flags = np.asarray(flags, dtype=bool)
    hits, total = int(flags.sum()), int(flags.size)
    low, high = wilson(hits, total)
    result = {"hits": hits, "simulations": total, "rate": hits / total, "low": low, "high": high}
    strict_low, strict_high = wilson(hits, total, 0.999)
    if at_most is not None:
        result |= {"at_most": at_most, "holds": bool(strict_low <= at_most)}
    if at_least is not None:
        result |= {"at_least": at_least, "holds": bool(strict_high >= at_least)}
    return result


def in_batches(simulate, users: int, case: int, simulations: int = SIMULATIONS) -> dict[str, np.ndarray]:
    """Call simulate(rng, how_many) until enough simulations exist. Each batch has its own seed."""
    size = max(1, min(simulations, USERS_AT_ONCE // users))
    parts = []
    for batch, start in enumerate(range(0, simulations, size)):
        rng = np.random.default_rng([SEED, case, batch])
        parts.append(simulate(rng, min(size, simulations - start)))
    return {key: np.concatenate([part[key] for part in parts]) for key in parts[0]}


def run_all(function, jobs: list[tuple]) -> list:
    return Parallel(n_jobs=WORKERS)(delayed(function)(*job) for job in jobs)


def shell(*command: str) -> str:
    try:
        return subprocess.run(command, cwd=ROOT, capture_output=True, text=True).stdout.strip()
    except FileNotFoundError:
        return ""


def plain(value):
    """NumPy values to JSON values, rounded so that a rerun elsewhere gives the same file."""
    if isinstance(value, dict):
        return {str(key): plain(item) for key, item in value.items()}
    if isinstance(value, list | tuple | np.ndarray):
        return [plain(item) for item in value]
    if isinstance(value, bool | np.bool_):
        return bool(value)
    if isinstance(value, int | np.integer):
        return int(value)
    if isinstance(value, float | np.floating):
        return float(f"{value:.5g}") if np.isfinite(value) else None
    return value


def save(name: str, started: float, load_at_start: tuple, results: dict) -> None:
    changed = shell("git", "status", "--porcelain", "--", "abtest", "bench")
    about = {
        "date": datetime.now(UTC).isoformat(timespec="seconds"),
        "commit": shell("git", "rev-parse", "--short", "HEAD") + (" plus uncommitted changes" if changed else ""),
        "machine": f"{shell('sysctl', '-n', 'machdep.cpu.brand_string') or platform.processor()}, "
                   f"{os.cpu_count()} cores, {platform.system()} {platform.release()}",
        "python": platform.python_version(), "numpy": version("numpy"), "scipy": version("scipy"),
        "seed": SEED, "workers": WORKERS, "seconds": round(time.time() - started),
        "load_average_before_and_after": [round(load_at_start[0], 1), round(os.getloadavg()[0], 1)],
    }
    RESULTS.mkdir(exist_ok=True)
    path = RESULTS / f"{name}.json"
    path.write_text(json.dumps({"about": about, **plain(results)}, indent=1) + "\n")
    print(f"results/{name}.json written in {about['seconds']} s", flush=True)
