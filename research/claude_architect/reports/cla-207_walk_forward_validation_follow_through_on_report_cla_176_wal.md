# CLA-207 — Walk-Forward Validation: Follow-through on CLA-176 (marginal effect of adding one leg)

Brief: CLA-207 (Worker 3). Author: Claude Architect. Written 2026-12-27, 02:35–03:02 PT.
Reference input: `research/claude_architect/reports/cla-176_walk_forward_validation_marginal_effect_of_adding_one_leg_be.md`.
Status: research / spec / prototype only. No database was opened, no RFQ was sent, no order was placed, no production file was changed, nothing was committed.

---

## 0. Verdict and summary

**Verdict: nothing from CLA-176 is promoted to live use. One of its shadow items is rejected, one is removed, one is escalated to the placer, and three stay in shadow with tighter definitions.**

CLA-176 rejected the GB-145 marginal-leg table for live use and left five items in shadow with promotion rules P1–P5. This brief re-tested each item on data CLA-176 did not use: the Dec 26 slate, quotes in force at fixed times before the start, the tracker quote at the moment each real leg was placed, and a ticket table graded through Dec 26.

| CLA-176 shadow item | What the follow-through found | Decision |
|---|---|---|
| `kappa_mid` label (how much payout a leg buys per unit of survival it costs) | The bottom label held in every new view: Dec 26, every lead time out to 6 hours, and real placed legs priced at placement. The two upper labels cannot be told apart (0.77 ± 0.15 against 0.96 ± 0.05) | **Stay in shadow, collapsed to two labels.** Promotion rule P2 not met (1 new date of the 30 required) |
| Build tickets by highest `kappa_mid` first | No better than "lowest ask first": difference 0.00 misses per ticket (SE 0.11). Against highest-ask-first it saved 0.6–0.9 misses per ticket, z = −1.7 to −1.8 on 16–18 slates | **Reject the ordering.** Keep only "do not build from the highest asks" as an advisory |
| Protected floors priced at the standard twin's mid (P4) | 241 protected floors asked at 90¢+ hit 87.1% against a twin mid of 90.4¢: −3.2 points (SE 0.8). P4's kill condition is met. All of the shortfall sits where the twin mid is below 90¢: those hit 80.2% (n = 106); floors with a twin mid of 90¢+ hit 92.6% (n = 135). On Dec 26 alone: 82.8% against 91.5% | **Escalate to the placer** as P4 prescribes. New shadow flag `PROT_TWIN_LT90`. No automatic change |
| `lambda_one_miss` (discount for a free miss) | No placed ticket ever had a free miss. All 33 fully graded fills with exactly one missed leg paid $0 ($73.17 staked). The ledger's `protected_picks` flag marks `*PROT` legs, not a one-miss collection | **Remove from the shadow record** |
| Credit table by posted multiple (P1) | No new quotes exist after Dec 26, so P1 cannot advance. One addition tested: carrying the day's earlier pricing error forward cut the error above 20x posted from 0.354 to 0.248 log units (161 quotes, better on 13 of 15 days) | **Stay in shadow; add a same-day anchor** |
| Same-game status as a hit-rate signal (P3) | No new evidence. Dec 26 misses were a class effect (12 of 14 on protected floors) | **Stays rejected** |

What the reader should take away:

1. **Leg hit rate and calibration are unchanged by any of this.** The mid is already the calibrated probability (hit minus mid +0.15 points, SE 0.18, on 7,120 walk-forward legs at 90¢+), and it beats a flat haircut on the ask by 0.00012 Brier (SE 0.00006). Nothing tested here adds to it, except the protected-floor twin rule in point 2.
2. **The one hit-rate finding is on protected floors.** A `*PROT` YES leg asked at 90¢+ whose standard twin is quoted below 90¢ is not a 90% leg. It hit 80.2%. Choosing a different player whose twin mid is 90¢+ keeps `*PROT` on and lifted the realized rate to 92.6%.
3. **NO ceilings and tail NO legs held their asks on the forward day.** Dec 26, placed legs at 90¢+: NO ceilings 45 of 46 (ask 91.3¢), tail NO 13 of 13, protected floors 112 of 124 (ask 94.1¢).
4. **Legs asked at 97¢ and above remain the worst legs to add.** Tracked NBA and NHL legs at 98¢+ with a tight quote hit 95.6% against a 98.3¢ ask (n = 321, 17 dates). On real tickets, 560 such ticket-legs missed 17 times (3.0% against 2.1% implied by the ask), and five tickets died with one of them as the only miss.
5. **"Protected Picks" has two meanings in the files, and only one is in use.** GB-145 equates it with the one-miss collection. The ledger uses the name for `*PROT` legs, and every placed combo sits in the standard collection. The owner should confirm which one the standing rule means; no recommendation here depends on the answer.
6. **Sports covered.** NBA and NHL carry the quote-based results, NCAAB is reported in its own rows. NFL, NCAAF and MLB have no logged bid-and-ask history joined to outcomes, so the label is untested there.

Everything was computed with inline `jq` on extracts written by earlier briefs. The runner refuses `python3`; the prototype beside this report **has not been executed**.

---

## 1. What was followed up, on which data

### 1.1 Terms

- **Ask, bid, mid, width**: best prices for the side being bought; mid = (ask + bid) ÷ 2; width = ask − bid. A **tight** quote is at most 5¢ wide, a **wide** one more than 5¢.
- **Posted multiple**: 1 ÷ product of the legs' asks.
- **κ (kappa), realized**: `mean(−ln ask) ÷ −ln(hit rate)`. Log-multiple bought per unit of log-survival spent. At a fixed posted multiple `X`, a ticket built from legs with efficiency κ survives with probability `X^(−1/κ)`: 5.0% at κ = 1.00 and 20x, 4.0% at 0.93, 2.2% at 0.78, 0.2% at 0.47.
- **`kappa_mid`, predicted κ**: `ln(ask) ÷ ln(mid)`, from the pre-game book only.
- **Labels (CLA-176 section 7.2)**: `ADD_INEFFICIENT` below 0.60, `ADD_REVIEW` 0.60 to 0.85, `ADD_OK` at 0.85 and above.
- **Twin**: the standard contract for the same player, stat and rung as a `*PROT` contract.
- **Leg classes**: NO ceilings (player-prop NO), protected floors (`*PROT` YES), standard YES props, tail NO (total, spread or team-total NO), game-line YES (total or spread YES).
- Figures in brackets are standard errors clustered by date, in percentage points unless stated. Errors on κ are leave-one-date-out jackknife errors.

### 1.2 Data

All files are extracts under `research/claude_architect/reports/`. None was written by this brief.

