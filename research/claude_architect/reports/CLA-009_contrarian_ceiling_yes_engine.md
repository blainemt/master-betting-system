# CLA-009: Contrarian Ceiling YES Engine (fading our own bearish blind spots)

Claude Architect, Worker 3. Written 2026-12-26 (PT). Spec only. No production file, database, daemon or order was touched.

Labels: **[V]** read in code or a repo report. **[C]** computed by hand in this session from [V] numbers. **[H]** hypothesis or design proposal. **[U]** not verified.

## Bottom line

1. **Do not deploy a "flip to YES" rule.** A model-below-market gap shows that the model and market disagree. It does not show that YES is cheap. If the market is right, buying YES in these two cases returns about **−6% to −7%** at size (−8% to −9% on one contract). [C]
2. **The repo's own history points against the flip.** Where model and market disagreed, realized results landed between them, closer to the market. YES needs results *beyond* the market, by more than fee plus half-spread. [V/C]
3. **The served NBA model has a serious data defect that should be fixed before any edge is measured.** Since about Dec 1–2 it appears to build player state from the current season only. Siakam's `sample_n` was 100 on Nov 15, 19 on Dec 2 and 29 today. [V]
4. **The served tail is also mis-weighted.** The most extreme training residual gets about 0.5% probability instead of about 0.1%. Today's file gives Dybantsa about 0.5% for 57+ points and Clingan about 0.5% for 30+ rebounds. [V/C]
5. **What to build:** a market-anchored ceiling model that must prove it beats the Kalshi mid, run in shadow only. The immediately defensible use of the gap is to **stop counting these NO legs as positive edge**, not to buy the YES.

Confidence: **high** on the code and forecast-file findings and the arithmetic; **moderate** that the Dec 1 archive caused the history truncation; **moderate to high** that the blind flip is negative EV; **unknown** whether a conditional ceiling model has any edge.

---

## 1. The two trigger cases

Source: `research/preflight/2026-12-26_cos089_morning_preflight.md` and `data/predictions/nba_2026-12-26.json` (built 08:46 PT).

| | Dybantsa 25+ pts | Clingan 14+ reb |
|---|---:|---:|
| NO ask / spread at preflight [V] | 0.72 / 0.01 (brief: 0.73) | 0.76 / 0.01 |
| Implied YES ask / mid [C] | 0.29 / 0.285 | 0.25 / 0.245 |
| Model P(YES), summed from served pmf [V/C] | **0.1646** | **0.1749** |
| Model mean / SD [V] | 17.19 / 8.19 | 10.07 / 4.09 |
| Breakeven P(YES) at size: a + 0.07·a(1−a) [C] | 0.304 | 0.263 |
| Breakeven, 1 contract (2c fee) [C] | 0.31 | 0.27 |
| EV if the market mid is true [C] | −6.4% | −6.9% |
| Mean shift that would reconcile model with mid, same shape [C] | about **+3.7 pts** | about **+1.1 reb** |

The pmf sums reproduce the preflight `model_p` exactly (NO 0.8354 and 0.8251), so these distributions are what priced the legs.

The brief and FBQ-746 report that both NO legs lost. I did not verify the box scores. Two legs chosen *because* they lost are anecdotes. They must be excluded from every evaluation set.

**The disagreement is about location, not tail shape.** For Dybantsa, 25+ sits only about 0.9 SD above the model mean. Holding the mean fixed, a normal approximation needs SD ≈ 12.9 (from 8.2) to reach 0.285. That is not credible. The market is pricing a higher mean or a higher-minutes state. [C]

---

## 2. Why the model can be bearish: mechanisms

### M0. Serving state has no prior seasons (data defect)

Evidence:
- `models/v2/nba/features.py` `load_games()` drops any box score whose event is not in a local scoreboard file. [V]
- Every file in `data/raw/nba_v2/scoreboard/` and `scoreboard_updates/` is dated 2026-10 or later. [V]
- In today's forecast, none of 1,430 market rows has `sample_n` of 40 or more; 165 are in the 30s. [V]
- Siakam: 100 (Nov 15), 19 (Dec 2), 29 (Dec 26). [V]
- `data/raw/ARCHIVED_TO_DRIVE.md` records `nba_v2` being archived in `offload_20261201T1404`. The timing matches. I did not check which members were removed. [U]

Effects [H, size unmeasured]:
- The GLM uses `history_n` as a feature. Veterans now look like early-career players, which training never showed it in this combination.
- Position-role priors, opponent-position defense and league rates are built from about two months.
- Players with few games this season (returners, late starters) are shrunk almost like newcomers.

