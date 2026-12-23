# Simulations

Every number here comes from simulated users with a known true effect. Tables are generated from `results/*.json` by `python -m bench.report`, and CI checks that they still match.

**How to read a rate.** "4.9% (4.5 to 5.3)" is the share of simulated experiments, with a 95% Wilson interval for simulation error. ✕ marks a broken promise: a 99.9% interval lies wholly on the wrong side of the target. That rule was set before the first run. With this many rows, a few 95% intervals miss their target by luck alone.

Unless stated otherwise: 10,000 experiments per row, α = 5%, two-sided, each user assigned at random.

## Watching an experiment

40,000 experiments without an effect, 10,000 users each, equally spaced looks. The exact column is a numerical integration that shares no code with the engine. The same experiments are used in every row, so the rows move together.

<!-- table:looks -->
| Looks | Ordinary interval | Ordinary, exact calculation | Always-valid interval |
| --- | ---: | ---: | ---: |
| 1 | 4.9% (4.7 to 5.1) | 5.0% | 0.2% (0.2 to 0.3) |
| 2 | 8.1% (7.8 to 8.4) | 8.3% | 0.4% (0.3 to 0.5) |
| 5 | 14.0% (13.7 to 14.3) | 14.2% | 0.7% (0.6 to 0.7) |
| 10 | 19.2% (18.8 to 19.5) | 19.3% | 0.9% (0.8 to 0.9) |
| 20 | 24.7% (24.3 to 25.1) | 24.8% | 1.1% (1.0 to 1.2) |
| 50 | 32.0% (31.5 to 32.5) | 32.0% | 1.3% (1.2 to 1.4) |
| 100 | 37.3% (36.8 to 37.7) | 37.4% | 1.5% (1.4 to 1.6) |
<!-- end -->

The always-valid interval is wrong less often than the 5% it allows, because the experiment ends. Its promise covers looking forever.

## Where does the always-valid interval hold?

No effect. Looks every 100 users up to 20,000, twice the planned size. Each column starts looking at a different number of users.

<!-- table:forever -->
| Metric | Treated | Always-valid, from 100 users | From 500 | From 2,000 | Ordinary interval, from 500 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Minutes watched (bell-shaped) | 50% | 1.9% (1.7 to 2.2) | 1.9% (1.7 to 2.2) | 1.9% (1.6 to 2.2) | 37.0% (36.1 to 38.0) |
| Minutes watched (bell-shaped) | 10% | 2.1% (1.8 to 2.3) | 2.0% (1.8 to 2.3) | 2.0% (1.7 to 2.3) | 36.8% (35.9 to 37.8) |
| Purchased, yes or no (10%) | 50% | 2.3% (2.0 to 2.6) | 2.3% (2.0 to 2.6) | 2.2% (1.9 to 2.5) | 36.2% (35.3 to 37.2) |
| Purchased, yes or no (10%) | 10% | ✕ 6.3% (5.9 to 6.8) | 4.2% (3.8 to 4.6) | 2.6% (2.3 to 3.0) | 39.7% (38.8 to 40.7) |
| Basket value (skewed) | 50% | 2.1% (1.8 to 2.4) | 2.1% (1.8 to 2.4) | 2.0% (1.8 to 2.3) | 36.5% (35.5 to 37.4) |
| Basket value (skewed) | 10% | 5.3% (4.8 to 5.7) | 5.2% (4.8 to 5.7) | 4.2% (3.8 to 4.6) | 41.1% (40.2 to 42.1) |
| Spend per visitor (95% zeros, skewed) | 50% | 1.4% (1.2 to 1.6) | 1.4% (1.2 to 1.6) | 1.4% (1.2 to 1.6) | 35.3% (34.3 to 36.2) |
| Spend per visitor (95% zeros, skewed) | 10% | ✕ 17.8% (17.1 to 18.6) | ✕ 17.8% (17.1 to 18.6) | ✕ 12.8% (12.2 to 13.5) | 55.5% (54.5 to 56.5) |
| CUPED, correlation 0.7 | 50% | 1.9% (1.7 to 2.2) | 1.9% (1.7 to 2.2) | 1.8% (1.6 to 2.1) | 36.7% (35.8 to 37.7) |
| CUPED, correlation 0.7 | 10% | 2.6% (2.3 to 3.0) | 2.6% (2.3 to 3.0) | 2.5% (2.2 to 2.9) | 37.8% (36.8 to 38.7) |
| Clicks per session | 50% | 2.3% (2.0 to 2.6) | 2.3% (2.0 to 2.6) | 2.2% (2.0 to 2.5) | 37.8% (36.9 to 38.8) |
| Clicks per session | 10% | 4.4% (4.1 to 4.9) | 3.8% (3.5 to 4.2) | 2.9% (2.6 to 3.2) | 40.8% (39.9 to 41.8) |
<!-- end -->