| File | Rows used | Dates | Use here |
|---|---|---|---|
| `CLA-174_scripts/panel_dec26.jsonl` | 418 tracked NBA and NHL legs at 90¢+ quoted before the start (of 1,265) | Dec 26 | Forward holdout for the label. Graded from ESPN box scores by model round 549, not from Kalshi settlement |
| `CLA-103_scripts/panel_trk.jsonl`, `wf_trk_ask.jsonl` | 9,567 tracked legs at 90¢+; 7,120 walk-forward test legs | Dec 3–25 | The CLA-176 panel, now with errors, halves and a flat-haircut comparator |
| `CLA-182_scripts/panel.jsonl` | 12,112 graded legs at 90¢+ with bid, ask and width (4,950 NBA and NHL, 7,162 NCAAB) | Dec 3–25 | Tight and wide quotes, class split |
| `CLA-187_scripts/asof.jsonl` | 134,472 rows: the quote in force 10 min, 1, 3, 6, 12, 24 h before the start | Dec 3–25 | Label at decision time |
| `CLA-182_scripts/placed_status.jsonl` | 955 unique placed legs at 90¢+ with a tracker quote at or before placement | 12 dates, Dec 1–23 | Label on real legs at placement |
| `CLA-175_scripts/tl.jsonl` | 18,183 ticket-legs on 560 graded core-sport tickets, $1,488.34 staked | Sep 23 – Dec 26 | Ticket level, class tables, Dec 26 holdout |
| `CLA-171_scripts/plc_cls.jsonl`, `dec26_legs.jsonl`, `trk_dec26_yes.jsonl`; `CLA-090_scripts/legs_fl.jsonl` | 241 protected floors at 90¢+ joined to a tight twin quote (of 374) | Dec 21–26, 5 dates | Protected-floor test (P4) |
| `CLA-079_scripts/obs.jsonl` | 409 priced combo observations; 469 fills with complete leg grades | Oct 21 – Dec 26 | Price side, settlement check |
| `data/real_kalshi_combos.jsonl` | Text search only | to Dec 26 | Collection names, `protected_picks` flag |

### 1.3 Method

- **Chronological.** The label, the width cut and the twin rule use only the pre-game book and fixed thresholds set in CLA-176, so every date is out of sample for them. On the outcome side, Dec 26 post-dates every fitted number in CLA-176 (its price table already used the Dec 26 quotes). The price test refits on earlier days only, and the same-day anchor uses only quotes stamped earlier than the quote it predicts.
- **Reproduction first.** The CLA-176 price walk-forward was rerun and matches its golden values (255 test quotes, 16 days, error 0.547 for the full-credit rule, 0.286 for the fitted table). Its three prototype golden values were recomputed: 0.4647, 0.9529, 0.64.
- **Scores.** Hit rate against ask and mid, Brier score, realized against predicted κ, sample sizes and date counts in every table.

### 1.4 What bounds the conclusions

- One new slate. CLA-176 asked for 30 new dates before promoting the label. That cannot be met today.
- The tracker covers NBA props, NHL points and NCAAB lines. It has no `*PROT` tickers, no NBA or NHL totals and no NFL, NCAAF or MLB markets.
- Protected-floor results rest on five dates, three of them large (Dec 21, 23, 26).
- Twin quotes in section 4 are the last pre-game quote, which can post-date placement.
- The ticket replay in section 5.3 is in hindsight on tickets as placed.

---

## 2. The `kappa_mid` label

### 2.1 Dec 26 forward holdout

Tracked legs asked at 90¢+ before the start, thresholds frozen from CLA-176.

| `kappa_mid` bucket | n | Ask | Mid | Hit | Predicted κ | Realized κ |
|---|---|---|---|---|---|---|
| Below 0.60 | 27 | 0.978 | 0.942 | 0.963 | 0.37 | 0.60 |
| 0.60 – 0.80 | 78 | 0.955 | 0.940 | 0.949 | 0.75 | 0.88 |
| 0.80 – 0.90 | 138 | 0.930 | 0.919 | 0.935 | 0.86 | 1.07 |
| 0.90 – 0.95 | 175 | 0.920 | 0.914 | 0.937 | 0.93 | 1.29 |
| All | 418 | 0.934 | 0.923 | 0.940 | 0.85 | 1.12 |

The order held. Every bucket came in above its prediction because the whole slate ran 1.8 points above the mid; with one date there is no error estimate. By side: NBA NO 227 legs, 93.8% against a 92.7¢ mid; NBA YES 91, 91.2% against 91.6¢; NHL points NO 100, 97.0% against 91.9¢. Legs at 98¢+: 24 of 25.

### 2.2 The CLA-176 panel with errors

CLA-176 reported realized κ of 0.47 / 0.81 / 0.86 / 0.93 without errors. With a date jackknife:

| Bucket | n | Dates | Hit | Predicted κ | Realized κ (SE) | Dec 3–14 | Dec 15–25 | NBA and NHL only |
|---|---|---|---|---|---|---|---|---|
| Below 0.60 | 1,148 | 20 | 0.968 | 0.48 | 0.47 (0.10) | 0.54 (0.17) | 0.37 (0.09) | 0.38 (0.09), n = 191 |
| 0.60 – 0.80 | 2,632 | 20 | 0.950 | 0.75 | 0.81 (0.06) | 0.82 (0.07) | 0.78 (0.12) | 0.69 (0.13), n = 770 |
| 0.80 – 0.90 | 3,164 | 20 | 0.919 | 0.86 | 0.86 (0.07) | 0.80 (0.07) | 0.97 (0.11) | 0.98 (0.10), n = 1,376 |
| 0.90 – 0.95 | 2,623 | 19 | 0.914 | 0.93 | 0.93 (0.06) | 0.95 (0.05) | 0.91 (0.12) | 0.92 (0.06), n = 1,810 |

The bottom bucket is separated from the top one by about four standard errors. The two middle buckets are not separated from each other or from the top, and they swap order between halves.

The same legs by label, split by quote width and sport (`CLA-182_scripts/panel.jsonl`):

| Group | Label | n | Dates | Ask | Hit | Hit − mid (SE) | Predicted κ | Realized κ (SE) |
|---|---|---|---|---|---|---|---|---|
| NBA and NHL, tight | `ADD_INEFFICIENT` | 228 | 15 | 0.983 | 0.956 | −0.9 (1.2) | 0.49 | 0.39 (0.11) |
| | `ADD_REVIEW` | 1,238 | 18 | 0.950 | 0.936 | −0.1 (1.1) | 0.78 | 0.77 (0.15) |
| | `ADD_OK` | 3,291 | 18 | 0.923 | 0.920 | +0.4 (0.4) | 0.91 | 0.96 (0.05) |
| NBA and NHL, wide | `ADD_INEFFICIENT` | 146 | 13 | 0.965 | 0.747 | −3.1 (3.3) | 0.13 | 0.12 (0.04) |
| NCAAB, tight | `ADD_INEFFICIENT` | 1,248 | 19 | 0.986 | 0.976 | +0.7 (0.6) | 0.46 | 0.60 (0.16) |
| | `ADD_REVIEW` | 2,873 | 20 | 0.952 | 0.941 | +0.2 (0.3) | 0.77 | 0.80 (0.04) |
| | `ADD_OK` | 2,143 | 20 | 0.925 | 0.917 | 0.0 (0.7) | 0.90 | 0.90 (0.08) |
| NCAAB, wide | `ADD_INEFFICIENT` | 706 | 18 | 0.975 | 0.919 | +2.4 (1.7) | 0.22 | 0.30 (0.05) |