The direction of bias is unknown. This is **not** specific to ceilings: every NBA `model_p` since about Dec 2 is suspect, including the NO edges on today's ladders. Rookies such as Dybantsa have no prior NBA history, so M0 reaches them only through the pooled priors.

### M1. Rookie and young-star breakout ramps

Served points and rebounds use `v3_glm_empirical`: chain `minutes_h7 × role_rate_h7`, times a regularized GLM correction. [V]

- **Recency lag.** Minutes use a 7-appearance half-life. After a step change in role, roughly 1 − 2^(−n/7) of the step is reflected: 26% after 3 games, 39% after 5, 50% after 7, 75% after 14. [C]
- **Heavy shrinkage.** The per-minute rate adds 150 pseudo-minutes of position-role average (`v3_features.py:27`). Decay weighting cuts effective exposure to about 10 games, so a 30 mpg player carries about **33% prior weight**, a 20 mpg player about 43%. [C]
- **Example.** A true rate 30% above the role pool is estimated about 8% low before the GLM correction. [C]
- **Role flag.** Starter/bench prior switches only when half of the last 10 are starts. [V]

The GLM can offset some of this. Whether the final mean is biased for ramping players is **[H]**. FBQ-734 tested regime-shift and rookie/veteran features and found NO EDGE against the market [V], so expect the market to have this already.

### M2. Injury-vacancy usage spikes (largest structural omission)

- The served points, rebounds, assists and threes families are not the `_availability` variants. They exclude `missing_minutes`, `missing_usage`, `starter_projection_change` and the teammate-out rates. [V]
- The only NBA vacancy artifact in `models/lab/artifacts/` is for PRA. Both trigger rows show `vacated_adj: 0.0`. [V]
- Even the unserved availability chain multiplies the *unadjusted* `minutes_h7` by the teammate-out rate (`v3_features.py:34`), and a first-time absence has no matching history. [V]
- Questionable teammates get no adjustment. [V]

So the model is essentially blind to vacated volume. Redistribution is real, but FBQ-172, FBQ-198, FBQ-227 and PPA-002 found the market or close already moves with it. [V] **This mechanism explains why the market beats us. It does not by itself make YES cheap.** The open exception is a short window after news, before the Kalshi ladder reprices. [H]

### M3. Fast pace and weak defense

- Inputs are 10-game team and opponent pace and a 25-game, position-group opponent allowance. [V]
- No market game total or spread enters the model. [V]
- There is no explicit pace × defense interaction; LightGBM or interaction variants tested elsewhere did not beat baseline. [V]

The missing total matters most: the market's scoring-environment view is absent. Pace and defense studies returned NO EDGE against price, so treat this as a minor feature, not a thesis. [V/H]

### M4. Right-tail compression and mis-shaping

- `EmpiricalCount` pools standardized residuals (y−μ)/√μ across all players and seasons. SD is a fixed multiple of √μ. There is no player dispersion and no minutes-state mixture (`p0.py:108-125`). [V]
- **Atom defect:** 199 quantiles span 0.001–0.999 and each receives weight 1/199. The two endpoints each get about 5× their nominal mass. [V/C] This produces isolated far-tail lumps: Dybantsa P(57+) ≈ 0.50%; Clingan P(30+) ≈ 0.50%. [C]
- **Global compression is not supported.** TAILCAL found the full half-point ladder calibrated within about 1 point, on an earlier served family. [V]

So: compression for specific subgroups (rookies, volatile minutes) is a testable **[H]**. Far-tail rungs are likely **over**priced by the model, and a ceiling engine must never certify a 40+ type rung from this pmf.

### M5. Line placement carries information (probably dominant)

TAILCAL, season B, at strikes books actually hung [V]:

| Market | Model claimed | Actually hit | N |
|---|---:|---:|---:|
| NBA points, 80–90% bucket | 83.5% | 67.9% | 667 |
| NBA rebounds, 80–90% bucket | 83.7% | 64.5% | 361 |

This is the same confidence band as the trigger cases. The model is badly overconfident when it strongly disagrees with a hung line. TAILCAL's fitted blend gives the model a logit weight of only 0.04 (points) and 0.13 (rebounds) next to the market. [V] These came from the availability families on mostly main lines, so transfer to today's family and to 25c alt rungs is an extrapolation.

---

## 3. Evidence for and against YES

