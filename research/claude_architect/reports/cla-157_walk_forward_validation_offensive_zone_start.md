# CLA-157 — Walk-forward validation: offensive-zone start %

**Worker:** Claude Architect (Worker 4) · **Run:** 2026-12-27 PT · **Catalog item:** NHL-09 in `research/discovery/niche_micro_stats_catalog.md`
**Scope:** NHL only. Offensive-zone starts have no counterpart in the other five core sports, and no other sport was touched.
**Status:** research and shadow specification. No production file was edited, no order or RFQ was sent, no database was opened, nothing was committed.

---

## 1. Verdict

**Reject.** Offensive-zone start % does not improve the hit rate or the calibration of any leg class we trade. Do not add it to the NHL model, to the pre-placement gate, to the Protected-floor selector, to the NO-ceiling selector, to the tail-total or spread boosters, or to the Dabble 16-leg engine.

Keep it only as a logged annotation for pre-bet and post-mortem audits (section 10). It is nearly free to compute from play-by-play we already fetch.

The feature itself is real and measurable. An in-season index built from play-by-play matches MoneyPuck's zone-start share at r = 0.88 for forwards and 0.81 for defencemen, and it predicts a skater's deployment in his next game. The rejection is about what it adds once the model or the market already knows the player's scoring rate: nothing that survives out of sample.

| Target in the brief | Sample | Result (± is a date-clustered standard error) | Verdict |
|---|---|---|---|
| 90%+ YES floors (shots on goal) | 783 production floors, Nov 8–Dec 22 | High-index minus low-index gap to the claim: −3.7 ± 1.9 points, the opposite of the catalog's hypothesis. A tercile correction makes Brier worse by 0.0003 ± 0.0002 | Reject |
| Protected star floors (points 1+ YES) | 971 production legs at 55%+; 41 real Kalshi YES legs | No gradient (−2.8 ± 3.9). Correction makes Brier worse by 0.0031 ± 0.0015. No real YES leg fell in the low tercile | Reject |
| NO ceilings | 9,325 shots and 9,460 points production ceilings; 597 real Kalshi NO legs at 90c+ | Production legs flat (+0.05 ± 0.61 and −0.23 ± 0.54). Real legs: low-index legs under-hit the ask by 3.6 ± 2.2, all of it from Dec 3–9; after Dec 9 the gap is +0.3 ± 2.9 | Reject; shadow watch |
| Right-tail breakouts | 9,592 shots and 9,592 points tail legs (3–25%) | +0.05 ± 0.97 and +0.53 ± 1.00 | Reject |
| Tail-total boosters | 324 test games | Team zone-faceoff features do not beat the base rate on NO Over 8.5 / 9.5 or NO Under 3.5 (Brier 0.0824 vs 0.0823 on NO Over 9.5) | Reject |
| Extreme spread boosters | 324 test games; 435 games with a Kalshi moneyline | Raw gradient is large (home side loses by 3+ in 8.1% vs 32.6% of games), but the moneyline already correlates 0.60 with the feature; the residual is −4.8 ± 3.2 points | Not promoted; shadow watch |
| Dabble 16-leg accuracy | 359 real graded legs, 25 dates | No tercile difference on "less" legs (72.7% / 76.9% / 69.0%); five "more" legs in the low tercile | Reject (underpowered) |
| Combo multiplier efficiency | — | No per-leg probability change, so no multiplier change | No action |
| Pre-bet and post-mortem audit | — | Useful as a grouping field: the Dec 3–9 NO-leg losses sat in low-index forwards | Log only |

No standing rule changes. Protected Picks stay enabled on every Kalshi parlay, *PROT stays on every YES player prop, Dabble slips stay at exactly 16 legs, and a ceiling rung at its exposure cap is replaced by a different player, never by a tighter rung. Nothing in this report gives a reason to depart from any of them.

---

## 2. Data used, and what could not be read

Everything was computed with inline `jq`. Python, DuckDB and gzip readers are refused in the research runner, so no parquet file was read and the prototype in section 10 was not executed. Every number below is saved under `research/claude_architect/reports/CLA-157_scripts/` (file table in its `README.md`).