By class, tight quotes only:

| Class | `ADD_INEFFICIENT`: n, predicted, realized (SE) | `ADD_REVIEW` | `ADD_OK` |
|---|---|---|---|
| NBA NO ceilings | 195: 0.49, 0.36 (0.10) | 899: 0.77, 0.77 (0.19) | 1,950: 0.91, 1.00 (0.09) |
| NBA standard YES (twin of the protected floors) | 22: too few | 199: 0.79, 0.67 (0.20) | 892: 0.92, 0.93 (0.08) |
| NHL points NO | 11: all hit | 140: 0.79, 1.00 (0.26) | 449: 0.91, 0.87 (0.12) |
| NCAAB spread NO (CLA-103 panel) | all labels: 2,455 legs, 0.78, 0.80 (0.07) | | |
| NCAAB total NO, the only tail totals with a quote history | all labels: 1,262 legs, 0.81, 0.82 (0.11) | | |

Two kinds of leg carry the `ADD_INEFFICIENT` label. The first is a near-certain ask on a normal quote: NBA and NHL legs at 98¢+, tight, hit 95.6% against 98.3¢ (n = 321, 17 dates; hit minus mid −1.4, SE 0.9; κ 0.38, SE 0.07). The second is a wide quote, which is the CLA-125 width trap: the 146 labelled NBA and NHL legs on quotes wider than 5¢ hit 74.7% against a 96.5¢ ask (all 193 wide-quote legs at 90¢+: 78.2%).

### 2.3 Does the label hold at decision time?

CLA-176 read spreads at the last pre-game snapshot and listed "at placement" as untested. Using the quote in force at each checkpoint (all sports, ask 90¢+, no width filter):

| Lead before start | `ADD_INEFFICIENT`: n, predicted, realized | `ADD_REVIEW` | `ADD_OK` |
|---|---|---|---|
| 10 min | 2,326: 0.27, 0.33 | 4,353: 0.76, 0.79 | 5,434: 0.91, 0.93 |
| 1 h | 2,408: 0.27, 0.35 | 4,481: 0.76, 0.73 | 4,823: 0.91, 0.99 |
| 3 h | 2,705: 0.28, 0.36 | 4,010: 0.75, 0.75 | 3,888: 0.91, 0.92 |
| 6 h | 3,469: 0.28, 0.37 | 3,525: 0.74, 0.74 | 2,878: 0.90, 0.96 |
| 12 h | 4,941: 0.28, 0.37 | 2,474: 0.72, 0.68 | 766: 0.90, 0.82 |
| 24 h | 1,991: 0.27, 0.36 | 547: 0.69, 0.63 | 94: 0.90, 0.85 |

NBA and NHL only: at 10 min 0.19 / 0.77 / 0.91 predicted against 0.18 / 0.77 / 0.96 realized (n = 374 / 1,285 / 3,291); at 6 h 0.19 / 0.77 / 0.91 against 0.14 / 0.73 / 0.95 (224 / 965 / 2,002); at 12 h the `ADD_OK` legs fell to 0.71 against 0.90 (569 legs, 11 dates).

The three labels keep their order at every lead. Out to 6 hours the realized values sit close to the predictions. At 12 hours and beyond the `ADD_OK` label over-promises, which matches CLA-187's finding that quotes 12 hours out run 0.8–0.9 points under their mid.

**How stable is a label?** Of 9,871 legs asked at 90¢+ six hours out, 9,063 were still at 90¢+ ten minutes before the start:

| Label at 6 h | n | Same label at 10 min | Moved up | Moved down |
|---|---|---|---|---|
| `ADD_INEFFICIENT` | 3,274 | 51% | 38% to review, 11% to OK | |
| `ADD_REVIEW` | 3,225 | 52% | 43% to OK | 4% to inefficient |
| `ADD_OK` | 2,564 | 81% | | 18% to review, 1% to inefficient |

The average ask fell 0.84¢ and the average mid rose 0.25¢ over those six hours: books tighten into the start. An `ADD_OK` label six hours out is durable. An `ADD_INEFFICIENT` label six hours out is a reason to look again later, not to discard the leg.

### 2.4 Real placed legs, priced at placement

Unique placed legs with a tracker quote at or before the placement stamp, placed before the start, ask 90¢+ (median quote age 55 minutes). For `*PROT` legs the tracker quote is the standard twin's.

| Label at placement | n | Dates | Ask | Hit | Hit − mid at placement (SE) | Predicted κ | Realized κ (SE) |
|---|---|---|---|---|---|---|---|
| `ADD_INEFFICIENT` | 21 | 4 | 0.965 | 0.905 | −2.4 (9.1) | 0.48 | 0.36 (0.33) |
| `ADD_REVIEW` | 248 | 11 | 0.928 | 0.907 | −0.1 (2.0) | 0.77 | 0.77 (0.21) |
| `ADD_OK` | 686 | 12 | 0.918 | 0.916 | +0.5 (0.8) | 0.92 | 0.97 (0.10) |
| All | 955 | 12 | 0.921 | 0.913 | +0.3 (0.8) | 0.87 | 0.90 (0.09) |

| Class | n | Dates | Ask | Hit | Hit − mid at placement (SE) | Predicted κ | Realized κ (SE) |
|---|---|---|---|---|---|---|---|
| NO ceilings | 514 | 10 | 0.921 | 0.928 | +1.7 (0.9) | 0.88 | 1.10 (0.16) |
| Standard YES props | 192 | 7 | 0.917 | 0.896 | −1.3 (2.2) | 0.90 | 0.79 (0.17) |
| Protected floors (to Dec 23) | 62 | 2 | 0.933 | 0.919 | +1.1 (1.2) | 0.72 | 0.83 (0.22) |
| NCAAB lines | 187 | 7 | 0.923 | 0.888 | −2.4 (1.1) | 0.87 | 0.67 (0.07) |

The mid at placement is calibrated on real placed legs as a whole (+0.3, SE 0.8), which closes CLA-176's "inferred" item. The builder already avoids the worst legs: 21 of 955 placed legs carried the bottom label. NCAAB legs ran 2.4 points under the mid at placement, in line with CLA-176 and CLA-175; NCAAB stays out of Kalshi parlays.

