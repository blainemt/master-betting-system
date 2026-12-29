# CLA-111 — Dabble sharp-anchor probability engine prototype

**Author:** Claude Architect (Worker 2) · **Date:** Dec 26, 2026 (PT) · **Status:** research prototype. Nothing was placed, no production file was edited, no SQLite database was opened.

**How the numbers were produced.** Python and DuckDB were refused in this runner, so every measurement was computed with inline `jq` on JSON and CSV files. The Python prototype beside this report has not been executed; its self-test checks against values from the `jq` runs. The Odds API parquet history could not be opened, so the historical sharp-book backfill is specified but not run.

**Labels.** [M] measured here from files. [C] computed from stated inputs. [Q] quoted from another repo document. [P] proposed value, not tested.

**Scope and standing rules.** Six core sports only (NBA, NFL, NHL, NCAAB, NCAAF, MLB); the prototype raises an error on any other sport. A Dabble slip is exactly 16 legs; the slip function refuses any other count. When a leg is at its exposure cap the selector takes a different player and never a tighter rung of the same player. Legs are ranked on hit probability and calibration, not on quoted payout. Stakes and payouts are in dollars. No Kalshi ticket is built here; Protected Picks stays on for every Kalshi parlay and `*PROT` stays mandatory on every YES player prop.

---

## 0. Findings

1. **The engine is a four-tier probability with one rule per tier.** Book consensus when one exists, else Dabble's own no-vig price, else the model with its log-odds shrunk by about half, else nothing usable. On 962 graded Dabble legs scored walk-forward it averaged 64.6% against a 66.2% hit rate, Brier 0.2146. The probability the builders claimed on the same legs averaged 67.9% against 66.0%, Brier 0.2172 (893 legs). The Brier difference is −0.0030 ± 0.0034, so the gain is in calibration, not in ranking [M].
2. **The market price needs no shrinkage.** Refitting the anchor on earlier legs made it worse out of sample: Brier 0.1977 as is, 0.1984 with a shrunk refit, 0.2008 with a raw refit (561 test legs, 27 dates) [M]. The 12-row ledger agrees: shrinking the anchor halfway to 50% is rejected (2.7 log-likelihood units below the best fit), and the best fit is not distinguishable from no change [M].
3. **The model's blend weight is zero.** The fitted weight on the model's disagreement was negative in 18 of 18 walk-forward refits; clipped to the allowed range of 0 to 0.15 it is 0 every time [M]. This reproduces CLA-088 on an independent pass.
4. **A model-only leg is a 60% leg whatever the model says.** The raw model claimed 67.6% on 302 model-only legs that hit 60.3%. The fitted map is `logit(p) = 0.09 + 0.55 × logit(model)`, which brings the average to 60.7%. The shrunk number still does not rank legs: its 0.60–0.65 band hit 55.9% and its 0.55–0.60 band hit 64.8% [M]. Model-only legs stay ineligible for a slip.
5. **Independent-leg arithmetic understates how much slips vary.** On 54 fully graded 16-leg slips the actual spread of hits was 1.58 times the predicted variance; 14 slips reached 13+ hits against 9.0 expected [M]. A shared slip factor fixes the spread (ratio 1.05, 11.3 expected). The whole effect comes from model-priced slips (ratio 2.15); for market-anchored slips independence scores the same as the factor model [M].
6. **Market-anchored slips beat their own forecast by 0.64 legs** (11.12 hits against 10.47 expected, ± 0.36, 34 slips). Anchored legs hit 2.6 ± 2.0 points above the anchor overall and 3.9 ± 1.6 points above it at 0.80 and higher (99 legs) [M]. That is suggestive, not established; the engine does not add it back.
7. **The ledger is 12 entries on 10 distinct slips: $22.23 staked, $4.82 returned by its own estimate** ($3.92 when all rows use one payout convention; no settled app amount is on disk). Its `misses` column stops counting when a slip dies (entry `01a25817` shows 7; the box scores say 9), so it must be scored as "7 or more". The engine expected 75.8 misses over the 12 entries against 64 recorded [M].
8. **A sharp-book consensus could not be tested against outcomes.** Only 143 graded legs carry any book price, all from Nov 10–14. What could be measured: on one NBA event nine books agreed to within 1.1 points (standard deviation) after de-vig, the two sharp-set books sat 0.7 points from the majors, prop hold was 6.0–7.5%, and the choice of de-vig method moves a 0.60–0.70 favourite by 1.5 points [M]. On the Dec 26 dry-run slip, 9 of 10 "sharp-anchored" legs rested on one or two books [M].
9. **16/16 is a tail the data cannot check.** The 54 slips produced no 16/16 against 0.57–0.76 expected. In dollars the engine's expected return on the 12 ledger entries is $25.62, of which $17.69 is the 16/16 tier; excluding that tier it is $7.94 against $3.92 on the same payout convention ($4.82 as the ledger records it) [C].

**What to do next, in order:** (a) run the prototype self-test; (b) backfill book consensus onto the 503 Dabble-anchored graded legs from the parquet history and rerun the walk-forward, which answers "is the sharp anchor better than Dabble's own price" without waiting weeks; (c) run the engine in shadow on every built slip with the schema in section 9; (d) promote against section 10.

---

## 1. Evidence base

| Source | Used for | Label |
|---|---|---|
| `research/claude_architect/reports/CLA-088_scripts/legs_u.jsonl` (1,089 unique slip legs, 962 graded in core sports) | Leg-level walk-forward | M |
| `…/CLA-088_scripts/legs_all.jsonl` (1,425 slip-leg rows) | Slip membership: 78 slips of exactly 16 rows, 54 fully graded | M |
| `research/dabble_tracking/results_ledger.csv` (12 entries, Dec 8–11) | Slip outcomes and dollars | M |
| `research/live_tracker/dabble_entries.json` | Entry-to-slip mapping for the ledger | M |
| `research/dabble_tracking/slips/2026-12-08_dabble{A,B}_1350.json` | Legs of the two ledger slips missing from the leg table | M |
| `data/odds_api_historical/_probes/probe_nba_event.json`, `_probes/probes/{nhl,nfl}_event.json` | Book hold, cross-book dispersion, de-vig comparison, market keys | M |
| `data/odds_api_historical/manifest.json`, parquet footers under `event_odds/` | Coverage counts and column names only | M |
| `research/dabble_tracking/backtest_gb151/dryrun_v21_snapshot1510.json` | Forward example with live book matches | M |
| `research/dabble_tracking/build_dabble16_v2.py` (1,335 lines, commit `d56fdf33e`, 6:48 PM PT Dec 26; unchanged at 8:57 PM) | How v2.1 forms its consensus | Q |
| CLA-088, CLA-089 reports | Anchor ladder, prior walk-forward, rare-event work | Q |

