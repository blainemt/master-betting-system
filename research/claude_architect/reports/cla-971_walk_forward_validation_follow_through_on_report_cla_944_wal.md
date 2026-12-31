# CLA-971 — Follow-through on CLA-944: walk-forward validation of the GB-145 "Practical rule from the experiments"

**Worker:** Claude Architect, Worker 3 · **Written:** 2026-12-30, 7:46–8:10 AM PT · **Mode:** research, spec and prototype only
**Builds on:** `cla-944_walk_forward_validation_practical_rule_from_the_experiments.md` (pass 4, written 6:17–6:50 AM the same day). This report does not repeat it. It tests the four things CLA-944 listed as open or fragile.
**Scope:** NBA, NFL, NHL, NCAAB, NCAAF, MLB. No soccer, tennis or UFC anywhere.
No database, parquet file or protected app was opened. No order or quote request was sent, no production file was edited, no daemon was touched, nothing was committed.

---

## 0. Verdict

**Reject the rule again as a way to raise leg hit rate or calibration. Keep it as a ticket-construction default. Nothing is promoted and nothing goes live.** Two shadow items are added: a return-per-dollar measure for the pre-bet audit, and a same-team term for NHL stacks.

What this pass adds, in order of weight:

1. **The independence result survives 20 re-draws of the synthetic tickets.** CLA-944 built its tickets from one hash seed. Across 20 seeds, all nine one-leg-per-game cells average 0.991–1.013 of the expected survival. NBA same-game cells average 0.986–1.002. Two of CLA-944's single-seed cells were off-centre draws (section 6).
2. **NHL same-team NO points legs are not independent, and the earlier pass understated it.** Their pair correlation is +0.156 (SE 0.036, 15 dates); opposite-team pairs are −0.017 (SE 0.032). It is +0.167 (SE 0.033) in Dec 3–14, a window with no leg-level hot run. Eight-leg same-game NHL tickets survived 1.19 times as often as the product of their legs implies, and above 1.10 in every one of 20 seeds. A walk-forward same-team term fixes the count (observed ÷ expected 1.01) but improves the Brier score at t = −1.5 only. It stays in shadow. For two or three legs at 90¢+ the lift is only 2–5%, which is why sibling pass CLA-958 read the same stacks as drift (section 3.3.1).
3. **Fill efficiency should be measured against the survival forecast, not the ask product.** Fill multiple × product of mids is the expected return per $1 staked under the forecast CLA-944 validated. Over 120 pregame fills ($408.35 staked) it is **$0.40**; under 25x posted it is $0.76; at 250x posted and above it is $0.22. The one-leg-per-game premium is smaller on this measure than on the ask-product measure, and its sign holds on two of three slates.
4. **Five new fills (Dec 30, $12.49 staked) start the forward test of the frozen fill models.** All five were posted under 6x, where every model predicts almost no markup, so they cannot yet separate the models (errors 0.06–0.08 log units for all six).

| Rule bullet (GB-145) | New evidence in this pass | Verdict |
|---|---|---|
| 1. Stack independent 85–99¢ legs from other games | 20-seed means for one-per-game tickets: 0.991–1.013 (nine cells). Different-game pair correlation −0.001 to −0.003 in all three groups. No slate-level factor | Independence confirmed. Still not an accuracy signal |
| 2. Avoid legs from a game already on the ticket | NBA: same-game pairs −0.004 (SE 0.010); nothing to avoid on outcomes. NHL: same-team pairs +0.156, which *raises* stack survival. Placed legs hit the same whether alone in their game or one of five or more (section 3.4) | Rejected as an outcome rule. It is a price and exposure matter only |
| 3. Re-quote after each addition | Dec 30 round logs show 7–11 quotes per request and one round each; still no maker identity | Procedure. Not testable |
| 4. Keep `*PROT` on every YES player prop | Standing. Protected YES under 96¢ ran −4.8 points against the ask as one of five or more legs in its game (204 legs) and −4.1 as one of two to four (22 legs): the shortfall does not depend on structure | Rule stays; 96¢ floor stays in shadow |

**What to know before relying on this:**

- **Python did not run in this session.** Every number comes from inline `jq`. The prototype in section 7.3 is unexecuted.
- **The 20 seeds reuse the same legs, games and dates.** They remove ticket-assembly noise only. The uncertainty on a seed mean is still the date-clustered standard error in the table, not the seed spread.
- **The NHL result rests on 1,085 legs, 109 games and 15 dates.** It replicates CLA-642 (+0.12 same-team) in a universe the placer never touched, so it is a second look at a known effect, not a discovery.
- **Five live fills carry a Dec 30 slate date** (4:41–4:44 AM PT, `fast_parlay_placer.py`, audit verdict `UNVERIFIED`, each filled at 1.5x–4.8x under a 50x–1,000x label). The research-only hold in `CLAUDE.md` predates them. I used their pre-game prices as forward data and make no judgment on how they came to be placed. Section 4.4 has the audit counts.
- **Outcome tests stop at Dec 26.** No result for a game on or after Dec 27 was read.
- **Thin sports.** The tracked universe holds NBA props, NHL points and NCAAB lines. NFL and MLB have no outcome rows here; NCAAF appears only in fill prices. For those the result is "not shown".

---

## 1. What this pass adds

| Open item in CLA-944 | Done here | Section |
|---|---|---|
| "Hash pick. A different seed gives different tickets" (limit) | 20 seeds, all 16 cells | 3.1 |
| NHL same-game lean "consistent, not significant here" | Pair correlations split by same team, opposite team and different game, with date-clustered errors | 3.2 |
| K1: "never apply a learned factor" | Walk-forward test of one specific factor (same-team pair term), with an NBA placebo | 3.3 |
| "None of these moves when a leg is the only one from its game" (stated, no table) | Placed legs by how many legs their game had on the ticket | 3.4 |
| P2: "zero fills after the freeze" | Five Dec 30 fills scored against frozen models A, H, F, M0, M1 and S943-1 | 4.1 |
| "An `eff` above 1 means the asks were wide, not that the fill was a bargain" | Efficiency restated against mids; per-leg toll split into spread and maker parts | 4.2 |
| P3: placed-ticket survival "not started" | Pre-seal count on 49 graded pregame tickets | 4.3 |
| Pre-bet audit (brief priority) | Under-target and audit-verdict census by slate; label census on the Dec 30 legs | 4.4 |

Not repeated: the leg bucket tables by class and band (CLA-944 sections 5.1–5.3), the ticket-level walk-forward of learned factors and offsets (3.2), the 16-leg cross-sport sets (3.4), and the fill-model fits (4.2–4.3).