| Evidence | What it says | Direction for YES |
|---|---|---|
| Engine R1 gap buckets, NBA [V] | Gap ≥0.20: model 79.6, hit 53.1, market 50.1. Gap 0.10–0.20: 64.6 / 51.8 / 50.5 | **Against.** Implied model weight about +0.10 [C]; truth did not pass the market |
| TAILCAL blend applied to the two cases [C] | P(YES) ≈ 0.255 and 0.186; EV ≈ −16% and −29% | **Against** (extrapolated) |
| Structural Under bias (NEGATIVE_RESULTS) [V] | Under beat median-book no-vig in six markets, +1.1 to +3.1 pp | **Against** |
| H11 sweep 8b, NBA YES after fees [V] | 10–25c: −13.8%; 25–75c: −7.3% | **Against** (base rate) |
| FBQ-354 maker YES and FBQ-323 cheap YES [V] | Negative ROI; tiny samples | **Against**, weak |
| R16 book-vs-Kalshi [V] | No edge from book median; marked do-not-retest on that data | "Sharp confirmation" alone is not a new idea |
| FBQ-323 high-tail NO [V] | Fair ≥0.80 NO: fair 92.2, hit 90.5, so longshot YES won 1.7 pp above proxy fair | **For**, but about fee-sized and on a proxy price |
| TAILCAL actual strikes [V] | Model badly overconfident | **For fading the model's number**, not for beating the market |
| Dec 25 post-mortem [V] | NO props hit 94.7% vs 86.9% ask | Against; one slate, selected legs |

R1 pools both directions and is mostly main lines, so it is not a direct test of 20–35c ceiling YES. That test has not been run.

**A warning for today's tickets.** On D26_80_500X, 13 of 24 legs have `p_cal − ask > 0.05`, and calibrated-model fair is 102.8x against 610.4x from asks. That implies the model rates each leg about 7.7% above the ask on average. [V/C] An earlier ticket study supported vetoing `cal_p − ask > 0.05` (`research/ticket_arrangement/REPORT.md`, as summarized in CLA-002). These gaps should be treated as model error until shown otherwise.

---

## 4. Payout arithmetic

**Singles:** YES at 20c–33c pays 5x–3x gross. 35c pays 2.86x.

**Parlays:** at 20–35c per leg, 10x–50x is essentially **2–3 legs**. Four legs pay about 66x (all at 35c) to 625x (all at 20c). A 4-leg ticket within 50x needs a geometric-mean price of at least 37.6c, outside the band. Three legs fit under 50x only if the geometric mean is at least 27.1c. [C]

With combo price c = m × Π(ask) (m = RFQ markup) and one taker fee of about 0.07·c(1−c) (assumed to apply to combos):

`EV = Π(p_i / a_i) / [ m × (1 + 0.07(1−c)) ] − 1`

Required geometric-mean p/a to break even [C]:

| | m = 1.00 | m = 1.10 | m = 1.25 |
|---|---:|---:|---:|
| 2 legs (c ≈ 0.07) | 1.032 | 1.082 | 1.154 |
| 3 legs (c ≈ 0.02) | 1.022 | 1.055 | 1.101 |

The values of m are scenarios. Use a real quote. Parlaying multiplies a negative leg edge; it cannot rescue one.

---

## 5. Engine specification (shadow only)

### 5.1 Integrity gates (fail closed)

| Gate | Rule |
|---|---|
| G-state | Reject all NBA rows while veteran history is truncated. Canary: a multi-season veteran shows `sample_n` = 100 |
| G-tail | Reject rungs where more than 25% of P(Y≥k) comes from the top residual atom |
| G-injury | Point-in-time report ≤30 min old at decision; player not Q/D/DTD |
| G-quote | Two-sided Kalshi quote ≤120 s old; YES spread ≤2c (report ≤5c as sensitivity); depth covers size |
| G-minutes | Projected minutes ≥24 (low-minute YES legs clustered in the Dec 25 misses) |
| G-dedupe | One rung per player-stat-game: mid closest to 0.27, chosen without outcomes |
| G-conflict | Do not pair a ceiling YES with a held NO on the same player-stat; it pays fees on both sides |

### 5.2 Candidate trigger

- YES ask `a` in [0.20, 0.35].
- Disagreement `d = mid_yes − p_model_yes ≥ 0.05` (primary). Report 0.03, 0.07 and 0.10 as dose-response only.
- The trigger creates a **candidate**, never a bet.

### 5.3 Probability model

Anchor on the market and let ceiling features move it:

`logit(p_ccy) = logit(mid_yes) + β0 + β·x`, ridge-penalized toward β = 0, fitted in-fold.

With β = 0 the engine reproduces the market and correctly bets nothing.