It fails for spending with 10% treated, and for purchases with 10% treated when looking starts at 100 users (about 10 in the treatment arm, and one purchase expected). Starting later helps a little. An even split helps much more, because the errors caused by skew cancel between arms of equal size.

## What the always-valid interval costs

Bell-shaped metric. An ordinary test needs 2,500 users for 80% power at the planned effect. Looks every 50 users, up to 15,000. "Average users used" stops each experiment at the first crossing, or at the size in the column before it.

<!-- table:cost -->
| True effect / planned | Ordinary power at 2,500 | Always-valid power at 2,500 | Always-valid: users for 80% power | Average users used | Estimate at the stop / truth |
| --- | ---: | ---: | ---: | ---: | ---: |
| 0.5 | 28.8% (27.9 to 29.7) | 9.8% (9.2 to 10.4) | over 15,000 |  |  |
| 1 | 80.4% (79.6 to 81.2) | 50.9% (49.9 to 51.9) | 4,200 | 2,551 | 1.39 |
| 1.5 | 98.8% (98.6 to 99.0) | 91.7% (91.2 to 92.2) | 1,900 | 1,225 | 1.32 |
| 2 | 100.0% (99.9 to 100.0) | 99.8% (99.7 to 99.9) | 1,150 | 766 | 1.27 |
<!-- end -->

"Estimate at the stop" is the average over experiments that stopped. It is above 1 because experiments stop when luck is on their side. Report the interval, not only the estimate.

## One look: false positives and coverage

Skewness: purchase 2.7, basket 6.2, spend 20.2. Coverage uses a real effect of +10%.