## 2. Data, seal and method

### 2.1 Sources

| Source | What it is | Size used |
|---|---|---|
| `CLA-781_scripts/g781.jsonl` | Settled tracked legs with the last quote at or before tip − 30 min, game dates Dec 3–26 | 14,498 legs with mid 85–97¢ and width 5¢ or less |
| `CLA-884_scripts/fx.jsonl` | One row per fill-leg slot, Dec 23–29, with outcomes attached only for ticker tokens up to `26DEC26` | 9,565 slots, 167 usable fills, 131 pregame |
| `data/real_kalshi_combos.jsonl` | Fill ledger; only `combo_fill` rows and only pre-game fields were read | 5 fills with slate date Dec 30; audit fields for 186 non-top-up fills |

### 2.2 The seal

- Outcomes come only from `g781` (pre-filtered to Dec 26 and earlier) and from `fx.y`, which is empty for tokens after `26DEC26`. Every placed-leg pass also filters on the ticker token.
- From Dec 27–30 fills only asks, bids, leg lists, stake, potential payout and audit fields were read. No settlement row was printed.

### 2.3 Definitions

- **Band, IND ticket, SG ticket, adjusted expectation, `eff`, maker ratio, posted multiple:** as in CLA-944 section 2.3, unchanged.
- **Seed:** CLA-944 chose one leg per player and ordered legs by a hash of the leg id. Here the same hash is multiplied by a seed-specific constant modulo 1,000,003 before sorting. Seed 0 leaves the hash unchanged and reproduces CLA-944's tickets exactly (checked on three cells: 407 tickets and 328 survivors, 123 and 60, 91 and 48).
- **Pair correlation:** Σ over pairs of rᵢrⱼ ÷ Σ over pairs of sᵢsⱼ, where r = outcome − (mid + group bias) and s = √(p(1 − p)). Zero under independence. Standard error from date clusters.
- **Variance ratio:** variance of summed residuals per game ÷ the binomial variance (game ratio), and per date ÷ the sum of game-level squares (date ratio). Both are 1 under independence.
- **Team stack:** every in-band NO points leg of one team in one game, two legs or more. **Game stack:** the same for both teams together.
- **`ret_hat`:** fill multiple × product of leg mids. It is the expected payout per $1 staked if each leg hits at its mid. Computed only when every leg has a bid.
- **Toll per leg:** −ln(`ret_hat`) ÷ legs, in percent. It splits into a spread part, −ln(mid product ÷ ask product) ÷ legs, and a maker-and-fee part, −ln(`eff`) ÷ legs.

### 2.4 Walk-forward design for the same-team term

Expanding window by game date; the first four dates are burn-in. For each test date, ρ̂ is the same-team pair correlation over all earlier dates, using raw residuals against the mid and no bias term. The forecast for a stack is

```
P_pair = min( min(mid_i),  Π mid_i × (1 + ρ̂ × Σ over same-team pairs of √((1 − mid_i)(1 − mid_j) ÷ (mid_i × mid_j))) )
```

Two benchmarks: the plain product of mids, and a "bias-adjusted independent" product of (mid + d), where d is the mean of hit − mid over the test dates. The second uses test-period information, so it is tilted in favour of independence.

---

## 3. Outcome side

### 3.1 Twenty seeds of the synthetic-ticket test (Dec 3–26)

Observed survival ÷ adjusted expected survival. A value of 1 means the tickets survive as often as their legs imply.

| Group | Type | K | Tickets | CLA-944 (seed 0) | 20-seed mean | Seed SD | Seed range | Date-clustered SE | Seeds above 1 |
|---|---|---|---|---|---|---|---|---|---|
| NBA props | IND | 3 | 407 | 1.006 | 0.999 | 0.011 | 0.982–1.024 | 0.026 | 9 |
| NBA props | IND | 4 | 265 | 1.005 | 1.003 | 0.018 | 0.969–1.053 | 0.038 | 11 |
| NBA props | IND | 8 | 80 | 1.033 | 1.013 | 0.067 | 0.900–1.161 | 0.112 | 14 |
| NBA props | SG | 3 | 462 | 0.998 | 1.000 | 0.011 | 0.975–1.020 | 0.024 | 12 |
| NBA props | SG | 4 | 332 | 0.987 | 1.002 | 0.017 | 0.973–1.033 | 0.033 | 11 |
| NBA props | SG | 8 | 123 | 0.954 | 0.986 | 0.065 | 0.862–1.085 | 0.092 | 8 |
| NCAAB lines | IND | 3 | 473 | 0.998 | 1.000 | 0.010 | 0.989–1.022 | 0.022 | 7 |
| NCAAB lines | IND | 4 | 350 | 1.002 | 1.003 | 0.018 | 0.967–1.038 | 0.030 | 11 |
| NCAAB lines | IND | 8 | 163 | 0.993 | 0.994 | 0.049 | 0.925–1.079 | 0.068 | 7 |
| NCAAB lines | SG | 3 | 98 | 1.018 | 1.018 | 0.016 | 0.995–1.056 | 0.048 | 17 |
| NHL NO points | IND | 3 | 296 | 0.998 | 0.998 | 0.011 | 0.966–1.014 | 0.041 | 9 |
| NHL NO points | IND | 4 | 203 | 0.996 | 0.996 | 0.023 | 0.956–1.058 | 0.058 | 6 |
| NHL NO points | IND | 8 | 59 | 0.947 | 0.991 | 0.080 | 0.879–1.216 | 0.155 | 6 |
| NHL NO points | SG | 3 | 328 | 1.020 | 1.019 | 0.011 | 1.000–1.045 | 0.033 | 19 |
| NHL NO points | SG | 4 | 232 | 1.031 | 1.039 | 0.019 | 1.008–1.073 | 0.044 | 20 |
| NHL NO points | SG | 8 | 91 | 1.127 | **1.185** | 0.047 | 1.103–1.282 | 0.111 | 20 |

- **One leg per game: independence holds in every cell.** The nine IND means lie between 0.991 and 1.013, and the seeds split evenly above and below 1.
- **NBA same-game, different players: also independent.** The eight-leg cell that looked weakest in CLA-944 (0.954) was a low draw; its mean is 0.986.
- **NHL same-game: 59 of 60 seed-cells are above 1** (the other is 1.000 to three decimals). The eight-leg mean is 1.185, 1.7 date-clustered standard errors above 1. CLA-944's 1.127 was the low end of the range.
- **Seed noise is real at eight legs.** A single seed moves an eight-leg cell by ±0.05 to ±0.08. Any single-seed figure at that size should be read with that in mind.

