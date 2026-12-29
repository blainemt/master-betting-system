# Strategy Lab Exp 5 (cycle 2, Nov 28 2026, ~8:30 PM PT): same-game correlation vs maker pricing

PAPER ONLY. Read-only. Script `exp5_sgp_corr.py` -> `exp5_results.json` (~6 s, seed 20261128).
**Hypothesis tested: B-MKT-02** (same-game correlation vs maker pricing; v1/c1 candidate Exp 5). Also answers the "realized pair hit rate by pair type" half of IDEA-2026-11-28-09. NOT tested: SCH-P11 (needs triple-leg maker quotes), SCH-P04 (curve already fitted in Exp 1).
**Verdict: NOT CONFIRMED as a bettable edge.** Same-player correlation is real and stable; makers appear to price very little of it. But no pair type is profitable out of sample at the observed maker fill ratio. Whether one becomes profitable depends on short same-game quotes we have almost no data on.

## Design (in the script docstring before scoring)
- **Truth side.** Paper-trial graded sides with frozen ask 0.55-0.95, one side per ticker: 24,175 sides over 18 nights (NBA 18,727; NHL 3,247; NFL 2,201).
  - Every same-game pair counts, about 1.65M pairs. Relation classes: same player/same stat (nested rungs, never selectable), same player/different stat (SAMEP), teammates, opponents, game-level. Direction classes: NN, YY, YN.
  - Control: cross-game random pairs (CG), same sport and night.
  - Lift = joint hit rate ÷ mean product of asks. Correlation effect = SG lift ÷ CG lift.
- **Bet.** 2-leg combo at c = a1·a2/R plus fee 0.07·c·(1−c).
  - R = maker fill ratio. Primary R = 0.9365 (Exp 1 median for ≤10 legs). Sensitivity: R = 1.00, and R = 0.961 (median of the only 7 same-game ≤4-leg RFQs).
- **Split.** Same as Exp 4: train Nov 6-22 (13 nights), test Nov 23-27 (5 nights).
  - Selection: train ROI > 0 at R = 0.9365, ≥300 train pairs.
  - CIs: night-cluster bootstrap, plus a game-cluster bootstrap added as a diagnostic after the first run. Flat $1 per pair.
- **Maker side.** 150 linked RFQs with ratio ≤ 1.2. Correlation index = Σ log(train correlation effect) over the ticket's same-game pairs. Category found for 9,000 of 11,070 pairs.
  - Fit: OLS ln(ratio) ~ legs + ln(posted) + index. A slope of −1 means the maker fully prices correlation; 0 means it ignores it.

## Results
**Correlation effects (SG lift ÷ CG lift), train / test:**

| class | NBA | NHL | NFL |
|---|---|---|---|
| same player, diff stat, NN | **1.100 / 1.111** | n/a | 1.245 / 1.125 |
| same player, diff stat, YY | **1.079 / 1.085** | n/a | 0.969 / 1.256 |
| same player, diff stat, YN | **0.932 / 0.929** | n/a | 0.864 / 0.810 |
| teammates NN / YY / YN | 1.011 / 1.040; 0.981 / 0.992; 0.998 / 1.005 | 1.047 / 1.012; 1.300 / 1.181; 0.931 / 1.021 | noisy |
| opponents NN / YY / YN | 1.010 / 1.023; 0.986 / 1.006; 1.000 / 0.992 | ~1.0 (0.98-1.05), YY 1.24 / 1.01 | noisy |

- NBA same-player correlation is about ±7-11% of the joint, and identical in train and test. **High confidence it is real.**
- Cross-player same-game correlation in NBA is about 0 (within ±4%).
- NHL and NFL numbers rest on few games.

**Pooled ROI (R = 0.9365):**
- All same-game pairs except nested rungs: train −12.6% [−13.7, −11.2]; test −11.5% [−14.7, −9.4].
- Cross-game control: train −12.7%; test −12.1% [−16.9, −8.2].
- Same-game pairs as a whole are no better than cross-game pairs. Correlation only matters in the same-player classes.

**Selected on train:** nfl|OPP|NN and nfl|SAMEP|NN, train ROI +1.0% (3 nights, 9 games).
- Test: 7,156 pairs, **+14.5%**. The night CI [+2.3, +37.0] comes from only 4 nights. **The game-cluster CI is [−14.5, +35.9] over 5 games.**
- Strongest counterargument: in test week, *all* NFL unders hit. Cross-game NFL NN control: +13.6% (lift 1.246). Game-level NN: +21.0%. Teammate NN: +18.1%. The opponent correlation effect in test is 0.978, below 1.
- So this is an NFL-unders regime over 5 games, not correlation. **Rejected (moderate-high confidence).**

**Post-hoc lead (not selected by the rule): NBA same-player, same-direction pairs (SAMEP NN + YY).**

| R | train (13 nights / 92 games) | test (4 nights / 33 games) |
|---|---|---|
| 1.00 | +2.7% [night +1.3, +4.1] [game +0.7, +4.8] | +3.2% [night −1.0, +5.5] [game +0.3, +6.0] |
| 0.961 | −1.2% [−2.5, +0.1] | −0.7% [night −4.7, +1.5] |
| 0.9365 | −3.6% [−4.9, −2.3] | −3.2% [−7.1, −1.0] |

- Break-even is about R ≈ 0.97. The pairs would need to be bought at ≥97% of the product of asks.
- Our only observations of short same-game quotes: 7 RFQs, median 0.961. **Not profitable at any fill ratio we have observed.**
- Prices are 11:00 AM frozen asks, not placement-time asks.

**Maker pricing (150 RFQs):** ln(ratio) = 1.147 − 0.0083·legs − 0.301·ln(posted) **− 0.046·corr_index**. RFQ-bootstrap CI for the corr_index slope: [−0.098, −0.003].
- The slope is far from −1. Makers price little or none of the pairwise same-game correlation we measure, or our index is too noisy to show it (attenuation).
- Mostly >10-leg tickets. **Low-moderate confidence.**
- Real tickets (172 linked RFQs) contain 114 same-player YN pairs (lift about 0.93) and 339 same-player same-direction pairs. No nested-rung pairs.

## What this changes
- **No betting rule.** No preregistered pair class beats the ask out of sample after the fill haircut and fee.
- **Building real tickets (moderate confidence, small effect):**
  - Avoid same-player opposite-direction legs (e.g. points over + rebounds under). They cut the joint about 7% (NBA) to 15-20% (NFL), and the maker doesn't appear to refund it.
  - Same-player same-direction stacks raise the joint about 8-11%.
  - Cross-player same-game legs in NBA are close to independent, so "script" stacking of teammates and opponents buys nothing measurable.
- **Cheapest decisive test (needs a human or the RFQ owner, not Strategy Lab):** quote ~30 two-leg NBA same-player same-direction combos and record ratio vs product of asks. If the median is ≥0.97, the post-hoc lead becomes testable forward. Below 0.96, kill it.
