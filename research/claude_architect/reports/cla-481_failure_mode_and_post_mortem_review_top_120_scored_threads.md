# CLA-481 — Failure-Mode and Post-Mortem Review: Top 120 Scored Threads

**Author:** Claude Architect, worker 3. **Written:** December 27, 2026, 11:20 PM to about 11:50 PM PT.
**Scope:** research only, covering our 6 core sports. No bets or RFQs were placed, no production code was edited, no SQLite database was opened, and no results from December 27 or later were read.
**Topic source:** `research/discovery/reddit_alpha/catalog.md:503-626`, the "Top 120 scored threads" table. The row labels come from CLA-202 (`reports/CLA-202_scripts/labels.jsonl`).
**Scripts and outputs:** `research/claude_architect/reports/CLA-481_scripts/`. Every number below came from an inline `jq` program run there; the README lists the programs. The runner refused `python3`, so the Python in §9 was **not executed**.

---

## 0. Bottom line

1. **Only 4 thread families in the top 120 map onto placed-ticket failures.** The others are excluded sports, tools, or off-season MLB (no placed MLB legs in December), or claims CLA-202 already rejected. The 4 families are:
   - consensus gates (#1);
   - "the market beats your model" (#3, #8, #11, #12, #27);
   - closing-line value against the betting record (#5, #14, #40, #76, #103, #111, #117);
   - same-game parlay correlation (#105).
2. **A consensus gate (#1) would have cut winners, not losers.** Take placed legs with a mid of 0.90 or more and a model probability under 0.90: they hit **96.0%** against a 91.7 mid. That is +4.3 pp with z 3.46 (game-clustered), and the sign holds in both halves of December. Dropping them rescues **0** tickets and drops **460 winners** for 35 misses. On those legs the model's Brier is worse than the mid's by 0.0093 (date-clustered z 5.2).
3. **"Market beats model" holds on our own placed legs.** Mid Brier is 0.10835 on 3,294 legs. The model scores 0.11011, min(model, mid) 0.10900 and the ask 0.10880. Dropping model-edge legs (model ≥ mid + 3c) after the standing cuts rescues 13 tickets against a random-drop null of 12.4, which is nothing. **Rank by mid**, as the standing rule already says.
4. **Closing-line value cannot sort misses on placed legs. Its real failure is coverage.**
   - Legs whose mid fell 3c or more after placement ran −3.2 pp against the mid; legs that rose 3c or more ran −3.0. Both are noise (|z| < 1).
   - **2,145 of 4,545 unique placed legs (47%) have no tracked close.** That includes **all 728 `*PROT` YES floors** and **all 269 NFL legs**. Closing-line value cannot be audited on the class with the biggest drag.
5. **Same-player dependence is the one live failure mechanism the top 120 points at (#105).**
   - Pairs of placed legs on the **same player** both miss **2.13×** as often as independence at the mid predicts (203 against 95.1).
   - Pairs from the same game but different players run 1.14×. NFL is the outlier at 1.65×; NBA is 1.06× and NHL 1.07×.
   - After the standing cuts, keeping one leg per player rescues 2 tickets against a null of 0.82.
   - Adding an NFL cap of two legs per game rescues 3 more, all in the late fold.
   - The replay gain is small: $309.91 rises to $333.91 gross on $415.85 staked.
6. **The ticket record is unlucky as well as mispriced.** We won 1 of 223 complete tickets, against 4.66 expected at the mid and 5.77 at the ask; P(≤ 1 win | mid) = 0.030. On the 29 tickets of 25x or shorter, legs missed 75 times against 79.8 expected, so leg accuracy was fine there. The shortfall in wins (1 against 3.86) is dispersion plus the same-player clustering in point 5, not miscalibrated legs.
7. **Nothing here is promotable.** Two items go to shadow: the one-leg-per-player rule (S-DEDUP) and the NFL same-game cap (S-NFL2). One audit fix goes to Blaine for review: closing-quote capture for `*PROT` and NFL legs (A-CLOSE). Each needs a forward t-stat of 3.0 or more before any live use.

---

## 1. Data and definitions

| Input | Rows | Dates | Use |
|---|---:|---|---|
| `CLA-473_scripts/pl473.jsonl` | 9,481 placed ticket-legs; 223 tickets have every leg priced | Dec 3–26 | Placed-leg calibration and ticket counterfactuals |
| `CLA-286_scripts/s4_trk_flags.jsonl` | 13,193 tracked tight legs, last ask 85–98c | Dec 3–26 | Universe check of passed winners |
| `CLA-088_scripts/legs_u.jsonl` | 902 graded Dabble legs in slips of 16 or fewer; 447 carry both a model p and a Dabble price | Oct 21–Dec 25 | Dabble 16-leg check |

- **Unique placed legs:** one row per `ticker|side`, keeping the earliest placement. The filter is `mid != null and bid >= 0.30`, because empty books create fake edges (CLA-470, CLA-473). This leaves **4,545 legs** on 18 dates: 3,058 NBA, 717 NHL, 501 NCAAB and 269 NFL.
- `mid` is the placement mid and `a` the placement ask. `md` is the model probability: `cpt` (cal_p when it differs from the ask) if present, else `mp`. `fm` and `lm` are the first and last tracked mid. `mv` is the last tracked mid minus the placement mid, in cents.
- **S3 (standing cuts already proposed):** `*PROT` YES under 96c, unprotected YES props (`STD_PROP_YES`), and NCAAB.
- **Gap** is hit rate minus mean mid, in pp. **SE** is game-clustered unless marked otherwise. **Brier** is scored against the mid unless marked otherwise.
- **Random-drop null:** for a ticket of n legs with M misses, dropping k legs at random rescues it with probability Π_{i<M} (k−i)/(n−i) (CLA-473). The null is summed over tickets.

Trap: the CLA-202 label file runs one rank behind the catalog from catalog row 37 (`1bfw1ep`) onward, because that row is missing from the labels. This report cites catalog ranks and thread ids.

---

## 2. Which top-120 threads can explain a placed-ticket failure

| Family | Catalog ranks (thread id) | Claim | Testable on placed tickets? | Verdict |
|---|---|---|---|---|
| A. Consensus gate | #1 (1r21vru) | Bet only when the top models agree | Yes: model and mid both ≥ 0.90 | **Rejected.** Disagreement legs are winners (§3.1) |
| B. Market baseline | #3 (1ubletl), #8 (1upss5h), #11 (1xngnab), #12 (1yf7jy5), #27 (1ymk169), #22 (1l0r0vs) | Models rarely beat the market | Yes: model-edge flags and Brier | **Confirmed.** The mid beats the model (§3.2) |
| C. CLV against record | #5 (1tc3o7h), #14 (1r2hqhh), #40 (1yil9sj), #76 (1yio09t), #103 (1yrg6bw), #111 (1yri958), #117 (1yndpk0) | Closing-line value is the truer skill signal; missing closes are a problem | Yes: drift before placement, move after placement, close coverage | **Null as a leg filter; confirmed as an audit gap** (§3.3, §5) |
| D. Parlay correlation | #105 (1pqwuqj) | Same-game parlay legs are not independent | Yes: pair double-miss ratio, ticket dedupe | **Confirmed for same-player legs**; NFL same-game weak (§3.4) |
| E. Kalshi NBA + CBB lessons | #43 (1ylswcs) | College basketball on Kalshi is hard | Yes: NCAAB legs | Confirmed; already excluded live (−2.5 pp) |
| F. Cross-venue prices | #61 (1yoy7r6) | Kalshi against sportsbook fair price | Done by CLA-474 (`legs_book_placed`) | Null after the 96c rule (CLA-474) |
| G. Form, momentum, hot hand | #6 (1rsftm6), #66 (1m8z91), #93 (12t6lj), #102 (1vped59), #82 (1qft4sg), #119 (1r1k8e6) | Recent form and environment predict props | No features in the placed-leg extract | Null in CLA-200 and CLA-468 (form selection −14.6 pp placed); not re-tested |
| H. Referees | #52 (1bbefyw) | Refs monitor lines | — | CLA-427: 3.6% of misses whistle-related |
| I. MLB metrics | #9, #10, #17, #20, #30, #32, #73, #77, #87, #94, #95 | Umpires, pitchers, bullpen totals | No placed MLB legs in December | No data |
| J. Method hygiene | #23 (1i65n8a), #39 (1hw38vo) | Optimise log-loss, guard against leakage | Already in force | Applied in this report |
| — | Soccer, tennis, World Cup, KBO | — | Out of scope | Excluded |

---

## 3. Leg-level failure modes (two-sided)

### 3.1 Family A: consensus gate (#1) cuts winners

Unique placed legs, `b ≥ 0.30` (`p1_flag_calibration.jsonl`):

| Flag | n | Misses | Hit | Mid | Gap | SE | z | Brier | Gap after S3 (n) | Early gap (z) | Late gap (z) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---|---|
| ALL | 4,545 | 636 | 86.0 | 86.1 | −0.1 | 0.6 | −0.1 | 0.1143 | +1.6 (2,763) | −0.6 (−0.53) | +0.2 (0.22) |
| AGR_BOTH (model ≥ .90 and mid ≥ .90) | 907 | 69 | 92.4 | 92.7 | −0.3 | 1.0 | −0.27 | 0.0696 | +1.3 (566) | −1.6 | +0.1 |
| **AGR_FAIL (mid ≥ .90, model < .90)** | **251** | **10** | **96.0** | **91.7** | **+4.3** | 1.2 | **3.46** | 0.0405 | +5.6 (155) | +4.7 (2.71) | +3.9 (2.18) |
| MID ≥ .90, no model | 339 | 27 | 92.0 | 92.1 | −0.0 | 1.5 | −0.02 | 0.0729 | +1.3 (288) | −1.5 | +0.4 |

What AGR_FAIL contains (`p3_agree_fail_decomp.json`):
- **153 NBA/NHL prop ceiling NO legs** hit 97.4 against a 91.7 mid (z 4.44).
- 40 alt-spread NO legs hit 95.0 against 92.1.
- 28 unprotected YES legs hit 96.4 against 91.1.
- Only 11 are `*PROT` YES legs (90.9 against 92.9).
- By sport: NBA 184 legs at +5.0 (z 3.78), NCAAB 59 at +1.4, NHL 8 at +9.9.
- The model sits 3–6c below the mid on 99 legs, 6–10c below on 60 and 10c or more below on 36.

The ticket counterfactual (`p2_ticket_cf.jsonl`) drops 495 placed legs with 35 misses and 460 winners. It rescues 0 tickets (null 0.43); after S3 it rescues 1 (null 1.43).

Brier (`p9_model_vs_mid_brier.jsonl`): on the 251 AGR_FAIL legs the mid scores 0.0405 and the model 0.0498 (Δ +0.0093, date-clustered z 5.23).

Universe check (`p4_universe_flags.jsonl`): tracked legs at the last quote with mid ≥ 0.90 and `c1` < 0.90 total 1,220, almost all NCAAB. They hit 92.5 against a 92.4 mid (+0.2, z 0.21). The placed-leg gap therefore does not extend to the tracked universe; the tracked model covers too few NBA props to test that sport.

**Reading.** Requiring the model to agree with a 90c+ mid throws away the model's most wrong calls. Those are the legs where it is too low on NBA ceiling NO and alt-spread NO, and they are among our best placed legs. Thread #1's lesson (the commenter found ranking leakage) is the one that transfers. The consensus filter itself does not.

### 3.2 Family B: market baseline (#3, #8, #11, #12, #27)

| Slice | n | Brier mid | Brier ask | Brier model | Brier min(model, mid) | Δ model − mid (date-clustered z) |
|---|---:|---:|---:|---:|---:|---|
| All with a model p | 3,294 | **0.10835** | 0.10880 | 0.11011 | 0.10900 | +0.00176 (1.82) |
| Dec 3–15 | 1,249 | **0.12419** | 0.12439 | 0.12710 | 0.12498 | +0.00292 (1.19) |
| Dec 16–26 | 2,045 | **0.09867** | 0.09929 | 0.09973 | 0.09925 | +0.00106 (2.51) |
| `*PROT` YES | 608 | **0.11960** | 0.12128 | 0.12124 | 0.12002 | +0.00163 (4.96) |
| NBA ceiling NO | 1,304 | 0.08655 | **0.08654** | 0.08719 | 0.08741 | +0.00064 (0.73) |
| NCAAB | 351 | **0.14057** | 0.14102 | 0.14753 | 0.14215 | +0.00697 (1.13) |

Model-edge flags on unique placed legs (model − mid ≥ 3c): **E3** n 502, −1.7 pp (z −0.71). |model − mid| ≥ 5c: **DIS5** n 443, −2.1 pp (z −0.98).

Ticket counterfactuals:

| Rule | Base | Affected | Dropped (misses/wins) | Rescued | Random-drop null |
|---|---|---:|---|---:|---:|
| E3 | raw | 140 | 1,188 (274/914) | 16 | 9.07 |
| E3 | after S3 | 101 | 589 (114/475) | 13 | **12.42** |
| DIS5 | after S3 | 95 | 466 (68/398) | 3 | 4.10 |

**Reading.** The mid is the best leg probability on every slice. Model-edge drops only work through overlap with S3. This repeats CLA-463 and CLA-473 on the same legs, and the top-120 threads add no new failure here.

### 3.3 Family C: closing-line value against record

Unique placed legs:

| Flag | Timing | n | Hit | Mid | Gap | z | Gap after S3 (n) |
|---|---|---:|---:|---:|---:|---:|---|
| DRIFT_DN (mid − first tracked mid ≤ −3c) | before placement* | 114 | 77.2 | 82.3 | −5.1 | −1.24 | −1.5 (71) |
| DRIFT_UP (≥ +3c) | before placement* | 157 | 86.6 | 86.1 | +0.5 | 0.20 | +3.9 (90) |
| DRIFT_FLAT | before placement* | 2,129 | 86.6 | 86.1 | +0.5 | 0.54 | +1.8 |
| CLV_NEG3 (last mid − placement mid ≤ −3c) | after placement | 89 | 84.3 | 87.4 | −3.2 | −0.84 | +5.0 (54) |
| CLV_POS3 (≥ +3c) | after placement | 78 | 79.5 | 82.4 | −3.0 | −0.64 | +2.6 (52) |
| CLV_FLAT | after placement | 2,233 | 86.5 | 86.0 | +0.5 | 0.55 | +1.6 |

*`fm` is the first tracked mid. The extract has no timestamp for it, so some "before placement" rows may be after placement. Treat DRIFT as a soft label.

- **Tickets:** DRIFT_DN rescues 0 raw and 1 after S3 (null 0.95). DRIFT_UP rescues 0.
- **Universe** (tracked legs, close against first quote, 13,193 legs): DRIFT_DN 334 legs, −2.0 pp (z −0.92), and −6.2 pp (z −1.55) in the late fold only. DRIFT_UP +0.4. Nothing reaches z 2.
- **Reading.** Thread #103 (records and closing-line value disagree) and thread #111 (closing-line value on props is noisy by segment) describe our placed legs exactly. A move in either direction after placement goes with a slightly lower hit rate, which looks like news arriving rather than information about one side. No closing-line value veto or re-check rescues tickets.

### 3.4 Family D: parlay correlation (#105)

Pairs of unique placed legs in the same game (`p11_pair_dependence.json`). The independence expectation is Σ (1 − mid_i)(1 − mid_j). The pairs overlap, so this is descriptive and no SE is given.

| Pair type | Pairs | Both missed | Expected | Ratio | NBA | NHL | NFL | NCAAB |
|---|---:|---:|---:|---:|---|---|---|---|
| Same player | 5,026 | 203 | 95.1 | **2.13** | 136 / 74.2 | 4 / 3.4 | 26 / 9.9 | 37 / 7.6 |
| Same game, different players | 76,260 | 1,626 | 1,421.9 | **1.14** | 1,154 / 1,084.4 (1.06) | 139 / 129.7 (1.07) | **321 / 194.9 (1.65)** | 12 / 12.9 |

Ticket counterfactuals (keep the highest-mid leg per player; cap NFL at the top two legs per game by mid):

| Rule | Base | Affected | Dropped (misses/wins) | Rescued | Null |
|---|---|---:|---|---:|---:|
| SAMEPLAYER | raw | 77 | 835 (176/659) | 0 | 0.11 |
| SAMEPLAYER | after S3 | 54 | 284 (47/237) | **2** | 0.82 |
| SAMEGAME2 (all sports, cap 2 per game) | after S3 | 188 | 2,734 (357/2,377) | 40 | 24.98 |

SAMEGAME2 rescues 1.6× its null, but it cuts the median ticket to a few legs. It is a ticket-length change, not a leg fix, and §4 shows that shorter tickets are what wins. It is not proposed as a rule.

### 3.5 Class table for the brief's priority legs

Unique placed legs, NCAAB excluded (`p10_class_table.jsonl`):

| Class | n | Misses | Hit | Mid | Ask | Gap | SE | Brier |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| **`*PROT` YES ≥ 96c (protected star floors)** | 88 | 0 | 100 | 95.0 | 97.5 | +5.0 | 0.2 | 0.0028 |
| `*PROT` YES < 96c | 640 | 119 | 81.4 | 85.3 | 87.6 | −3.9 | 2.1 | 0.1488 |
| Unprotected YES props | 641 | 100 | 84.4 | 85.8 | 86.8 | −1.4 | 1.6 | 0.1249 |
| Prop ceiling NO | 2,311 | 266 | 88.5 | 86.9 | 87.9 | +1.6 | 0.8 | 0.0974 |
| **Tail-total NO (boosters)** | 115 | 9 | 92.2 | 84.1 | 85.3 | **+8.0** | 2.4 | 0.0732 |
| Alt-spread NO | 134 | 28 | 79.1 | 83.5 | 84.1 | −4.4 | 3.9 | 0.1631 |
| Total floor YES | 83 | 12 | 85.5 | 84.6 | 85.5 | +0.9 | 6.0 | 0.1193 |
| Moneyline / spread YES | 29 | 8 | 72.4 | — | — | about −4 | ~10 | — |

None of the top-120 threads speaks to right-tail breakout legs, and none was placed as a class. These numbers match CLA-452: tail-total NO at 85c+ is a lead, `*PROT` under 96c is the drag, and 96c+ floors are near-certain.

### 3.6 Dabble 16-leg check: agreement and market baseline

Dabble legs with both a model p and Dabble's own price q = 1/decimal (447 legs; `p7_dabble_agreement.json`):

| Cell | n | Hit | Model | q | Brier model | Brier q |
|---|---:|---:|---:|---:|---:|---:|
| All | 447 | 65.3 | 65.9 | 62.9 | 0.2218 | **0.2177** |
| Both ≥ .70 | 86 | 82.6 | 82.2 | 80.4 | 0.1427 | 0.1408 |
| **Model ≥ .70, q < .70** | 32 | **56.3** | 73.7 | 65.0 | 0.2834 | 0.2559 |
| Model − q ≥ 5c | 167 | 58.7 | 67.1 | 59.0 | 0.2474 | 0.2383 |

- Dabble's own price scores better than our model. The legs the model alone likes miss 17 pp under the model, which matches CLA-473's −4.7 pp edge result and CLA-466's finding that the 16-leg failure is at the leg level.
- 33 full 16-leg slips: hits ran from 5 to 15, none reached 16/16, and the mean was 10.0–11.9 by era.
- **Fix (already a standing rule):** rank Dabble legs by the market price, use the model only as a veto, and keep slips at exactly 16 legs.

---

## 4. Ticket-level post-mortem

### 4.1 Record against expectation (#5, #103)

From `p5_ticket_record_vs_expected.json` and `p6_short_tickets.json`:

| Multiplier at ask | Tickets | Median legs | Wins | E[wins] at mid | E[wins] at ask | E[wins] at close | Tickets with ≤ 1 miss |
|---|---:|---:|---:|---:|---:|---:|---:|
| ≤ 5x | 7 | 9 | 1 | 2.47 | 2.70 | 2.46 | 5 |
| 5–25x | 22 | 24 | 0 | 1.39 | 1.83 | 1.43 | 7 |
| 25–100x | 45 | 35 | 0 | 0.53 | 0.81 | 0.54 | 1 |
| 100–1,000x | 95 | 40 | 0 | 0.25 | 0.41 | 0.25 | 0 |
| > 1,000x | 54 | 45 | 0 | 0.01 | 0.03 | 0.02 | 0 |
| **All** | **223** | — | **1** | **4.66** | **5.77** | **4.70** | 13 |

- P(≤ 1 win | mid) = **0.030**. P(≤ 1 win | mid) on the 29 tickets of 25x or shorter = 0.061.
- On those 29 short tickets, legs missed 75 times against 79.8 expected at the mid. Leg accuracy was on target, and **30 of the 75 misses were S3 legs**.
- The one win was a 9-leg ticket at 2.9x on Dec 16 (Π mid 0.31).
- **Reading.** Thread #5's trap ("88% bootstrap confidence while the record is under 50%") runs the other way here. The ask-implied 5.77 wins overstate what the legs deliver, the mid's 4.66 is honest leg by leg, and the remaining shortfall fits dispersion amplified by same-player pairs (§3.4).

Misses on the 29 short tickets, by class:
- **NBA ceiling NO at 84–96c: the largest group.** Each such leg was calibrated (§3.5). These tickets carried 20–38 of them, so 2–6 misses were expected.
- `*PROT` YES at 75–95c: 13 misses, all S3.
- NCAAB legs (mostly tail-total NO and alt-spread NO): 10 misses, all S3.

### 4.2 Replay of the standing cuts plus the two shadow fixes

From `p12_fix_set_replay.jsonl` and `p13_fix_set_folds.jsonl`. A ticket "wins" in replay if every kept leg hit. Gross = stake × Π(1/ask kept) × 0.881, the credit share measured by CLA-473.

| Rule set | Tickets | Legs | Misses (exp. at mid) | Wins | E[wins] at mid | ≤ 1 miss | Median x | Replay gross | E[gross] at mid |
|---|---:|---:|---|---:|---:|---:|---:|---:|---:|
| Raw | 223 | 9,027 | 1,321 (1,270.5) | 1 | 4.66 | 13 | 218.2 | $6.45 | $215.77 |
| Dedupe only | 223 | 8,192 | 1,145 (1,147.4) | 1 | 5.77 | 18 | 130.0 | $6.45 | $226.10 |
| S3 | 214 | 5,302 | 653 (727.1) | 32 | 17.74 | 55 | 21.8 | $309.91 | $260.32 |
| S3 + dedupe | 214 | 5,018 | 606 (686.0) | 34 | 19.74 | 60 | 17.6 | $323.85 | $265.42 |
| **S3 + dedupe + NFL cap 2** | 214 | 4,910 | 587 (669.0) | **37** | 21.47 | 63 | 16.7 | **$333.91** | $267.12 |

Stake is $415.85 in every row. By fold, Dec 3–15 / Dec 16–26:
- S3: 5 / 27 wins.
- S3 + dedupe: 5 / 29.
- S3 + dedupe + NFL cap 2: 5 / 32.

Caveats:
- S3 was chosen on these same December legs, so its 32 wins against 17.7 expected is in-sample (CLA-473 §4.2). The honest increments are dedupe's +2 wins (null 0.82) and the NFL cap's +3, which come only from late-December NFL slates.
- Even the best row returns 0.80 of stake in replay. **No rule set here makes the December ticket book profitable.**

---

## 5. Auditing failure: closing quotes are missing where they matter (#14, #40, #76)

From `p8_close_coverage.json`:

| Class / sport | Unique placed legs | No tracked close | Share |
|---|---:|---:|---:|
| `*PROT` YES | 728 | **728** | **100%** |
| NFL (all classes) | 269 | **269** | **100%** |
| Prop ceiling NO | 2,311 | 813 | 35% |
| Tail-total NO | 180 | 137 | 76% |
| Unprotected YES | 641 | 178 | 28% |
| All | 4,545 | 2,145 | 47% |

- The share without a close grew over the month: 3 of 389 legs on Dec 3, 630 of 785 on Dec 21 and 193 of 327 on Dec 26.
- Legs with a close hit +0.2 pp against the mid; legs without hit −0.4. Coverage is not selecting on outcome. It does block every closing-line value post-mortem on the two classes Blaine bets most heavily, and on the class (`*PROT` <96c) that causes 58% of the drag (CLA-452).
- **Fix A-CLOSE (audit only, no leg effect).** At T−5 min before each game's start, write one GET-only quote row per placed leg (`ticker`, `side`, `bid`, `ask`, `mid`, `ts`) to a research-side close file. Score closing-line value from that file in the post-mortem. This changes nothing live, but it is still tracker code, so Blaine must approve it.

---

## 6. Proposed shadow rules and promotion criteria

All rules below run in shadow only. None enters a live ticket until Blaine has seen it and said yes. Each tested version is logged in `CLA-481_scripts/multiple_testing_ledger.jsonl`.

### S-DEDUP: one leg per player per ticket (thread #105)

- **Feature.** `unit = game_token + "|" + player_token`, taken from the ticker (team code plus surname token; key on team and token to avoid the name-token collisions CLA-438 found).
- **Rule.** If a ticket holds two or more legs with the same `unit`, keep the leg with the highest placement mid. Ties go to the lower `ask − mid`, then to the safer rung. Never swap to a tighter rung on the same player; if the kept rung is at its exposure cap, take a different player.
- **Evidence.**
  - Same-player pairs double-miss 2.13× (203 against 95.1).
  - After S3, 2 rescues against a null of 0.82 and +$13.94 in replay.
  - Late fold only. In-sample.

### S-NFL2: at most two NFL legs per game per ticket

- **Rule.** Keep the top two by mid per NFL game, applied after S-DEDUP.
- **Evidence.**
  - NFL same-game different-player pairs double-miss 1.65× (321 against 194.9). NBA and NHL are 1.06–1.07×.
  - +3 rescues and +$10.06 in replay, all Dec 16–26.

### R-NOCONSENSUS: never gate on model agreement (thread #1)

- **Lint.** Fail any ticket builder that drops a leg because `model_p < 0.90 <= mid`.
- **Evidence.** Those legs hit 96.0 against a 91.7 mid (z 3.46). The model's Brier there is 0.0093 worse (z 5.2), and the gate drops 460 winners for 35 misses.

### A-CLOSE: closing-quote capture for every placed leg (§5)

Audit only.

### Promotion criteria (pre-registered here; the forward window starts Dec 28, 2026)

1. **Forward test, Backtest 05 first.** S-DEDUP and S-NFL2 are scored on placed tickets from Dec 28 onward. The Dec 27 holdout stays sealed.
2. **Leg test.** Same-player pair double-miss ratio > 1.5, with a 95% interval from a game-block bootstrap that excludes 1.0, on at least 1,000 new same-player pairs.
3. **Ticket test.** Rescues minus the summed random-drop null, divided by the square root of the summed null-rescue variance (Σ p(1−p)): **t ≥ 3.0** on at least 150 new complete tickets.
4. **No damage.** Over the same tickets, median kept multiplier ≥ 0.8× the pre-rule median. Kept-leg hit rate minus mid ≥ −0.5 pp.
5. **Multiple testing.** The ledger holds 58 tested versions from this brief. Apply Holm across S-DEDUP and S-NFL2 at the family level; the bar stays at t ≥ 3.0.
6. **Sign-off.** Blaine reviews before anything goes live. Protected Picks stays on every ticket, and `*PROT` stays mandatory on every YES player prop.

---

## 7. Shadow-output schema

One JSON line per ticket leg, written to `research/claude_architect/reports/CLA-481_scripts/shadow/YYYY-MM-DD.jsonl` (research side only):

```json
{
  "schema": "cla481.shadow.v1",
  "slate_date": "2026-12-28",
  "ticket_label": "D28_W1",
  "ticket_id": "S2026...",
  "ticker": "KXNBAPTSPROT-26DEC28XXXYYY-XXXPLAYER25-20",
  "side": "yes",
  "sport": "nba",
  "cls": "PROT_FLOOR_YES",
  "unit": "26DEC28XXXYYY|XXXPLAYER25",
  "game": "26DEC28XXXYYY",
  "ask": 0.97, "bid": 0.95, "mid": 0.96, "model_p": 0.94,
  "placed_ts": "2026-12-28T15:02:11-08:00",
  "flags": {
    "S3": false,
    "SAMEPLAYER_DROP": false,
    "NFL2_DROP": false,
    "AGR_FAIL": false,
    "E3": false,
    "DRIFT_DN": false
  },
  "close": {"ts": null, "bid": null, "ask": null, "mid": null},
  "clv_c": null,
  "result": null
}
```

The ticket-level line adds `n_legs`, `n_kept_s3`, `n_kept_dedupe`, `n_kept_nfl2`, `pi_mid_kept`, `pi_ask_kept`, `null_rescue_p` and `rescued` (filled at settlement).

---

## 8. Pseudocode

```
for each ticket T (complete, every leg priced):
    L  = legs of T
    K3 = [l in L if not S3(l)]            # S3: PROT YES <96c, STD_PROP_YES, NCAAB
    KD = for each unit in K3: argmax_mid(legs of that unit)
    KN = KD minus NFL legs ranked 3+ by mid within their game
    for rule, K in [(S3,K3),(DEDUP,KD),(NFL2,KN)]:
        D = L - K;  n=|L|;  M=misses(L);  k=|D|
        rescued  = |K|>0 and M>0 and all(hit(l) for l in K)
        null_p   = prod_{i<M} (k-i)/(n-i)  if 0<M<=k<n  else 0
        emit {ticket, rule, rescued, null_p, pi_mid(K), pi_ask(K)}
aggregate: t = (sum rescued - sum null_p) / sqrt(sum null_p*(1-null_p))
```

---

## 9. Prototype Python (not executed; the runner refused `python3`)

```python
"""CLA-481 shadow scorer: S3 / S-DEDUP / S-NFL2 ticket counterfactuals.
Research-only. Reads a placed-leg JSONL with fields ticket, tk, sd, sport, cls,
unit, game, a, mid, y. Never touches live code, SQLite or the network."""
import json, math, sys
from collections import defaultdict

def s3(l):
    return ((l["cls"] == "PROT_FLOOR_YES" and l["a"] < 0.96)
            or l["cls"] == "STD_PROP_YES" or l["sport"] == "ncaab")

def dedupe(legs):
    best = {}
    for l in legs:
        u = l["unit"]
        if u not in best or l["mid"] > best[u]["mid"]:
            best[u] = l
    return list(best.values())

def nfl_cap(legs, cap=2):
    out = [l for l in legs if l["sport"] != "nfl"]
    by_game = defaultdict(list)
    for l in legs:
        if l["sport"] == "nfl":
            by_game[l["game"]].append(l)
    for g in by_game.values():
        out += sorted(g, key=lambda l: -l["mid"])[:cap]
    return out

def null_p(n, m, k):
    if m == 0 or k < m or k >= n:
        return 0.0
    p = 1.0
    for i in range(m):
        p *= (k - i) / (n - i)
    return p

def score(tickets):
    rules = {
        "S3": lambda L: [l for l in L if not s3(l)],
        "S3_DEDUP": lambda L: dedupe([l for l in L if not s3(l)]),
        "S3_DEDUP_NFL2": lambda L: nfl_cap(dedupe([l for l in L if not s3(l)])),
    }
    out = {}
    for name, f in rules.items():
        resc = nul = var = 0.0
        for L in tickets.values():
            K = f(L)
            n, m, k = len(L), sum(1 - l["y"] for l in L), len(L) - len(K)
            if K and m > 0 and all(l["y"] == 1 for l in K):
                resc += 1
            p = null_p(n, m, k) if K else 0.0
            nul += p
            var += p * (1 - p)
        out[name] = {"rescued": resc, "null": round(nul, 2),
                     "t": round((resc - nul) / math.sqrt(var), 2) if var > 0 else None}
    return out

def load(path):
    T = defaultdict(list)
    with open(path) as fh:
        for line in fh:
            r = json.loads(line)
            if r.get("mid") is None or r.get("a") is None:
                continue
            T[r["ticket"]].append(r)
    return T

if __name__ == "__main__":
    print(json.dumps(score(load(sys.argv[1])), indent=1))
```

Expected output on `CLA-473_scripts/pl473.jsonl` is S3 31 / S3_DEDUP 33 / S3_DEDUP_NFL2 36 rescued tickets. The jq replay counts 32 / 34 / 37 "wins" because it also counts the one raw winner. Note one difference from the jq: this loader drops unpriced legs, whereas the jq drops whole tickets with any unpriced leg. Filter the same way before comparing.

---

## 10. What failed, what passed, and what to do

| # | Failure mode tied to a top-120 thread | Missed legs it explains | Passed winners if "fixed" | Action |
|---|---|---|---|---|
| 1 | Consensus gate (#1) | 35 | 460 | **Do not adopt** (R-NOCONSENSUS lint) |
| 2 | Model-edge legs (#3, #8, #12, #27) | 114 after S3 | 475 | No new rule; rank by mid (standing) |
| 3 | Closing-line value / drift (#5, #103, #111) | 32 after S3 (DRIFT_DN) | 104 | No veto; fix close capture (A-CLOSE) |
| 4 | Same-player parlay dependence (#105) | 47 after S3 | 237 | **Shadow S-DEDUP** |
| 5 | NFL same-game dependence (#105) | small | small | **Shadow S-NFL2** |
| 6 | NCAAB on Kalshi (#43) | 176 | 864 | Already excluded live |
| 7 | Dabble model-only legs (#3, #12) | 32-leg cell, −17 pp | — | Standing: rank Dabble by market price, exactly 16 legs |

Brief priorities:
- **Protected star floors:** keep 96c+ only (88 of 88 hit).
- **Tail-total NO boosters:** +8.0 pp, independent of the threads.
- **Combo multiplier efficiency:** shorter tickets are where the wins are (§4.1).
- **Pre-bet and post-mortem auditing:** A-CLOSE.

---

## 11. Reproducibility and limits

- Every input is a sibling extract dated Dec 26 or earlier. Nothing from Dec 27 onward was read.
- The pair ratios use overlapping pairs and carry no SE.
- Ticket replays are in-sample for S3.
- `fm` has no timestamp.
- The tracked universe model `c1` covers mostly NCAAB, so the NBA consensus-gate universe check is thin (54 non-NCAAB legs).
- No MLB legs were placed in December, so the MLB threads stay untested.