<!-- table:fixed -->
| Metric | Treated | Users | False positives, Welch | False positives, equal-variance t | Coverage of a real effect, Welch | Interval too high / too low |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Minutes watched (bell-shaped) | 50% | 200 | 4.8% (4.4 to 5.3) | 4.8% (4.4 to 5.2) | 95.3% (94.9 to 95.7) | 2.3% / 2.4% |
| Minutes watched (bell-shaped) | 50% | 1,000 | 4.7% (4.3 to 5.1) | 4.7% (4.3 to 5.1) | 94.9% (94.5 to 95.3) | 2.5% / 2.5% |
| Minutes watched (bell-shaped) | 50% | 10,000 | 5.0% (4.6 to 5.4) | 5.0% (4.6 to 5.4) | 94.8% (94.3 to 95.2) | 2.5% / 2.7% |
| Minutes watched (bell-shaped) | 10% | 200 | 5.2% (4.8 to 5.6) | 5.2% (4.8 to 5.6) | 95.1% (94.7 to 95.5) | 2.5% / 2.4% |
| Minutes watched (bell-shaped) | 10% | 1,000 | 5.3% (4.9 to 5.8) | 5.6% (5.1 to 6.0) | 95.0% (94.5 to 95.4) | 2.4% / 2.6% |
| Minutes watched (bell-shaped) | 10% | 10,000 | 5.1% (4.7 to 5.6) | 5.1% (4.7 to 5.5) | 94.7% (94.2 to 95.1) | 2.7% / 2.6% |
| Purchased, yes or no (10%) | 50% | 200 | 4.7% (4.3 to 5.1) | 4.6% (4.2 to 5.0) | 95.2% (94.8 to 95.6) | 2.2% / 2.5% |
| Purchased, yes or no (10%) | 50% | 1,000 | 4.8% (4.4 to 5.2) | 4.8% (4.4 to 5.2) | 95.1% (94.6 to 95.5) | 2.4% / 2.6% |
| Purchased, yes or no (10%) | 50% | 10,000 | 4.8% (4.4 to 5.2) | 4.8% (4.4 to 5.2) | 94.9% (94.4 to 95.3) | 2.4% / 2.7% |
| Purchased, yes or no (10%) | 10% | 200 | ✕ 14.0% (13.3 to 14.6) | 3.7% (3.3 to 4.1) | ✕ 87.7% (87.0 to 88.3) | 0.4% / 12.0% |
| Purchased, yes or no (10%) | 10% | 1,000 | ✕ 6.0% (5.6 to 6.5) | 5.0% (4.6 to 5.4) | ✕ 93.6% (93.1 to 94.0) | 1.1% / 5.3% |
| Purchased, yes or no (10%) | 10% | 10,000 | 5.0% (4.6 to 5.4) | 5.0% (4.6 to 5.4) | 94.6% (94.2 to 95.0) | 2.0% / 3.4% |
| Basket value (skewed) | 50% | 200 | 5.0% (4.6 to 5.5) | 4.9% (4.5 to 5.4) | 95.2% (94.7 to 95.6) | 2.2% / 2.7% |
| Basket value (skewed) | 50% | 1,000 | 4.7% (4.3 to 5.1) | 4.7% (4.3 to 5.1) | 95.1% (94.6 to 95.5) | 2.1% / 2.8% |
| Basket value (skewed) | 50% | 10,000 | 5.2% (4.8 to 5.7) | 5.2% (4.8 to 5.7) | 95.0% (94.6 to 95.4) | 2.4% / 2.6% |
| Basket value (skewed) | 10% | 200 | ✕ 10.6% (10.0 to 11.2) | 5.3% (4.9 to 5.8) | ✕ 88.2% (87.6 to 88.9) | 0.2% / 11.5% |
| Basket value (skewed) | 10% | 1,000 | ✕ 7.5% (7.0 to 8.1) | 4.8% (4.4 to 5.2) | ✕ 92.9% (92.3 to 93.3) | 0.5% / 6.6% |
| Basket value (skewed) | 10% | 10,000 | ✕ 5.7% (5.3 to 6.2) | 5.1% (4.6 to 5.5) | 94.4% (94.0 to 94.9) | 1.6% / 4.0% |
| Spend per visitor (95% zeros, skewed) | 50% | 200 | 2.6% (2.3 to 2.9) | 2.6% (2.3 to 2.9) | 97.1% (96.7 to 97.4) | 0.9% / 2.0% |
| Spend per visitor (95% zeros, skewed) | 50% | 1,000 | 4.6% (4.2 to 5.0) | 4.6% (4.2 to 5.0) | 95.8% (95.4 to 96.2) | 2.0% / 2.2% |
| Spend per visitor (95% zeros, skewed) | 50% | 10,000 | 4.8% (4.4 to 5.2) | 4.8% (4.4 to 5.3) | 95.3% (94.9 to 95.7) | 2.4% / 2.2% |
| Spend per visitor (95% zeros, skewed) | 10% | 200 | ✕ 29.0% (28.1 to 29.9) | ✕ 6.7% (6.2 to 7.2) | ✕ 67.5% (66.6 to 68.4) | 0.0% / 32.5% |
| Spend per visitor (95% zeros, skewed) | 10% | 1,000 | ✕ 15.9% (15.2 to 16.6) | 5.2% (4.8 to 5.7) | ✕ 84.6% (83.9 to 85.3) | 0.0% / 15.3% |
| Spend per visitor (95% zeros, skewed) | 10% | 10,000 | ✕ 7.4% (6.9 to 8.0) | 4.5% (4.1 to 4.9) | ✕ 92.3% (91.7 to 92.8) | 0.5% / 7.2% |
| Minutes watched (bell-shaped), treatment twice as noisy | 10% | 1,000 | 5.0% (4.5 to 5.4) | ✕ 24.7% (23.9 to 25.6) | 94.9% (94.4 to 95.3) | 2.5% / 2.6% |
<!-- end -->

- Welch's interval keeps its promise with even splits, for every metric and size tested.
- With 10% treated, skewed metrics need thousands of users, and the most skewed one fails even at 10,000. The misses are one-sided: the interval sits too low, because a small arm rarely contains its few big spenders.
- The equal-variance t-test does better in those rows. Its assumption is true there, as both arms are identical. When the small arm is twice as noisy, it is wrong about 25% of the time and Welch is not.

## Sample size

Users come from the formula in `power.py`, then the experiment is simulated at that size.

