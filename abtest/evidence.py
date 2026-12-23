"""The saved simulation results that the page shows. Nothing is computed here."""
import json
from pathlib import Path

RESULTS = Path(__file__).resolve().parent.parent / "results"


def saved(name: str) -> dict:
    return json.loads((RESULTS / f"{name}.json").read_text())


def find(rows: list[dict], **wanted) -> dict:
    [row] = [r for r in rows if all(r[key] == value for key, value in wanted.items())]
    return row


def calibration() -> dict:
    """How often each method claims an effect when there is none. The target is 5%."""
    fixed, peeking, estimators = saved("fixed"), saved("peeking"), saved("estimators")
    one_look, looks = fixed["calibration"], peeking["number_of_looks"]
    forever, ratios = peeking["always_valid_error"], estimators["ratio"]

    def welch(metric, share, users):
        return find(one_look, metric=metric, treatment_share=share, users=users, treatment_noise=1.0)["false_positive"]

    groups = [
        ("Watching an experiment", [
            ("Ordinary interval, 1 look", find(looks, looks=1)["fixed"]),
            ("Ordinary interval, 5 looks", find(looks, looks=5)["fixed"]),
            ("Ordinary interval, 20 looks", find(looks, looks=20)["fixed"]),
            ("Ordinary interval, 100 looks", find(looks, looks=100)["fixed"]),
            ("Always-valid interval, 100 looks", find(looks, looks=100)["always_valid"]),
        ]),
        ("Clicks per session, 1,000 users, 1 look", [
            ("Naive: sessions are independent", find(ratios, users=1000, treatment_share=0.5)["false_positive_naive"]),
            ("Delta method", find(ratios, users=1000, treatment_share=0.5)["false_positive_delta"]),
        ]),
        ("Very skewed spending", [
            ("Ordinary, 1 look, 50% treated, 10,000 users", welch("spend", 0.5, 10_000)),
            ("Ordinary, 1 look, 10% treated, 10,000 users", welch("spend", 0.1, 10_000)),
            ("Always-valid, 50% treated", find(forever, metric="spend", treatment_share=0.5)["from_500"]),
            ("Always-valid, 10% treated", find(forever, metric="spend", treatment_share=0.1)["from_500"]),
        ]),
    ]
    return {"simulations": peeking["settings"]["simulations"], "target": 0.05, "groups": [
        {"title": title, "rows": [{"label": label, **{k: r[k] for k in ("rate", "low", "high")}} for label, r in rows]}
        for title, rows in groups]}


def repeated() -> dict:
    """Each demo scenario run many times with other users."""
    data = saved("scenarios")
    return {"runs": data["settings"]["runs"], "scenarios": data["scenarios"]}