**Leg table.** 962 graded unique legs, Oct 21 to Dec 25, 39 dates: NBA 476, NHL 446, NFL 40. No graded Dabble leg exists for NCAAB, NCAAF or MLB, so those three sports are defined in the engine and untested.

**Tier of each leg, by what was recorded when the slip was built [M].**

| Tier | Meaning | Legs | Dates | Hit rate | Mean of its input |
|---|---|---:|---:|---:|---:|
| S | A book or Pinnacle no-vig price was stored in the slip | 143 | 5 (Nov 10–14) | 67.1% | 66.7% |
| D | Dabble two-sided no-vig only | 503 | 25 | 69.6% | 66.4% |
| M | Model probability only | 302 | 12 | 60.3% | 67.6% |
| N | Neither | 14 | 3 | 64.3% | — |

**Limits that shape everything below.**

- The table holds only legs a builder chose. It says nothing about legs left on the board.
- Tier S is five consecutive dates with unknown books and unknown quote age. It cannot support a claim about sharp books.
- Slips built on the same date share legs, so slip-level errors are clustered by date throughout.
- `results_ledger.csv` has 12 rows. A fit on it can estimate one number, weakly. The leg-level fits carry the weight; the ledger is used as a cross-check (section 6).

---

## 2. The engine

### 2.1 Inputs per candidate leg (exact definitions)

| Field | Definition |
|---|---|
| `book_rows` | Odds API event-odds rows for the leg's player, market and exact Dabble line: `bookmaker`, Over and Under `price`, `market_last_update`. Main and `_alternate` markets kept apart |
| `fair_prop_b` | Per book: `io / (io + iu)` with `io = 1/decimal(selected side)`, `iu = 1/decimal(other side)` |
| `fair_power_b` | Per book: `io^k`, with `k` solving `io^k + iu^k = 1` |
| `hold_b` | `io + iu − 1` |
| `age_b` | Scoring time minus `market_last_update`, seconds |
| `sharp_p` | Median of `fair_prop_b` over the books the ladder selects (section 2.2) |
| `book_range` | Max minus min of `fair_prop_b` over all fresh books at the line |
| `dabble_novig_p` | `(1/dec_sel) / (1/dec_sel + 1/dec_opp)` from the Dabble feed, with `price_updated` age |
| `model_p` | Production pmf probability for the leg (`data/predictions/<sport>_<date>.json`), null if the market has no model |
| `model_gap` | `logit(model_p) − logit(anchor)` |
| `cell_rate` | Hit rate of earlier graded legs in the same league, stat and side, with 10 pseudo-legs at the overall earlier hit rate |

`logit` clips its argument to 0.01–0.99.

### 2.2 Anchor ladder

The ladder is CLA-088 section 6.2 (T1 Pinnacle present, T2 sharp-set book plus another, T3 three majors, T3b translated line, T4 Dabble no-vig, T5 none). This report keeps it and adds four things from measurement:

| Addition | Value | Basis |
|---|---|---|
| Thin-consensus flag | `THIN_CONSENSUS` when fewer than 3 fresh books sit at the exact line | 9 of 10 book-matched legs on the Dec 26 dry-run had one or two books [M] |
| Dispersion flag | `ANCHOR_DISPERSED` when `book_range > 0.06` | 3 of 58 keys exceeded 6 points and none exceeded 8 on the NBA probe [M] |
| De-vig recorded twice | `sharp_p` (proportional, used) and `sharp_p_power` (logged) | Section 3.3 |
| Book quote age | Reject a book row older than 20 minutes | v2.1 reads no `last_update` field at all (no match for it in the file) [M] |

Engine tier codes: **S** = T1–T3b, **D** = T4, **M** = no anchor but a model, **N** = neither.

### 2.3 Leg probability

```
if sharp_p is not None:        anchor, tier = sharp_p, "S"
elif dabble_novig_p is not None: anchor, tier = dabble_novig_p, "D"

if anchor is not None:
    p = anchor                                    # identity calibrator
    if w > 0 and model_p is not None:             # w = 0 at launch
        p = sigmoid(logit(anchor) + min(w, 0.15) * model_gap)
        p = min(anchor + 0.02, max(anchor - 0.05, p))
elif model_p is not None:
    p, tier = sigmoid(alpha_m + beta_m * logit(model_p)), "M"
else:
    p, tier = cell_rate, "N"
```

| Parameter | Launch value | How it is refitted |
|---|---|---|
| `w` (model weight on anchored legs) | 0 [M] | One-parameter logistic on earlier legs with both; clipped to 0–0.15; raised only under gate G5 |
| `alpha_m, beta_m` (model-only map) | 0.092, 0.549 [M: Dec 25 refit, 700 earlier legs with a model] | Two-parameter logistic of outcome on `logit(model_p)` over every earlier graded leg with a model; shrunk toward (0, 0.5) by `n / (n + 150)` |
| Anchor calibrator | Identity [M] | A refit `logit(p') = a + b·logit(anchor)`, shrunk to identity by `n / (n + 300)`, is computed and logged as `p_anchor_refit_shadow`; it does not move `p` |
| Upward and downward bounds on a blended leg | +2 / −5 points [P, CLA-088] | — |

Eligibility for a slip: tier S or D only. Tier M and N legs are scored for the record and never selected.

### 2.4 Slip probability (exactly 16 legs)

One shared factor per slip, `u ~ N(0, 1)`:

```
logit(p_i | u) = theta_i + tau_i * u          theta_i solved so that E_u[p_i | u] = p_i
pmf(hits)      = sum over 7 Gauss-Hermite nodes of weight_k * PoissonBinomial({p_i | u_k})
```

| Tier of the leg | `tau` | Implied correlation between two such legs at p = 0.65 [C] | Measured cross-game residual correlation [M] |
|---|---:|---:|---:|
| S, D | 0.25 | 0.014 | +0.015 ± 0.014 (7,447 pairs, 28 dates) |
| M, N | 0.55 | 0.061 | +0.063 ± 0.017 (5,915 pairs, 11 dates) |

Outputs per slip: expected hits, standard deviation, P(16/16), P(15+), P(14+), P(13+), P(12+), P(9 or fewer). Both the independent and the factor version are written.

