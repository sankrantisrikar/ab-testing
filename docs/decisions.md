# Design and decisions

Written before the code. Later changes are at the end, with their reasons.

## The idea

A statistics library is easy to write and easy to get subtly wrong. So **no statistical claim in this repository rests on a formula alone**. Each one is tested by running thousands of experiments where the true answer is known, and counting how often the method is right.

## Design

**Everything comes from six sums.** For each arm we keep the number of users and the sums of `y`, `y²`, `x`, `x²` and `xy`. They can be added across days. They are enough for a plain difference in means, for CUPED (`x` = behaviour before the experiment) and for ratio metrics (`x` = the denominator, such as sessions). The app and the simulations call the same functions on the same sums, so what is tested is what runs.

| Part | Method | Source |
|---|---|---|
| Assignment | SHA-256 of `salt:user`, mapped to [0, 1), cut by the split | |
| Fixed interval | Welch's t | Welch 1947 |
| Power | Normal approximation, unequal splits allowed | |
| CUPED | Slope pooled within arms | [Deng, Xu, Kohavi, Walker 2013](https://doi.org/10.1145/2433396.2433413) |
| Ratio metrics | Delta method, as one linearised value per user | [Deng, Knoblich, Lu 2018](https://arxiv.org/abs/1803.06336) |
| Always-valid interval | Normal-mixture confidence sequence | [Waudby-Smith and others 2024](https://arxiv.org/abs/2103.06476), theorem 2.2; boundary from Robbins 1970 |
| Split check, once | Chi-square | |
| Split check, at any time | Beta mixture against the planned split | [Lindon and Malek 2022](https://arxiv.org/abs/2011.03567) |

**The sequential method.** After `n` users, with `r = c · n / planned users`, the interval is

    effect ± standard error × sqrt( 2 (1 + r) / r × log( sqrt(1 + r) / α ) )

This is the same boundary as the mixture sequential probability ratio test of [Johari, Pekelis and Walsh](https://arxiv.org/abs/1512.04922). The constant `c = −2 log α + log(−2 log α) + 1` makes it narrowest near the planned size. Any other choice of `c` made in advance is also valid.

It assumes:

1. Users are independent, and each is counted once with a finished outcome.
2. The metric has a finite variance.
3. `c`, the planned size and α are fixed before the data is seen.
4. There are enough users at the first look for the normal approximation. The guarantee is asymptotic: it is **not** exact for a few users of a very skewed metric. The simulations measure how many are enough.

## Rules set before running the simulations

- α = 5%, two-sided. Target power 80%. No setting is changed after seeing a result.
- Each rate has a 95% Wilson interval for its simulation error.
- With dozens of rates, some 95% intervals miss by luck. So a claim **fails** only if a 99.9% Wilson interval lies wholly on the wrong side of the target. Otherwise it **holds**. Rates that fail are reported, not tuned away.
- Simulated users are assigned at random one by one, as a real experiment does. Arm sizes are never forced to match.
- Every simulation has a fixed seed, and the seed is saved with the result.

## Choices

- **One sequential method, not several.** A confidence sequence gives an interval, which people need, and works for all three estimators because it only needs an estimate, a standard error and a user count.
- **The split check is sequential too.** A chi-square test looked at every day has the same peeking problem as the metric.
- **The covariate is tested like a metric.** If the "before" data differs between arms, the treatment probably touched it. The same always-valid interval checks this, at 0.1%.
- **A hash, not a random number.** The same user gets the same arm on every machine, with nothing stored.
- **No framework, few dependencies.** NumPy and SciPy at run time. statsmodels only in tests, as an independent answer.

## Out of scope

More than two arms, many metrics with multiple-testing control, group-sequential designs, returning users whose outcome keeps growing, interference between users, quantile metrics, and any real product data. All data is simulated.

## Changes made while building

- **More simulations for the peeking table.** The first run used 10,000 experiments, and every ordinary rate was a little below the exact calculation (13.5% against 14.2% for 5 looks). All rows share the same experiments, so this could be one unlucky draw or a bug. 40,000 experiments with other seeds agreed with the exact values. The table now uses 40,000. The first 10,000 are kept, not replaced.
- **The failures stayed in.** The always-valid interval broke its promise for skewed spending with 10% treated. Welch did too. Nothing was tuned afterwards. The app shows both in its last step.
- **No fix for skew was added.** Capping very large values is common, but it changes the question being asked. It is left as an exercise.
- **The split alternative.** Its prior spreads about one percentage point around the plan. It was fixed before the simulations. It makes the check slower than a single chi-square test at the end, and the table shows by how much.
- **One planted bug was missed at first:** a split prior centred on 50% whatever the plan. The check stays honest with that bug, but goes blind for uneven plans. A test for a 10% plan was added.
- **Demo runs are picked by hand.** The page therefore reports what happens in 2,000 other runs of the same scenario.
