"""Copy numbers from results/*.json into the tables in the README and docs.

python -m bench.report           rewrite the tables
python -m bench.report --check   fail if a table no longer matches its result file
"""

import json
import re
import sys

from abtest.experiment import ANALYSES, SCENARIOS
from abtest.simulate import METRICS
from bench.common import RESULTS, ROOT

DOCUMENTS = [ROOT / "README.md", ROOT / "docs" / "benchmarks.md", ROOT / "docs" / "interview.md"]
NAMES = {
    **{key: m.title for key, m in METRICS.items()},
    "cuped": "CUPED, correlation 0.7",
    "ratio": "Clicks per session",
}


def read(name: str) -> dict:
    return json.loads((RESULTS / f"{name}.json").read_text())


def percent(value: float, digits: int = 1) -> str:
    return f"{value * 100:.{digits}f}%"


def with_error(rate: dict, digits: int = 1) -> str:
    """The rate, its 95% simulation error, and a mark if the claim about it failed."""
    text = f"{percent(rate['rate'], digits)} ({rate['low'] * 100:.{digits}f} to {rate['high'] * 100:.{digits}f})"
    return text if rate.get("holds", True) else f"✕ {text}"


def against_5_percent(rate: dict) -> str:
    """For common practice, which promises 5% but was saved without a verdict."""
    return with_error(rate | {"holds": rate["low"] <= 0.05})


def share(value: float) -> str:
    return percent(value, 0)


def table(heads: list[str], rows: list[list[str]]) -> str:
    lines = [heads, ["---"] + ["---:"] * (len(heads) - 1), *rows]
    return "\n".join("| " + " | ".join(line) + " |" for line in lines)


def looks_table() -> str:
    return table(
        ["Looks", "Ordinary interval", "Ordinary, exact calculation", "Always-valid interval"],
        [
            [str(r["looks"]), with_error(r["fixed"]), percent(r["fixed_exact"]), with_error(r["always_valid"])]
            for r in read("peeking")["number_of_looks"]
        ],
    )


def fixed_table() -> str:
    return table(
        [
            "Metric",
            "Treated",
            "Users",
            "False positives, Welch",
            "False positives, equal-variance t",
            "Coverage of a real effect, Welch",
            "Interval too high / too low",
        ],
        [
            [
                NAMES[r["metric"]] + (", treatment twice as noisy" if r["treatment_noise"] != 1 else ""),
                share(r["treatment_share"]),
                f"{r['users']:,}",
                with_error(r["false_positive"]),
                with_error(r["false_positive_pooled_t"]),
                with_error(r["coverage"]),
                f"{percent(r['interval_too_high'])} / {percent(r['interval_too_low'])}",
            ]
            for r in read("fixed")["calibration"]
        ],
    )


def power_table() -> str:
    return table(
        ["Metric", "Treated", "Relative effect", "Users needed", "Planned power", "Simulated power"],
        [
            [
                NAMES[r["metric"]],
                share(r["treatment_share"]),
                f"+{share(r['lift'])}",
                f"{r['users']:,}",
                percent(r["power_planned"]),
                with_error(r["power_simulated"]),
            ]
            for r in read("fixed")["power"]
        ],
    )


def forever_table() -> str:
    return table(
        ["Metric", "Treated", "Always-valid, from 100 users", "From 500", "From 2,000", "Ordinary interval, from 500"],
        [
            [
                NAMES[r["metric"]],
                share(r["treatment_share"]),
                with_error(r["from_100"]),
                with_error(r["from_500"]),
                with_error(r["from_2000"]),
                with_error(r["fixed_from_500"]),
            ]
            for r in read("peeking")["always_valid_error"]
        ],
    )