What the factor is: for model-priced legs it is a shared miscalibration, the nights when the model's lean was wrong across the slate (same-side pairs +0.080 ± 0.021, opposite-side pairs about zero) [M]. For anchored legs it is small and not distinguishable from zero. It is not same-game dependence; that is separate (section 5.4).

---

## 3. Sharp-book consensus: what the files allow

### 3.1 What exists

- `data/odds_api_historical/event_odds/sport=<s>/kind=<close|close_alts|open>/<event>.parquet`. Columns read from a file footer: `sport, phase, kind, snapshot_ts, requested_date, event_id, commence_time, home_team, away_team, bookmaker, book_last_update, market, market_last_update, outcome, player, point, price` [M]. File counts: NBA close 85, NHL close 76, NBA close-with-alternates 3,039, NHL 3,340 [M]. The manifest reports 23.5 million rows and a harvester still running at 5:40 PM PT [M]. The one footer inspected has a snapshot 4.4 minutes before tip [M].
- The files are compressed parquet. This runner had no tool that opens them, so no price was read from them.
- Three raw API probes are plain JSON and were read. Prices there are American odds.
- Market keys seen in the probes [M]: NBA `player_points, player_rebounds, player_assists, player_threes`; NHL `player_points, player_assists, player_goals, player_shots_on_goal, player_shots_on_goal_alternate`; NFL `player_pass_yds, player_rush_yds, player_reception_yds, player_receptions, player_pass_tds, player_anytime_td` plus three `_alternate` yardage markets. A parquet footer also shows `player_threes_alternate`. Keys for combination stats and double-double were not seen and are unverified.
- No probe contains a Pinnacle row (books: FanDuel, DraftKings, BetMGM, Caesars, BetRivers, Fanatics, Bovada, BetOnline, Circa) [M]. The live builder requests `regions=us,eu,us2` (line 383), which should include it; whether the parquet does is unknown.

### 3.2 One event, nine books [M]

NBA, Oklahoma City at Atlanta, snapshot 9.4 minutes before tip, 461 two-sided main-line prop rows.

| Measure | Value |
|---|---:|
| Hold by book | FanDuel 6.05%, Circa 6.32% (13 rows), BetOnline 6.41%, DraftKings 6.55%, Bovada 6.67%, Fanatics 7.14%, BetMGM 7.15%, Caesars 7.23%, BetRivers 7.54% |
| Player-market-line keys quoted by 3+ books | 58 |
| Standard deviation across books of the de-vigged Over probability | mean 1.13 points, 90th percentile 1.95 |
| Keys with a book range above 6 points / above 8 points | 3 / 0 |
| Sharp-set median (Circa, BetOnline) minus majors' median, 43 keys | mean absolute 0.69 points, 90th percentile 1.40, none above 4 |
| Newest quote per book | all within 2 minutes of the snapshot |

Reading: near tip, books agree with each other far more tightly than the model agrees with any of them (the model-versus-anchor gap in the leg table runs to 7+ points on 86 legs [Q, CLA-088]). On this one event a three-major median is within about a point of the sharp-set books, so T3 is a reasonable anchor when no sharp-set book quotes the line. One event is an illustration.

### 3.3 De-vig method [M]

| Favourite's proportional fair probability | Rows | Mean hold | Power minus proportional |
|---|---:|---:|---:|
| 0.50–0.60 | 337 | 6.8% | +0.34 points |
| 0.60–0.70 | 120 | 6.7% | +1.45 points (max 2.05) |
| 0.70–0.80 | 4 | 6.4% | +2.03 points |

The method matters by more than the cross-book spread once a leg is above 0.65. Which one is right cannot be settled here: no stored leg has both raw book prices and an outcome. The only related evidence is that Dabble-anchored and book-anchored legs at 0.80+ hit 91.9% against a mean anchor of 88.0% (99 legs, +3.9 ± 1.6 points), which leans toward the higher (power) number without being a test of it. Launch rule: score on proportional, log power, decide under gate G6.

Dabble's own feed carries no hold: across 563 graded legs with both decimals the summed implied probability averaged 0.998, and 4 legs were more than 1 point away from 1.00 [M]. "Dabble no-vig" is Dabble's raw implied probability, and the de-vig question does not arise for tier D.

### 3.4 Dabble against the books on a live slate [M]

Dec 26 dry-run of builder v2.1 (16 legs, 3:10 PM PT): 10 legs matched a book price. Books behind each of those 10: one book on 5 legs, two on 4, nine on 1. Book consensus minus Dabble no-vig: mean −0.2 points, mean absolute 3.0 points. Across the whole board the builder matched 800 of 1,163 sides and dropped 17 for a gap above 8 points.

A 3-point average gap between Dabble and a one-or-two-book "consensus" is well above the cross-book spread in 3.2 (books sat about 1 point apart). Either Dabble's price is the noisier one (CLA-088 found 78.8% of Dabble quotes on recent slips unchanged for 30+ minutes) or a single book is. The files cannot say which, and that is exactly what the backfill in section 8.2 would answer.

---

## 4. Leg-level walk-forward results

Every parameter used on a date was fitted on legs from earlier dates only. ± values are date-clustered standard errors.

### 4.1 Anchored legs: should the market price be shrunk?

561 test legs on 27 dates (a date is tested once 80 earlier anchored legs exist), hit rate 69.9% [M].

| Probability | Mean | Brier | Log loss | Brier minus anchor |
|---|---:|---:|---:|---:|
| Anchor as is | 67.6% | **0.1977** | **0.5762** | — |
| Anchor refit, shrunk to identity by n/(n+300) | 68.2% | 0.1984 | 0.5776 | +0.0007 ± 0.0006 |
| Anchor refit, raw | 69.2% | 0.2008 | 0.5859 | +0.0031 ± 0.0018 |

The fitted slope was above 1 on each of the nine refit dates inspected (1.86 on the first 115 legs, 1.13 on the last 593) with an intercept near zero (−0.006 at the end). In sample that says favourites were under-priced; out of sample acting on it lost. The calibrator stays at identity.

### 4.2 Anchored legs: does the model add anything?

370 test legs on 18 dates with both an anchor and a model, hit rate 66.5% [M].

| Probability | Brier | Brier minus anchor |
|---|---:|---:|
| Anchor as is | **0.2172** | — |
| Anchor plus fitted model weight, clipped to 0–0.15 | 0.2172 | 0 (the clip binds at 0 on every date) |
| Anchor plus fitted model weight, unclipped | 0.2190 | +0.0019 ± 0.0012 |
| Raw model | 0.2202 | +0.0030 ± 0.0025 |
| Shrunk model alone | 0.2231 | +0.0060 ± 0.0029 |