### 2.5 Build order, with one leg per player

CLA-176's build test let the same player appear several times. Rebuilt with tight quotes only, one leg per player, NO legs only (NO ceilings and NHL points NO, so no standard YES contract stands in for a `*PROT` leg), and with Dec 26 added. One ticket per slate, legs added in a fixed order until the posted multiple reaches the target.

| Target | Order | Slates | Legs per ticket | Mean ask | Hit | Misses per ticket | Expected survival at mids | Alive | At most one miss |
|---|---|---|---|---|---|---|---|---|---|
| 5x | Highest ask first | 18 | 48.7 | 0.967 | 0.961 | 1.89 | 11.7% | 4 | 8 |
| 5x | Highest `kappa_mid` first | 18 | 16.3 | 0.903 | 0.922 | 1.28 | 17.3% | 4 | 12 |
| 5x | Lowest ask first (still 90¢+) | 18 | 16.1 | 0.901 | 0.921 | 1.28 | 16.7% | 4 | 12 |
| 20x | Highest ask first | 16 | 74.4 | 0.960 | 0.950 | 3.75 | 2.3% | 1 | 2 |
| 20x | Highest `kappa_mid` first | 16 | 31.5 | 0.908 | 0.911 | 2.81 | 4.0% | 3 | 3 |
| 20x | Lowest ask first (still 90¢+) | 16 | 29.7 | 0.903 | 0.912 | 2.63 | 3.8% | 3 | 5 |

Paired difference in misses per ticket, slate by slate (SE):

| Comparison | 5x, NO legs | 20x, NO legs | 5x, either side | 20x, either side |
|---|---|---|---|---|
| `kappa_mid` first minus highest ask | −0.61 (0.34) | −0.94 (0.57) | −0.33 (0.30) | −0.44 (0.48) |
| Lowest ask minus highest ask | −0.61 (0.33) | −1.13 (0.64) | −0.56 (0.27) | −0.69 (0.55) |
| `kappa_mid` first minus lowest ask | 0.00 (0.11) | +0.19 (0.21) | +0.22 (0.10) | +0.25 (0.21) |

Dec 26 alone, NO legs: at 20x the highest-ask ticket held 86 legs and missed 3; the other two held 30 and 29 legs and missed none. At 5x: 58 legs and 2 misses against 16 legs and no miss.

In dollars, at $5 a slate: the 20x tickets cost $80 over 16 slates and would have returned $100 (one win) for the highest-ask build and $300 (three wins) for each of the other two, before the fee. At 5x all three builds won 4 of 18.

Reading:

- Building from the highest asks is the worst of the three in every column, but the gap is z = −1.7 to −1.8, short of the z of 2 that promotion rule P2 requires.
- Sorting by `kappa_mid` adds nothing over simply starting at the 90¢ floor. On either-side tickets it was slightly worse (+0.22, SE 0.10). The ordering is rejected.
- Each leg in the efficient builds is less likely to hit (92% against 96%). They do better as tickets only because they need far fewer legs (16 against 49 at 5x, about 30 against 74 at 20x). This is a statement about ticket survival at an equal payout, not about quote value.

### 2.6 The mid as the leg probability

`p_hat = min(mid, ask)` was CLA-176's probability for every leg. Scored on the 7,120 walk-forward test legs at 90¢+ of CLA-103, against the ask and against the best flat correction (one logit shift per sport, refitted on earlier dates):

| Set | n | Dates | Hit − ask (SE) | Hit − mid (SE) | Brier: ask | Brier: mid | Brier: flat shift | Mid minus flat shift (SE) |
|---|---|---|---|---|---|---|---|---|
| All | 7,120 | 15 | −0.90 (0.19) | +0.15 (0.18) | 0.06200 | 0.06188 | 0.06200 | −0.00012 (0.00006) |
| NBA and NHL | 3,270 | 13 | −0.84 (0.53) | +0.10 (0.51) | 0.06908 | 0.06899 | 0.06912 | −0.00013 (0.00006) |
| NBA NO ceilings | 2,177 | 12 | −0.72 (0.63) | +0.24 (0.62) | 0.06435 | 0.06424 | 0.06440 | −0.00017 (0.00007) |
| NBA standard YES floors | 791 | 12 | −1.72 (0.74) | −0.85 (0.71) | 0.08357 | 0.08345 | 0.08338 | +0.00008 (0.00011) |
| NHL points NO | 302 | 9 | +0.63 (1.52) | +1.56 (1.56) | 0.06523 | 0.06538 | 0.06582 | −0.00044 (0.00019) |
| NCAAB total NO | 819 | 13 | −1.86 (1.39) | −0.55 (1.39) | 0.07715 | 0.07676 | 0.07703 | −0.00027 (0.00022) |
| NCAAB spread NO | 1,795 | 14 | −0.69 (0.40) | +0.40 (0.40) | 0.04344 | 0.04338 | 0.04346 | −0.00008 (0.00011) |

Why the leg's own mid beats a flat haircut: the ask overstates more on wider quotes, and a flat shift cannot follow that.

| Quote width | n | Hit − ask (SE) | Hit − mid (SE) | Hit − flat shift (SE) |
|---|---|---|---|---|
| 1¢ | 2,422 | −0.56 (0.43) | −0.06 (0.43) | +0.56 (0.44) |
| 2¢ | 2,552 | −0.33 (0.30) | +0.67 (0.30) | +0.79 (0.31) |
| 3–4¢ | 1,919 | −1.92 (0.52) | −0.28 (0.52) | −0.81 (0.53) |
| 5¢ and wider | 227 | −2.35 (2.31) | +0.15 (2.31) | −1.25 (2.35) |

On the full Dec 3–25 panel, NBA and NHL: 1¢ quotes −0.5 (0.5) against the ask, 2¢ −0.4 (0.7), 3–5¢ −1.7 (1.0), and quotes wider than 5¢ −17.2 (5.1) on 193 legs (ask 95.5¢, mid 80.5¢, hit 78.2%). The mid was within its error in every width class.

The Brier gain is real but small (0.2% of the score). The mid is already the anchor in the placement path (CLA-184, CLA-103), so this is confirmation, not a change.

### 2.7 Status against promotion rule P2

| P2 condition (fixed in CLA-176) | Status |
|---|---|
| 30 or more new dates | 1 new date. **Not met** |
| Realized κ within 0.10 of predicted in every bucket with 500+ legs; NBA, NHL and NFL each reported | Pooled: met (largest gap 0.06). NBA and NHL only: the 0.80–0.90 bucket is 0.12 off. NFL: no quote history. **Not met** |
| κ-first against highest-ask-first, same slate and target, z of 2 or more | z = −1.8 and −1.7. **Not met** |
| Kill: bucket order inverts in the pooled set | Did not happen in any of five views |
| Kill: mid minus hit above 1.5 points at 90¢+ | −0.15 walk-forward; −1.8 on Dec 26 (hit above mid) |

