# Exp 6: combo markup curve vs leg count (SCH-P04), Strategy Lab cycle 3, Nov 28 2026 (~10:30 PM PT)

Paper only and read-only. Script: `exp6_markup_curve.py`. Output: `exp6_results.json`. Hypothesis id: **SCH-P04** (`research/scout/hypotheses.jsonl`). It overlaps Ideas Bot IDEA-22 (the leg-count optimizer).

## The claim
- Kalshi's combo markup over the product of leg asks is about 1.00 for 2-4 legs and grows about 2.9% per leg after that (Moshrefi 2026, b ≈ 0.029).
- `engine/parlay_rules.py` uses a flat `FITTED_MARKUP = 1.1006` for every leg count, which would be the wrong shape.

## Strongest counterargument, stated up front
- This is a **cost model, not an edge.** Even if it's right, it only changes how much we expect to pay. It can't make a combo +EV unless the legs beat their asks.
- Our RFQ sample is mostly long same-game tickets: 160 of 169 rows have ≥ 8 legs. So the "2-4 legs are fair" part rests on **8 quotes** (6 same-game, 2 cross-game).

## Data
- 169 RFQ rows over 25 dates (Oct 21 to Nov 28).
  - 167 come from `c1_rfq_quotes.json` (date known, 0 < ratio ≤ 1.2, the same filter as Exp 1; 3 rows with ratio > 1.2 excluded).
  - 2 are the Nov 28 10:02 PM PT quote-only 2-leg NBA team-total sets in `research/bankroll_scaling/safe_leg_requote_log.jsonl`.
- Definitions: ratio = quoted multiplier ÷ posted multiplier, and markup = 1 ÷ ratio. The target is ln(ratio).
- Rows by leg count:

| legs | same-game | cross-game |
|---|---:|---:|
| 2-4 | 6 | 2 |
| 5-7 | 0 | 2 |
| 8-12 | 11 | 5 |
| 13-20 | 33 | 9 |
| 21-40 | 58 | 6 |
| 41+ | 37 | 0 |

- Median markup by leg count (all data, descriptive only):

| legs | median markup | IQR |
|---|---:|---|
| 2-4 | 1.011 | 1.000-1.044 |
| 5-7 (n=2) | 1.121 | — |
| 8-12 | 1.112 | 0.988-1.495 |
| 13-20 | 1.334 | 1.125-1.729 |
| 21-40 | 2.034 | 1.179-3.002 |
| 41+ | 2.778 | 1.692-4.329 |

## Models (fixed before looking at the test split)
- **M0, engine:** flat markup 1.1006.
- **M1, SCH-P04 prior (no fitting):** markup 1.00 up to 4 legs, then exp(0.029 × (n − 4)).
- **M2:** a + b·n.
- **M3:** a + b·ln(posted). This is the Exp 1 form.
- **M4:** n + ln(posted) + a same-game flag.
- **M5:** a + b·max(n − 4, 0), i.e. P04's shape with the slope refit.

Tests:
- **Primary:** chronological split by date. Train is Oct 21 to Nov 20 (116 rows); test is Nov 21-28 (53 rows, 7 dates).
- **Secondary:** an expanding window. Each date from Nov 6 to Nov 28 is predicted from all earlier dates (115 rows, 15 dates).
- **Metric:** MAE of ln(ratio). CIs are 95% date-cluster bootstraps (4,000 reps).

## Results

**MAE of ln(ratio), lower is better:**

| model | chrono test MAE | vs M0 [95% CI] | rolling MAE | vs M0 [95% CI] |
|---|---:|---|---:|---|
| M0 flat 1.10 | 1.072 | — | 0.826 | — |
| M1 P04 prior | **0.635** | **−0.438 [−0.784, −0.214]** | 0.658 | −0.168 [−0.383, +0.019] |
| M2 n | 0.699 | −0.373 [−0.608, −0.202] | 0.649 | −0.178 [−0.348, −0.006] |
| M3 ln posted | 0.730 | −0.342 [−0.856, −0.043] | **0.628** | −0.198 [−0.439, +0.016] |
| M4 n + ln posted + same-game | 0.720 | −0.352 [−0.890, −0.041] | 0.646 | −0.181 [−0.438, +0.040] |
| M5 P04 shape, refit | 0.701 | −0.372 [−0.608, −0.201] | 0.650 | −0.176 [−0.347, −0.005] |

- **The flat 1.10 is the worst model in both tests.** Every alternative beats it in the chrono split, and every CI excludes 0. In the rolling test, two of five CIs exclude 0 (M2 and M5) and the other three just touch it.
- **No alternative is distinguishable from the others.**
  - M1 vs M3: chrono −0.095 [−0.211, +0.088]; rolling +0.030 [−0.138, +0.213].
  - The same-game flag adds nothing: coefficient −0.02 to −0.03.
  - Leg count and ln(posted) are too collinear in this sample to separate.
- **All-data refit of P04's slope: −0.0290 per leg past 4.** This matches Moshrefi's 0.029. It is in-sample (it includes the test dates), so it is consistent with the claim but not proof of it.
- **Every model underpredicts recent markups.** Chrono-test bias in ln(ratio): M1 +0.28, M2 +0.45, M3 +0.51. Late-November quotes carried more markup than the curves fitted on earlier data predict (roughly 1.3x on average under M1). Payout forecasts from any curve fitted on October data will run optimistic.
- **Short combos:**
  - The 10 quotes with 7 or fewer legs had observed markups of 0.988-1.160.
  - The two 2-leg cross-game quotes are 0.988 and 0.993: the maker paid at or slightly above the product, which is tick rounding (see SCH-P01).
  - M3 and M4, the Exp 1 form, extrapolate nonsense at 2 legs: predicted markups of 0.30-0.41, a maker paying 2.5-3.3x the product. So any leg-count optimizer must use an n-based or capped curve, never raw M3.

## Verdict on SCH-P04: SHAPE CONFIRMED, NOT AN EDGE
- **High confidence:** the flat 1.10 markup is wrong in shape. It overstates the cost of 2-4 leg combos (observed ~1.01) and badly understates it for 20+ legs (median 2.0-2.8).
- **Moderate confidence:** markup ≈ 1.00-1.05 for 2-4 legs. That rests on n = 8, 7 of 8 same-game, and the cross-game 2-4 claim has n = 2.
- **Low confidence:** the exact slope. 0.029 per leg fits all the data, but recent quotes run above every curve.
- **Effect on EV:**
  - None of this makes anything beat the market. With the markup at about 1.0, a 3-leg combo's cost is just the fee, so EV ≈ (hit/ask)^3 × 1/(1 + fee) − 1.
  - Exp 1 measured leg hit/ask at about 0.98-1.01 in the paper pool, giving k = 3 EV of −3% to −12%.
  - What it does change is leg-count choice. Each leg past about 4 costs about 3% in markup (more on recent quotes), so a leg added past 4 needs hit/ask ≥ about 1.03 just to break even on the markup.

## Recommendation (no code changed by Strategy Lab)
- Replace the flat `FITTED_MARKUP = 1.1006` in `engine/parlay_rules.py` with the piecewise markup: 1.0 up to 4 legs, then exp(0.029 × (n − 4)). Treat it as a *floor* for recent long tickets, given the +0.28 bias.
- This is a change to payout forecasts and leg-count choice only. It is not a signal to bet.
- Owner: whoever maintains the engine (out of Strategy Lab scope, and nothing live was touched).

## Not testable here
- **SCH-P11** (third-order same-game dependence) needs same-game triple RFQ quotes. Only 7 short same-game RFQs exist. Marked BLOCKED on data, not tested.