Fitted weight: negative on 18 of 18 dates, from −1.18 at the first tested date to −0.38 at the last. These rows match CLA-088 section 4.1 to the fourth decimal, from a separately written program.

### 4.3 Model-only legs: how far to shrink the model

| Sample | Probability | Mean | Hit rate | Residual | Brier |
|---|---|---:|---:|---:|---:|
| Tier M, 302 legs, 12 dates | Raw model | 67.6% | 60.3% | −7.3 ± 4.4 | 0.2477 |
| | Engine (shrunk map) | 60.7% | 60.3% | −0.5 ± 5.3 | 0.2441 |
| | Cell rate | 61.9% | 60.3% | | 0.2541 |
| Every leg with a model, 705 legs, 30 dates | Raw model | 66.4% | 63.1% | | 0.2318 |
| | Engine map | 60.3% | 63.1% | | 0.2319 |
| | Raw refit, no shrinkage to the prior | 61.3% | 63.1% | | 0.2384 |

Fitted slope on the model's log-odds by refit date: 0.30 (Nov 3, 243 legs), 0.48 (Nov 19), 0.67 (Dec 1–8), 0.56 (Dec 25, 700 legs) [M]. The model's stated edge over 50% should be roughly halved.

The shrunk map removes the 7-point overstatement on tier M. It does not improve accuracy measurably (Brier difference −0.0036 ± 0.0097), and it compresses every leg into 0.55–0.65 where the bands are out of order:

| Engine band, tier M | Legs | Mean | Hit rate |
|---|---:|---:|---:|
| 0.55–0.60 | 108 | 57.6% | 64.8% |
| 0.60–0.65 | 161 | 62.0% | 55.9% |
| 0.65–0.70 | 19 | 67.3% | 47.4% |

Raw-model bands on the same legs: 0.70–0.80 hit 53.3% (60 legs) and 0.80–0.90 hit 68.2% (22 legs). A model-only leg carries no usable ranking.

### 4.4 Whole engine against what the builders claimed

| | Legs | Mean | Hit rate | Brier | Log loss |
|---|---:|---:|---:|---:|---:|
| Engine | 962 | 64.6% | 66.2% | 0.2146 | 0.6149 |
| Builder claim (`p_est`, else raw model) | 893 | 67.9% | 66.0% | 0.2172 | 0.6215 |
| Engine on those 893 | 893 | | | 0.2142 | |

Difference on the 893: −0.0030 ± 0.0034. By month, engine against claim: October 0.2558 against 0.2662 (179 legs, the model era), November 0.1828 against 0.1826 (370), December 0.2263 against 0.2288 (344) [M].

Calibration by band [M]:

| Band | Engine legs | Engine mean | Engine hit | Claim legs | Claim mean | Claim hit |
|---|---:|---:|---:|---:|---:|---:|
| below 0.55 | 113 | 51.5% | 56.6% | 78 | 51.1% | 56.4% |
| 0.55–0.60 | 226 | 57.6% | 64.2% | 166 | 57.5% | 59.6% |
| 0.60–0.65 | 303 | 62.0% | 61.1% | 174 | 62.7% | 59.8% |
| 0.65–0.70 | 110 | 66.8% | 60.9% | 161 | 67.0% | 64.6% |
| 0.70–0.80 | 111 | 76.2% | 76.6% | 177 | 75.9% | 67.8% |
| 0.80–0.90 | 52 | 84.7% | 86.5% | 77 | 84.4% | 77.9% |
| 0.90+ | 47 | 91.6% | 97.9% | 60 | 91.8% | 96.7% |

The practical difference is at 0.70 and above. A builder claim of 0.70–0.90 hit 70.9% on 254 legs; an engine value in that range hit 79.8% on 163. The engine puts fewer legs there, and the ones it does put there belong.

### 4.5 Where the anchor itself may be off

| Slice of anchored legs | Legs | Dates | Hit minus anchor |
|---|---:|---:|---:|
| All | 646 | 30 | +2.6 ± 2.0 |
| Tier S | 143 | 5 | +0.4 ± 4.5 |
| Tier D, November | 160 | 13 | +1.4 ± 2.6 |
| Tier D, December | 343 | 12 | +4.0 ± 2.8 |
| Anchor 0.80+ | 99 | 11 | +3.9 ± 1.6 |
| Anchor below 0.70 | 442 | 19 | +2.9 ± 2.7 |
| NBA / NHL | 284 / 362 | | +3.1 ± 2.8 / +2.1 ± 2.7 |
| Less / More | 494 / 152 | | +2.0 ± 2.5 / +4.4 ± 4.0 |

Every slice is positive and only the 0.80+ slice is beyond two standard errors. The legs are builder-selected, so a positive residual can also be the builders' gates working (legs with the model far above the market were vetoed, and those are the legs that lose). The engine adds nothing back; gate G2 watches the residual in shadow.

---

## 5. Slip level: exactly-16-leg probabilities against outcomes

### 5.1 Sample

78 slip files have exactly 16 leg rows in the leg table. 54 have all 16 legs graded and are scored here (28 dates, 566 hits in 864 legs). The other 24: 9 with one ungraded leg, 5 with 2–3 ungraded, 4 with 4–12 ungraded, 6 with none graded. Of the 54, 34 are market-anchored (12 or more tier S or D legs) and 20 are model-priced (4 or fewer). No slip fell between.

Actual hits: 5 (2 slips), 6 (2), 7 (5), 8 (4), 9 (4), 10 (10), 11 (6), 12 (7), 13 (7), 14 (5), 15 (2), 16 (0).

### 5.2 Independent legs with engine probabilities [M]

| | All 54 | Anchored 34 | Model-priced 20 |
|---|---:|---:|---:|
| Mean hits, actual | 10.48 | 11.12 | 9.40 |
| Mean hits, expected | 10.17 | 10.47 | 9.66 |
| Actual minus expected | +0.31 ± 0.50 | +0.64 ± 0.36 | −0.26 ± 1.06 |
| Variance ratio (actual squared error / predicted variance) | 1.58 | 1.20 | 2.15 |
| Slips with 10+ hits (6 or fewer misses): actual / expected | 37 / 32.6 | 27 / 21.8 | 10 / 10.8 |
| 12+ hits | 21 / 15.3 | 16 / 11.8 | 5 / 3.6 |
| 13+ hits | 14 / 9.0 | 11 / 7.6 | 3 / 1.5 |
| 14+ hits | 7 / 4.7 | 5 / 4.3 | 2 / 0.4 |
| 15+ hits | 2 / 2.1 | 2 / 2.0 | 0 / 0.1 |
| 16 hits | 0 / 0.57 | 0 / 0.56 | 0 / 0.01 |

