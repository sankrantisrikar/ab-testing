# Simulations

Every number here comes from simulated users with a known true effect. Tables are generated from `results/*.json` by `python -m bench.report`, and CI checks that they still match.

**How to read a rate.** "4.9% (4.5 to 5.3)" is the share of simulated experiments, with a 95% Wilson interval for simulation error. ✕ marks a broken promise: a 99.9% interval lies wholly on the wrong side of the target. That rule was set before the first run. With this many rows, a few 95% intervals miss their target by luck alone.

Unless stated otherwise: 10,000 experiments per row, α = 5%, two-sided, each user assigned at random.

## Watching an experiment

40,000 experiments without an effect, 10,000 users each, equally spaced looks. The exact column is a numerical integration that shares no code with the engine. The same experiments are used in every row, so the rows move together.

<!-- table:looks -->
<!-- end -->

The always-valid interval is wrong less often than the 5% it allows, because the experiment ends. Its promise covers looking forever.

## Where does the always-valid interval hold?

No effect. Looks every 100 users up to 20,000, twice the planned size. Each column starts looking at a different number of users.

<!-- table:forever -->
<!-- end -->

It fails for spending with 10% treated, and for purchases with 10% treated when looking starts at 100 users (about 10 in the treatment arm, and one purchase expected). Starting later helps a little. An even split helps much more, because the errors caused by skew cancel between arms of equal size.

## What the always-valid interval costs

Bell-shaped metric. An ordinary test needs 2,500 users for 80% power at the planned effect. Looks every 50 users, up to 15,000. "Average users used" stops each experiment at the first crossing, or at the size in the column before it.

<!-- table:cost -->
<!-- end -->

"Estimate at the stop" is the average over experiments that stopped. It is above 1 because experiments stop when luck is on their side. Report the interval, not only the estimate.

## One look: false positives and coverage

Skewness: purchase 2.7, basket 6.2, spend 20.2. Coverage uses a real effect of +10%.

<!-- table:fixed -->
<!-- end -->

- Welch's interval keeps its promise with even splits, for every metric and size tested.
- With 10% treated, skewed metrics need thousands of users, and the most skewed one fails even at 10,000. The misses are one-sided: the interval sits too low, because a small arm rarely contains its few big spenders.
- The equal-variance t-test does better in those rows. Its assumption is true there, as both arms are identical. When the small arm is twice as noisy, it is wrong about 25% of the time and Welch is not.

## Sample size

Users come from the formula in `power.py`, then the experiment is simulated at that size.

<!-- table:power -->
<!-- end -->

## CUPED

2,000 users, true effect 0.1 standard deviations. The ± is a 95% error from 50 groups of simulations.

<!-- table:cuped -->
<!-- end -->

**A covariate the treatment has changed.** Correlation 0.7. The bias is −(slope × how far the covariate moved). The check is one look at α = 0.1%.

<!-- table:moved -->
<!-- end -->

At 0.1 standard deviations the estimate loses 70% of the true effect, and the check notices in only about 15% of experiments. A covariate must be measured before the start. The check is a safety net, not a replacement for that.

## Clicks per session

Users are assigned, but each has several sessions. One user in five is heavy: more sessions, and more clicks in each. The naive analysis treats every session as an independent person.

<!-- table:ratio -->
<!-- end -->

The naive standard error is about a quarter too small, and more users do not help. The delta method needs enough users in the smaller arm: with 10% of 200 or 1,000 users treated it still fails, and with 200 users split evenly it is slightly over.

## Is the split right?

100,000 experiments per row, 28 days, 1,000 users a day, α = 0.1%. Treatment users go missing at random with the given chance.

<!-- table:split -->
<!-- end -->

## Is the hash as good as a coin?

2,000 experiment names, the same 5,000 users and outcomes each time. Pairs are 1,000 pairs of experiments.

<!-- table:hash -->
<!-- end -->

## The demo scenarios, repeated

Each scenario in the app with 2,000 other sets of users, looked at every evening from 500 users on. The runs shown in the app are not among them.

<!-- table:scenarios -->
<!-- end -->

"The new page does nothing" and "Clicks per session" have no effect, so every exclusion of zero there is a false alarm. In "Some users go missing" there is no effect either, and the bias comes from the missing users.

## Where and when

MACHINE. Three workers. Other work was running on this shared machine. That affects the times, not the rates.

<!-- table:runs -->
<!-- end -->