### 3.2 Pair correlations and variance ratios (no chunking)

Means over 20 seeds; standard errors from date clusters. NHL has one in-band leg per player, so its universe is the same in every seed.

| Group | Legs / games / dates | Same game, all pairs | Same team | Opposite team | Different game, same date | Game variance ratio | Date variance ratio |
|---|---|---|---|---|---|---|---|
| NBA props | 1,504 / 117 / 18 | −0.004 (0.010) | −0.003 (0.013) | −0.006 (0.014) | −0.0014 (0.0026) | 0.95 | 0.87 |
| NCAAB lines | 1,472 / 707 / 20 | +0.064 (0.043) | — | — | −0.0033 (0.0019) | 1.06 | 0.64 |
| NHL NO points | 1,085 / 109 / 15 | +0.067 (0.023) | **+0.156 (0.036)** | −0.017 (0.032) | −0.0030 (0.0046) | 1.63 | 0.85 |

- **Different games on the same slate: no dependence in any group.** All three estimates are slightly negative and within two standard errors of zero. No date ratio is above 1, so there is no slate-level factor that sinks many games at once. This is the direct support for bullet 1, and for treating 16 one-per-game legs as independent.
- **NBA same-game pairs are flat,** for teammates and opponents alike.
- **NHL dependence is a same-team effect only.** Teammates' NO points legs hit and miss together (+0.156, 4.3 standard errors). Legs on opposing teams do not (−0.017). The plain mechanism: when a team is held to few goals, most of its skaters finish under their points line together.
- **NCAAB same-game pairs** are different markets on one game (total, spread, moneyline). The estimate is positive but 1.5 standard errors from zero and ranges from −0.01 to +0.10 across seeds.
- **Looks taken:** ten correlations and six ratios. The NHL same-team figure clears a ten-way correction, and CLA-642 had predicted it.

**The pair figure reproduces the ticket figures.** At a 90¢ mid, one same-team pair lifts joint survival by about ρ × (1 − p) ÷ p = 1.7%. Random same-game tickets of 3, 4 and 8 legs hold about 1.4, 2.8 and 13 same-team pairs, giving lifts of about 1.02, 1.05 and 1.2. Observed: 1.019, 1.039 and 1.185.

### 3.3 Walk-forward: a same-team term for NHL stacks (shadow candidate S971-1)

Test dates only (the fifth NHL date onward, 11 dates). ρ̂ ran from 0.200 on the first test date to 0.165 on the last (range 0.156–0.215).

| Stack | Stacks | Survived | Product of mids: expected, obs ÷ exp (SE) | Bias-adjusted independent | Same-team term, prior-only ρ̂ | Brier: mids / bias-adj / pair | Pair − mids (t) | Dates better |
|---|---|---|---|---|---|---|---|---|
| NHL team stack | 144 | 104 | 85.3, 1.22 (0.09) | 95.1, 1.09 (0.05) | 102.6, **1.01 (0.03)** | 0.2175 / 0.2038 / 0.2005 | −0.0170 (−1.49) | 7 of 11 |
| NHL game stack | 75 | 37 | 27.4, 1.35 (0.16) | 33.7, 1.10 (0.09) | 37.9, 0.98 (0.09) | 0.2714 / 0.2580 / 0.2529 | −0.0185 (−1.19) | 7 of 11 |
| NBA team stack (placebo) | 206 | 127 | 109.4, 1.16 (0.06) | 124.8, 1.02 (0.02) | 108.9, 1.17 (0.06) | 0.2360 / — / 0.2374 | +0.0015 (+1.76) | — |
| NBA game stack (placebo) | 103 | 35 | 29.1, 1.20 (0.11) | 37.8, 0.93 (0.07) | 28.8, 1.22 (0.12) | 0.2196 / — / 0.2206 | +0.0010 (+1.86) | — |

NHL team stacks by size:

| Legs in stack | Stacks | Survived | Expected: mids / bias-adj / pair |
|---|---|---|---|
| 2 | 11 | 9 | 8.8 / 9.2 / 9.0 |
| 3 | 19 | 16 | 13.4 / 14.4 / 14.3 |
| 4–5 | 58 | 41 | 35.7 / 39.6 / 41.3 |
| 6+ | 56 | 38 | 27.3 / 31.9 / 37.9 |

- **The product of mids under-forecast NHL team stacks by 22% out of sample** (104 survived against 85.3; 2.5 standard errors).
- **About half of that gap is leg-level drift, not dependence.** On the test dates NHL legs hit 2.1 points above their mids. Granting independence that drift (which a forecaster could not have known) still leaves 104 against 95.1, a 9% gap at 1.9 standard errors.
- **The same-team term closes the count using earlier dates only** (1.01 for team stacks, 0.98 for game stacks) and gains most at six legs or more.
- **It does not clear the bar.** The Brier gain is t = −1.5 and −1.2 on 11 dates. Against the bias-adjusted benchmark the gain is 0.003. The promotion mark is t of 3.
- **The NBA placebo behaves as it should.** ρ̂ stays between −0.03 and +0.01, the term does nothing, and all of NBA's 16–20% surplus over the mid product is the December leg-level lean CLA-944 described (1.02 after bias adjustment).

#### 3.3.1 Reconciling with CLA-958 and CLA-921 (written the same morning)

CLA-958 looked at the same NHL team stacks at mid 90¢+ and called the pooled +6.0 points per stack "a Dec 15–26 leg-level hot run, not a stable credit". CLA-921 found same-team pair correlations of 0.10–0.23 in both halves of the month. Both are right, and the split below shows how. Bias is removed inside each window, so a hot run cannot pass as dependence.

| Legs | Window | Legs / dates | Leg hit / mid | Same-team ρ (SE) | Opposite-team ρ (SE) | Team stacks: survived / product of mids / bias-adjusted | Obs ÷ bias-adjusted (SE) |
|---|---|---|---|---|---|---|---|
| Band 85–97¢ | Dec 3–14 | 767 / 10 | 89.0% / 89.7 | **+0.167 (0.033)** | −0.010 (0.040) | 152: 101 / 89.7 / 86.7 | **1.17 (0.07)** |
| Band 85–97¢ | Dec 15–26 | 318 / 5 | 93.4% / 90.2 | +0.103 (0.082) | −0.052 (0.020) | 59: 43 / 34.3 / 41.1 | 1.05 (0.07) |
| Mid 90¢+ | Dec 3–14 | 374 / 10 | 90.9% / 92.1 | +0.180 (0.079) | −0.062 (0.037) | 103: 80 / 79.0 / 76.0 | 1.05 (0.04) |
| Mid 90¢+ | Dec 15–26 | 162 / 5 | 98.8% / 92.8 | no misses to measure | −0.020 (0.025) | 45: 43 / 35.1 / 42.6 | 1.01 (0.02) |
| Mid 90¢+ | all | 536 / 15 | 93.3% / 92.3 | +0.194 (0.082) | −0.051 (0.032) | 148: 123 / 114.1 / 118.2 | 1.04 (0.04) |

