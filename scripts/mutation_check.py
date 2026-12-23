"""Plant one bug at a time in a copy of the code. The tests must notice each one.

  python -m scripts.mutation_check

A clean copy runs first, because a broken harness would look like a catch.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TESTS = ["tests/test_assign.py", "tests/test_estimate.py", "tests/test_interval.py", "tests/test_power_split.py",
         "tests/test_experiment.py"]
BUGS = [  # what goes wrong, file, right text, wrong text
    ("exposure and arm share one salt", "assign.py", 'f"{experiment}/arm"', 'f"{experiment}/exposure"'),
    ("assignment ignores the experiment", "assign.py", 'f"{salt}:{user}"', 'f"{user}"'),
    ("variance divided by n, not n - 1", "estimate.py", "a = spread_control / (control.n - 1)", "a = spread_control / control.n"),
    ("arms swapped in the variance", "estimate.py", "b = spread_treatment / (treatment.n - 1) / treatment.n",
     "b = spread_treatment / (treatment.n - 1) / control.n"),
    ("CUPED variance forgets the slope", "estimate.py", "yy - 2 * slope * xy + slope**2 * xx", "yy"),
    ("CUPED slope from one arm", "estimate.py", "np.divide(xy0 + xy1, spread", "np.divide(xy0, spread"),
    ("CUPED corrects in the wrong direction", "estimate.py", "- slope * (treatment.x", "+ slope * (treatment.x"),
    ("ratio ignores the link between clicks and sessions", "estimate.py", "- 2 * r * s.xy", "- 0 * r * s.xy"),
    ("one user counts as enough", "estimate.py", "usable = (control.n > 1) & (treatment.n > 1) & (se > 0)", "usable = se >= 0"),
    ("one-sided limit in a two-sided interval", "interval.py", "1 - alpha / 2) * estimate.se", "1 - alpha) * estimate.se"),
    ("always-valid boundary without its square root term", "interval.py", "(0.5 * np.log1p(r) - np.log(alpha))",
     "(-np.log(alpha))"),
    ("always-valid p-value can rise again", "interval.py", "np.maximum.accumulate(log_evidence, axis=-1)", "log_evidence"),
    ("sample size ignores the split", "power.py", "sd**2 / (1 - treatment_share) + sd_treatment**2 / treatment_share",
     "2 * (sd**2 + sd_treatment**2)"),
    ("split prior not centred on the plan", "split.py", "PRIOR_USERS * treatment_share, PRIOR_USERS * (1 - treatment_share)",
     "PRIOR_USERS * 0.5, PRIOR_USERS * 0.5"),
    ("split alarm switches itself off", "split.py", "np.maximum.accumulate(evidence, axis=-1)", "evidence"),
    ("a decision is forgotten the next day", "experiment.py", "if decided is None and abs(", "decided = None\n        if abs("),
    ("decides before the first look", "experiment.py", "if not open_for_decisions[day]:", "if False:"),
    ("covariate alarm never fires", "experiment.py", "np.abs(moved.effect) > always_valid_width(moved, planned, COVARIATE_ALPHA)",
     "np.abs(moved.effect) > np.inf"),
]


def tests_pass(bug: tuple | None) -> bool:
    with tempfile.TemporaryDirectory() as folder:
        copy = Path(folder)
        for part in ("abtest", "bench", "tests", "results"):
            shutil.copytree(ROOT / part, copy / part)
        shutil.copy(ROOT / "pyproject.toml", copy)
        if bug:
            _, name, right, wrong = bug
            file = copy / "abtest" / name
            code = file.read_text()
            assert code.count(right) == 1, f"'{right}' must appear once in {name}"
            file.write_text(code.replace(right, wrong))
        done = subprocess.run([sys.executable, "-m", "pytest", "-q", "-x", *TESTS], cwd=copy,
                              capture_output=True, text=True, env={**os.environ, "OMP_NUM_THREADS": "2"})
        if done.returncode not in (0, 1):
            raise SystemExit(f"The tests did not run:\n{done.stdout}{done.stderr}")
        return done.returncode == 0


def main() -> None:
    if not tests_pass(None):
        raise SystemExit("The tests fail on the clean copy, so this check proves nothing.")
    print("clean copy: tests pass")
    caught = {}
    for bug in BUGS:
        caught[bug[0]] = not tests_pass(bug)
        print(f"{'caught' if caught[bug[0]] else 'MISSED'}: {bug[0]}", flush=True)
    path = ROOT / "results" / "mutations.json"
    path.write_text(json.dumps({"clean_copy_passes": True, "caught": caught}, indent=1) + "\n")
    if not all(caught.values()):
        raise SystemExit("Some planted bugs were missed.")


if __name__ == "__main__":
    main()