<!-- table:power -->
| Metric | Treated | Relative effect | Users needed | Planned power | Simulated power |
| --- | ---: | ---: | ---: | ---: | ---: |
| Minutes watched (bell-shaped) | 50% | +3% | 2,481 | 80.0% | 79.8% (79.0 to 80.6) |
| Minutes watched (bell-shaped) | 20% | +3% | 3,876 | 80.0% | 79.6% (78.8 to 80.4) |
| Purchased, yes or no (10%) | 50% | +20% | 7,677 | 80.0% | 80.6% (79.8 to 81.4) |
| Purchased, yes or no (10%) | 20% | +20% | 12,569 | 80.0% | 80.6% (79.8 to 81.4) |
| Basket value (skewed) | 50% | +10% | 5,962 | 80.0% | 80.6% (79.8 to 81.3) |
| Basket value (skewed) | 20% | +10% | 9,846 | 80.0% | 82.7% (81.9 to 83.4) |
| Spend per visitor (95% zeros, skewed) | 50% | +30% | 21,341 | 80.0% | 80.9% (80.1 to 81.7) |
| Spend per visitor (95% zeros, skewed) | 20% | +30% | 35,899 | 80.0% | 83.4% (82.7 to 84.1) |
<!-- end -->

## CUPED

2,000 users, true effect 0.1 standard deviations. The ± is a 95% error from 50 groups of simulations.

<!-- table:cuped -->
| Correlation | Variance removed | Theory (correlation²) | Coverage | Power, plain | Power, CUPED |
| --- | ---: | ---: | ---: | ---: | ---: |
| 0.00 | 0.0% ± 0.1 | 0.0% | 95.0% (94.5 to 95.4) | 61.0% (60.0 to 62.0) | 61.0% (60.1 to 62.0) |
| 0.30 | 9.1% ± 0.9 | 9.0% | 94.9% (94.5 to 95.3) | 60.4% (59.5 to 61.4) | 64.6% (63.7 to 65.6) |
| 0.50 | 25.6% ± 1.2 | 25.0% | 95.0% (94.5 to 95.4) | 60.9% (60.0 to 61.9) | 72.9% (72.1 to 73.8) |
| 0.70 | 49.6% ± 1.0 | 49.0% | 95.0% (94.5 to 95.4) | 61.6% (60.6 to 62.5) | 88.6% (87.9 to 89.2) |
| 0.90 | 81.1% ± 0.7 | 81.0% | 95.2% (94.8 to 95.6) | 61.0% (60.1 to 62.0) | 99.9% (99.9 to 100.0) |
| 0.59 (skewed data) | 35.3% ± 1.5 | 34.8% | 95.3% (94.9 to 95.7) | 62.1% (61.1 to 63.0) | 80.0% (79.2 to 80.8) |
<!-- end -->

**A covariate the treatment has changed.** Correlation 0.7. The bias is −(slope × how far the covariate moved). The check is one look at α = 0.1%.

<!-- table:moved -->
| Treatment moves the covariate by | Average CUPED estimate (truth 0.100) | Expected bias | Coverage, CUPED | Coverage, plain | Covariate check alarms |
| --- | ---: | ---: | ---: | ---: | ---: |
| 0 sd | 0.100 ± 0.001 | 0.000 | 95.0% (94.6 to 95.4) | 95.2% (94.7 to 95.6) | 0.1% (0.0 to 0.2) |
| 0.05 sd | 0.065 ± 0.001 | −0.035 | 80.1% (79.3 to 80.8) | 95.0% (94.6 to 95.4) | 1.5% (1.2 to 1.7) |
| 0.1 sd | 0.030 ± 0.001 | −0.070 | 40.9% (39.9 to 41.8) | 95.1% (94.6 to 95.5) | 14.6% (14.0 to 15.4) |
| 0.2 sd | −0.040 ± 0.001 | −0.140 | 0.9% (0.7 to 1.1) | 95.3% (94.8 to 95.7) | 88.4% (87.8 to 89.0) |
| 0.5 sd | −0.250 ± 0.001 | −0.350 | 0.0% (0.0 to 0.0) | 94.8% (94.4 to 95.3) | 100.0% (100.0 to 100.0) |
<!-- end -->

At 0.1 standard deviations the estimate loses 70% of the true effect, and the check notices in only about 15% of experiments. A covariate must be measured before the start. The check is a safety net, not a replacement for that.

## Clicks per session