- **My 90¢+ rows reproduce CLA-958's numbers** (148 stacks; +6.0 points pooled; +1.0 in the first window).
- **At 90¢+ CLA-958's reading holds.** The second window is all leg drift (98.8% hit, almost no misses), and the first window's lift is 5% at 1.3 standard errors.
- **The dependence itself is not drift.** In Dec 3–14 the legs ran slightly *under* their mids, yet teammates' legs moved together at +0.167 (5 standard errors) and team stacks in the full band survived 17% more often than independence allows (2.4 standard errors).
- **The two fit one model.** The lift per same-team pair is ρ × (1 − p) ÷ p. At a 92¢ mid and two or three legs that is 2–5%; at 87¢ and five or six legs it is 20–40%. The effect matters for long stacks of softer legs and is nearly invisible on short stacks of 90¢+ legs.

S971-1 is therefore the pair form of CLA-958's shadow item S958-1, not a rival to it. Its forward test should carry CLA-958's condition that leg hit stays within 2 points of leg mid in the test window (section 9, P6).

**Why this matters for the rule.** Bullet 2 says to avoid a second leg from the same game. On outcomes the NHL evidence points the other way: same-team NO points legs make a ticket *more* likely to survive than the product says. Whether that is worth paying for depends on the maker's stacking charge (CLA-944 section 4.3: about 0.07 × ln(posted) × ln(legs per game) in log price). For eight legs from one game at about 2.3x posted that charge is roughly 11% of the payout against a survival lift of 18% (SE 11%). The two are the same size within error. No edge is claimed.

### 3.4 Does a leg hit differently when it is alone in its game on the ticket?

Placed legs on pregame tickets, game dates Dec 23–26 (2,530 graded slots, 989 unique legs). "Legs from its game" counts slots on the same ticket. Legs are unique within a cell; a leg can appear in two cells through different tickets. Errors clustered by game.

| Bucket | Legs from its game on the ticket | Legs | Games | Hit | Ask | Hit − ask (SE) | Brier |
|---|---|---|---|---|---|---|---|
| 90%+ legs kept by the rule (ask 90–97.5¢, no protected YES under 96¢) | 1 | 27 | 17 | 100% | 91.1 | +8.9 | 0.0082 |
| | 2–4 | 64 | 27 | 95.3% | 92.4 | +2.9 (3.4) | 0.0462 |
| | 5+ | 234 | 29 | 93.2% | 93.4 | −0.2 (2.1) | 0.0632 |
| NO ceilings in band (ask 85–97.5¢) | 1 | 29 | 18 | 96.6% | 90.3 | +6.3 (3.4) | 0.0353 |
| | 2–4 | 93 | 28 | 89.2% | 89.3 | −0.1 (3.6) | 0.0931 |
| | 5+ | 294 | 27 | 90.5% | 90.6 | −0.1 (2.2) | 0.0853 |
| Protected floors under 96¢ (ask 85¢+) | 1 | 2 | 2 | 100% | 88.0 | not shown | — |
| | 2–4 | 22 | 12 | 86.4% | 90.5 | −4.1 (6.3) | 0.1118 |
| | 5+ | 204 | 26 | 85.3% | 90.1 | −4.8 (2.0) | 0.1280 |
| Protected floors 96¢+ | 1 / 2–4 / 5+ | 2 / 19 / 81 | 2 / 10 / 22 | 100% | 97.0 / 98.1 / 98.0 | +2 to +3 | 0.0005 |
| Tail-total NO boosters (ask 85¢+) | 2–4 / 5+ | 2 / 16 | 2 / 3 | 100% | 91.5 / 88.8 | not shown (5 games) | — |
| Spread and moneyline (ask 85¢+) | 2–4 / 5+ | 2 / 10 | 2 / 3 | 100% | 85.5 / 88.0 | not shown (5 games) | — |

- **Stacking does not hurt a leg.** Legs sharing their game with four or more others hit at their ask in every class that has data (−0.2, −0.1), except protected floors under 96¢, which miss by the same 4–5 points whether lightly or heavily stacked.
- **"Solo" legs look better but the cell is tiny.** 27 of 27 kept 90%+ legs hit; a 93% leg does that 15% of the time. Solo NO ceilings went 28 of 29, which a 90.5% leg matches or beats 22% of the time. Before Dec 27 the placer rarely built one-per-game tickets, so solo legs are 5% of the sample.
- **Tail-total and game-line boosters cannot be judged here:** 30 legs over 5 games in four days.

---

## 4. Price side

### 4.1 Forward test of the frozen fill models: Dec 30 fills

CLA-944 froze models A and H on fills through Dec 29. These five fills were placed at 4:41–4:44 AM PT on Dec 30 and were not in its sample. Error = actual log maker ratio − forecast.

| Tag | Legs / games / same-game extras | Posted | Fill | `eff` | Quotes | M0 (full product) | M1 (legs) | A | H | F | S943-1 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| D30_AM_50X | 17 / 13 / 4 | 5.63x | 4.76x | 0.846 | 8 | −0.113 | +0.067 | −0.089 | −0.103 | −0.082 | −0.113 |
| D30_AM_100X | 17 / 13 / 4 | 4.93x | 4.22x | 0.855 | 7 | −0.103 | +0.077 | −0.080 | −0.094 | −0.074 | −0.103 |
| D30_AM_250X | 17 / 13 / 4 | 4.93x | 4.25x | 0.863 | 7 | −0.094 | +0.086 | −0.071 | −0.085 | −0.066 | −0.094 |
| D30_AM_500X | 4 / 4 / 0 | 1.44x | 1.46x | 1.013 | 11 | +0.035 | +0.078 | +0.041 | +0.035 | +0.035 | +0.035 |
| D30_AM_1000X | 5 / 5 / 0 | 1.60x | 1.63x | 1.016 | 11 | +0.044 | +0.097 | +0.051 | +0.044 | +0.044 | +0.044 |
| **Root mean square error** | | | | | | 0.084 | 0.082 | **0.069** | 0.077 | 0.063 | 0.084 |