The mean is right. The spread is too narrow, and the gap is concentrated in model-priced slips: two of them reached 14 hits when 0.4 were expected, and three finished at 5–6.

### 5.3 Adding the slip factor [M]

Log score = sum over slips of the log probability assigned to the actual hit count (higher is better).

| Model | All 54 | Anchored 34 | Model-priced 20 | Variance ratio, all |
|---|---:|---:|---:|---:|
| Independent | −123.68 | −70.59 | −53.09 | 1.58 |
| One `tau` for every leg: 0.2 / 0.3 / 0.4 / 0.5 / 0.6 | −121.94 / −120.80 / **−120.26** / −120.50 / −121.45 | best −70.20 at 0.3 | best −49.14 at 0.6 | 1.04 at 0.4 |
| Engine (0.25 anchored legs, 0.55 model-only legs) | **−119.35** | −70.19 | −49.16 | 1.05 |

With the engine's factor: 13+ hits expected 11.3 (actual 14), 14+ 6.2 (7), 15+ 2.8 (2), 16/16 0.76 (0); the central 80% interval contained the outcome on 46 of 54 slips (44 independent).

The two `tau` values were read off the full sample, so those rows are in-sample. Walk-forward checks:

| Walk-forward rule | Slips scored | Factor | Independent | Gain |
|---|---:|---:|---:|---:|
| One `tau`, chosen on all earlier slips (10+ required) | 43 | −95.57 | −98.01 | +2.44 |
| `tau` by slip type, chosen on earlier slips of that type (8+ required, else 0.3) | 54 | −120.26 | −123.68 | +3.42 |
| Same, only slips where `tau` was actually fitted | 35 | −79.09 | −81.70 | +2.60 ± 2.36 |
| … anchored slips | 34 | −70.72 | −70.59 | −0.13 |
| … model-priced slips | 20 | −49.54 | −53.09 | +3.55 |

Reading: the factor is supported for model-priced slips and neutral for anchored slips. On the 24 December slips (23 anchored on Dabble no-vig, one model-priced), independence scored −49.96 against −50.20 with the factor (variance ratio 1.04 independent). The launch value of 0.25 for anchored legs is therefore a small allowance matched to the measured pair correlation, not a fitted improvement, and gate G4 decides whether it stays.

### 5.4 Same-game and same-player dependence [M]

Residual correlation between two legs on the same date, engine probabilities:

| Pair | NBA | NHL |
|---|---:|---:|
| Same team, same side | +0.07 ± 0.06 (354) | +0.11 ± 0.08 (139) |
| Same team, opposite sides | +0.01 ± 0.07 (158) | −0.30 ± 0.08 (64) |
| Opposing teams, same side | −0.01 ± 0.02 (1,075) | +0.13 ± 0.05 (365) |
| Opposing teams, opposite sides | −0.06 ± 0.04 (357) | −0.11 ± 0.06 (201) |
| Same player, two legs (both leagues) | +0.40 ± 0.12 (63) | |

NHL legs in one game move with the game's scoring level whichever team they are on. A slip of mostly Less legs stacked in a few NHL games is more all-or-nothing than the slip factor alone implies. The prototype does not model this yet; the extension is a per-game factor with loading +1 for More and −1 for Less in NHL games [P]. Until then the slip row carries `max_legs_one_game` and `n_nhl_same_side_pairs` so the effect can be measured in shadow. One leg per player stays a hard rule.

### 5.5 Against the builders' own slip numbers

49 of the 54 slips have a claimed probability on every leg. Same slips, log score [M]:

| | All 49 | Anchored 32 | Model-priced 17 |
|---|---:|---:|---:|
| Builder claim, independent (what the slip files printed) | −109.55 | −63.66 | −45.89 |
| Engine, independent | −110.58 | −63.33 | −47.25 |
| Engine with factor | **−106.41** | | |

On model-priced slips the builder's claim expected 10.49 hits and the engine 9.65; the slips averaged 9.06. The engine's mean is closer, yet its independent log score is 1.4 worse on 17 slips, because the slips were so dispersed that a too-high mean happened to cover the lucky ones. The factor version is the one that scores best. None of these gaps is large for 49 slips on 27 dates.

---

## 6. The ledger: 12 entries

### 6.1 Reconciliation [M]

`research/live_tracker/dabble_entries.json` maps every ledger row to a slip file: four Dec 8 entries on slips A, B, C, D of 3:30 PM; four on slips A and B of 1:50 PM (two entries each); two on Dec 10; two on Dec 11. Twelve entries, ten distinct slips, $22.23 staked, $4.82 returned, −$17.41, all as the ledger estimates them (section 6.3). The entry file lists 16 entries; the four with no slip mapping have no ledger row.

**Trap in the `misses` column.** Entry `01a25817` (slip D, settled 7:52 PM) shows 7 misses. The graded legs of that slip show 9. The tracker stops counting once a slip is dead. The other seven slips that are in the leg table agree with the box-score count; the two 1:50 PM slips are not in the leg table and their counts are taken from the ledger as recorded. Any fit on this file must treat a dead row as "7 or more misses".

| Slip | Ledger misses | Engine expected misses | Engine P(6 or fewer misses) | Engine P(3 or fewer) |
|---|---:|---:|---:|---:|
| Dec 8 A 3:30 | 4 | 5.58 | 0.678 | 0.161 |
| Dec 8 B 3:30 | 4 | 5.84 | 0.633 | 0.135 |
| Dec 8 C 3:30 | 5 | 7.94 | 0.261 | 0.021 |
| Dec 8 D 3:30 | 7+ (9) | 7.99 | 0.254 | 0.019 |
| Dec 8 A 1:50 (2 entries) | 3 | 5.84 | 0.633 | 0.134 |
| Dec 8 B 1:50 (2 entries) | 6 | 6.13 | 0.579 | 0.107 |
| Dec 10 300x | 5 | 5.47 | 0.697 | 0.174 |
| Dec 10 500x | 7+ | 5.70 | 0.658 | 0.147 |
| Dec 11 A | 6 | 6.33 | 0.541 | 0.092 |
| Dec 11 B | 7+ (8) | 7.03 | 0.411 | 0.050 |