Users are assigned, but each has several sessions. One user in five is heavy: more sessions, and more clicks in each. The naive analysis treats every session as an independent person.

<!-- table:ratio -->
| Users | Treated | False positives, naive | False positives, delta method | Coverage, delta method | Standard error / real spread: naive | Delta method |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 200 | 50% | ✕ 14.6% (13.9 to 15.3) | ✕ 5.7% (5.3 to 6.2) | 94.6% (94.2 to 95.0) | 0.74 | 0.98 |
| 200 | 10% | ✕ 17.3% (16.5 to 18.0) | ✕ 12.3% (11.6 to 12.9) | ✕ 87.7% (87.1 to 88.4) | 0.73 | 0.87 |
| 1,000 | 50% | ✕ 14.6% (14.0 to 15.3) | 5.0% (4.6 to 5.5) | 94.8% (94.3 to 95.2) | 0.74 | 1.00 |
| 1,000 | 10% | ✕ 14.9% (14.2 to 15.6) | ✕ 6.9% (6.4 to 7.4) | ✕ 93.2% (92.7 to 93.7) | 0.74 | 0.98 |
| 5,000 | 50% | ✕ 14.4% (13.7 to 15.1) | 4.7% (4.3 to 5.2) | 94.7% (94.3 to 95.2) | 0.74 | 1.00 |
| 5,000 | 10% | ✕ 14.5% (13.8 to 15.2) | 5.2% (4.8 to 5.7) | 94.4% (93.9 to 94.8) | 0.75 | 1.00 |
<!-- end -->

The naive standard error is about a quarter too small, and more users do not help. The delta method needs enough users in the smaller arm: with 10% of 200 or 1,000 users treated it still fails, and with 200 users split evenly it is slightly over.

## Is the split right?

100,000 experiments per row, 28 days, 1,000 users a day, α = 0.1%. Treatment users go missing at random with the given chance.

<!-- table:split -->
| Planned treated | Treatment users lost | Chi-square once, at the end | Chi-square every day | Always-valid, every day | Half of runs alarmed by day |
| --- | ---: | ---: | ---: | ---: | ---: |
| 50% | 0% | 0.11% (0.09 to 0.13) | ✕ 1.00% (0.94 to 1.06) | 0.01% (0.01 to 0.02) |  |
| 50% | 1% | 0.71% (0.66 to 0.77) | 2.46% (2.36 to 2.55) | 0.12% (0.10 to 0.15) |  |
| 50% | 2% | 5.29% (5.16 to 5.43) | 10.17% (9.99 to 10.36) | 1.05% (0.99 to 1.12) |  |
| 50% | 5% | 82.70% (82.46 to 82.93) | 87.03% (86.82 to 87.24) | 56.10% (55.79 to 56.41) | 27 |
| 50% | 10% | 100.00% (100.00 to 100.00) | 100.00% (100.00 to 100.00) | 100.00% (100.00 to 100.00) | 8 |
| 10% | 0% | 0.11% (0.09 to 0.13) | ✕ 0.99% (0.93 to 1.05) | 0.01% (0.01 to 0.02) |  |
| 10% | 1% | 0.24% (0.21 to 0.28) | 1.23% (1.16 to 1.30) | 0.04% (0.03 to 0.05) |  |
| 10% | 2% | 1.00% (0.94 to 1.07) | 2.87% (2.77 to 2.97) | 0.15% (0.13 to 0.18) |  |
| 10% | 5% | 21.58% (21.33 to 21.84) | 29.91% (29.62 to 30.19) | 6.65% (6.50 to 6.81) |  |
| 10% | 10% | 96.62% (96.50 to 96.73) | 97.68% (97.58 to 97.77) | 85.23% (85.01 to 85.45) | 19 |
<!-- end -->

## Is the hash as good as a coin?

2,000 experiment names, the same 5,000 users and outcomes each time. Pairs are 1,000 pairs of experiments.

<!-- table:hash -->
| Check | Result | Expected |
| --- | ---: | ---: |
| Split differs from 50/50 at the 5% level | 4.9% (4.0 to 5.9) | 5% |
| Test on a metric finds an effect that is not there | 4.5% (3.7 to 5.5) | 5% |
| Two experiments are related at the 5% level | 5.8% (4.5 to 7.4) | 5% |
| Users in the same arm of two experiments | 50.0% | 50% |
<!-- end -->

## The demo scenarios, repeated