- **All six models miss by 0.06–0.08.** Every ticket was posted under 6x, where each model predicts a markup near zero. These fills cannot rank the models. P2 needs 100 fills; it has 5, on one wave, three of them near-copies (14 or more of 17 legs shared).
- **The stacked tickets paid about 10% under the ask product at only 5x posted.** Model H forecast 1% and model F 3%. CLA-944's under-25x stacked median was 0.975; these three are 0.85–0.86. One wave, so a note, not a finding.
- **The two one-per-game tickets filled 1.3–1.6% above the ask product.** That is quote width: their legs are 3.6–3.8¢ wide on average. Section 4.2 measures them against mids.
- **P1 tally.** Both short tickets are one leg per game, core non-NCAAB legs (NBA and NCAAF), posted under 1,000x. P1 now has 4 qualifying fills on 3 slates; it needs 30 on 5.

### 4.2 Return per dollar against the survival forecast

`eff` compares the fill with the ask product. CLA-944 showed (and section 3 confirms) that tickets survive at the product of *mids*. So the buyer's expected return per $1 is `ret_hat` = fill multiple × product of mids. Pregame fills with a bid on every leg: 115 from Dec 23–29 plus the 5 from Dec 30.

| Period | Posted | Structure | Fills | Median legs / games | Median `eff` | Median `ret_hat` (range) | Stake-weighted `ret_hat` | Toll per leg | of which spread |
|---|---|---|---|---|---|---|---|---|---|
| Dec 23–26 | under 25x | stacked | 15 | 15 / 5 | 0.975 | 0.778 (0.45–0.92) | 0.756 | 1.19% | 1.06% |
| Dec 23–26 | 25–250x | stacked | 22 | 34 / 7 | 0.799 | 0.521 (0.21–0.75) | 0.539 | 1.88% | 0.93% |
| Dec 23–26 | 25–250x | one-per-game | 1 | 20 / 20 | 1.148 | 0.533 | 0.533 | 3.15% | 3.84% |
| Dec 23–26 | 250–1,000x | stacked | 11 | 43 / 7 | 0.605 | 0.233 (0.09–0.57) | 0.354 | 2.39% | 1.01% |
| Dec 23–26 | 1,000x+ | stacked | 5 | 33 / 5 | 0.234 | 0.160 (0.09–0.44) | 0.287 | 5.55% | 0.92% |
| Dec 23–26 | 1,000x+ | one-per-game | 1 | 20 / 20 | 0.389 | 0.327 | 0.327 | 5.59% | 0.87% |
| Dec 27–29 | 25–250x | one-per-game | 2 | 45 / 45 | 1.206 | 0.774 (0.76–0.78) | 0.773 | 0.58% | 0.98% |
| Dec 27–29 | 25–250x | stacked | 21 | 49 / 12 | 0.745 | 0.365 (0.09–0.62) | 0.349 | 2.19% | 1.52% |
| Dec 27–29 | 250–1,000x | one-per-game | 3 | 70 / 59 | 0.984 | 0.494 (0.22–0.56) | 0.426 | 1.01% | 1.04% |
| Dec 27–29 | 250–1,000x | stacked | 16 | 71.5 / 12 | 0.448 | 0.164 (0.06–0.49) | 0.216 | 2.69% | 1.54% |
| Dec 27–29 | 1,000x+ | one-per-game | 1 | 78 / 78 | 0.768 | 0.199 | 0.199 | 2.07% | 1.74% |
| Dec 27–29 | 1,000x+ | stacked | 17 | 88 / 15 | 0.260 | 0.043 (0.003–0.35) | 0.096 | 3.57% | 1.60% |
| Dec 30 | under 25x | one-per-game | 2 | 4.5 / 4.5 | 1.014 | 0.926 (0.92–0.93) | 0.926 | 1.72% | 2.04% |
| Dec 30 | under 25x | stacked | 3 | 17 / 13 | 0.855 | 0.705 (0.70–0.71) | 0.705 | 2.06% | 1.14% |

Totals, stake-weighted: all 120 fills ($408.35) `ret_hat` 0.400 and `eff` 0.684; under 25x posted (20 fills) 0.764 and 0.921; 250x posted and above (54 fills, $178.34) 0.221 and 0.515.

By slate (stake-weighted `ret_hat`; median toll per leg):

| Slate | Stacked: fills, `ret_hat`, toll | One-per-game: fills, `ret_hat`, toll | One-per-game − stacked toll |
|---|---|---|---|
| Dec 23 | 7, 0.327, 1.64% | — | — |
| Dec 25 | 22, 0.427, 2.98% | — | — |
| Dec 26 | 24, 0.604, 1.32% | 2, 0.441, 4.37% | +3.05 points (worse) |
| Dec 27 | 28, 0.223, 2.20% | — | — |
| Dec 28 | 15, 0.223, 2.94% | — | — |
| Dec 29 | 11, 0.276, 2.48% | 6, 0.512, 0.97% | −1.51 points (better) |
| Dec 30 | 3, 0.705, 2.06% | 2, 0.926, 1.72% | −0.34 points (better) |

- **Each leg costs the ticket about 1–3% of its expected return.** Roughly 1–1.5 points of that is half the quote width, which is paid on every leg under any structure. The rest is the maker's markup and the fee, and it grows with the posted multiple.
- **Long tickets return little in expectation.** A stacked ticket posted at 250–1,000x has a median `ret_hat` of 0.16–0.23; above 1,000x, 0.04–0.16. The true figure lies between `ret_hat` and `eff` if a leg's real probability lies between its mid and its ask; for NBA props in December it sat near the ask (CLA-944 section 3.2), for NCAAB and NHL near the mid.
- **The one-per-game premium is smaller than `eff` suggested, and not yet established.** On Dec 29 it holds against mids (toll 0.97% against 2.48% per leg). On Dec 30 most of the 16-point `eff` gap is quote width; the toll gap is 0.34 points. On Dec 26 the two bowl tickets were *worse* than that day's stacked tickets, because their legs were 3.8% wide. Two of three slates favour one-per-game. P1 stays open.
- **This is not an argument about leg accuracy.** It says what the multiplier costs. The brief ranks hit probability above quote value, and nothing here changes a leg probability.

### 4.3 Pre-seal check of the survival forecast on placed tickets

49 pregame tickets from Dec 23–26 have every leg graded. One survived (a 10-leg ticket at 2.3x posted, $5.00 staked, $11.25 paid). The products of asks sum to 2.65 expected survivors; on the 48 with every bid present the products of mids sum to 2.24. One survivor against 2.24 expected happens 35% of the time. In dollars, $164.71 was staked and $11.25 returned, against a `ret_hat` expectation of $89.19 on $158.45; the difference is one or two winners and has no statistical weight. P3 and the new P7 need the sealed dates.