def cost_table() -> str:
    def users(value):
        return f"{value:,.0f}" if value is not None else "over 15,000"

    return table(
        [
            "True effect / planned",
            "Ordinary power at 2,500",
            "Always-valid power at 2,500",
            "Always-valid: users for 80% power",
            "Average users used",
            "Estimate at the stop / truth",
        ],
        [
            [
                f"{r['true_effect_over_planned']:g}",
                with_error(r["fixed_power"]),
                with_error(r["always_valid_power_same_users"]),
                users(r["always_valid_users_for_80_percent"]),
                users(r["average_users_when_capped_there"]) if "median_users" in r else "",
                f"{r['effect_at_stop_over_truth']:.2f}" if "median_users" in r else "",
            ]
            for r in read("peeking")["cost"]
            if r["true_effect"]
        ],
    )


def cuped_table() -> str:
    return table(
        ["Correlation", "Variance removed", "Theory (correlation²)", "Coverage", "Power, plain", "Power, CUPED"],
        [
            [
                f"{r['correlation']:.2f}" + (" (skewed data)" if r["skewed"] else ""),
                f"{r['variance_removed'] * 100:.1f}% ± {r['variance_removed_error'] * 100:.1f}".replace(
                    "-0.0%", "0.0%"
                ),
                percent(r["variance_removed_theory"]),
                with_error(r["coverage"]),
                with_error(r["power_plain"]),
                with_error(r["power_cuped"]),
            ]
            for r in read("estimators")["cuped"]
        ],
    )


def moved_table() -> str:
    return table(
        [
            "Treatment moves the covariate by",
            "Average CUPED estimate (truth 0.100)",
            "Expected bias",
            "Coverage, CUPED",
            "Coverage, plain",
            "Covariate check alarms",
        ],
        [
            [
                f"{r['covariate_moved']:g} sd",
                f"{r['average_estimate']:.3f} ± {r['average_estimate_error']:.3f}".replace("-", "−"),
                f"{r['bias_theory']:.3f}".replace("-0.000", "0.000").replace("-", "−"),
                with_error(r["coverage_cuped"]),
                with_error(r["coverage_plain"]),
                with_error(r["check_alarm"]),
            ]
            for r in read("estimators")["covariate_moved"]
        ],
    )


def ratio_table() -> str:
    return table(
        [
            "Users",
            "Treated",
            "False positives, naive",
            "False positives, delta method",
            "Coverage, delta method",
            "Standard error / real spread: naive",
            "Delta method",
        ],
        [
            [
                f"{r['users']:,}",
                share(r["treatment_share"]),
                with_error(r["false_positive_naive"]),
                with_error(r["false_positive_delta"]),
                with_error(r["coverage_delta"]),
                f"{r['naive_se_over_real_spread']:.2f}",
                f"{r['delta_se_over_real_spread']:.2f}",
            ]
            for r in read("estimators")["ratio"]
        ],
    )


def split_table() -> str:
    return table(
        [
            "Planned treated",
            "Treatment users lost",
            "Chi-square once, at the end",
            "Chi-square every day",
            "Always-valid, every day",
            "Half of runs alarmed by day",
        ],
        [
            [
                share(r["treatment_share"]),
                share(r["lost"]),
                with_error(r["once_at_the_end"], 2),
                with_error(r["chi_square_every_day"], 2),
                with_error(r["always_valid"], 2),
                f"{r['median_day_of_alarm']:g}" if "median_day_of_alarm" in r else "",
            ]
            for r in read("assignment")["split"]
        ],
    )


def hash_table() -> str:
    h = read("assignment")["hashing"]
    return table(
        ["Check", "Result", "Expected"],
        [
            ["Split differs from 50/50 at the 5% level", with_error(h["split_check_below_5_percent"]), "5%"],
            ["Test on a metric finds an effect that is not there", with_error(h["false_positive"]), "5%"],
            ["Two experiments are related at the 5% level", with_error(h["pairs_of_experiments_dependent"]), "5%"],
            ["Users in the same arm of two experiments", percent(h["same_arm_in_two_experiments"]), "50%"],
        ],
    )


