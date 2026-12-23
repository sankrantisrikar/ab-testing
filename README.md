# A/B Testing

Tells you when it is safe to stop an A/B test early, and proves its promises by simulating thousands of experiments where the true answer is known.

[![tests](https://github.com/sankrantisrikar/ab-testing/actions/workflows/ci.yml/badge.svg)](https://github.com/sankrantisrikar/ab-testing/actions/workflows/ci.yml)

![The guided demo: an experiment stops early and safely, a false win appears and fades, CUPED decides sooner, and two broken experiments are refused](docs/media/demo.gif)

This is a real recording of the app running locally ([video](docs/media/demo.mp4)). You can also [click through a recorded run](https://sankrantisrikar.github.io/ab-testing/demo/). That page replays saved results; nothing is computed behind it, but the day slider works.

```bash
git clone https://github.com/sankrantisrikar/ab-testing.git
cd ab-testing
make demo
```

Needs Python 3.13 (tested on macOS and in a 2-core Linux container). No API key and no account. All users are simulated.

## The problem

A team starts an A/B test and looks at the dashboard every day. The moment the result is "significant", they stop and ship. That breaks the test. A 95% interval keeps its promise for **one** look, at a size chosen in advance. Look 20 times and about one in four tests of a useless change will show a "win" or a "loss" at some point.

Other mistakes are just as quiet: users who go missing from one group, "past" data that the change already touched, and sessions counted as if they were separate people.

## How it works

```mermaid
flowchart LR
    a["User id"] --> b["Hash picks the arm"]
    b --> c["Six sums per arm, per day"]
    c --> d["Estimate:<br>plain, CUPED or ratio"]
    c --> e["Checks: users missing?<br>past data changed?"]
    d --> f["Interval valid at every look"]
    f --> g["Stop, keep running,<br>or do not use"]
    e --> g
    h["Thousands of simulated<br>experiments"] -. test the same code .-> c
```

- **Assignment** is a salted hash, so a user always gets the same arm and nothing is stored: [`assign.py`](abtest/assign.py).
- **Estimates** need only six sums per arm. One set of functions gives the plain difference, CUPED (removes noise that past behaviour predicts) and ratio metrics such as clicks per session: [`estimate.py`](abtest/estimate.py).
- **The always-valid interval** is a normal-mixture confidence sequence ([Waudby-Smith and others, 2024](https://arxiv.org/abs/2103.06476)). It is wider than the ordinary one and may be read at any time: [`interval.py`](abtest/interval.py).
- **The split check** (sample ratio mismatch) may also be read at any time: [`split.py`](abtest/split.py).
- **The one rule:** a method is trusted only where simulation shows that it keeps its promise. The app and the simulations run the same code.

![Day 10 of an experiment without any effect. The ordinary interval lies above zero, the always-valid interval does not](docs/media/app.png)

## Results

All results are simulated. Brackets show the 95% simulation error. ✕ marks a broken promise.

<!-- table:main -->
| Nothing changed. How often is an effect claimed? | Common practice | This engine | Promised |
| --- | ---: | ---: | ---: |
| Looking 20 times | ✕ 24.7% (24.3 to 25.1) | 1.1% (1.0 to 1.2) | at most 5% |
| Looking 100 times | ✕ 37.3% (36.8 to 37.7) | 1.5% (1.4 to 1.6) | at most 5% |
| Clicks per session, counted as if sessions were independent | ✕ 14.6% (14.0 to 15.3) | 5.0% (4.6 to 5.5) | 5% |
| 10% treated and twice as noisy, with an equal-variance t-test | ✕ 24.7% (23.9 to 25.6) | 5.0% (4.5 to 5.4) | 5% |
| Split check read every day for 28 days | ✕ 1.00% (0.94 to 1.06) | 0.01% (0.01 to 0.02) | at most 0.1% |
<!-- end -->

**What safety costs.** An ordinary test planned for 2,500 users and 80% power, on a bell-shaped metric:

<!-- table:cost -->
| True effect / planned | Ordinary power at 2,500 | Always-valid power at 2,500 | Always-valid: users for 80% power | Average users used | Estimate at the stop / truth |
| --- | ---: | ---: | ---: | ---: | ---: |
| 0.5 | 28.8% (27.9 to 29.7) | 9.8% (9.2 to 10.4) | over 15,000 |  |  |
| 1 | 80.4% (79.6 to 81.2) | 50.9% (49.9 to 51.9) | 4,200 | 2,551 | 1.39 |
| 1.5 | 98.8% (98.6 to 99.0) | 91.7% (91.2 to 92.2) | 1,900 | 1,225 | 1.32 |
| 2 | 100.0% (99.9 to 100.0) | 99.8% (99.7 to 99.9) | 1,150 | 766 | 1.27 |
<!-- end -->

- **If the effect is exactly as planned, the always-valid method needs up to 4,200 users instead of 2,500** for the same power, though it uses about 2,550 on average. Limited to 2,500 users it finds the effect half of the time, not 80%.
- **If the effect is larger than planned, it saves users.** At twice the planned effect it stops after about 770 on average.
- **Early stops exaggerate.** The estimate at the moment of stopping is on average 27 to 39% too large. The interval still covers the truth.

**Where it fails.** Spending where 95% of users spend nothing, with only 10% of users treated: the always-valid interval was wrong in 18% of experiments, not 5%, and even one ordinary look at 10,000 users was wrong in 7%. With an even split the same metric was fine. The guarantee needs enough users for averages to look normal, and a small, skewed arm does not have them.

**CUPED** removed 50% of the variance at a correlation of 0.7, as theory says (49%), and raised power from 62% to 89% at the same size. But when the treatment moved the covariate by 0.2 standard deviations, the estimate pointed the wrong way and the interval covered the truth 1% of the time. The check on the covariate caught 88% of those cases.

Every table, the methods and the raw files: [docs/benchmarks.md](docs/benchmarks.md).

## What was tested

72 automated tests, including these attempts to break it:

| Attempt | Result |
|---|---|
| Peek 100 times at 40,000 experiments without an effect | Ordinary interval fooled in 37.3%. An exact calculation that shares no code says 37.4% |
| Compare every estimator with SciPy or statsmodels | Agree: Welch, regression with a covariate, errors clustered by user, sample size, chi-square |
| Give the always-valid method small, skewed, uneven data | **It fails**, see above. Even splits and later first looks help |
| Drop light users from one arm | The estimate is fooled, the split alarm rings |
| Feed CUPED a covariate the treatment changed | Refused when the check rings. Small changes slip through: at 0.05 sd it caught 1.5% |
| Read a chi-square split check every day | False alarms in 1.0%, ten times the promise. The always-valid check: 0.01% |
| Reuse the same users in 2,000 experiments | The hash behaves like a coin, and experiments are unrelated |
| Plant 18 bugs one at a time ([script](scripts/mutation_check.py)) | All caught. The first attempt missed one, so a test was added |

## Design trade-offs

| Choice | Gains | Costs |
|---|---|---|
| Always-valid interval | Look and stop whenever you like | Wider at every look; more users if the effect is as small as planned |
| Confidence sequence, not group-sequential | No fixed schedule of looks | A schedule fixed in advance would need fewer users |
| Six sums, not rows | Days can be added; the metric can be watched cheaply | No medians or quantiles, and no CUPED for ratio metrics |
| Always-valid split check | Safe to read daily | Slower: losing 5% of treatment users is caught in 56% of runs by day 28, against 83% for one chi-square test at the end |
| Refuse the result when an alarm rings | Nobody ships a broken experiment | A rare false alarm wastes an experiment |

## Limitations

- **The sequential guarantee is asymptotic.** Small and very skewed arms break it, as shown. The app waits for 500 users, which is not enough for such data.
- Users must be independent and counted once with a finished outcome. Returning users whose totals keep growing are not handled.
- The checks can miss small problems. No alarm is not proof of clean data.
- Two arms and one metric. Watching many metrics needs a further correction.
- The simulated metrics are invented. Real data can be more skewed or drift over time, and neither was tested.
- The runs shown in the demo were picked by hand as clear examples. The page says how often the same thing happens in 2,000 other runs.

## Commands

| Command | What it runs |
|---|---|
| `make demo` | The app, on a free local port |
| `make test` | All tests. Browser tests are skipped if no browser is installed |
| `make lint` | Style, and that every table matches its result file |
| `make bench` | Every simulation, about 3 minutes, then refreshes the tables |
| `make mutants` | Plants 18 bugs and checks that the tests notice |
| `make record` | Re-creates the screenshot, video and replay |

`abtest/` is the engine, server and page. `bench/` writes `results/`. Design history is in [docs/decisions.md](docs/decisions.md), interview notes in [docs/interview.md](docs/interview.md).

## Credits and license

Built by Srikar Sankranti with substantial help from Claude, Anthropic's AI model, which wrote much of the code, tests and documentation under my direction.

Methods: CUPED from [Deng, Xu, Kohavi and Walker 2013](https://doi.org/10.1145/2433396.2433413); the delta method for ratio metrics from [Deng, Knoblich and Lu 2018](https://arxiv.org/abs/1803.06336); the sequential split check from [Lindon and Malek 2022](https://arxiv.org/abs/2011.03567). All data is simulated. The code is under the [MIT License](LICENSE).