### 4.4 Pre-bet audit census (pre-game fields only)

Non-top-up fills by slate date, in-play tickets included.

| Slate | Fills | With a target | Fill under 50% of target | Fill under 10% of target | Median fill ÷ target | Floor fallback noted | Audit verdict logged |
|---|---|---|---|---|---|---|---|
| Dec 23 | 17 | 17 | 7 | 1 | 0.67 | 0 | none |
| Dec 25 | 26 | 22 | 6 | 5 | 0.67 | 0 | none |
| Dec 26 | 40 | 36 | 6 | 4 | 0.95 | 0 | BLOCK 5 |
| Dec 27 | 28 | 28 | 3 | 0 | 1.17 | 0 | BLOCK 28 |
| Dec 28 | 31 | 30 | 16 | 3 | 0.44 | 0 | BLOCK 30 |
| Dec 29 | 39 | 27 | 13 | 9 | 0.52 | 1 | UNVERIFIED 5, skipped (user-directed one-off) 4 |
| Dec 30 | 5 | 5 | 5 | 5 | 0.017 | 5 | UNVERIFIED 5 |

- **Every Dec 30 ticket filled at under 2% of its label.** The ledger note reads "fallback to model_p >= 0.87: tier not buildable at 0.87". The tickets tagged 500X and 1000X are 4 and 5 legs and paid 1.46x and 1.63x.
- **Leg census, Dec 30:** 24 unique legs on 60 slots (13 NBA, 6 NCAAB, 5 NCAAF). 14 of the 24 have a mid under 90¢ and none under 87¢; 4 are wider than 3¢. The one protected leg (93¢ ask, 89¢ bid) is under the 96¢ shadow floor and sits on all five tickets. The model probability exceeds the mid in every leg type: spread NO 93.2 against 89.5, tail-total NO 96.6 against 89.5, team-total NO 93.3 against 90.9, team-total YES 91.5 against 89.1.
- **Audit reading.** A rung label that the fill misses by 50x or more misstates exposure in any report keyed by tag. Rule K9 in section 7 labels it. Whether these fills should exist under the research-only hold is Blaine's call.
- **NCAAB.** The runbook text bars NCAAB legs from live tickets; a Dec 29 note records Blaine lifting that ban. Six of the 24 legs are NCAAB. Reported, not judged.

---

## 5. Bucket summary for the four leg groups in the brief

CLA-944 sections 5.1–5.3 hold the class-by-band tables and are not reproduced. The new cut is by ticket structure (section 3.4). In one line each:

| Group | Sample | Hit − quote by structure | Calibration effect of the rule |
|---|---|---|---|
| 90%+ legs (kept set) | 325 placed leg-cells, Dec 23–26 | +8.9 alone (27 legs), +2.9 (64), −0.2 with 5+ (234) | None shown; solo cell too small |
| Protected floors under 96¢ | 228 | −4.1 (22), −4.8 with 5+ (204) | None. The shortfall is the leg, not the stack |
| Protected floors 96¢+ | 102 | 102 for 102 | None |
| NO ceilings in band | 416 | +6.3 alone (29), −0.1 (93), −0.1 with 5+ (294) | None shown |
| NHL NO points, tracked universe | 1,085 | Same-team pairs +0.156; ticket survival 1.02–1.19 of product | Product of mids under-forecasts same-team stacks (shadow S971-1) |
| Tail-total NO boosters | 18 placed, 5 games | not shown | Not testable in Dec 23–26 |

---

## 6. Corrections to CLA-944

| CLA-944 statement | This pass | Status |
|---|---|---|
| NBA same-game, 8 legs: 0.954 (SE 0.052), "the weakest cell" | 20-seed mean 0.986; seed 0 was a low draw | Corrected. NBA same-game is independent at every size |
| NHL same-game, 8 legs: 1.127, "1.3 standard errors from 1" | 20-seed mean 1.185, every seed 1.10 or higher; pair form +0.156 same team at 4.3 standard errors | Corrected upward. The effect is real and is same-team only |
| NHL one-per-game, 8 legs: 0.947 | Mean 0.991 | Corrected |
| K1: "never apply a learned factor or offset" | Holds for different games and for NBA. For NHL same-team stacks a prior-only pair term calibrates counts (1.01 against 1.22) but gains only t = −1.5 on Brier | Kept for live use. One shadow exception logged |
| K2: NHL cap of two NO points legs per team "as an exposure rule" | Confirmed as a per-team matter: opposite-team pairs are flat | Kept; wording sharpened |
| CLA-958 (sibling): NHL same-team gap at 90¢+ "is a leg-level hot run" | True for the 90¢+ stacks and the Dec 15–26 window. In the full band and the no-drift window the pair dependence is +0.167 at 5 standard errors | Reconciled (3.3.1) |
| Section 4.1: one-per-game tickets "were paid the ask product" | True against asks. Against mids, the premium holds on Dec 29, shrinks to 0.3 points per leg on Dec 30 and reverses on Dec 26 | Qualified |
| P1: "2 qualifying fills on 2 slates"; P2: "zero fills after the freeze" | 4 on 3; 5 fills on 1 wave, models not separable | Updated |
| Limit: standard errors "somewhat optimistic" | Seed spread quantified separately (0.01 at 3 legs, 0.05–0.08 at 8) | Partly addressed. No small-sample correction was added |

One method trap from this pass, for anyone repeating the seed test: appending a seed string to the leg id before a polynomial rolling hash does not re-randomise anything. The hash is linear, so each seed is a constant shift modulo the prime and the sort order barely changes. My first run did this and showed a seed SD of 0.001. The fix is a multiplicative scramble of the base hash.

---

## 7. Revised rule (R971)

Changes from R944 only. K5–K8 and the standing rules are unchanged: Protected Picks on every Kalshi parlay, `*PROT` on every YES player prop, Dabble slips exactly 16 legs, switch player when a safer rung is capped, stakes in dollars.