| Source | Coverage | Used for |
|---|---|---|
| `research/nhl/cos050_cos051_2026-12-22/phys/pbp/*.json` | 600 games, Sep 29–Dec 22, 2026 | Faceoff zones and event participants. 26,424 five-on-five faceoffs (8,772 in the home side's offensive zone, 8,221 in its defensive zone, 9,431 neutral) and 7,815 at other strengths |
| `research/freebuff_runs/ext007_work/cache/moneypuck_skaters_{2023..2026}.csv` | Three full seasons plus a 2026-27 snapshot written Dec 24 | Vendor zone-start counts: validation, the prior-season term, and the season-level test |
| `CLA-150_scripts/legs150.jsonl`, `pl150.jsonl` | 12,861 player-games on 50 production slates (Oct 21–Dec 22); 113,535 rung legs | Production v3 shots and points probabilities with outcomes |
| `CLA-150_scripts/kl150.jsonl` | 2,136 graded real Kalshi `KXNHLPTS` legs, 14 dates (Dec 3–21): 2,082 NO, 54 YES | Hit rate against the last pre-game ask |
| `CLA-088_scripts/legs_u.jsonl` | 451 real Dabble NHL legs (446 graded) | Dabble accuracy |
| `CLA-084_scripts/g_2026.jsonl` | 600 final scores | Totals and margins |
| `kalshi_nhl_spread_2026_study.csv` (same NHL folder) | 435 games with a Kalshi moneyline mid | Market control for margins |
| `data/raw/nhl_v2/espn/*.json` | 139 games with a DraftKings close (Nov 27–Dec 21) | Second market control |

Not on disk: NHL shift charts and the NHL Edge zone-time endpoint (the catalog's other two sources). Web access is withheld in this runner, so neither was fetched. No Kalshi NHL shots-on-goal market exists in the tracker or the placed ledger, so every shots result is measured against the production model, not against a price. No on-disk price exists for a ±2.5 NHL alternate spread.

The production NHL model has no zone-start input: a search of `models/v2/nhl` and `research/live_snipe` for zone-start terms returns nothing.

---

## 3. Feature definitions

### 3.1 The two measurements

**Vendor zone-start share (MoneyPuck).** `I_F_oZoneShiftStarts / (I_F_oZoneShiftStarts + I_F_dZoneShiftStarts)`, five-on-five rows. It counts shifts that begin on a faceoff. In 2025-26 only 21.6% of five-on-five shift starts were end-zone faceoffs (177,095 of 819,613); 17.2% were neutral-zone faceoffs and 61.2% were changes on the fly. The league share was 50.7% offensive.

**Play-by-play twin (built here).** Shift charts are not on disk, so on-ice presence is inferred from events:

1. For each five-on-five faceoff (`situationCode` 1551), take the zone from the home side's view. The feed writes `zoneCode` from the faceoff winner's side, so it is flipped when the away team wins.
2. Credit each skater once per faceoff if he is named in any event from the faceoff up to 40 seconds later and before the next faceoff: faceoff taker, shooter, scorer, assister, shot blocker, hitter, player hit, giveaway or takeaway player, penalty taker or drawer.
3. The credit goes to the offensive, defensive or neutral zone as seen from the skater's own team.

This measures on-ice end-zone faceoffs sampled by event participation, which is close to, but not the same as, shift starts.

### 3.2 Does the twin measure the right thing?

End-of-sample twin share against the MoneyPuck 2026-27 five-on-five snapshot, skaters with at least 40 counts in both:

| Twin version | Skaters | r | Twin mean | Vendor mean |
|---|---:|---:|---:|---:|
| 10-second window, all skaters | 258 | 0.749 | 0.546 | 0.517 |
| 20-second window, all skaters | 433 | 0.749 | 0.560 | 0.513 |
| **40-second window, forwards** | 371 | **0.879** | 0.526 | 0.528 |
| **40-second window, defencemen** | 190 | **0.814** | 0.565 | 0.476 |
| Centres only, faceoffs taken (exact, no sampling) | 185 | 0.863 | 0.496 | 0.512 |
| All strengths, 20-second window | 490 | 0.849 | 0.565 | 0.510 |
| Prior-season vendor share, forwards (the CLA-068 proxy) | 334 | 0.716 | 0.524 | 0.529 |
| Prior-season vendor share, defencemen | 176 | 0.505 | 0.471 | 0.467 |

Three things follow. The 40-second window is the best version. Defencemen read 9 points too high on the twin (they are named in more offensive-zone events than defensive-zone ones), so the index must be taken relative to the position mean. And the in-season twin tracks current deployment far better than the prior-season number CLA-068 had to use (0.88 vs 0.72 for forwards, 0.81 vs 0.51 for defencemen), so this is a fairer test of the idea than CLA-068 could run.

### 3.3 The as-of index

For a skater before a game, using only games on strictly earlier dates:

```
n         = O + D                         (twin counts, five-on-five, 40-second window)
rel_twin  = O / n − position_mean_twin    (F or D; mean over the slate's skaters, as-of)
rel_prior = prior-season vendor share − position_mean_prior   (needs ≥ 40 starts; else 0)
ozs_idx   = n/(n+K) · rel_twin + K/(n+K) · rel_prior ,   K = 30
```

K was picked on the tune window (Oct 15–Nov 7) by the correlation with the skater's realised twin share in the game being predicted; nothing else was tuned.

| Correlation with the game's realised share | Forwards, tune (1,957) | Forwards, test (3,917) | Defence, tune (664) | Defence, test (1,386) |
|---|---:|---:|---:|---:|
| K = 30 (chosen) | 0.353 | 0.384 | 0.255 | 0.242 |
| K = 60 | 0.344 | 0.378 | 0.252 | 0.234 |
| K = 120 | 0.330 | 0.364 | 0.242 | 0.217 |
| Twin only | 0.337 | 0.366 | 0.219 | 0.228 |
| Prior season only | 0.303 | 0.304 | 0.226 | 0.172 |

A single game's share is noisy (a winger sees two to five end-zone faceoffs), so 0.38 is a usable signal of deployment. The index has a standard deviation of 0.112 for forwards and 0.086 for defencemen in the test window. Tercile cuts learned on player-games before Dec 3 are −0.033 and +0.057.

Variants also tested: an all-strength index (it absorbs power-play and penalty-kill deployment), the centre's exact faceoff share, the prior-season term alone, and a role-change term (`rel_twin − rel_prior`, at least 30 twin counts).

### 3.4 Team features for game-level legs

From exact five-on-five faceoff counts, as-of, at least five prior games per team:

- `toz`, `ooz`: each team's offensive-zone share of its end-zone faceoffs. `ozd = toz − ooz` (home minus away) has a standard deviation of 0.057.
- `tez + oez`: the two teams' end-zone faceoffs per game, summed (a game averages 28.3).

---

## 4. Season-level evidence (three seasons of vendor data)

This test uses MoneyPuck's own numbers, so measurement error in the twin plays no part in it.

**Zone-start share persists.** Year-to-year r for five-on-five share: 0.64, 0.70, 0.68 across the three season pairs (forwards 0.65–0.70; forwards who stayed on the same team 0.73–0.75; forwards who changed team 0.43–0.58).

**It mostly restates scoring rate.** Among forwards, five-on-five share correlates 0.29–0.34 with the same season's shots per 60 and 0.44–0.47 with points per 60. Coaches give offensive-zone faceoffs to their scorers.

**Beyond the player's own rate it adds almost nothing.** Next-season per-game rate regressed on the prior-season per-game rate plus prior-season zone-start share (standardised coefficient on the share):

| Season pair | Forwards, shots | Forwards, points | Defence, shots | Defence, points |
|---|---:|---:|---:|---:|
| 2023-24 → 2024-25 | +0.049 ± 0.028 (n 355) | +0.094 ± 0.032 | +0.082 ± 0.040 (n 180) | +0.025 ± 0.044 |
| 2024-25 → 2025-26 | +0.023 ± 0.028 (n 361) | +0.044 ± 0.031 | +0.092 ± 0.043 (n 177) | +0.097 ± 0.047 |
| 2025-26 → 2026-27 (to Dec 23) | +0.045 ± 0.032 (n 323) | +0.075 ± 0.035 | +0.064 ± 0.041 (n 163) | +0.054 ± 0.048 |

The sign is consistently positive, and R² moves by 0.001 to 0.007 (for example forwards' points 0.731 → 0.738).

**Out of sample the gain is about 1% of the residual error.** Coefficients fitted on earlier pairs, scored on the next:

| Test season | Forwards, shots | Forwards, points | Defence, shots | Defence, points |
|---|---:|---:|---:|---:|
| 2025-26 | −1.0 ± 0.8% | 0.0 ± 1.5% | −2.4 ± 2.7% | −0.9 ± 0.6% |
| 2026-27 | −0.7 ± 1.1% | −1.2 ± 1.3% | −1.4 ± 2.6% | −0.5 ± 1.4% |

(Change in mean squared error; negative is better. None differs from zero on its own.)

**A change in deployment does not come with a change in output.** For forwards, the correlation between the year-over-year change in zone-start share and the change in shots per game is 0.02, 0.02, 0.05; for points per game 0.00, 0.06, 0.07. This is the result that undercuts the "role change" story: a player who is newly sheltered does not start shooting or scoring more.

So the best case for the feature is a 1% error reduction against a model that knows only last season's rate. The production model knows much more (rolling in-season rates, ice time, opponent), which is the test in section 5.

---

## 5. Walk-forward on production probabilities (2026-27)

Method. Test blocks are Nov 8–21, Nov 22–Dec 5, Dec 6–14 and Dec 15–22. For each block, tercile cuts of the index and any correction are learned only on rows dated before the block. One leg per player-game per class. A leg's "claim" is the production probability that it wins; "gap" is hit rate minus claim. Two corrected probabilities are compared: `a1` adds the training-window overall gap, `a2` adds the training-window gap of the leg's tercile. If the index carried information, `a2` would have a lower Brier score than `a1`.

### 5.1 Counts: actual over predicted

9,292 player-games with at least five prior games.

| Index tercile | n | Mean index | Shots: actual / production | Ratio | Points: actual / production | Ratio |
|---|---:|---:|---|---:|---|---:|
| Low | 3,010 | −0.120 | 1.227 / 1.190 | 1.031 ± 0.017 | 0.326 / 0.321 | 1.014 ± 0.042 |
| Middle | 3,111 | +0.011 | 1.542 / 1.502 | 1.027 ± 0.016 | 0.504 / 0.440 | 1.146 ± 0.031 |
| High | 3,171 | +0.115 | 1.845 / 1.825 | 1.011 ± 0.020 | 0.583 / 0.563 | 1.035 ± 0.029 |

High minus low: shots −0.021 ± 0.026, points +0.021 ± 0.051. The block-by-block sign for shots flips (high-tercile ratio above the low-tercile ratio in two blocks, below in two). Production under-predicts points by about 7% overall, most in the middle tercile, which is a calibration matter unrelated to zone starts. Among star forwards (production points mean at least 0.75; n 1,020) the shots ratio is 0.966 / 1.020 / 0.909 and the points ratio 1.112 / 1.035 / 1.060: no ordering.

### 5.2 90%+ YES floors (shots on goal)

Highest rung with a production probability of at least 90%. 783 legs; overall claim 92.8%, hit 92.7%.

| Tercile | n | Claim | Hit | Gap |
|---|---:|---:|---:|---:|
| Low | 275 | 92.46% | 94.91% | +2.44 ± 1.41 |
| Middle | 246 | 92.64% | 91.06% | −1.59 ± 1.48 |
| High | 262 | 93.19% | 91.98% | −1.21 ± 1.22 |

| Block | n | Low-tercile gap | High-tercile gap |
|---|---:|---:|---:|
| Nov 8–21 | 299 | +1.9 | +0.5 |
| Nov 22–Dec 5 | 316 | +3.1 | −4.4 |
| Dec 6–14 | 123 | +2.7 | −0.9 |
| Dec 15–22 | 45 | +0.6 | +6.4 |

Brier: production 0.0670 ± 0.0081; `a1` 0.0672; `a2 − a1` = +0.0003 ± 0.0002 (worse).

The catalog files this feature under "90%+ Protected YES floor", expecting sheltered players to have safer floors. The data lean the other way: floors on low-index (defensively deployed) skaters beat their claim in four of four blocks, and floors on high-index skaters do not. The high-minus-low gap is −3.7 ± 1.9 points. It is not usable: the high-tercile gap changes sign across blocks, and a correction learned on earlier dates makes the Brier score worse. This agrees with CLA-068, where a zone-start tilt widened the floor set and those floors hit 92.1% against 93.1% predicted.

### 5.3 NO ceilings

Lowest rung with a production probability of at most 10%; the leg is NO on that rung.

| Class | Tercile | n | Claim | Hit | Gap |
|---|---|---:|---:|---:|---:|
| Shots NO | Low | 2,976 | 94.01% | 93.48% | −0.53 ± 0.37 |
| | Middle | 3,158 | 93.94% | 93.38% | −0.56 ± 0.43 |
| | High | 3,191 | 93.75% | 93.26% | −0.48 ± 0.48 |
| Points NO | Low | 3,023 | 96.45% | 96.26% | −0.19 ± 0.39 |
| | Middle | 3,183 | 95.83% | 94.88% | −0.95 ± 0.43 |
| | High | 3,254 | 95.38% | 94.96% | −0.42 ± 0.37 |

High minus low: shots +0.05 ± 0.61, points −0.23 ± 0.54. Brier: shots 0.0614 ± 0.0022, points 0.0439 ± 0.0023; `a2 − a1` = 0.0000 in both. Production ceilings run about half a point over-confident everywhere, with no dependence on the index.

### 5.4 Right tail (breakouts)

Lowest rung with a production probability between 3% and 25%, YES side.

| Class | Tercile | n | Claim | Hit | Gap |
|---|---|---:|---:|---:|---:|
| Shots | Low | 3,070 | 15.77% | 17.20% | +1.43 ± 0.57 |
| | Middle | 3,240 | 16.09% | 16.85% | +0.76 ± 0.67 |
| | High | 3,282 | 16.67% | 18.16% | +1.48 ± 0.78 |
| Points | Low | 3,070 | 13.41% | 13.39% | −0.02 ± 0.74 |
| | Middle | 3,240 | 12.49% | 14.01% | +1.52 ± 0.61 |
| | High | 3,282 | 12.98% | 13.50% | +0.51 ± 0.68 |

High minus low: shots +0.05 ± 0.97, points +0.53 ± 1.00. Brier `a2 − a1`: 0.0000 and +0.0001 ± 0.0001. A sheltered deployment does not flag breakouts that production misses.

### 5.5 Star points floors

Production almost never rates a points 1+ leg at 70% (seven legs in the test window), so the star-floor proxy is points 1+ with a production probability of at least 55%: 971 legs.

| Tercile | n | Claim | Hit | Gap |
|---|---:|---:|---:|---:|
| Low | 330 | 60.41% | 65.45% | +5.05 ± 2.49 |
| Middle | 309 | 61.34% | 63.11% | +1.77 ± 3.05 |
| High | 332 | 61.91% | 64.16% | +2.24 ± 3.01 |

High minus low: −2.8 ± 3.9. `a2 − a1` = +0.0031 ± 0.0015 (worse). Production under-claims these legs by about three points in every tercile; the index does not say where.

### 5.6 Variants

| Variant | Shots floors: low / middle / high gap | Shots NO: low / high | Points NO: low / high | Brier `a2 − a1` on floors |
|---|---|---|---|---:|
| All-strength index | +3.1 ± 1.3 / −2.5 ± 2.2 / −1.5 ± 1.5 | −0.6 / −0.4 | −0.5 / −0.7 | +0.0005 ± 0.0002 |
| Prior season only (CLA-068 proxy) | −0.4 ± 1.6 / +1.8 ± 1.3 / −1.4 ± 1.6 | −0.1 / −0.2 | −0.5 / −0.3 | +0.0008 ± 0.0003 |
| Centre faceoff share (n 315 floors) | +3.7 ± 2.3 / +0.5 ± 2.2 / +0.5 ± 1.9 | −0.8 / +0.2 | −0.3 / −0.6 | +0.0008 ± 0.0009 |
| Role change, twin minus prior (n 766) | +0.5 ± 1.5 / −0.7 ± 1.9 / −0.2 ± 1.3 | −0.7 / −0.6 | −0.1 / −0.7 | +0.0009 ± 0.0004 |
| Forwards only (n 681) | +2.4 ± 1.7 / −2.9 ± 1.7 / −1.9 ± 1.5 | — | — | +0.0002 ± 0.0003 |
| Production shots mean under 3.2 (n 617) | +2.5 ± 1.7 / −1.1 ± 1.7 / −2.0 ± 1.4 | — | — | +0.0007 ± 0.0004 |

No variant improves Brier. The role-change term, the one place a rolling-rate model could plausibly lag, is flat.

### 5.7 Continuous tilt

To check that terciles are not hiding a linear effect, the correction `a3 = claim + g0 + c · (index − mean)` was fitted by least squares on each training window and scored on the next block.

| Class | n | Fitted slope `c` by block | Brier `a3 − a1` | Log loss `a3 − a1` |
|---|---:|---|---:|---:|
| Shots floors 90%+ | 783 | +0.18, −0.07, −0.24, −0.26 | +0.00005 ± 0.00016 | −0.00001 ± 0.00134 |
| Shots NO 90%+ | 9,325 | +0.02, +0.01, +0.01, +0.02 | 0.00000 ± 0.00001 | +0.00002 ± 0.00005 |
| Points NO 90%+ | 9,460 | −0.05, −0.05, −0.04, −0.02 | +0.00002 ± 0.00002 | +0.00011 ± 0.00027 |
| Shots right tail | 9,592 | +0.02, −0.02, −0.02, −0.02 | +0.00002 ± 0.00002 | +0.00007 ± 0.00007 |
| Points right tail | 9,592 | +0.16, +0.11, +0.06, +0.05 | +0.00011 ± 0.00007 | +0.00024 ± 0.00027 |
| Star points 1+ at 55%+ | 971 | +0.83, +0.27, −0.05, −0.08 | +0.00297 ± 0.00124 | +0.00776 ± 0.00319 |

No class gains: every Brier change is zero or positive. The only slope with a stable sign is on points (high-index skaters reach points tails slightly more often than production says, in line with section 4), and it shrinks toward zero as the season's sample grows.

---

## 6. Real Kalshi legs

2,136 graded `KXNHLPTS` legs on 14 dates (Dec 3–21), all joined to the index. Tercile cuts (−0.033, +0.057) were learned on player-games before Dec 3. Legs with a quote 5c or wider are excluded (they overstate hit rates; CLA-125), leaving 2,041 NO and 41 YES legs.

### 6.1 NO legs at 90c or more

| Tercile | n | Mean ask | Hit | Gap to ask | Gap to production `cp` | Brier of the ask |
|---|---:|---:|---:|---:|---:|---:|
| Low | 129 | 92.73c | 89.15% | −3.58 ± 2.16 | −3.57 ± 2.16 | 0.0976 |
| Middle | 221 | 92.54c | 90.95% | −1.59 ± 2.22 | −1.71 ± 2.21 | 0.0822 |
| High | 247 | 92.29c | 93.52% | +1.23 ± 1.93 | +1.02 ± 1.92 | 0.0615 |

High minus low: +4.8 ± 2.9. Across all NO legs (n 2,041) the terciles read −3.1 ± 2.6, −1.4 ± 1.6, +1.8 ± 1.1, and a regression of (result − ask) on the index has slope +0.25 ± 0.09 with date clusters and ± 0.10 with team clusters.

In dollars, ignoring fees: a $100 stake on the average low-tercile leg (92.73c) returned $96.14 in expectation, a loss of $3.86; the same stake on the average high-tercile leg (92.29c) returned $101.33.

Read plainly, NO legs on defensively deployed forwards lost to the ask and NO legs on sheltered scorers beat it. That would be a tradeable ceiling veto if it held. It does not hold.

### 6.2 The effect is one week

| Dates | NO 90c+: low tercile (n, gap) | NO 90c+: high tercile | All NO: low tercile | All NO: high tercile |
|---|---|---|---|---|
| Dec 3–9 | 56, −8.7 | 129, +0.1 | 175, −9.2 | 502, +0.2 |
| Dec 10–15 | 48, −1.0 | 70, +2.2 | 104, +3.2 | 271, +1.1 |
| Dec 16–21 | 25, +3.0 | 48, +3.0 | 72, +2.6 | 194, +6.8 |

Day by day, the low tercile was below the ask on six of seven dates in Dec 3–9 and above it on five of seven dates afterwards. Treating Dec 3–9 as the training week and Dec 10–21 as the holdout:

| Holdout, Dec 10–21 | Low tercile | High tercile |
|---|---|---|
| All NO legs | +3.0 ± 2.5 (n 176) | +3.5 ± 1.6 (n 465) |
| NO at 90c+ | +0.3 ± 2.9 (n 73) | +2.5 ± 1.3 (n 118) |

The slope on the holdout is +0.13 ± 0.07 on seven dates. A $100 low-tercile leg in the holdout returned about $100.40, not $96.14.

### 6.3 Controls on the full sample

| Cut | Low tercile | High tercile |
|---|---|---|
| Forwards | −4.7 ± 3.4 (249) | +3.1 ± 1.3 (738) |
| Defencemen | +0.9 ± 2.9 (102) | −2.5 ± 2.0 (229) |
| NO on 1+ points | −2.3 ± 6.1 (91) | +3.2 ± 4.4 (85) |
| NO on 2+ points | −3.3 ± 2.5 (250) | +2.4 ± 1.3 (723) |
| NO on 3+ points | −3.9 ± 10.4 (10) | −1.7 ± 2.1 (159) |
| Production points mean under 0.45 | −4.6 ± 3.6 (167) | +3.3 ± 2.8 (198) |
| Production points mean 0.45–0.70 | −3.1 ± 4.2 (139) | +3.7 ± 1.9 (342) |
| Production points mean 0.70+ | +2.8 ± 5.5 (45) | −0.5 ± 1.9 (427) |
| Opponent allows few shots | −4.1 ± 2.8 (102) | +3.9 ± 1.8 (342) |
| Opponent allows many shots | −4.1 ± 2.6 (151) | −0.7 ± 2.5 (387) |

The pattern is confined to forwards with a production points mean under 0.70 and reverses for defencemen. It is not a team artefact (104 low-tercile players; the misses are spread over more than eight teams with no team above five). It is the same Dec 3–13 episode that CLA-120 (opponent expected goals against) and CLA-150 (opponent block rate) each found and each saw fade: a week in which NO legs on depth forwards lost. Three different features have now "explained" that week, which is the mark of one bad stretch, not of three signals.

### 6.4 YES legs (Protected floors)

41 real YES legs with a tight quote, all points 1+: none in the low tercile, 11 in the middle (ask 78.6c, hit 90.9%, +12.3 ± 9.5) and 30 in the high (ask 74.2c, hit 80.0%, +5.8 ± 5.4). Our YES legs are already placed on sheltered scorers, so the index cannot rank them, and there is no real-leg evidence either way. *PROT remains mandatory on every one of them.

---

## 7. Dabble 16-leg accuracy

451 real NHL legs (assists 143, shots on goal 149, points 121, goals 35, saves 3; 356 "less", 95 "more"). 359 skater legs dated Nov 8 or later are graded and joined, on 25 dates; they hit 71.0%. Cuts (−0.036, +0.054) were learned before Nov 8.

| Side | Tercile | n | Hit | Gap to model probability | Gap to Dabble-implied probability |
|---|---|---:|---:|---:|---:|
| Less | Low | 55 | 72.7% | −3.3 ± 8.2 | 0.0 ± 8.4 |
| | Middle | 108 | 76.9% | +1.7 ± 4.6 | +2.4 ± 4.5 |
| | High | 116 | 69.0% | −3.1 ± 4.5 | −1.6 ± 4.4 |
| More | Low | 5 | 40.0% | — | — |
| | Middle | 19 | 63.2% | +4.4 ± 7.3 | +1.7 ± 7.2 |
| | High | 56 | 67.9% | +8.2 ± 4.3 | +6.6 ± 4.6 |

"Less" legs show no ordering. "More" legs on high-index skaters beat the model by 8.2 ± 4.3 points, but 56 of the 80 "more" legs are already in that tercile and only five sit in the low one, so there is no contrast to act on. Restricting to legs that were in a 16-leg slip (354) gives 70.2% / 74.8% / 68.2%.

For scale: at 71% per leg a 16-leg slip clears with probability 0.71¹⁶ = 0.4%, and at 75% with 1.0%. A feature would need to move the leg hit rate by several points to matter, and this one moves it by nothing measurable.

---

## 8. Tail totals and spread boosters (game level)

515 games have both teams with five prior games; 324 fall in the test window.

### 8.1 Are the team features real?

| Check | r |
|---|---:|
| As-of zone-share difference vs the game's realised share | 0.166 |
| As-of end-zone faceoff volume vs the game's realised count | 0.120 |
| As-of end-zone volume vs final total | 0.035 |
| Realised end-zone count vs final total | −0.144 |
| As-of zone-share difference vs home margin | 0.241 |
| Realised zone share vs home margin | −0.035 |

Team zone share barely carries from game to game, and the realised share is unrelated to the margin because trailing teams earn offensive-zone faceoffs late. The as-of difference predicts margin only because it proxies for team strength (r = 0.44 with the as-of goal-differential gap).

### 8.2 Tail totals

Walk-forward terciles of end-zone faceoff volume:

| Tercile | n | Mean total | NO Over 8.5 | NO Over 9.5 | NO Over 10.5 | NO Under 3.5 | NO Under 4.5 |
|---|---:|---:|---:|---:|---:|---:|---:|
| Low | 105 | 5.90 | 85.7% | 95.2% | 97.1% | 82.9% | 74.3% |
| Middle | 147 | 6.44 | 83.0% | 88.4% | 89.8% | 88.4% | 83.0% |
| High | 72 | 6.60 | 77.8% | 90.3% | 93.1% | 91.7% | 83.3% |

Brier, tercile rate against plain base rate (both learned on earlier games): NO Over 9.5 0.0824 vs 0.0823; NO Over 8.5 0.1443 vs 0.1439; NO Under 3.5 0.1125 vs 0.1114. The tercile version is worse each time. The 95.2% cell is not monotone and does not survive. Terciles of the absolute zone-share difference are equally flat (NO Over 9.5: 92.0% / 90.5% / 89.6%). On the 139 games with a DraftKings close, end-zone volume correlates −0.09 with the closing total and +0.15 with the total's miss, well inside noise for that sample.

### 8.3 Spread boosters

Cuts on the zone-share difference (−0.046, +0.017) were fixed on games before Nov 8.

| Home side's zone-share edge | n | Home wins | Home loses by 3+ | Home wins by 3+ |
|---|---:|---:|---:|---:|
| Low (away side has the edge) | 46 | 41.3% | 32.6% | 13.0% |
| Middle | 167 | 40.7% | 24.0% | 18.0% |
| High | 111 | 62.2% | 8.1% | 24.3% |

The high tercile beat the low one in four of four blocks (home loses by 3+: 3% / 9% / 5% / 15% against 38% / 27% / 43% / 27%). A "home +2.5" leg in the high tercile would have hit 91.9% (102 of 111). This is the only result in the brief that looks like a booster, so it was checked against the market.

| Control | Result |
|---|---|
| As-of goal-differential gap | Partial r with margin stays at 0.18 (n 515). In the two lower goal-differential terciles the high-edge cell has far fewer 3+ losses than the low-edge cell (0% of 9 and 7.0% of 43, against 30.8% of 26 and 37.5% of 16); in the top tercile it is level with the middle cell (10.2% of 59 against 9.1% of 44) |
| Kalshi moneyline mid, 435 games | The moneyline correlates 0.60 with the zone-share edge. Adding the edge to the moneyline: home win +0.72 ± 0.59, home loses by 3+ −0.63 ± 0.46, margin +4.1 ± 3.0 (coefficients per unit of edge; none reaches two standard errors) |
| Same, by tercile in the test window | High tercile: moneyline 60.2%, home won 62.2% (+2.0 ± 4.7); lost by 3+ 8.1% against 12.9% expected from the moneyline (−4.8 ± 3.2). Low tercile: 32.6% against 25.8% (+6.8 ± 6.5) |
| DraftKings close, 139 games | r = 0.50 with the closing home probability; r = 0.14 with the result's miss |
| Symmetric version | The side with an edge of 0.06 or more, home or away, lost by 3+ in 11.9% of 42 games against 16.0% of 282 others |

The market already prices most of it. What is left, about five points on a 3+ loss, is 1.5 standard errors on 111 games, and no price history for a ±2.5 line is on disk to score it against. It stays a shadow watch item (section 11). It is also a team-strength reading, not a deployment reading, so it would not be independent of the moneyline-based boosters we already run.

---

## 9. What this means for each pipeline

- **Protected star floors.** No change. The index does not rank the YES legs we place, and on production floors it points the wrong way. *PROT stays on every YES player prop.
- **NO ceilings.** No veto. Production ceilings are flat across the index; the real-leg gap was one week. If a ceiling rung is at its exposure cap, switch to another player as the standing rule says. Do not use this index to choose that player.
- **Right-tail breakouts.** No tilt. Sheltered deployment does not mark breakouts production misses.
- **Tail-total and spread boosters.** No new booster. The home-edge reading goes to shadow only.
- **Dabble 16-leg.** No change to leg selection or to the slip size of 16.
- **Combo multiplier efficiency.** With no per-leg probability change there is nothing to re-price. A flagged NO leg is not a reason to accept a worse multiplier or to drop a leg.
- **Pre-bet audit and post-mortem.** Log the index and its tercile on every NHL skater leg. It costs one pass over play-by-play we already hold, and it lets a post-mortem group busts by deployment. On the Dec 3–9 losses that grouping is informative (175 low-tercile NO legs ran 9.2 points under the ask); it would have stopped three briefs from each crediting a different feature for the same week.
- **Capture jobs.** Do not build the NHL Edge zone-time capture or a shift-chart scraper for this purpose. The season-level test used exact vendor numbers and still found a 1% gain, so a cleaner in-season measurement would not change the verdict.

---

## 10. Shadow specification

### 10.1 Thresholds

| Item | Value | Learned on |
|---|---|---|
| Event window | 40 seconds after a five-on-five faceoff, before the next faceoff | Validation against MoneyPuck (section 3.2) |
| Shrinkage K | 30 counts | Tune window, Oct 15–Nov 7 |
| Prior-season minimum | 40 offensive plus defensive zone starts | Fixed |
| Index tercile cuts | −0.033, +0.057 | Player-games before Dec 3; refit monthly on strictly earlier dates |
| Team edge cuts | −0.046, +0.017 | Games before Nov 8 |
| Minimum team games | 5 | Fixed |

### 10.2 Pseudocode

```
state = {}                                   # per skater: O, D, N counts
for game in games_before(slate_date):        # strictly earlier dates only
    cur = None
    for play in game.plays (shootout dropped):
        if play is a faceoff:
            zone_home = play.zoneCode if winner is home else flip(play.zoneCode)
            cur = (time, zone_home, situationCode == "1551"); seen = {}
        if cur and cur.five_on_five and play.time − cur.time <= 40:
            for skater named in play, not yet in seen:
                zone = zone_home if skater is home else flip(zone_home)
                state[skater][zone] += 1; seen.add(skater)

for skater on slate:
    n = O + D
    rel_twin  = O/n − slate_position_mean_twin        (0 if n == 0)
    rel_prior = prior_share − slate_position_mean_prior   (0 if under 40 prior starts)
    ozs_idx   = n/(n+30) * rel_twin + 30/(n+30) * rel_prior
    tercile   = 0 if ozs_idx < −0.033 else 1 if ozs_idx < 0.057 else 2
    write shadow row                      # never read by the placer or the gate
```

A Python version with a `--selftest` is in `CLA-157_scripts/cla157_ozs_shadow.py`. It also sums team faceoff counts and writes the team fields below. It was not executed in this runner; run the self-test before any other use.

### 10.3 Shadow-output schema

One JSON line per skater per slate, written before the first puck drop to a shadow directory (suggested `research/shadow/nhl_ozs/YYYY-MM-DD.jsonl`).

| Field | Type | Meaning |
|---|---|---|
| `schema` | string | `cla157_ozs_shadow_v1` |
| `asof` | ISO time | Build time; must precede the game start |
| `game_id`, `player_id`, `team`, `opp` | | League ids and codes (`LAK`, `NJD`, `SJS`, `TBL`, `UTA`) |
| `pos_group` | `F` / `D` | |
| `twin_oz`, `twin_dz`, `twin_nz`, `n_twin` | int | As-of counts; `n_twin` = offensive + defensive |
| `rel_twin`, `rel_prior` | float / null | Shares relative to the position mean |
| `ozs_idx`, `ozs_tercile`, `cuts` | float, 0–2, pair | Index, tercile, the cuts in force |
| `team_oz_share`, `opp_oz_share`, `team_edge` | float / null | Section 3.4; null under five games |
| `flag_low_ozs_points_no_watch` | bool | Forward, tercile 0 (watch S1) |
| `flag_low_ozs_sog_floor_note` | bool | Tercile 0 (watch S2) |
| `flag_home_edge_watch` | bool | Home side, `team_edge` ≥ +0.017 (watch S3) |
| `shadow_only` | true | Constant; a consumer that sees it must not gate on the row |
| `graded` | object / null | Filled after settlement: leg ticker, side, ask, bid, result, realised twin counts |

---

## 11. Promotion criteria

Nothing is promoted now. Three readings are logged, each with a stated hypothesis and a kill rule. All counts are of new legs or games after Dec 22, 2026.

| Watch | Hypothesis | Evidence so far | Promote only if all hold | Kill if |
|---|---|---|---|---|
| S1 `low_ozs_points_no_watch` | Kalshi points NO at 90c+, quote under 5c wide, on a low-tercile forward, under-hits the ask by 2 points or more | −3.6 ± 2.2 (n 129); +0.3 ± 2.9 on the Dec 10–21 holdout | 400 flagged legs on 30 dates; gap ≤ −2.0 with date-clustered z ≤ −2.5; negative in 3 of 4 consecutive date blocks; survives the cuts in section 6.3; Brier of (ask + correction) below Brier of the ask with paired z ≤ −2 | Gap is zero or positive after the first 200 flagged legs |
| S2 `low_ozs_sog_floor_note` | Production 90%+ shots floors on low-tercile skaters beat their claim by 2 points | +2.4 ± 1.4 (n 275), four of four blocks; model-relative only | A priced shots market exists (Kalshi or 300 Dabble shots legs); gap to the price ≥ +2.0 with z ≥ 2.5; a correction learned on earlier dates lowers Brier | No priced market by the end of the 2026-27 regular season, or the gap to price is under +1 on 300 legs |
| S3 `home_edge_watch` | A home side with a top-tercile zone-share edge loses by 3 or more less often than its moneyline implies | 8.1% against 12.9% expected (−4.8 ± 3.2, n 111) | 250 flagged games with a recorded Kalshi price for the home +2.5 leg; hit rate above that price by 3 points with z ≥ 2.5; holds in 3 of 4 blocks; holds with the moneyline as a regressor at z ≥ 2 | Residual to the moneyline is inside ±2 points after 150 flagged games |

At 400 legs and a 92% hit rate one standard error is about 1.4 points, so S1 needs a true gap near 3.5 points to pass. If it passes, the action would be a ceiling veto on the flagged player with a switch to a different player, never a move to a tighter rung, and every stake stays in dollars under the existing sizing rule.

---

## 12. Limits

- One season of leg-level data: 600 games, 50 production slates, 14 dates of real Kalshi legs, 25 dates of Dabble legs. The season-level test covers three seasons but is annual.
- The twin samples on-ice players through events. It matches the vendor at 0.81–0.88 and reads high for defencemen, which the position-relative index removes. It is not a shift chart.
- The MoneyPuck 2026-27 file is a single snapshot. It was used to validate the twin and as the target season in section 4, never as a feature in a leg test.
- Shots-on-goal results are relative to the production model because no Kalshi shots market is on disk.
- The DraftKings "close" for NHL is the last pre-game ESPN snapshot for most games.
- The market-control regressions in section 8.3 use classical standard errors on game-level rows.
- All arithmetic ran in `jq`. The Python prototype is unexecuted.

---

## Appendix A. Reproduction

`CLA-157_scripts/README.md` holds the file table, the three build programs in full (`zs_games.jsonl`, `zs_feat.jsonl`, `zs_idx.jsonl`), the shared walk-forward functions and the leg-class definitions. Result files map to sections as follows.

| Section | File |
|---|---|
| 3.2, 3.3 | `res_V1b_twin_by_pos.json`, `res_V2_mp_persistence.json`, `res_V3_asof_validity.json` (the window-by-window pass was printed only) |
| 4 | `res_S1_season_partial.json`, `res_S2_season_oos.json` |
| 5.1 | `res_C1_count_ratio.json` |
| 5.2–5.4 | `res_L1_legs.json` |
| 5.5, 5.6 | `res_L2_variants.json` |
| 5.7 | `res_L3_linear_tilt.json` |
| 6 | `res_K1_kalshi.json`, `res_K2_kalshi_robust.json` |
| 7 | `res_D1_dabble.json` |
| 8 | `res_G1_totals_margins.json`, `res_G2_market_control.json`, `res_G3_margin_control.json`, `res_G4_kalshi_ml_control.json` |

Reusable extracts for later briefs: `zs_games.jsonl` (per-game faceoff zones and per-skater twin counts), `zs_idx.jsonl` (as-of index for all 21,600 skater-games), `mp_all.jsonl` (four seasons of MoneyPuck zone starts and rates), `gm157.jsonl` (game table with as-of team zone features) and `ksp.jsonl` (Kalshi moneyline mid by game id).