| Feature | Definition (all as of decision time) | Mechanism |
|---|---|---|
| `ramp_min` | mean minutes, last 3, minus `minutes_h7` | M1 |
| `ramp_rate` | per-minute rate, last 5, over 150-minute-shrunk rate, minus 1 | M1 |
| `young_x_ramp` | (≤2 NBA seasons) × `ramp_min` | M1 |
| `vac_usage`, `vac_min` | prior usage and minutes of teammates officially Out, position-weighted | M2 |
| `vac_new` | first game without that teammate | M2, possible market lag |
| `news_lag` | minutes since the Out timestamp while the rung has not moved | M2 |
| `team_total`, `abs_spread` | two-sided book total and spread at decision time | M3, blowout risk |
| `pace_x_def` | pace z × opponent-position allowance z | M3 |
| `ceil_freq` | beta-binomial-shrunk share of prior games that would reach k at projected minutes | M4 |
| `mix_tail` | P(Y≥k) = Σ_m P(M=m)·NB(≥k; μ(m), α_player), with α_player shrunk to position-role | M4 |
| `book_gap` | two-sided sharp no-vig YES minus Kalshi mid, at the same strike | information lag |

Do not use inferred absences from the target box score; `v3_features.py` flags that as leakage.

### 5.4 Score and filter

```
fee  = ceil(7 * C * a * (1 - a)) / 100 / C          # per contract, C = intended count
p_lo = 20th percentile of p_ccy over game-block bootstrap refits
S    = (p_lo - a - fee) / (a + fee)
PASS = gates_ok and 0.20 <= a <= 0.35 and d >= 0.05 and S > 0
rank = S, descending
```

Log every candidate with its features, including rejects, so the filter itself can be tested.

### 5.5 Parlays and sizing

- Build only from legs that pass as singles, and only after singles are promoted.
- 2–3 legs, different games, different players. No same-game in v1.
- Joint = Π p_lo (cross-game correlation ≈ 0 per CLA-002).
- Require a real RFQ: accept only if Π p_lo ≥ all-in price per contract.
- Until promotion: **paper only.** If later approved: quarter-Kelly, `f = 0.25·(p_lo − c)/(1 − c)` with c the all-in price, capped at $5 per slip and $10 per ET slate across the ceiling bucket.

---

## 6. Test protocol for Freebuff (`00_FBQ-747`)

FBQ-747 was already running when this was written (status file, 12:53 PT). Apply these as an addendum, and label anything computed before it as exploratory.

### 6.1 Amendments needed to the queued brief

1. **Refit the model inside each fold.** Served artifacts train through 2026-04-13, which covers both F1 and F2 test seasons. Scoring them with those artifacts is in-sample. This includes the residual quantiles and dispersion.
2. **F3 is exposed, not a holdout.** December has been examined many times. Add **F4**: ET slates from 2026-12-27, with rule and coefficients frozen and hashed first.
3. **Split December by serving state.** Before and after the truncation (about Dec 2) are different models. Any later fix starts a new cohort.
4. **Exclude** 26DEC26 (motivating slate) and Nov 28–29.
5. **Historical injury status is mostly missing** (official/ESPN events begin about Dec 8). In F1/F2, define vacancy only as "missed t−1 and t−2" (FBQ-227 style). Test same-day Outs only in F3/F4.
6. **Prices must be two-sided.** One-sided alternate Overs support no no-vig value and no ROI claim. Closing prices may be a benchmark but not a morning entry.
7. **Void handling:** report excluding scalar settlements, and again paying the scalar value.

### 6.2 Primary question and arms

Primary statistic: `R = mean(y_yes − mid_yes)` on deduplicated candidates. Also report `w = R / mean(p_model_yes − mid_yes)`. The premise needs **R > fee + half-spread** (so w < 0).

| Arm | Selection | Role |
|---|---|---|
| A1 | a in band and d ≥ 0.05 | the literal flip (primary) |
| A2 | S > 0 from §5 | ceiling model (primary) |
| A3 | A1 and `vac_usage` in the top train-fold tercile | M2 |
| A4 | A1 and `ramp_min` in the top train-fold tercile | M1 |
| C1 | every YES in band, no model | base-rate control |
| C2 | a in band and d ≤ −0.05 | reverse-gap placebo |
| C3 | A2 with features permuted within ET date | leakage/noise control |

BH at q ≤ 0.05 over A1–A4 in each dataset. Gap thresholds, stats, sports and odds bands are descriptive. NBA first; open NHL/NFL/NCAAB only as separate, separately counted families.

### 6.3 Folds, units, costs