Seven of the ten slips finished with 6 or fewer misses against 5.3 expected. Over the 12 entries the engine expected 75.8 misses; the ledger records 64 (66 with slip D's true count). The slips did better than priced by about 0.8 legs each, in line with section 4.5.

### 6.2 Shrinkage fitted on the ledger alone [M]

Likelihood: the Poisson-binomial probability of each distinct slip's miss count, with dead slips scored as "7 or more". One parameter at a time, applied to every leg.

| Shift `d` in `logit(p) + d` | −0.4 | −0.2 | 0 | +0.1 | **+0.2** | +0.3 | +0.4 | +0.6 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Log-likelihood | −20.74 | −17.60 | −15.76 | −15.33 | **−15.23** | −15.46 | −15.99 | −17.98 |

| Slope `s` in `s × logit(p)` | 0 | 0.25 | 0.5 | 0.75 | 1 | **1.25** | 1.5 | 2 | 3 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Log-likelihood | −22.32 | −19.92 | −18.02 | −16.64 | −15.76 | **−15.36** | −15.43 | −16.85 | −24.05 |

- Best shift +0.2 (about +4.5 points at 0.65), 0.52 above no shift. A 95% interval needs a drop of 1.92: roughly −0.15 to +0.5. No shift is inside it.
- Best slope about 1.25, 0.40 above a slope of 1. Interval roughly 0.65 to 2.1. A slope of 0.5 (halving the market's log-odds) sits 2.66 below the best and is rejected.
- Both point the same way as the leg-level fit (slope 1.13, intercept near zero on 593 legs) and neither is distinguishable from identity.

**Answer to "what shrinkage does the ledger support":** none toward 50%. Ten slips can rule out heavy shrinkage of the market price and cannot do more.

### 6.3 Dollars [C]

Payout estimate = stake × (slip multiplier / 10,000) × the standard 16-pick Hedge tier for the miss count (10,000, 250, 20, 8, 3, 1, 0.5 for 0–6 misses) [Q]. The ledger labels this an estimate and says the app's betslip is the real number; its two Dec 11 rows used unscaled tiers.

| On $22.23 staked across the 12 entries | Dollars |
|---|---:|
| Return as the ledger records it (an estimate; Dec 11 rows on unscaled tiers) | $4.82 |
| Return with all 12 rows on the scaled convention used for the engine rows below | $3.92 |
| Engine expected return, independent legs | $12.06 |
| Engine expected return, with slip factor | $25.62 |
| … of which the 16/16 tier | $17.69 |
| … every other tier | $7.94 |

More than two thirds of the modelled value sits in a 16/16 outcome whose probability per slip is 0.01% to 0.25% and which the 54-slip record cannot confirm (0 seen, 0.57–0.76 expected). The tiers that can be checked returned $3.92 against $7.94 expected, like for like. The engine's job is the hit probability; whether an entry is worth its stake needs the multiplier read from the app. CLA-112 (written in parallel) audits the ledger's payout conventions in detail; no settled Dabble amount is recorded anywhere on disk.

---

## 7. Forward example: the Dec 26 dry-run slip [C from M inputs]

Builder v2.1, snapshot 3:10 PM PT, 8 NBA and 8 NHL legs, held, not placed. Anchor per leg as the builder recorded it (10 book-matched, 6 Dabble no-vig). Mean leg probability 0.718, lowest 0.623.

| | Expected hits | P(16/16) | P(15+) | P(14+) | P(13+) | P(12+) |
|---|---:|---:|---:|---:|---:|---:|
| Independent (matches the builder's own diagnostic block) | 11.48 | 0.42% | 3.28% | 12.14% | 29.0% | 51.1% |
| Engine, `tau` 0.25 | 11.48 | 0.70% | 4.46% | 14.33% | 31.1% | 51.6% |

Flags the engine would attach: `THIN_CONSENSUS` on 9 legs (one or two books), no book quote age available on any leg.

For scale, sixteen legs all at 0.70 [C]: P(16/16) 0.33% independent, 0.58% at `tau` 0.25, 1.88% at 0.55; P(13+) 24.6%, 27.0%, 33.2%.

---

## 8. Prototype and implementation

### 8.1 Code

`research/claude_architect/reports/CLA-111_scripts/cla111_sharp_anchor_engine.py` (not executed here).

| Function | Purpose |
|---|---|
| `american_to_decimal`, `devig_two_way` | Proportional and power fair probability, hold |
| `consensus(quotes, now_ts)` | CLA-088 ladder T1–T3 at the exact line, 20-minute age filter, `ANCHOR_DISPERSED` and `THIN_CONSENSUS` flags, both de-vig values |
| `leg_probability(sharp_p, dabble_novig_p, model_p, cell_rate)` | Section 2.3; returns `(p_engine, tier)` |
| `refit(history)` | Weekly refit of the model-only map (used) and the anchor calibrator (shadow) on earlier graded legs |
| `slip_pmf(legs)`, `slip_metrics(pmf)` | Section 2.4; raises on any leg count other than 16 |
| `expected_payout_dollars(pmf, stake, multiplier)` | Estimate in dollars from the scaled Hedge table |
| `pick_sixteen(cands, exposure_capped)` | Ranks tier S and D legs by `p_engine`, one per player; an exposure-capped leg removes that player and the next player is taken; returns 16 legs or nothing |
| `score_slip_file(path)` | Reads a builder slip JSON and returns the shadow rows; raises on a non-core sport |
| `load_close_rows(root, sport, kind)` | Read-only parquet loader for the backfill (needs `pyarrow`; untested) |
| `selftest()` | Golden values from the `jq` runs (README) |

First command: `python3 cla111_sharp_anchor_engine.py --selftest`, expecting `PASS`. If it fails, the Python is wrong, not the report: the report's numbers came from the `jq` programs.

### 8.2 Backfill that should run first

Purpose: put a book consensus on the 503 tier-D graded legs (and a clean one on the 143 tier-S legs), then rerun the section 4 walk-forward with tier S populated. That turns "sharp against Dabble" from an untested design choice into a measured one.

```
for each graded leg in CLA-088_scripts/legs_u.jsonl with lg in (nba, nhl, nfl):
    event  = match Odds API event on (home_team, away_team, commence_time within 15 min of the slip's start_utc)
    rows   = event_odds rows, kind in (close, close_alts), market = MARKET[lg][stat], player name
             matched on lowercase letters only, point == leg line, bookmaker fresh at snapshot_ts
    quotes = pair Over and Under per bookmaker        # one-sided rows are skipped, counted
    c      = consensus(quotes, snapshot_ts)           # None -> leg stays tier D
    write leg + {sharp_p, sharp_p_power, anchor_tier, n_books, book_range, mean_hold, flags}
rerun README program P1 with s = sharp_p
report: tier S coverage; Brier(sharp_p) vs Brier(dabble_novig_p) on legs with both, date-clustered;
        same for sharp_p_power; residual by band
```

Caution for whoever runs it: a closing snapshot is later than the time the slip was built. It tests whether book prices are calibrated on these legs, which is the question; it does not reproduce what the builder could have seen. The `open` files and the builder's own stored `sharp_detail` are the as-of sources for that second question.

### 8.3 Daily shadow job

```
after each builder run (no change to the builder):
    out = score_slip_file(<new slip json>)            # 16 legs or an error
    append out.legs  -> shadow legs file (section 9.1)
    append out slip  -> shadow slips file (section 9.2)
after grading:
    fill result fields; weekly: params = refit(all graded shadow legs dated before the week)
```

One change is needed from the builder's owner and is not made here: store, for each selected leg, the raw book rows used (book, both prices, `last_update`). Today the slip keeps book names and counts only, so quote age cannot be audited.

---

## 9. Shadow-output schema

### 9.1 Leg rows (`research/dabble_tracking/shadow/cla111_legs_<YYYY-MM-DD>.jsonl`, one row per scored leg) [P]

| Field | Type | Notes |
|---|---|---|
| `engine_version` | string | `cla111_v0` |
| `scored_at_utc`, `slate_date` | string | |
| `slip_id` | string or null | null for pool legs not on a slip |
| `leg_key` | string | `date|player|stat|line|side` |
| `sport` | string | one of the six core sports |
| `espn_event`, `odds_api_event_id`, `start_utc` | string | |
| `player`, `team`, `stat`, `line`, `side` | | |
| `dabble_decimal`, `dabble_opp_decimal`, `dabble_novig_p`, `dabble_quote_age_s` | number | |
| `anchor_tier` | string | T1, T2, T3, T3b, T4, T5 |
| `tier` | string | S, D, M, N |
| `sharp_p`, `sharp_p_power` | number or null | proportional (used), power (logged) |
| `n_books`, `books_used`, `book_range`, `mean_hold`, `max_book_age_s` | | |
| `raw_book_rows` | array | `{book, price_sel, price_opp, last_update_utc, alternate}` |
| `model_p`, `model_src`, `model_gap` | | |
| `w_model`, `model_only_ab`, `p_anchor_refit_shadow` | | parameters in force |
| `p_engine` | number | section 2.3 |
| `tau` | number | 0.25 or 0.55 |
| `flags` | array | `THIN_CONSENSUS`, `ANCHOR_DISPERSED`, `SHARP_DABBLE_GAP_GT_8PP`, `QUOTE_OLD`, `MODEL_ONLY` |
| `eligible`, `exclusion_code` | | tier M or N is never eligible |
| `result`, `actual`, `hit`, `graded_at_utc` | | filled after grading |

### 9.2 Slip rows (`…/cla111_slips_<YYYY-MM-DD>.jsonl`) [P]

| Field | Notes |
|---|---|
| `engine_version`, `slip_id`, `slate_date`, `built_at_utc` | |
| `n_legs` | must equal 16; the row is not written otherwise |
| `leg_keys` | 16 keys |
| `n_tier_S`, `n_tier_D`, `mean_p`, `min_p` | |
| `max_legs_one_game`, `n_nhl_same_side_pairs` | for section 5.4 |
| `independent`: `exp_hits, sd_hits, p_16, p_ge15, p_ge14, p_ge13, p_ge12, p_le9` | |
| `engine_v0`: the same eight fields | with the slip factor |
| `slip_multiplier_app`, `stake_dollars`, `est_payout_dollars` | multiplier only when read from the app; payout is an estimate |
| `placed`, `entry_id` | from the tracker, if entered |
| `hits`, `misses_final`, `payout_dollars` | after grading; `misses_final` is the box-score count, not the tracker's count at death |

---

## 10. Promotion criteria

The engine starts in shadow. It ranks nothing and changes no stake until the gates for that use pass. All tests use graded shadow rows dated after the parameters were fitted, with date-clustered errors.

| Gate | Test | Sample | Pass |
|---|---|---|---|
| G1 integrity | Raw book rows stored; no book row older than 20 minutes used; every slip row has 16 legs; no non-core sport | 14 slate days | 95% of selected legs with raw rows; zero violations of the other three |
| G2 leg calibration | Mean of hit minus `p_engine`; bands 0.55–0.65, 0.65–0.75, 0.75–0.85, 0.85+ | 600 graded tier-S legs on 20+ dates | 95% interval of the mean residual includes 0 with half-width ≤ 4 points; every band with 80+ legs within 6 points; Brier ≤ the builder's `p_est` on the same legs |
| G3 sharp against Dabble | Brier(`sharp_p`) minus Brier(`dabble_novig_p`) on legs with both | 400 legs (the section 8.2 backfill can supply this at once) | One-sided 90% upper bound ≤ +0.002: book consensus becomes the primary anchor. Otherwise Dabble no-vig stays primary and the book price is a cross-check |
| G4 slip distribution | Log score against independent; variance ratio; 80% interval coverage; count of 13+ slips | 60 graded 16-leg slips on 25+ dates | Log score ≥ independent − 1.0; ratio 0.75–1.30; coverage 70–90%; 13+ count inside the engine's central 90% range. If independent wins by more than 1.0, set anchored `tau` to 0 |
| G5 model weight, per sport | Fitted `w` and Brier gain of the blend | 8 weekly refits | `w > 0` in 80% of refits and gain ≥ 0.001 with an interval excluding 0; then `w` ≤ 0.15 |
| G6 de-vig method | Power against proportional | 300 graded tier-S legs with anchor ≥ 0.70 | Power has lower Brier and a mean residual closer to 0; then `sharp_p_power` becomes the anchor |
| G7 new sport | G2's residual test alone | 150 graded shadow legs in that sport | NCAAB, NCAAF, MLB and NFL legs become eligible for engine ranking one sport at a time |

Sample sizes are set from the errors measured here: a mean residual on 646 anchored legs had a standard error of 2.0 points, and paired Brier differences on 370–561 legs had standard errors of 0.0006–0.0025.

**Demotion (back to shadow):** mean residual on the trailing 300 graded legs more than two clustered standard errors below zero; any slip row with a leg count other than 16; raw book rows missing on more than 5% of selected legs in a week.

**What promotion does not change:** stake size. The ledger's entries were $1.00 to $2.23 each. Nothing here supports a larger entry, and section 6.3 shows the dollar value of a slip cannot be judged without the app's multiplier.

---

## 11. Limits, and what would change these conclusions

- **No sharp-book test.** If the backfill shows book consensus beating Dabble no-vig by more than 0.002 Brier, the anchor order is confirmed and tier D becomes a fallback only. If it shows the reverse, the engine keeps working with Dabble no-vig primary; nothing else in it depends on the answer.
- **Selected legs only.** Every calibration number describes legs a builder picked under model gates. A selector that takes legs the old gates rejected (for example high-market legs the model disliked) is outside the sample; CLA-088 found those legs hit above the market on 24 cases.
- **Three sports untested, one thin.** NCAAB, NCAAF and MLB have no graded Dabble legs; NFL has 40, all model-only.
- **The slip factor is fitted on 54 slips.** Its gain is 1.1 standard errors on the walk-forward subset. If shadow slips are all anchored and show a variance ratio near 1, drop it.
- **16/16 is unverified** at any setting. Report it, do not bank it.
- **The anchor may be a few points low at 0.80+.** If G2 confirms a positive residual there on legs the new selector chose, the fix is the de-vig method or a band offset, tested under G6, not a model blend.
- **Python unexecuted.** The self-test is the control.

## Appendix A. Per-slip record (54 slips) [M]

Type A = market-anchored, M = model-priced. E = engine expected hits. P13 and P16 use the engine with the slip factor.

| Slip | Type | Hits | E | P(13+) | P(16) |
|---|---|---:|---:|---:|---:|
| 10-21 entry1 / entry2 / entry3 | M | 12 / 11 / 12 | 9.57 / 9.48 / 9.08 | 0.148 / 0.141 / 0.112 | 0.0046 / 0.0042 / 0.0029 |
| 10-28 less16 | M | 10 | 10.47 | 0.236 | 0.0099 |
| 10-30 3k16 / 7k / kahuna / kahuna_variant | M | 7 / 8 / 7 / 7 | 9.84 / 9.83 / 9.85 / 9.85 | 0.172 each | 0.0059 each |
| 10-30 last2 / slip1 / slip3 | M | 9 / 8 / 6 | 9.84 / 9.82 / 9.82 | 0.171 each | 0.0058 each |
| 10-31 d16 | M | 13 | 8.84 | 0.097 | 0.0023 |
| 11-01 props16 / td_safe / td_scorer | M | 10 / 14 / 10 | 9.25 / 9.86 / 9.00 | 0.124 / 0.174 / 0.107 | 0.0034 / 0.0060 / 0.0027 |
| 11-02 d16 | M | 14 | 9.44 | 0.138 | 0.0041 |
| 11-04 delivered16 | M | 9 | 10.10 | 0.197 | 0.0073 |
| 11-06 delivered16 / replace_white_rj | M | 5 / 5 | 9.59 / 9.59 | 0.150 each | 0.0047 each |
| 11-10 rebuild_1539 / replace_stutzle_roslovic | A | 10 / 15 | 9.98 / 9.71 | 0.117 / 0.094 | 0.0012 / 0.0009 |
| 11-14 delivered16 / rebuild_1400 | A | 15 / 10 | 14.72 / 12.58 | 0.960 / 0.548 | 0.2747 / 0.0286 |
| 11-18 allsport16_best_1104 | A | 14 | 14.03 | 0.867 | 0.1336 |
| 11-21 allsport16_best_1057 | A | 14 | 13.43 | 0.744 | 0.0703 |
| 11-25 best_1111 / mainlines_1114 | A | 13 / 13 | 12.70 / 12.70 | 0.576 each | 0.0329 each |
| 11-27 spec_1055 | A | 13 | 12.24 | 0.472 | 0.0197 |
| 11-28 final_1313 | A | 13 | 12.16 | 0.454 | 0.0178 |
| 11-29 dabble16_1054 | A | 7 | 10.23 | 0.140 | 0.0017 |
| 12-01 / 12-02 / 12-03 v6 / 12-04 | A | 13 / 12 / 8 / 6 | 12.07 / 10.89 / 10.48 / 9.88 | 0.433 / 0.219 / 0.169 / 0.108 | 0.0159 / 0.0037 / 0.0024 / 0.0011 |
| 12-07 A / B | A | 13 / 10 | 10.22 / 9.59 | 0.139 / 0.085 | 0.0017 / 0.0007 |
| 12-08 A / B / C / D (3:30 PM) | A | 12 / 12 / 11 / 7 | 10.42 / 10.16 / 8.06 / 8.01 | 0.161 / 0.135 / 0.021 / 0.019 | 0.0022 / 0.0016 / 0.0001 / 0.0001 |
| 12-09 dabble16_1216 | A | 10 | 9.44 | 0.073 | 0.0005 |
| 12-10 1530_thompson / 300x / 500x | A | 12 / 11 / 9 | 10.51 / 10.53 / 10.30 | 0.173 / 0.174 / 0.151 | 0.0025 / 0.0025 / 0.0020 |
| 12-11 1142_A / 1142_B | A | 10 / 8 | 9.67 / 8.97 | 0.092 / 0.050 | 0.0008 / 0.0003 |
| 12-16 dabble16_1531 | A | 10 | 9.08 | 0.055 | 0.0004 |
| 12-17 1408 / 1523 | A | 11 / 11 | 9.10 / 9.10 | 0.057 / 0.056 | 0.0004 each |
| 12-17 nbaalt_1424 | M | 11 | 10.06 | 0.190 | 0.0067 |
| 12-25 0804 / 1056 / alt_1131 / main_1131 | A | 10 / 12 / 14 / 9 | 8.81 / 9.07 / 9.36 / 7.92 | 0.043 / 0.055 / 0.070 / 0.018 | 0.0002 / 0.0004 / 0.0005 / 0.0001 |

The Dec 25 `alt_1131` slip went 14/16 where the engine gave 14+ a 2.2% chance, the largest single surprise in the record.

## Appendix B. Reproduction

Files and the one-line `jq` programs are in `research/claude_architect/reports/CLA-111_scripts/README.md`: `wf_legs.jsonl` (962 legs with every walk-forward output), `wf_slips.jsonl`, `wf_slips_tau.jsonl`, `slip_table.jsonl`. Inputs are the CLA-088 leg tables, the ledger, the tracker's entry file, two slip files, one dry-run file and three Odds API probe files. No database was opened and no network call was made.