def scenarios_table() -> str:
    rows = []
    for key, s in read("scenarios")["scenarios"].items():
        for name, a in s["analyses"].items():
            day = a["valid_day"]
            rows.append(
                [
                    SCENARIOS[key].title,
                    ANALYSES[name][0].split(":")[0],
                    with_error(a["peeking_stops"]),
                    with_error(a["one_look_at_the_end"]),
                    with_error(a["valid_stops"]),
                    f"{day:g}" if day else "",
                    with_error(s["split_alarm"]),
                    with_error(s["covariate_alarm"]) if name == "cuped" else "",
                ]
            )
    return table(
        [
            "Demo scenario",
            "Analysis",
            "Ordinary: excludes zero on some evening",
            "Ordinary: at the end only",
            "Always-valid: ever excludes zero",
            "Half stopped by day",
            "Split alarm",
            "Past-behaviour alarm",
        ],
        rows,
    )


def main_table() -> str:
    """The short version for the README."""
    peeking, estimators, fixed = read("peeking"), read("estimators"), read("fixed")
    looks = {r["looks"]: r for r in peeking["number_of_looks"]}
    ratio = next(r for r in estimators["ratio"] if r["users"] == 1000 and r["treatment_share"] == 0.5)
    noisy = next(r for r in fixed["calibration"] if r["treatment_noise"] != 1)
    split = next(r for r in read("assignment")["split"] if r["lost"] == 0 and r["treatment_share"] == 0.5)
    return table(
        ["Nothing changed. How often is an effect claimed?", "Common practice", "This engine", "Promised"],
        [
            [
                "Looking 20 times",
                against_5_percent(looks[20]["fixed"]),
                with_error(looks[20]["always_valid"]),
                "at most 5%",
            ],
            [
                "Looking 100 times",
                against_5_percent(looks[100]["fixed"]),
                with_error(looks[100]["always_valid"]),
                "at most 5%",
            ],
            [
                "Clicks per session, counted as if sessions were independent",
                with_error(ratio["false_positive_naive"]),
                with_error(ratio["false_positive_delta"]),
                "5%",
            ],
            [
                "10% treated and twice as noisy, with an equal-variance t-test",
                with_error(noisy["false_positive_pooled_t"]),
                with_error(noisy["false_positive"]),
                "5%",
            ],
            [
                "Split check read every day for 28 days",
                with_error(split["chi_square_every_day"], 2),
                with_error(split["always_valid"], 2),
                "at most 0.1%",
            ],
        ],
    )


def runs_table() -> str:
    rows = []
    for name in ("fixed", "peeking", "estimators", "assignment", "scenarios"):
        about = read(name)["about"]
        before, after = about["load_average_before_and_after"]
        rows.append(
            [
                f"`results/{name}.json`",
                about["date"][:16].replace("T", " "),
                f"`{about['commit']}`",
                f"{about['seconds']} s",
                f"{before} → {after}",
            ]
        )
    return table(["File", "Date (UTC)", "Commit", "Time", "Load average"], rows)


TABLES = {
    "main": main_table,
    "looks": looks_table,
    "fixed": fixed_table,
    "power": power_table,
    "forever": forever_table,
    "cost": cost_table,
    "cuped": cuped_table,
    "moved": moved_table,
    "ratio": ratio_table,
    "split": split_table,
    "hash": hash_table,
    "scenarios": scenarios_table,
    "runs": runs_table,
}


def fill(text: str) -> str:
    def replace(match: re.Match) -> str:
        return f"<!-- table:{match[1]} -->\n{TABLES[match[1]]()}\n<!-- end -->"

    return re.sub(r"<!-- table:([a-z-]+) -->\n.*?<!-- end -->", replace, text, flags=re.S)


def main() -> None:
    stale = []
    for path in DOCUMENTS:
        old = path.read_text()
        new = fill(old)
        if new != old:
            stale.append(path.name)
            if "--check" not in sys.argv:
                path.write_text(new)
    if "--check" in sys.argv and stale:
        raise SystemExit(f"Tables do not match results/ in: {', '.join(stale)}. Run: python -m bench.report")
    print("Tables updated." if stale else "Tables match the result files.")


if __name__ == "__main__":
    main()