- F1: train 2023-24, test 2024-25. F2: train 2023-24..2024-25, test 2025-26. F3: December real Kalshi asks (exposed). F4: forward.
- Zero game overlap between folds; join on ET slate date.
- Entry: ask at T−30 minutes, fixed in advance.
- Fee: exact ceil per order, at C = 1 and at a $5 order.
- Uncertainty: B = 2,000 bootstrap by game and, separately, by ET date; report the wider 95% interval.
- Scores: log loss and Brier for p_ccy against mid; ROI after fee; reliability by price bucket.
- Keep the compact prediction panel.

### 6.4 Sample size reality

Minimum detectable edge at p ≈ 0.29 (one-sided α 0.05, 80% power, no clustering or multiplicity) [C]:

| Independent legs | 200 | 500 | 1,000 | 1,400 |
|---|---:|---:|---:|---:|
| Detectable p − breakeven | 8.0 pp | 5.0 pp | 3.6 pp | 3.0 pp |

A +2% ROI edge at 30c is 0.6 pp and needs about 35,000 legs. A December sample of a few hundred can only find a large edge. **INCONCLUSIVE is the likely honest outcome for thin subgroups, and it must not be read as a pass.**

### 6.5 Promotion gates (all required)

| # | Gate |
|---|---|
| P1 | R > 0 with 95% lower bound > 0 in F1 **and** F2 |
| P2 | After-fee ROI ≥ +2% with lower bound > 0 |
| P3 | Log loss beats `B1_market_close` (F1/F2) and Kalshi mid (F3/F4), interval excluding 0 |
| P4 | Passes BH; same sign in both halves of each test set |
| P5 | Real Kalshi evidence: ≥15 ET dates, ≥60 games, ≥200 legs |
| P6 | F4 forward confirmation at a pre-declared look, with the same rule |

Verdicts: `EDGE` (all pass), `NO EDGE` (any kill), `INCONCLUSIVE` (too little data). `DEPLOYABLE FIX` may be used only for a calibration change that improves log loss and claims no YES profit.

### 6.6 Kill rules

| # | Trigger | Action |
|---|---|---|
| K1 | R ≤ 0 in both F1 and F2 | Kill A1. No slicing to rescue it |
| K2 | R does not rise from d ≥ 0.03 to d ≥ 0.10 | Kill the gap trigger |
| K3 | C1, C2 or C3 does as well as the winning arm | Kill; the effect is not the blind spot |
| K4 | F4 at 200 legs: ROI ≤ −10% | Stop for futility |
| K5 | F4 at 500 legs: R ≤ 0 | Kill |
| K6 | Model, feature or serving change | Freeze old cohort, restart F4 |
| K7 | Singles not promoted | No ceiling parlays |
| K8 | Real quotes fail Π p_lo ≥ price on most tickets | Kill the parlay module |
| K9 | Any later live pilot: down $50, or hit rate below mean ask at 100 legs | Halt and re-audit |

F4 looks happen only at 200, 500 and 1,000 legs. Promotion only at a declared look, never on an early streak.

### 6.7 Acceptance tests before any outcome is scored

1. Reproduce P(YES) 0.1646 (Dybantsa 25+) and 0.1749 (Clingan 14+) from the stored pmfs.
2. Canary for M0: list `sample_n` for five multi-season veterans.
3. Future-poison: altering rows dated on or after the slate changes no feature.
4. With β forced to 0, A2 selects nothing.
5. Shuffled labels give no positive R or ROI.
6. Every ROI row has a two-sided price, a timestamp before tip and an exact fee.

---

## 7. Recommended order of work (owner decisions; none performed)

1. **Restore prior-season NBA boxes and scoreboards to the serving path,** then regenerate forecasts and compare `model_p` and ladder edges before and after. This is the most urgent item.
2. **Fix the residual-atom weighting** (quantile midpoints, (i+0.5)/199) as a tested change.
3. **For large-gap NO legs, price them at the market,** which removes their apparent edge. Do this now as a selection caution; it needs no YES position.
4. Run FBQ-747 with the §6 addendum.
5. Only if P1–P6 pass, consider a $5 pilot.

## 8. What I did not verify

- **No parquet or DuckDB query was run.** Python execution was not permitted in this session, so there is no new backtest and no estimate of YES performance in the 20–35c band.
- Sharp-book prices for the two trigger legs.
- Box scores for Dec 26.
- Which `nba_v2` files the Dec 1 archive removed, and how much M0 moves `model_p`.
- Whether other sports' serving paths have the same truncation.
- TAILCAL coefficients on the current served family.
- No live database, `:8787`, secrets or order endpoints were accessed. Nothing was committed or pushed.
