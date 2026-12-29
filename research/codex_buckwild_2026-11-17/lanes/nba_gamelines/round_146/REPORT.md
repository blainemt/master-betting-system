# Head coach: R145 built a score scaffold but still did not beat a price

R145's paired score simulation and five fabricated tests did not fit a real team model, settle a game or demonstrate a market edge. A far-alt event can also get zero simulated hits and look falsely impossible. This round drills exact marginal normal-tail arithmetic, while recognizing that more precise arithmetic cannot repair a bad distribution. Next drill: validate a timestamp-safe team model and venue settlement against independent native asks only after lane capacity and the original data seals allow it.

**Verdict: NEEDS_FORWARD_DATA.** No real game, price, outcome or economic test was run here, and nothing was promoted. Confidence is high in the specific synthetic checks below; confidence in model calibration, executable prices and profitability is unknown. The trained team model and all-rung paper watch remain unfinished.

## Two existing preregistrations formally reported

- [R137 moneyline](../round_137/PREREG.md): **WAITING**, not scored or retired. Five games were frozen for Dec 2 ET, with four coefficient-by-side inference slots. Its originally specified validation dates are Dec 2–3 ET. The season outcomes are separately sealed and its protocol requires independent authorization for outcome access; quote freshness, native side depth, settlement and actual fills also remain unauthenticated.
- [R139 totals](../round_139/PREREG.md): **WAITING**, not scored or retired. Twenty-nine rungs in one Dec 1 ET game were frozen, with four coefficient-by-side inference slots. Its original validation window is Dec 1–3 ET and outcomes are separately sealed pending authorized access. One game is insufficient for a meaningful game-cluster CI; NO depth, quote freshness, contract terms and settlement remain unauthenticated.

These are formal status reports of two already-open preregs, not economic scores. Both remain unscored frozen cohorts, so the Dec 1 manager rule prohibits a third lane preregistration. Accordingly no new `PREREG.md` or target cohort was created. No sealed outcome was read. The original eight planned inference slots remain unscored: n=0 newly graded legs/games, no effect sizes, intervals, p-values, BH/BY values, or realized paper ROI. The two source protocols specify two-sided hypotheses, game clustering, four-slot BH/BY each, fee proxy `0.07 × ask × (1−ask)` and recalculated +1¢ stress. Their local corrections would not control the wider adaptive search.

## Offline calculation added

[normal_tail.py](normal_tail.py) computes strict-greater-than marginal Gaussian probabilities for the four transformations of R145's paired home/away scores: margin, total and each team's total. It also computes both log tails directly, which preserves extreme-tail information when the floating-point probability underflows. It checks covariance shape, symmetry and positive semidefiniteness and handles zero variance and equality. It does **not** compute a joint distribution for a ticket, train a model, retrieve quotes, authenticate settlement or claim an executable edge. The continuous, unbounded normal model, fitted in-sample covariance and assumed strict comparison can be wrong; discrete scores, ties, overtime, postponement and voids require actual contract rules. [README](README.md) gives the scope and an invented example.

`PYTHONDONTWRITEBYTECODE=1 python3 -m unittest -v test_normal_tail`: **6/6 synthetic checks passed**. They cover projection arithmetic, covariance, monotone tails, a seeded 100,000-draw fabricated comparison, stable log-tail underflow, deterministic equality and malformed-input rejection. This is software evidence only, not a historical replay, a preregistered real-Kalshi test, or a probability-calibration result.

## Market scoreboard and parlay readiness

| Sport / market | Newly graded legs / games | Model vs ask log loss and calibration | Paper ROI at ask + fee / +1¢ |
|---|---:|---|---|
| NBA moneyline YES / NO | 0 / 0 | Unknown | Unknown / unknown |
| NBA totals YES / NO | 0 / 0 | Unknown | Unknown / unknown |
| NBA spread, team total and other sports | Not assessed | Unknown | Unknown / unknown |

The previously exposed, selected Nov 13–15 mixed-sport reference had n=473, model/ask log loss **0.375 / 0.313**, observed/model/ask **89.6% / 79.8% / 90.6%**. It is not a fresh NBA game-line result. New independent graded legs in the 75–<85% and 85–<95% bands: **0 / 0**; calibration, ROI and CIs are unknown.

Round-built 750x+ paper constructs / authenticated maker payouts / proven positive EV / newly settled / hits: **0 / 0 / 0 / 0 / 0**. Whole-day ticket counts, calibrated joint chance, actual payout-implied chance and fill haircut are unknown. Gross break-even before fees is **0.133333% at 750x** and **0.100000% at 1000x**; there is no calibrated model joint against which to calculate a gap. The [scoreboard entry](SCOREBOARD_ENTRY.md) states the same scope.

## Next drill

Keep R137 and R139 sealed until the original windows are complete, all target markets are final and their separate outcome-access requirements are met. Then authenticate event identity, exact contract rules, frozen forecast inputs, side-specific price and size, quote timing and settlement, and score the original four-slot tests using game clustering and preregistered costs/stress. Do not infer that waiting grants access. Once a legitimate score or principled retirement opens capacity, preregister a fresh multi-date, timestamp-safe forward test of actual team, rest, form, matchup and lineup features against both native asks and midpoint, including Brier, log loss, calibration, fees, +1¢, and appropriate global multiplicity. These small cohorts cannot by themselves support promotion.

Paper only; no bets, orders, RFQs or venue tickets; no protected service or sealed dataset touched. Local commit only.