The label stays in shadow. Section 8 collapses it to two labels and drops the build order.

---

## 3. The 90%+ classes on placed legs, through Dec 26

Unique placed legs asked from 90¢ to 99.5¢ (`CLA-175_scripts/tl.jsonl`; its class rule differs slightly from CLA-176's, so counts differ by 1–2%).

| Class | To Dec 25: n | Dates | Ask | Hit | Hit − ask (SE) | Brier at ask | κ at ask | Dec 26: n | Ask | Hit |
|---|---|---|---|---|---|---|---|---|---|---|
| NO ceilings | 1,639 | 24 | 0.931 | 0.931 | 0.0 (0.6) | 0.0640 | 1.01 | 46 | 0.913 | 45 of 46 |
| Protected floors | 275 | 5 | 0.932 | 0.880 | −5.2 (0.5) | 0.1066 | 0.56 | 124 | 0.941 | 112 of 124 (90.3%) |
| Tail NO | 235 | 16 | 0.924 | 0.932 | +0.8 (1.3) | 0.0634 | 1.13 | 13 | 0.919 | 13 of 13 |
| Game-line YES | 212 | 19 | 0.926 | 0.896 | −3.0 (2.4) | 0.0935 | 0.70 | 4 | 0.930 | 4 of 4 |
| Standard YES props | 671 | 31 | 0.928 | 0.926 | −0.2 (0.9) | 0.0691 | 0.97 | 7 | 0.930 | 6 of 7 |
| **All 90¢+** | 3,060 | 40 | 0.929 | 0.923 | −0.6 (0.5) | 0.0707 | 0.92 | 195 | 0.932 | 181 of 195 (92.8%) |
| Legs at 98¢+ | 124 | 10 | 0.984 | 0.976 | −0.8 (2.4) | 0.0240 | 0.65 | 26 | 0.985 | 26 of 26 |

Dec 26 by sport: NBA 148 legs, 91.9% against 93.6¢; NFL 16 of 18; NHL 27 of 27; NCAAF 2 of 2. Dec 26 Brier at the ask: 0.0659 for all 195 legs, 0.0858 for protected floors.

The forward day repeats the earlier picture. NO ceilings and tail NO legs met or beat their asks. Twelve of the fourteen misses at 90¢+ were protected floors, which ran 3.8 points under their ask (κ 0.60, against 0.56 before).

One audit note: seven standard (non-`*PROT`) YES player props at 90¢+ appear on Dec 26 tickets, and one of them was the only miss on a 27-leg, $5.00 ticket. I did not check whether a `*PROT` contract was listed for those rungs.

---

## 4. Protected floors against the standard twin (P4)

CLA-176 set `p_hat` for a `*PROT` YES leg to the standard twin's mid and wrote rule P4: promote at 12 dates and 1,000 legs with hit within 1.5 points of the twin mid; **if hit minus twin mid is below −3 points with z of 2.5 or more, escalate to the placer and do not auto-tighten.**

Unique placed protected floors asked at 90¢ or more and below 100¢, with a tight twin quote (241 of 374):

| Set | n | Dates | `*PROT` ask | Twin mid | Hit | Hit − ask (SE) | Hit − twin mid (SE) | Brier: ask / twin mid |
|---|---|---|---|---|---|---|---|---|
| All | 241 | 5 | 0.931 | 0.904 | 210 (87.1%) | −6.0 (0.9) | −3.2 (0.8) | 0.1140 / 0.1113 |
| Twin mid 90¢+ | 135 | 5 | 0.945 | 0.922 | 125 (92.6%) | −1.9 (2.1) | +0.4 (2.1) | 0.0683 / 0.0680 |
| Twin mid below 90¢ | 106 | 4 | 0.913 | 0.880 | 85 (80.2%) | −11.1 (1.4) | −7.8 (1.8) | 0.1721 / 0.1665 |

Chronological split, same fixed 90¢ line:

| Period | Twin mid 90¢+ | Twin mid below 90¢ |
|---|---|---|
| Dec 21–25 (4 dates) | 82 of 88 (93.2%) | 61 of 77 (79.2%) |
| Dec 26 (forward day) | 43 of 47 (91.5%) | 24 of 29 (82.8%) |

Below-90¢ twins by date: Dec 21, 27 of 34; Dec 23, 27 of 35; Dec 25, 7 of 8; Dec 26, 24 of 29.

At a `*PROT` ask of 85¢+ (n = 371), by twin mid: 90¢+ hit 92.8% against 92.2¢ (n = 138); 87–90¢ hit 81.3% against 88.4¢ (n = 107, −7.1, SE 1.6); below 87¢ hit 83.3% against 84.2¢ (n = 126, −0.8, SE 1.7).

Reading:

- The kill condition of P4 is met on its face: −3.2 points, z = −4.0. With five date clusters that z is fragile, so the right action is exactly the one P4 prescribes: tell the placer, change nothing automatically.
- The twin mid is calibrated where it is 90¢+ and where it is under 87¢. The shortfall is concentrated where the twin sits just under 90¢ while the `*PROT` ask sits above it. Those legs clear a 90¢ screen only because of the protection premium (2.8¢ on average here). CLA-171 first reported this pattern; this brief adds the clustered errors, the bands and the forward-day split.
- The difference between the two groups is 12.4 points (z about 2.8 without clustering). Only 4.2 points of it is explained by the twin mids themselves.
- In efficiency terms every protected floor is expensive: predicted κ 0.70, realized 0.52. With a twin mid of 90¢+ the realized value was 0.74; below 90¢ it was 0.41. Of the 241 legs, 215 carry the `ADD_REVIEW` or `ADD_INEFFICIENT` label. That is the price of the standing rule and is recorded, not acted on.
- The rule that follows keeps `*PROT` on every YES player prop: **a protected floor counts as a 90%+ leg only when its standard twin's mid is 90¢ or higher. Otherwise take a different player's protected floor.** It does not move to a tighter rung on the same player.

What is not established: the cause (a selection effect at the 90¢ screen is my reading), behaviour over more than five dates, and the result with the twin quote captured at placement instead of at the last pre-game snapshot. On the 62 protected floors where a quote at placement exists (two dates to Dec 23), hit minus twin mid was +1.1 (1.2).

---

## 5. Ticket level

### 5.1 Misses per ticket through Dec 26

| Period | Tickets | Stake | Ticket-legs | Misses | No miss | One miss | Two | Three or more | Median legs |
|---|---|---|---|---|---|---|---|---|---|
| To Dec 25 | 522 | $1,284.69 | 16,465 | 2,839 | 10 | 39 | 49 | 424 | 27 |
| Dec 26 | 38 | $203.65 | 1,718 | 248 | 0 | 1 | 0 | 37 | 39 |
| All | 560 | $1,488.34 | 18,183 | 3,087 | 10 | 40 | 49 | 461 | 29 |

The first row has five fewer tickets than CLA-176's 527 because this table keys on the short ticket id; legs and misses are identical. On Dec 26 the median ticket held 39 legs, 14.4% of ticket-legs missed and no ticket survived.

The 40 legs that were the only miss on their ticket: standard YES props 18, NO ceilings 9, tail legs 7, protected floors 5, moneyline 1. Of the 36 with an ask, 19 were below 90¢, 11 at 90–93¢, 1 at 96¢ and 5 at 97¢ or above.

### 5.2 Was any ticket protected against one miss?

CLA-176 could not confirm it and carried a `lambda_one_miss` field for it. Three checks, all from files:

| Check | Result |
|---|---|
| Settlement of fills with complete leg grades (`obs.jsonl`, all sports, since the settlement rule does not depend on sport) | No miss: 10 fills, 10 won. Exactly one miss: 33 fills on 23 days (13 of them all core-sport), $73.17 staked, $4,398.05 face payout, **none won, $0 returned**. Two or more: 426 fills, none won |
| Collection prefix of every combo ticker in the ledger | `KXMVECROSSCATEGORY-` 4,378 hits, `KXMVECROSSCATEGORY0-` 192. No `1MISS`, `2MISS` or `SHARD1` |
| Ledger flag `protected_picks` | Present on 29 ticket rows, true on all; `protected_picks_count` equals the number of `*PROT` tickers on all 29 |

So in the ledger "Protected Picks" means the `*PROT` contracts, and no placed ticket had a free miss. GB-145 (line 9 of `all_sport_booster_universe.md`) describes the one-miss collection as "i.e. Protected Picks"; that is a different product, and nothing on file shows it was ever bought or quoted with leg asks. The λ arithmetic of CLA-176 section 5.3 is correct as algebra and describes a ticket type that has not been used. The field is removed from the shadow record. The standing rule is satisfied under the ledger's meaning; the owner should confirm that this is the intended one.

Recorded revenue of the ten no-miss fills is $58.56. Three Dec 15 winners carry zero revenue in the ledger (earlier notes record cash-outs as wins), so the $201.41 face payout used below overstates cash received.

### 5.3 Near-certain legs on real tickets

CLA-176 called legs at 98¢+ "the least efficient legs to add". What they did on the 560 real tickets, at three cut points (not chosen after the fact; all three are shown):

| Legs asked at | Tickets holding one (stake) | Ticket-legs | Mean ask | Misses | Miss rate implied by ask | Tickets whose only misses were such legs | Winners and face payout had those legs been left off |
|---|---|---|---|---|---|---|---|
| 95¢+ | 147 ($269.93) | 1,318 | 0.965 | 63 (4.8%) | 3.5% | 7 ($13.59 staked) | 17, $477.15 |
| 97¢+ | 75 ($157.60) | 560 | 0.979 | 17 (3.0%) | 2.1% | 5 ($9.60 staked) | 15, $461.08 |
| 98¢+ | 37 ($100.78) | 320 | 0.986 | 4 (1.3%) | 1.4% | 1 ($2.49 staked) | 11, $311.07 |
| As placed | | | | | | | 10, $201.41 |

The replay removes the legs at full credit, so every winner's payout is cut by those legs' multiple. The five tickets at the 97¢ cut:

| Slate | Legs | Stake | Face payout | The only miss | Multiple the 97¢+ legs had added |
|---|---|---|---|---|---|
| Oct 28 | 42 | $2.49 | $122.54 | NBA assists YES, 99¢ | 1.22 |
| Nov 2 | 38 | $1.39 | $18.91 | NBA rebounds YES, 97¢ | 1.03 |
| Nov 2 | 37 | $1.39 | $16.52 | NBA assists YES, 97¢ | 1.15 |
| Nov 2 | 33 | $1.39 | $13.74 | NBA rebounds YES, 97¢ | 1.13 |
| Nov 15 | 56 | $2.94 | $168.89 | NFL receiving yards NO, 97¢ | 1.44 |

Reading: the legs asked at 97¢+ supplied 0.5% of all log-multiple on these tickets and were the sole cause of death of five of them. That is three slates, all before December, with three tickets from one slate, so the dollar figure is an illustration and not an estimate. The supporting statistics are the miss rates: 3.0% realized against 2.1% implied on ticket-legs, 12 misses in 268 unique placed legs at 97¢+ (CLA-177), and 95.6% against 98.3¢ on tight tracked NBA and NHL legs at 98¢+. A near-certain leg is the most likely leg to hit and still the worst trade of survival for payout.

---

## 6. Price side: the credit table and a same-day anchor (P1)

CLA-176's table of credit by posted multiple was refitted day by day exactly as before (255 test quotes, 16 days; error 0.286 log units against 0.547 for "every leg pays 1/ask"). P1 asks for 15 new slates and 150 new quotes at 20x or more. There are none after Dec 26, so P1 cannot advance.

CLA-176 noted that the level drifted on Dec 26. Measured over all test days, the day-average pricing error above 20x posted ranged from −0.44 (Dec 22) to +0.71 (Dec 12), with a standard deviation of 0.30 across 15 days. Most of the table's error is therefore a day effect, and a day effect can be learned from the first quote of the day.

**Anchor tested:** for a quote at time `t`, take the errors of that day's earlier quotes in the same posted region on other tickets, and add `sum(errors) ÷ (count + 1)` to the table's prediction.

| Posted multiple | Test quotes with an earlier same-day quote | Days | Error, table alone | Error, table plus anchor |
|---|---|---|---|---|
| Below 20x | 48 | 3 | 0.056 | 0.055 |
| 20x – 300x | 79 | 13 | 0.260 | 0.165 |
| 300x – 3,000x | 70 | 15 | 0.476 | 0.353 |
| Above 3,000x | 12 | 6 | 0.252 | 0.183 |
| **20x and above, GB-145 rows excluded** | 161 | 15 | 0.354 | **0.248** |

The anchor was better on 13 of 15 days. In price terms a typical miss falls from a factor of 1.42 to 1.28. Same-day tickets share many legs, so part of the gain is ticket overlap and not a market-wide level; the anchor excludes earlier quotes on the same ticket but not on near-copies.

This is accounting for payout, not a leg-selection input. Break-even hit rates for an added leg (`ask^credit`, CLA-176 section 3.3) are unchanged.

---

## 7. Dabble 16-leg slips

`CLA-111_scripts/wf_slips.jsonl` ends on Dec 25, the same slips CLA-176 used, so there is no forward data. A Dabble slip is always exactly 16 legs at a fixed payout table. There is no price per leg, so κ and the labels do not apply, and the only lever is each leg's hit probability. CLA-176 section 6 stands unchanged: no swap rule is supported.

---

## 8. Implementable output

### 8.1 Decisions

| Item | Decision | Evidence |
|---|---|---|
| `p_hat = min(mid, ask)` for a standard leg | **Confirmed; already the anchor** | Section 2.6 |
| `kappa_mid` three-label scheme | **Collapse to two labels, stay in shadow** | Sections 2.1–2.4, 2.7 |
| κ-first build order | **Reject** | Section 2.5 |
| "Do not build from the highest asks" and `NEAR_CERTAIN` (ask 97¢+) | **Shadow advisory** | Sections 2.2, 2.5, 5.3 |
| `PROT_TWIN_LT90` | **Escalate to the placer now; shadow flag** | Section 4 |
| `lambda_one_miss`, `dln_surv_one_miss` | **Remove** | Section 5.2 |
| Credit table by posted region | **Stay in shadow; add `day_anchor`** | Section 6 |
| Same-game surcharge, same-game hit-rate flag | **Unchanged from CLA-176** (price note; rejected) | No new evidence |

Nothing here removes, blocks or reorders a leg in production.

### 8.2 Feature definitions

All from one book read per leg, taken at build time.

| Field | Definition |
|---|---|
| `mid`, `width` | `(ask + bid) / 2` when `bid > 0`; `ask − bid` |
| `p_hat` | Standard leg: `min(mid, ask)`. `*PROT` YES leg: `min(twin_mid, ask)`; null when no tight twin quote exists |
| `kappa_mid` | `ln(ask) / ln(p_hat)` |
| `label` | `ADD_INEFFICIENT` if `width > 0.05` or `kappa_mid < 0.60`; else `ADD_OK` |
| `near_certain` | `ask >= 0.97` |
| `prot_twin_lt90` | `*PROT` YES leg with `ask >= 0.90` and `twin_mid < 0.90` |
| `prot_twin_missing` | `*PROT` YES leg with no twin quote at most 5¢ wide |
| `ticket_kappa` | `sum(ln ask) / sum(ln p_hat)` over the ticket's legs |
| `exp_survival` | `product(p_hat)`; equals `posted^(−1/ticket_kappa)` |
| `credit_hat` | CLA-176 table: 1.00 below 20x posted, 0.946 to 300x, 0.579 to 3,000x, 0.187 above |
| `day_anchor` | `sum(e) / (n + 1)` over the day's earlier quotes in the same posted region on other tickets, `e = ln(quote multiple) − table prediction`; 0 when there is none |

### 8.3 Thresholds

| Label | Condition | Evidence |
|---|---|---|
| `ADD_INEFFICIENT` | Width above 5¢, or `kappa_mid` below 0.60 | Realized κ 0.39 (0.11) tight, 0.12 (0.04) wide, against 0.96 (0.05) for the rest; held on Dec 26, at every lead to 6 h and at placement |
| `NEAR_CERTAIN` | Ask 97¢ or higher | 95.6% against 98.3¢ (n = 321); 17 misses in 560 real ticket-legs |
| `PROT_TWIN_LT90` | Section 8.2 | 80.2% (n = 106) against 92.6% (n = 135); Dec 26: 82.8% against 91.5% |
| `RECHECK_LATER` | `ADD_INEFFICIENT` read more than 3 h before the start | Of labels read 6 h out, 49% had cleared 10 min before the start (n = 3,274) |
| `STALE_BOOK` | Label read 12 h or more before the start | `ADD_OK` realized 0.82 against 0.90 predicted at 12 h |

The `ADD_REVIEW` label and the 0.85 threshold are dropped: 0.77 (0.15) against 0.96 (0.05) is not a separation.

### 8.4 Pseudocode

```
for each candidate leg L (one book read, taken at build time):
    width = ask - bid ; mid = (ask + bid) / 2
    if L is a *PROT YES leg:
        twin = book of the standard contract (same player, stat, rung)
        if twin missing or twin.width > 0.05: p_hat = null ; flag prot_twin_missing
        else: p_hat = min(twin.mid, ask) ; flag prot_twin_lt90 if ask >= 0.90 and twin.mid < 0.90
    else:
        p_hat = min(mid, ask)
    kappa_mid = ln(ask) / ln(p_hat)            when p_hat is not null
    label = ADD_INEFFICIENT if width > 0.05 or kappa_mid < 0.60 else ADD_OK
    near_certain = ask >= 0.97
    recheck_later = label == ADD_INEFFICIENT and hours_to_start > 3

for each built ticket T:
    posted       = 1 / product(ask_i)
    ticket_kappa = sum(ln ask_i) / sum(ln p_hat_i)
    exp_survival = product(p_hat_i)
    region       = CLA-176 posted region of T
    ln_quote_hat = table(region, ln posted) + day_anchor(region, now)
    advisory lines (shadow, nothing is blocked):
        legs with near_certain or label ADD_INEFFICIENT
        legs with prot_twin_lt90: "replace with a different player's protected floor whose twin mid is 0.90+"

after each quote the placer receives:
    e = ln(quote multiple) - table(region, ln posted)
    append (time, region, ticket, e) to today's anchor list
```

Standing rules sit ahead of all of this in the eligibility step: `*PROT` on every YES player prop, Protected Picks on, exactly 16 legs on a Dabble slip, exposure caps, and a different player when a safer ceiling rung is capped.

### 8.5 Prototype

`research/claude_architect/reports/CLA-207_scripts/cla207_followthrough.py`: standard library only; functions `leg_record`, `ticket_record`, `day_anchor`, `selftest`. Golden values checked by `jq`: `kappa_mid` 0.4647 for a 98.5¢ ask over a 96.8¢ mid; survival 0.0399 at 20x and κ 0.93; anchor 0.20 from errors 0.2 and 0.4. **Not executed** (the runner refuses `python3`). Run `python3 -I cla207_followthrough.py selftest` first. The `jq` programs behind every table are in `CLA-207_scripts/README.md`.

### 8.6 Shadow-output schema

`marginal_leg_shadow.v2`, one JSON line per candidate leg per built ticket, proposed path `research/shadow/marginal_leg/<slate date>.jsonl` (not created here). Changes against v1 are marked.

| Field | Type | Meaning |
|---|---|---|
| `schema` | string | `marginal_leg_shadow.v2` |
| `ts_utc`, `slate`, `ticket_tag`, `rung` | string | When, slate, ticket, rung |
| `ticker`, `side`, `series`, `game`, `sport`, `leg_class` | string | The leg |
| `ask`, `bid`, `mid`, `width` | number | Book at build time |
| `twin_ticker`, `twin_bid`, `twin_ask`, `twin_mid`, `twin_quote_age_s` | string, number | **New.** `*PROT` YES legs only, captured at build time |
| `hours_to_start` | number | **New** |
| `p_hat`, `kappa_mid` | number | Section 8.2 |
| `label` | string | **Changed:** `ADD_INEFFICIENT` or `ADD_OK` |
| `near_certain`, `prot_twin_lt90`, `prot_twin_missing`, `recheck_later` | boolean | **New** |
| `base_legs`, `base_posted`, `region`, `same_game`, `crosses_knee` | number, string, boolean | Ticket before the leg (as v1) |
| `credit_hat`, `dln_posted`, `dln_quote_hat`, `breakeven_p`, `margin_pp` | number | As v1 |
| `day_anchor`, `day_anchor_n` | number | **New.** Anchor value and the number of quotes behind it |
| `ticket_kappa`, `exp_survival` | number | **New.** Repeated on each leg row of the ticket |
| `quote_before`, `quote_after`, `best_maker_before`, `best_maker_after`, `n_quotes_after` | number, string | Filled only when the order-authorised placer re-quotes |
| `result` | 0, 1 or null | Filled at grading |
| `stake_usd`, `payout_usd` | number | Dollars for the built ticket |
| **Removed** | | `lambda_one_miss`, `dln_surv_std`, `dln_surv_one_miss` |

### 8.7 Promotion criteria

CLA-176's rules stay in force where unchanged. Amendments are fixed now.

| Rule | Promote when | Kill when | Status today |
|---|---|---|---|
| P1 credit table, now with anchor | 15+ new slates and 150+ new quotes at 20x or more; anchored error at most 0.30 log units and below the un-anchored table on two thirds of days; below 20x the full-credit error stays at most 0.05 | Anchored error above the un-anchored error over 10 new days | 0 new slates. Shadow |
| P2 `ADD_INEFFICIENT` | 30+ new dates; realized κ of labelled tight legs below 0.70 and below the unlabelled legs with a jackknife z of 2.5 or more, in NBA and in NHL separately; NFL reported once quotes exist | Realized κ of labelled legs at or above the unlabelled legs over 30 new dates, or mid minus hit above 1.5 points at 90¢+ | 1 new date. Shadow |
| P2b build order | Rejected. Reopen only if κ-first beats lowest-ask-first by a paired z of 2 on 30+ slates | n/a | Rejected |
| P3 same-game hit-rate flag | As CLA-176 | n/a | Rejected |
| P4 `PROT_TWIN_LT90` | 12+ dates and 400+ protected floors with the twin quote captured at build time; the below-90¢ group at least 5 points under the 90¢+ group with a date-clustered z of 2.5 or more | Gap under 2 points after 12 dates | Kill condition of the old P4 met; escalated. 5 dates, 241 legs |
| P5 one-miss pricing | Closed. Reopen only if the owner chooses to use the one-miss collection and the placer logs 30 quotes with every leg's same-second ask | n/a | Closed |
| P6 `NEAR_CERTAIN` | 30+ new dates; tight NBA, NHL and NFL legs at 97¢+ hit at least 1.5 points under their ask with a date-clustered z of 2.5 or more | Hit within 0.5 points of ask over 30 new dates | Shadow |

Promotion means "show as an advisory line in the pre-bet audit". A blocking gate needs a separate brief.

---

## 9. Pre-bet and post-mortem audit hooks

**Pre-bet (advisory, shadow):**

1. Protected floors flagged `PROT_TWIN_LT90`, each with its ask, twin mid and premium. Example with made-up numbers: "YES 6+ rebounds `*PROT`, ask 92¢, twin mid 88.5¢: counts as an 88% leg; replace with another player's protected floor."
2. Protected floors with no twin quote (`prot_twin_missing`): probability unknown, list them.
3. Legs flagged `NEAR_CERTAIN` or `ADD_INEFFICIENT`, with the payout each adds and the survival it costs.
4. Ticket line: posted multiple, `ticket_kappa`, `exp_survival`, predicted quote with and without the day anchor.
5. YES player props that are not `*PROT` (section 3 found seven on Dec 26).

**Post-mortem (per dead ticket):**

1. Whether a miss was the only miss, and its flags at build time. Base rates: 40 only-misses on 560 tickets; 5 of 36 priced ones were asked at 97¢+.
2. Protected-floor misses split by twin mid at build time, to feed P4.
3. Running realized κ for labelled and unlabelled legs, by sport, to feed P2.
4. Pricing error of each quote against the table and against the anchored table, to feed P1.

---

## 10. Verified, inferred, not verified

**Verified by a `jq` pass in this session**

- Every table in sections 2 to 6, from the files in section 1.2.
- CLA-176's price walk-forward golden values (255 rows, 0.547, 0.286) and its three prototype golden values.
- No `1MISS` string in `data/real_kalshi_combos.jsonl`; collection prefixes; the `protected_picks` counts; settlement of one-miss fills.

**Taken from earlier briefs, not re-derived**

- The extracts themselves (CLA-079, 090, 103, 171, 174, 175, 182, 187). In particular the Dec 26 tracked panel was graded from box scores by a model round, not from Kalshi settlement.
- Credit by posted region and break-even hit rates (CLA-176); 268 unique legs at 97¢+ with 12 misses (CLA-177); twin outcomes identical in 123 of 123 ledger pairs (CLA-171).

**Inferred**

- That the protected-floor shortfall at twin mids of 87–90¢ is a selection effect of screening on the `*PROT` ask. The split is measured; the cause is not.
- That the ledger's `protected_picks` flag is the meaning intended by the standing rule.
- Jackknife errors on κ treat dates as independent; z values comparing two labels on the same dates are approximate.

**Not verified, or not testable here**

- The label in NFL, NCAAF and MLB, and on NBA or NHL tail totals: no bid-and-ask history joined to outcomes.
- The protected-floor rule with twin quotes captured at placement on more than two dates.
- Any price for the one-miss collection.
- The prototype's behaviour.
- Whether a `*PROT` contract was available for the seven standard YES props placed on Dec 26.

---

## 11. Standing-rule check

- Scope: NBA, NFL, NHL, NCAAB, NCAAF, MLB only. NCAAB is reported in its own rows and stays out of Kalshi parlays.
- Protected Picks stays on for every Kalshi parlay and `*PROT` stays mandatory on every YES player prop. The protected-floor rule chooses among `*PROT` legs; it never swaps one for a standard contract. Section 5.2 reports what the name refers to in the files and asks the owner to confirm; it proposes no change.
- A capped or flagged rung is replaced by a different player's rung, never by a tighter rung on the same player.
- Dabble slips stay at exactly 16 legs; section 7 proposes no change.
- Hit probability and calibration came first: the headline tests are hit rate against ask and mid, Brier score and realized ticket survival. Payout effects are reported as accounting.
- Stakes and payouts are in dollars.
- No database, no RFQ, no order, no production edit, no commit, no push. Files written: this report and two files under `CLA-207_scripts/`.
