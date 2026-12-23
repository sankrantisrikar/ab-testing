# Interview notes

## Explain it in 60 seconds

People look at A/B tests every day and stop when they see a win. An ordinary 95% interval only allows one look, so this produces false wins: about 25% of the time with 20 looks. I built an engine whose interval stays valid at every look, and checks that catch missing users and bad covariates. Then I tested every claim by simulating thousands of experiments with a known answer. It also shows where the method fails: small treatment arms with very skewed spending.

## Critical code paths

1. [`estimate.py`](../abtest/estimate.py): `Sums` and `_combine`. Why six sums are enough. How `cuped` and `ratio` both turn into "one adjusted value per user, then Welch".
2. [`interval.py`](../abtest/interval.py): `always_valid_multiplier`. Where `r` comes from and what `tuning` does.
3. [`split.py`](../abtest/split.py): `split_evidence`. Why its average is exactly 1 when the split is right, and why that makes it safe to watch.
4. [`experiment.py`](../abtest/experiment.py): `verdicts`. A decision is kept once it is made.
5. [`bench/peeking.py`](../bench/peeking.py): `exact_peeking_error`. An answer that shares no code with the simulation.

## Likely questions

**Why does peeking inflate false positives?** Each look is another chance to cross the line by luck. The looks share data, so the rate grows slower than adding 5% each time, but it keeps growing.

**Why is the always-valid interval safe?** Average the likelihood ratio over many possible effects. If there is no effect, this evidence is a fair game: its expected value stays 1. A fair game that starts at 1 reaches 20 with a chance of at most 1/20 (Ville's inequality). The interval is every effect whose evidence has not reached 20.

**What does it cost?** For the planned effect, up to 4,200 users instead of 2,500 for 80% power, about 2,550 on average. For twice the effect, about 770 on average.

**When would you not use it?** When nobody will act before the end, use one fixed look: it has more power. When the looks are few and scheduled, a group-sequential design needs fewer users.

**What does CUPED assume?** That the covariate was fixed before the treatment. Then its true difference between arms is zero, and subtracting it removes noise but no effect. The gain is the squared correlation.

**Why does the per-session analysis fail?** Sessions of one user are alike, so 1,000 sessions carry less information than 1,000 people. The unit of analysis must match the unit of assignment. The delta method gives each user one value.

**Why not just use the split p-value every day?** It has the same peeking problem. Over 28 days its false alarm rate was ten times the promise.

**How do you know the simulations are right?** The peeking rates match an exact integration, and every estimator matches SciPy or statsmodels. 18 planted bugs are all caught.

**Welch or the equal-variance t-test?** Welch. With a small arm twice as noisy, the other one is wrong 25% of the time. But Welch is worse when a small arm is very skewed and both arms are alike. Neither is best everywhere.

## Answer these without help

1. A colleague stops a test on day 6 because p = 0.03 and has 20 more days planned. What do you tell them, and what would you do with the data already collected?
2. Derive why CUPED reduces the variance by the squared correlation, and what happens to the estimate if the treatment also moves the covariate.
3. The always-valid interval failed for spending with 10% treated. Explain why, why an even split helps, and name two other things you could try.

## Resume bullets

- Built an A/B testing engine in Python with hashed assignment, CUPED, delta-method ratio metrics and always-valid sequential intervals; in 40,000 simulated experiments, 100 looks raised false positives of an ordinary interval to LOOK100, against VALID100 for the sequential one.
- Validated every statistical claim with 10,000 to 100,000 seeded simulations per setting and against SciPy, statsmodels and an exact calculation; published the failure cases, including 18% error on very skewed metrics with a 10% treatment arm.