| Id | Rule | Change | Basis |
|---|---|---|---|
| K1 | Forecast ticket survival as the product of leg mids. Log the product of asks beside it | Also log `survive_hat_pair` when the ticket holds two or more NO points legs on one NHL team. Never use it live | 3.1–3.3 |
| K2 | NHL: at most two NO points legs per team per ticket | Stated per team, not per game. Tickets in one wave that share a team stack live and die together; count them as one exposure | 3.2 |
| K3 | Default to one leg per game when the slate offers enough games | Justification is now toll per leg against mids. Unproven: two of three slates | 4.2 |
| K4 | Forecast the fill before requesting quotes (model A baseline; H and S943-1 candidates) | Report `ret_hat` and toll per leg beside `eff`. Label a ticket `RET_UNDER_HALF` when `ret_hat` is under 0.50 | 4.1, 4.2 |
| K9 | New. When the fill is under 10% of the tag's target multiple, label the ticket `UNDER_TARGET_10` and report its exposure by fill multiple, not by tag. Label `AUDIT_UNVERIFIED` when the pre-bet verdict is missing or unverified | Audit label only | 4.4 |

### 7.1 Feature definitions (additions to CLA-944 section 7.1)

```
team(leg)        = for an NHL or NBA player prop, the team code that prefixes the player token and
                   matches the start or end of the game token; else null
mid_prod         = Π mid(leg), defined only when every leg has bid > 0
ret_hat          = fill_mult × mid_prod            (use fill_mult_hat before the fill)
toll_leg_pct     = −100 × ln(ret_hat) / n
spread_leg_pct   = −100 × ln(mid_prod / ask_prod) / n
maker_leg_pct    = −100 × ln(eff) / n               (toll = spread + maker)
t(leg)           = sqrt((1 − mid) / mid)
pair_sum         = Σ over NHL teams on the ticket of ((Σ t)² − Σ t²) / 2, NO points legs only
rho_used         = 0.156                            (frozen 2026-12-30; all 15 dates, SE 0.036)
survive_hat_pair = min(min(mid), mid_prod × (1 + rho_used × pair_sum))
under_target     = fill_mult / target_multiple
```

### 7.2 Pseudocode

```
for each candidate ticket, before any quote request:
    compute the CLA-944 row (n, G, SGD, SE, posted, survive_hat, lmk_hat, lmk_hat_stack)
    if every leg has a bid:
        ret_hat = fill_mult_hat × mid_prod ; toll, spread and maker parts per leg
        add RET_UNDER_HALF if ret_hat < 0.50
    if any NHL team has 2+ NO points legs:
        survive_hat_pair = pair formula ; add NHL_SAME_TEAM_STACK
        add NHL_TEAM_CAP_EXCEEDED if any team has 3+ such legs      (K2, exposure)
after the fill:
    recompute ret_hat with the real fill multiple
    add UNDER_TARGET_10 if fill_mult / target_multiple < 0.10
    add AUDIT_UNVERIFIED if the pre-bet verdict is absent or "UNVERIFIED"
after settlement (unsealed dates only):
    survived ; payout_realised
```

### 7.3 Prototype (unexecuted; `CLA-971_scripts/cla971_rule_shadow.py` is the same logic with a command-line entry and three more assertions)

```python
import math

RHO_NHL_SAME_TEAM = 0.156   # frozen 2026-12-30, do not refit in place
FEE = 0.07                  # inferred from fills (CLA-884), not checked against Kalshi terms

def price_from_mult(fm):
    return (1.07 - math.sqrt(1.07 ** 2 - 4 * FEE / fm)) / (2 * FEE)

def shadow_row(legs, stake=None, payout=None, target=None, audit=None, fill_mult_hat=None):
    """legs: dicts with ask, bid (may be None), game, team (may be None), nhl_no_points (bool)."""
    n = len(legs)
    ask_prod = math.prod(l["ask"] for l in legs)
    all_bid = all(l.get("bid") for l in legs)
    mids = [(l["ask"] + l["bid"]) / 2 for l in legs] if all_bid else None
    mid_prod = math.prod(mids) if mids else None
    fm = (payout / stake) if stake and payout else fill_mult_hat
    row = {"schema": "cla971.rule_wf_shadow.v2", "n": n, "G": len({l["game"] for l in legs}),
           "posted": 1 / ask_prod, "ask_prod": ask_prod, "mid_prod": mid_prod, "labels": []}
    if fm:
        row["eff"] = fm * ask_prod
        row["maker_leg_pct"] = -100 * math.log(row["eff"]) / n
    if fm and mid_prod:
        row["ret_hat"] = fm * mid_prod
        row["toll_leg_pct"] = -100 * math.log(row["ret_hat"]) / n
        row["spread_leg_pct"] = -100 * math.log(mid_prod / ask_prod) / n
        if row["ret_hat"] < 0.50:
            row["labels"].append("RET_UNDER_HALF")
    teams = {}
    for l in legs:
        if l.get("nhl_no_points") and l.get("team") and l.get("bid"):
            teams.setdefault((l["game"], l["team"]), []).append(math.sqrt((1 - (l["ask"] + l["bid"]) / 2) / ((l["ask"] + l["bid"]) / 2)))
    pair_sum = sum((sum(t) ** 2 - sum(x * x for x in t)) / 2 for t in teams.values())
    row["nhl_same_team_pairs"] = sum(len(t) * (len(t) - 1) // 2 for t in teams.values())
    if mid_prod and pair_sum > 0:
        row["survive_hat_pair"] = min(min(mids), mid_prod * (1 + RHO_NHL_SAME_TEAM * pair_sum))
        row["labels"].append("NHL_SAME_TEAM_STACK")
    if any(len(t) >= 3 for t in teams.values()):
        row["labels"].append("NHL_TEAM_CAP_EXCEEDED")
    if fm and target and fm / target < 0.10:
        row["labels"].append("UNDER_TARGET_10")
    if audit in (None, "UNVERIFIED"):
        row["labels"].append("AUDIT_UNVERIFIED")
    return row

def _self_test():
    # Dec 30 fill D30_AM_500X: four legs, one per game
    legs = [{"ask": 0.91, "bid": 0.88, "game": "a"}, {"ask": 0.91, "bid": 0.87, "game": "b"},
            {"ask": 0.90, "bid": 0.86, "game": "c"}, {"ask": 0.93, "bid": 0.89, "game": "d"}]
    r = shadow_row(legs, stake=2.4985, payout=3.65, target=500, audit="UNVERIFIED")
    assert abs(r["eff"] - 1.013) < 0.002 and abs(r["ret_hat"] - 0.932) < 0.002
    assert "UNDER_TARGET_10" in r["labels"] and "AUDIT_UNVERIFIED" in r["labels"]
    # two NHL teammates at a 0.90 mid: lift = 1 + 0.156 * (0.1 / 0.9)
    nhl = [{"ask": 0.91, "bid": 0.89, "game": "g", "team": "BUF", "nhl_no_points": True}] * 2
    r = shadow_row(nhl)
    assert abs(r["survive_hat_pair"] / r["mid_prod"] - (1 + 0.156 / 9)) < 1e-9
    assert abs(price_from_mult(1 / (0.5 * 1.035)) - 0.5) < 1e-9
```