Each scenario in the app with 2,000 other sets of users, looked at every evening from 500 users on. The runs shown in the app are not among them.

<!-- table:scenarios -->
| Demo scenario | Analysis | Ordinary: excludes zero on some evening | Ordinary: at the end only | Always-valid: ever excludes zero | Half stopped by day | Split alarm | Past-behaviour alarm |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| The new page works | Plain difference | 98.9% (98.3 to 99.3) | 97.9% (97.2 to 98.4) | 87.1% (85.6 to 88.5) | 15 | 0.1% (0.0 to 0.3) |  |
| The new page works | CUPED | 100.0% (99.8 to 100.0) | 100.0% (99.8 to 100.0) | 99.6% (99.1 to 99.8) | 9 | 0.1% (0.0 to 0.3) | 0.0% (0.0 to 0.2) |
| The new page does nothing | Plain difference | 25.1% (23.2 to 27.0) | 4.9% (4.0 to 5.9) | 1.4% (1.0 to 2.0) |  | 0.0% (0.0 to 0.2) |  |
| The new page does nothing | CUPED | 25.7% (23.8 to 27.6) | 5.4% (4.5 to 6.5) | 1.1% (0.8 to 1.7) |  | 0.0% (0.0 to 0.2) | 0.0% (0.0 to 0.2) |
| A smaller effect | Plain difference | 87.7% (86.2 to 89.1) | 77.1% (75.2 to 78.9) | 46.0% (43.8 to 48.1) |  | 0.0% (0.0 to 0.2) |  |
| A smaller effect | CUPED | 98.5% (97.9 to 98.9) | 96.7% (95.8 to 97.4) | 82.5% (80.8 to 84.1) | 17 | 0.0% (0.0 to 0.2) | 0.0% (0.0 to 0.2) |
| The "past" data is not from the past | Plain difference | 85.9% (84.3 to 87.3) | 75.5% (73.6 to 77.4) | 44.3% (42.1 to 46.5) |  | 0.0% (0.0 to 0.2) |  |
| The "past" data is not from the past | CUPED | 100.0% (99.8 to 100.0) | 100.0% (99.8 to 100.0) | 100.0% (99.8 to 100.0) | 2 | 0.0% (0.0 to 0.2) | 100.0% (99.8 to 100.0) |
| Some users go missing | Plain difference | 99.4% (98.9 to 99.6) | 98.5% (97.9 to 98.9) | 91.0% (89.6 to 92.1) | 14 | 99.8% (99.4 to 99.9) |  |
| Some users go missing | CUPED | 28.4% (26.5 to 30.4) | 5.7% (4.7 to 6.7) | 1.4% (1.0 to 2.0) |  | 99.8% (99.4 to 99.9) | 96.9% (96.0 to 97.6) |
| Clicks per session | Delta method | 20.6% (18.9 to 22.4) | 5.3% (4.4 to 6.4) | 1.7% (1.2 to 2.3) |  | 0.0% (0.0 to 0.2) |  |
| Clicks per session | Naive | 48.3% (46.1 to 50.5) | 14.7% (13.2 to 16.3) | 9.8% (8.6 to 11.2) |  | 0.0% (0.0 to 0.2) |  |
<!-- end -->

"The new page does nothing" and "Clicks per session" have no effect, so every exclusion of zero there is a false alarm. In "Some users go missing" there is no effect either, and the bias comes from the missing users.

## Where and when

Apple M4, 10 cores, 16 GB, macOS (Darwin 27.0.0), Python 3.13. Three workers. Other work was running on this shared machine. That affects the times, not the rates.

<!-- table:runs -->
| File | Date (UTC) | Commit | Time | Load average |
| --- | ---: | ---: | ---: | ---: |
| `results/fixed.json` | 2026-12-23 22:40 | `e4d9160` | 46 s | 3.4 → 3.7 |
| `results/peeking.json` | 2026-12-23 22:41 | `e4d9160` | 77 s | 3.7 → 4.2 |
| `results/estimators.json` | 2026-12-23 22:41 | `e4d9160` | 18 s | 4.2 → 4.2 |
| `results/assignment.json` | 2026-12-23 22:41 | `e4d9160` | 7 s | 4.2 → 4.1 |
| `results/scenarios.json` | 2026-12-23 22:42 | `e4d9160` | 3 s | 4.1 → 4.4 |
<!-- end -->