## 8. Shadow record `cla971.rule_wf_shadow.v2`

One JSON line per candidate ticket. All fields of `cla944.rule_wf_shadow.v1` are kept; these are added.

| Field | Type | Meaning |
|---|---|---|
| `mid_prod` | number or null | Product of mids; null if any leg lacks a bid |
| `ret_hat` | number or null | Fill multiple × `mid_prod` (forecast before the fill, actual after) |
| `toll_leg_pct`, `spread_leg_pct`, `maker_leg_pct` | number or null | Per-leg cost and its two parts, percent |
| `nhl_same_team_pairs` | int | Same-team pairs of NHL NO points legs |
| `survive_hat_pair`, `rho_used` | number or null | Pair-term survival forecast and the frozen ρ |
| `target_multiple`, `under_target` | number or null | Tag target and fill ÷ target |
| `audit_verdict` | string or null | Pre-bet audit verdict as logged |
| `labels` (additions) | list | `RET_UNDER_HALF`, `NHL_SAME_TEAM_STACK`, `NHL_TEAM_CAP_EXCEEDED`, `UNDER_TARGET_10`, `AUDIT_UNVERIFIED` |
| `payout_realised` | number or null | After settlement, unsealed dates only |

## 9. Promotion criteria and where each stands

| Id | Test | Pass mark | Standing after this pass |
|---|---|---|---|
| P1 | Structure premium on price, one-per-game minus stacked, core non-NCAAB legs, posted under 1,000x | Slate-clustered t ≥ 3.0 on at least 30 one-per-game fills from at least 5 slates | 4 fills on 3 slates. Against mids the sign holds on 2 of 3 slates. Not met |
| P2 | Forward error of frozen models A and H | Error ≤ 0.60 on at least 100 fills; beats M0 and M1 on 4 of 5 slates | 5 fills, 1 wave: A 0.069, H 0.077, M0 0.084, M1 0.082. All under 6x posted, so not informative. Not met |
| P3 | Survival of rule-compliant placed tickets against the product of mids | Observed ÷ expected in 0.90–1.10 on at least 60 tickets and 10 slates | Pre-seal: 1 survivor against 2.24 expected on 48 tickets. Needs sealed dates |
| P4 | Any accuracy claim for the rule | Forward t ≥ 3.0, counted in the ledger | 36 more structure cells, none near it. Do not expect this to pass |
| P5 | Maker presence after a 99–100¢ leg | Needs stored quotes with maker ids | Round logs hold quote counts only. Blocked |
| P6 (new) | S971-1: same-team pair term for NHL NO points stacks against the product of mids | Brier t ≤ −3.0 on at least 300 team stacks over at least 25 dates; pair forecast observed ÷ expected in 0.90–1.10; bias-adjusted independent benchmark still under-forecasting by 2 standard errors; leg hit within 2 points of leg mid in the test window (CLA-958's T958-2 condition) | t = −1.49 on 144 stacks and 11 dates; 1.01; 1.9 standard errors; leg drift was +2.1, just outside. Not met |
| P7 (new) | `ret_hat` as the audit's return measure | Realised payout ÷ Σ(stake × `ret_hat`) in 0.6–1.4 on at least 150 graded pregame tickets with at least 15 survivors | 48 tickets, 1 survivor. Needs sealed dates |

**Kill rules.** Retire S971-1 if prior-only ρ̂ falls under 0.05 after 25 dates, or if its observed ÷ expected leaves 0.85–1.15. Retire K3 as a price default if the one-per-game toll advantage is under 0.5 points per leg after 30 fills. CLA-944's kill rules for model A stand.

**Multiple testing.** About 160 looks in 10 families this pass (`CLA-971_scripts/multiple_testing_ledger.jsonl`), on top of CLA-944's 195. Nothing was promoted. The largest statistic is the NHL same-team pair correlation (4.3 standard errors, a replication of CLA-642). The next is the NHL team-stack count against the mid product (2.5), half of which is leg drift.

## 10. Limits

- **Seeds are not independent samples.** They share every leg and date. The multiplicative scramble is a simple hash, not a random number generator.
- **Small NHL sample.** 15 dates, 11 of them test dates. Date-clustered errors carry no small-sample correction and are somewhat optimistic.
- **The bias-adjusted benchmark looks ahead.** It uses the test-period leg drift. That favours independence, so the 9% residual gap is conservative, but the benchmark is not a usable forecast.
- **Mids on wide quotes.** The product-of-mids forecast was validated on legs 5¢ wide or less. Placed tickets hold wider legs, so `ret_hat` is a lower reading and `eff` an upper one.
- **Dec 30 is one wave of five tickets**, three nearly identical.
- **Selection in the fills.** The placer builds toward payout targets, so posted multiple, leg count and structure are partly outcomes of the quotes.
- **Not shown:** NFL, MLB and NCAAF on the outcome side; protected legs in the tracked universe; Dabble slips themselves; tail-total boosters by structure; any result from Dec 27 on.
- **Dabble.** No new 16-leg test was run. The different-game correlations in section 3.2 are the relevant evidence: sixteen one-per-game legs can be multiplied.

## 11. Files

All under `research/claude_architect/reports/CLA-971_scripts/`.

| File | Rows | What |
|---|---|---|
| `b971.jsonl` | 14,498 | In-band tracked legs (mid 85–97¢, width 5¢ or less), all legs per player |
| `seeds971.jsonl` | 320 | 20 seeds × 16 cells: tickets, survivors, expected, ratio, date-clustered SE |
| `vr971.jsonl` | 60 | 20 seeds × 3 groups: pair correlations and variance ratios |
| `wf971.jsonl`, `wf971_nba.jsonl` | 219, 309 | Walk-forward stack rows: survived, product of mids, bias-adjusted, pair term |
| `split971.json` | 1 | Section 3.3.1: NHL pair correlations and team stacks by window and mid cut |
| `fr971.jsonl` | 167 | Per-fill table from `fx`: structure, ask and mid products, `eff`, pre-seal survival |
| `fk971.jsonl` | 5 | Dec 30 fills with the frozen-model forecasts |
| `cla971_rule_shadow.py` | — | Section 7.3 prototype, unexecuted |
| `multiple_testing_ledger.jsonl` | 10 | Looks taken this pass |
| `README.md` | — | Build notes and the jq programs |
