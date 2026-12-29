# CLA-176 — Walk-Forward Validation: Marginal effect of adding one leg (best quote)

Brief: CLA-176 (Worker 4). Author: Claude (Chief Quant & Pre-Live Auditor). Written 2026-12-27, 01:03–01:24 PT.
Reference input: `research/discovery/all_sport_booster_universe.md` (GB-145), section 3, table "Marginal effect of adding one leg (best quote)".
Status: research / spec / prototype only. No database was opened, no RFQ was sent, no order was placed, no production file was changed, nothing was committed.

---

## 0. Verdict and summary

**Verdict: REJECT for live use. The marginal-leg table does not improve realized hit rate or calibration of any leg class. Three accounting fields from it go to SHADOW (section 7).**

The GB-145 table makes three claims. Each was tested chronologically on files already on disk.

| Claim in the GB-145 table | Walk-forward result | Decision |
|---|---|---|
| An independent 85–99¢ leg adds its full 1/ask to the payout | True only while the ticket's posted multiple is below 20x (mean absolute error 0.044 log units, 56 test quotes, 8 days). Above 20x the best quote paid 95%, 58% and 19% of each added leg's log-odds, and the full-credit rule missed by 0.34, 0.74 and 2.14 log units | **Reject as a general rule.** Shadow a credit table by posted multiple |
| Same-game legs are haircut, so prefer independent legs | The price penalty shows in history too (9 of 10 same-day comparisons). The hit rate does not follow: legs that were the only leg from their game ran 2.1 points under their ask, same-game legs 0.2 over. The shortfall is all NCAAB game-level legs; in the other five sports solo legs ran +0.8 (2.0) and same-game legs +0.1 (0.4) | **Reject as a hit-rate signal.** Keep as a price note only |
| A 99–100¢ leg adds about +1% and can cost payout if the best maker leaves | Legs asked at 98¢ and above add 1.5% of multiple and cost 2.9% of survival (1,664 tracked legs: ask 0.985, hit 0.971). They are the least efficient legs to add | **Supported, and stronger than stated.** Shadow a per-leg efficiency field |

What the reader should take away:

1. **Leg selection is unchanged.** Adding the marginal-leg class (independent or same-game) or a "pays for itself" flag to the ask left the walk-forward Brier score unchanged to four decimals: 0.0708 against 0.0707 on 2,905 legs asked at 90¢+ over 35 test dates.
2. **The 90%+ classes, on unique placed legs (section 4.1):** NO ceilings hit 93.2% against a 93.1¢ ask (n = 1,609); tail total and spread NO legs 93.1% against 92.4¢ (n = 232); standard YES props 92.6% against 92.8¢ (n = 659); `*PROT` YES floors 87.6% against 93.2¢ (n = 266, five dates).
3. **What decides the cost of one more leg is its half-spread, not its independence.** The ratio `ln(ask) ÷ ln(mid)` predicted, out of sample, how much survival each unit of multiplier cost: predicted 0.48 / 0.75 / 0.86 / 0.93 against realized 0.47 / 0.81 / 0.86 / 0.93 across four buckets (9,567 tracked legs at 90¢+).
4. **At a fixed 20x posted target, building from the highest asks is the worst build.** It needed 73 legs and had 2.3% expected survival; a build from tight-spread 90–92¢ legs needed 30 legs and had 4.0%. Realized over 17 slates: 0 against 1 ticket alive, 3.71 against 3.06 misses per ticket.
5. **In dollars.** A $5 ticket at 500x posted is quoted about 257x ($1,286). One more independent 92¢ leg raises that by 4.9% ($63), not 8.7%, and the leg must hit 95.3% to pay for itself. Tracked 90–95¢ legs hit 91.3%.
6. **Real tickets rarely die by one leg.** Of 2,839 missed ticket-legs on 527 graded tickets ($1,292.14 staked), 39 were the only miss on their ticket.
7. **Sports covered.** NBA, NHL and NCAAB carry the result. NFL has 230 priced placed legs at 90¢+, NCAAF 30, MLB none, so for those three the test is thin or impossible, not passed.

Everything was computed with inline `jq` (the runner refuses `python3` and `duckdb`). The Python prototype beside this report was written by hand and **has not been executed**.

---

## 1. What was tested, on which data

### 1.1 Terms

- **Posted multiple**: 1 ÷ product of the legs' side asks. `u = ln(posted)`.
- **Quote multiple**: 1 ÷ best quoted buyer price, before the fee.
- **Keep**: quote multiple ÷ posted multiple.
- **Credit**: the share of an added leg's `ln(1/ask)` that the quote actually paid. 100% means the leg was paid at full standalone odds.
- **κ (kappa)**: `ln(1/ask) ÷ ln(1/hit rate)`. Log-multiple bought per unit of log-survival spent. Above 1 the leg pays for itself at full credit; below 1 it costs more survival than it buys.
- **Solo leg**: the only leg from its game on that ticket. **Stacked leg**: its game has two or more legs on the ticket.
- **Leg classes** (from the series and side): NO ceilings (player-prop NO), standard YES props, protected floors (`*PROT` YES), tail NO (total, spread, team-total or margin NO), total YES floors, team YES (moneyline or spread YES).
- All "±" figures in brackets are standard errors clustered by game date, in percentage points.

### 1.2 Data

| File | Rows used | Dates | Use |
|---|---|---|---|
| `CLA-079_scripts/obs.jsonl` | 409 core-sport combo observations with every leg ask known: 246 fills, 127 unfilled quotes, 36 GB-145 RFQs | 21 days, Oct 21 – Dec 26 | Price side |
| `CLA-076_scripts/haircut_seed_obs.jsonl` | 31 single-leg GB-145 additions with every leg's book read in the same second | Dec 26 | Price side |
| `CLA-101_scripts/tickets.jsonl` | 527 graded core-sport tickets, 16,465 graded ticket-legs, 7,669 unique priced legs (ask 0.03–0.995) | 46 leg dates to Dec 25 | Outcome side, ticket level |
| `CLA-103_scripts/panel_trk.jsonl` | 17,868 tracked Kalshi legs asked at 80¢+ with a pregame ask and mid: NBA props 8,097, NCAAB lines 8,490, NHL points 1,281 | 20 dates, Dec 3–25 | Candidate universe |
| `CLA-171_scripts/dec26_legs.jsonl` | 392 priced graded legs of the Dec 26 tickets | Dec 26 | Forward holdout |
| `CLA-111_scripts/wf_slips.jsonl` | 54 fully graded 16-leg Dabble slips | 28 dates | Dabble |

New extracts written by this brief: `CLA-176_scripts/tl.jsonl` (ticket-leg table with class and legs-per-game), `nested_pairs.jsonl`, `README.md` (programs), `cla176_marginal_leg.py` (prototype, not executed).

### 1.3 Method

- **Chronological only.** Every fitted number uses rows dated strictly before the row it scores. Price side: expanding window by day, first test day Dec 2 (255 test rows, 16 days). Outcome side: expanding window by leg date, first test date Nov 1 (7,282 test legs, 41 dates).
- **Fixed-rule tests need no fit.** The GB-145 full-credit rule, the solo/stacked flag and the mid-based efficiency ratio use only the pregame book, so every date is out of sample for them.
- **Scores:** hit rate against ask and mid, Brier score, mean absolute error in log units for prices, sample sizes and date counts in every table.

### 1.4 Limits that bound every conclusion

- GB-145 is one evening, one four-leg base ticket at 1.3x, one same-game game. It cannot say anything about tickets above 20x on its own.
- Placed legs are a selected set. The tracked universe is not, but it has no `*PROT` tickers and no NBA or NHL totals or spreads.
- `*PROT` YES results rest on five to seven dates, three of them large.
- No row of `data/real_kalshi_combos.jsonl` contains the string `1MISS` (checked 01:08 PT). I could not confirm from files that any placed ticket used the one-miss (Protected Picks) collection, so the price of an added leg under Protected Picks is unmeasured.
- NCAAB is a core sport for this brief and is reported, but always in its own rows, because GB-145 keeps it out of Kalshi parlay recommendations.

---

## 2. The feature under test

For a ticket `T` and a candidate leg `ℓ` read from the same book snapshot:

| Field | Definition |
|---|---|
| `dln_posted` | `−ln(ask_ℓ)` |
| `same_game` | 1 if a leg of `T` shares the game with `ℓ` |
| `credit_hat` | Marginal credit for the region of `T`'s posted multiple (section 3.3) |
| `dln_quote_hat` | `credit_hat × dln_posted`, minus 0.057 if `same_game`, minus 0.17 if the addition crosses 20x posted |
| `p_hat` | The leg's mid, never above its ask. For a `*PROT` YES leg, the standard twin's mid when available |
| `breakeven_p` | `exp(−dln_quote_hat)`: the hit rate at which the leg neither adds nor removes expected payout |
| `kappa_mid` | `ln(ask) ÷ ln(mid)` |
| `lambda_one_miss` | `s ÷ (1 + s)`, `s = Σ (1 − p_i) ÷ p_i` over the legs of `T` (section 5.3) |

The GB-145 table is the special case `credit_hat = 1` for independent legs and about 0.94 for same-game legs. The questions are whether that special case predicts later quotes, and whether any of these fields says something about which legs hit.

---

## 3. Price side: does one more leg pay 1/ask?

### 3.1 GB-145 re-read under a same-second control

GB-145 compared each variant with a base quote interpolated in time while the base moved by about 1.7%. Each RFQ record also holds every leg's ask at the same second, so the cleaner measure is best-maker price ÷ product of same-second asks (CLA-076 extract, maker `3bfc7aa4`).

| Relation of the added leg | n | Maker quoted | Median credit | Range |
|---|---|---|---|---|
| Other sport | 14 | 14 | 1.000 | 0.940 – 1.022 |
| Other game, same sport | 5 | 4 | 1.000 | 0.991 – 1.001 |
| Same game | 12 | 8 | 0.944 | 0.928 – 0.990 |

Same-game additions carried a price about 5.9% above the product of asks (median log ratio 0.059 against 0.002 for independent legs), and the maker declined 4 of 12. This confirms the table at a 1.3x ticket. n = 31, one evening.

### 3.2 Walk-forward on real fills and quotes

Rule under test: `ln(quote) = ln(posted)`, that is, every leg is paid at full credit. Comparator: a straight line `ln(quote) = α + β·u` per region, refit each test day on earlier days only.

| Posted multiple | Test rows | Days | Median keep | Mean error of the rule (log) | MAE, full-credit rule | MAE, walk-forward fit | Last-fold fit |
|---|---|---|---|---|---|---|---|
| Below 20x | 56 | 8 | 1.00 | −0.019 | **0.044** | 0.056 | 0.031 + 0.968·u |
| 20x – 300x | 94 | 15 | 0.80 → 0.70 | −0.313 | 0.338 | **0.262** | −0.070 + 0.946·u |
| 300x – 3,000x | 85 | 15 | 0.63 → 0.48 | −0.732 | 0.737 | **0.455** | 1.952 + 0.579·u |
| Above 3,000x | 20 | 8 | 0.14 | −2.137 | 2.137 | **0.324** | 4.995 + 0.187·u |
| All | 255 | 16 | | | 0.547 | **0.286** | |

Median keep by finer bucket (test rows): below 5x 0.998 (n = 40); 5–20x 1.002 (16); 20–100x 0.796 (46); 100–300x 0.702 (48); 300–1,000x 0.625 (45); 1,000–3,000x 0.478 (40); above 3,000x 0.142 (20).

Reading: below 20x the GB-145 rule is right and beats a fitted line. From 20x upward it overstates the multiple by a growing margin, and by a factor of seven above 3,000x.

**Dec 26 alone (fit on dates to Dec 25).** Below 20x: 6 fills, rule MAE 0.023; 36 GB-145 quotes, rule MAE 0.035. At 20–300x: 14 fills, rule MAE 0.090, fit MAE 0.251. That day's quotes kept more than the earlier curve at every level above 20x (mean residual +0.25, +0.37, +0.69 by region). One day; it shows the curve's level is not stable, so the fit's 0.26–0.46 error is the honest accuracy.

### 3.3 Marginal credit of one leg, and what the leg must hit

Slope `β` is the marginal credit: the share of an added leg's log-odds that the quote pays.

| Posted multiple of the ticket before the leg | Observations | Slope, full sample | Range over 16 expanding folds | Credit used below |
|---|---|---|---|---|
| Below 20x | 68 | 0.993 | 0.957 – 0.983 | 1.00 (rule wins) |
| 20x – 300x | 115 | 0.938 | 0.852 – 0.983 | 0.946 |
| 300x – 3,000x | 190 | 0.571 | 0.559 – 0.680 | 0.579 |
| Above 3,000x | 36 | 0.180 | 0.187 – 0.241 | 0.187 |

There is also a level step at the 20x boundary: the last-fold lines give 2.931 just below and 2.764 just above, about 0.17 log units (15%). CLA-079 describes the same data with a continuous slope of 0.85 from 20x to 300x; both put the quote near 200x at 300x posted. Treat 0.85–0.95 as the range for that region.

Payout gain from one added independent leg, and the hit rate it needs to break even (`ask^credit`):

| Ask | Naive gain (1/ask) | Below 20x | 20x – 300x (credit 0.946; at 0.85 in brackets) | 300x – 3,000x | Above 3,000x |
|---|---|---|---|---|---|
| 85¢ | +17.6% | +17.6%, needs 85.0% | +16.6%, needs 85.8% (87.1%) | +9.9%, needs 91.0% | +3.1%, needs 97.0% |
| 90¢ | +11.1% | +11.1%, needs 90.0% | +10.5%, needs 90.5% (91.4%) | +6.3%, needs 94.1% | +2.0%, needs 98.1% |
| 92¢ | +8.7% | +8.7%, needs 92.0% | +8.2%, needs 92.4% (93.2%) | +4.9%, needs 95.3% | +1.6%, needs 98.5% |
| 95¢ | +5.3% | +5.3%, needs 95.0% | +5.0%, needs 95.3% (95.7%) | +3.0%, needs 97.1% | +1.0%, needs 99.1% |
| 97¢ | +3.1% | +3.1%, needs 97.0% | +2.9%, needs 97.2% (97.4%) | +1.8%, needs 98.3% | +0.6%, needs 99.4% |
| 99¢ | +1.0% | +1.0%, needs 99.0% | +1.0%, needs 99.1% (99.2%) | +0.6%, needs 99.4% | +0.2%, needs 99.8% |

Dollar examples at a $5 stake, before the fee:

- 10x posted: quoted 10x, pays $50. A 92¢ leg adds $4.35.
- 100x posted: quoted about 73x, pays $364. A 92¢ leg adds about $30.
- 500x posted: quoted about 257x, pays $1,286. A 92¢ leg adds about $63 and must hit 95.3%.
- 5,000x posted: quoted about 726x, pays $3,631. A 92¢ leg adds about $57 and must hit 98.5%.

Since tracked 90–95¢ legs hit 91.3% (section 4.4), every leg added above 300x posted lowers expected payout. This agrees with CLA-079's rule "never add legs to push a short quote over the line".

### 3.4 Same-game price penalty in history

Residual of each test fill or quote against the regional fit, split by the largest number of legs from one game on the ticket (GB-145 rows excluded):

| Region | 1 leg per game | 2–3 per game | 4+ per game |
|---|---|---|---|
| 20x – 300x | +0.247 (n = 4, 2 days) | +0.034 (22, 5 days) | −0.100 (68, 13 days) |
| 300x – 3,000x | +0.570 (3, 1 day) | +0.440 (18, 5 days) | +0.102 (64, 15 days) |

Same day and same region, tickets with at most 3 legs per game against tickets with 4 or more: 10 comparisons over 6 days, 9 positive, median +0.35 log units. So less-stacked tickets were quoted better, as GB-145 found. As a predictor it is weak: adding a walk-forward stacking offset moved the test MAE from 0.325 to 0.315 (219 rows). The direction is supported; the size is not pinned down.

The GB-145 figure of about 5.7% per same-game leg must not be compounded. The 13 real test tickets below 20x posted with four or more legs from one game were quoted 4.4% below posted in total, not 5.7% per leg, and CLA-175 found that compounding it over real tickets over-predicts the price about threefold. The shadow record therefore carries the surcharge only on the single leg being evaluated, and promotion rule P1 scores the credit table without it.

### 3.5 Nested real tickets

28 pairs on 15 slates where one fully priced ticket's legs are a strict subset of another's. Realized credit = change in log all-in price ÷ change in log posted.

| Base posted | Pairs | Slates | Median legs added | Median credit | Range |
|---|---|---|---|---|---|
| Below 20x | 7 | 5 | 9 | 0.81 | −0.77 – 1.55 |
| 20x – 300x | 15 | 9 | 9 | 0.56 | −0.07 – 1.23 |
| 300x – 3,000x | 5 | 4 | 7 | 0.77 | 0.41 – 0.77 |
| Above 3,000x | 1 | 1 | 8 | 0.29 | |

Only three pairs add exactly one leg (all Dec 3): a new-game 93¢ leg at 59x and again at 64x posted (credit 1.13 and 1.23, within one price tick of 1.0), and a same-game 80¢ leg at 142x (credit 0.85). The pairs were placed at different times and almost all added legs were same-game, so this table is a consistency check, not a measurement.

---

## 4. Outcome side: do the legs the rule favours hit more often?

### 4.1 Unique placed legs by class and price band

| Class | Band | n | Dates | Ask | Hit | Hit − ask (SE) | Brier at ask | κ |
|---|---|---|---|---|---|---|---|---|
| NO ceilings | 85–90¢ | 1,039 | 25 | 0.872 | 0.886 | +1.5 (0.8) | 0.1005 | 1.14 |
| NO ceilings | 90–95¢ | 1,234 | 23 | 0.921 | 0.924 | +0.3 (0.8) | 0.0703 | 1.04 |
| NO ceilings | 95–98¢ | 298 | 18 | 0.960 | 0.950 | −1.0 (0.8) | 0.0483 | 0.80 |
| NO ceilings | 98–99.5¢ | 77 | 5 | 0.985 | 1.000 | +1.5 | 0.0003 | no miss |
| Protected floors (`*PROT` YES) | 85–90¢ | 148 | 6 | 0.870 | 0.838 | −3.2 (2.3) | 0.1360 | 0.79 |
| Protected floors | 90–95¢ | 199 | 5 | 0.920 | 0.839 | −8.1 (0.6) | 0.1420 | 0.47 |
| Protected floors | 95–98¢ | 44 | 4 | 0.959 | 0.977 | +1.9 (2.3) | 0.0222 | 1.84 |
| Protected floors | 98–99.5¢ | 23 | 3 | 0.983 | 1.000 | +1.7 | 0.0003 | no miss |
| Tail NO (total, spread, team total) | 85–90¢ | 221 | 17 | 0.873 | 0.873 | 0.0 (1.7) | 0.1105 | 1.00 |
| Tail NO | 90–95¢ | 208 | 16 | 0.920 | 0.928 | +0.8 (1.2) | 0.0670 | 1.12 |
| Tail NO | 95–98¢ | 24 | 8 | 0.957 | 0.958 | +0.1 (4.9) | 0.0394 | 1.02 |
| Standard YES props | 85–90¢ | 447 | 28 | 0.871 | 0.886 | +1.4 (2.0) | 0.1010 | 1.14 |
| Standard YES props | 90–95¢ | 514 | 30 | 0.919 | 0.916 | −0.2 (1.1) | 0.0766 | 0.97 |
| Standard YES props | 95–98¢ | 123 | 17 | 0.957 | 0.967 | +1.1 (1.9) | 0.0322 | 1.34 |
| Standard YES props | 98–99.5¢ | 22 | 4 | 0.984 | 0.909 | −7.5 (2.7) | 0.0894 | 0.17 |
| Total YES floors | 90–95¢ | 173 | 16 | 0.923 | 0.879 | −4.4 (3.5) | 0.1088 | 0.62 |

All legs at 90¢+, by class and by sport:

| Group | n | Dates | Ask | Hit | Hit − ask (SE) | Brier at ask | κ |
|---|---|---|---|---|---|---|---|
| NO ceilings | 1,609 | 24 | 0.931 | 0.932 | +0.1 (0.6) | 0.0629 | 1.02 |
| Tail NO | 232 | 16 | 0.924 | 0.931 | +0.7 (1.3) | 0.0641 | 1.11 |
| Standard YES props | 659 | 31 | 0.928 | 0.926 | −0.2 (0.8) | 0.0687 | 0.97 |
| Protected floors | 266 | 5 | 0.932 | 0.876 | −5.6 (0.6) | 0.1100 | 0.53 |
| Total YES floors | 191 | 19 | 0.926 | 0.890 | −3.6 (3.2) | 0.0987 | 0.66 |
| Team YES | 48 | 12 | 0.927 | 0.958 | +3.1 (3.0) | 0.0412 | 1.78 |
| **All 90¢+** | 3,005 | 40 | 0.930 | 0.923 | −0.6 (0.5) | 0.0704 | 0.92 |
| NBA | 2,067 | 34 | 0.930 | 0.924 | −0.6 (0.6) | 0.0698 | 0.92 |
| NHL | 401 | 17 | 0.926 | 0.933 | +0.7 (1.1) | 0.0632 | 1.11 |
| NFL | 230 | 10 | 0.938 | 0.930 | −0.8 (2.1) | 0.0641 | 0.89 |
| NCAAB | 277 | 12 | 0.925 | 0.910 | −1.5 (0.8) | 0.0822 | 0.82 |
| NCAAF | 30 | 3 | 0.917 | 0.833 | −8.3 (6.1) | 0.1458 | 0.48 |
| MLB | 0 priced | | | | | | |

Tail NO at 85¢+ by sport: NBA 133 legs, 92.5% against 88.9¢, +3.6 (1.8); NCAAB 250, 90.4% against 90.4¢, 0.0 (2.1); NHL 49, 87.8% against 90.2¢, −2.5 (6.1); NFL 8; NCAAF 13 on one date. By type: spread NO 270, −0.9 (1.7); total NO 155, +1.3 (2.9); team-total NO 28, +7.6 (4.0).

The protected-floor shortfall is not a marginal-leg effect. CLA-171 showed that a `*PROT` ask prices a different contract, 2.3–3.2¢ above the standard twin's mid, with identical outcomes in 123 of 123 ledger pairs. A `*PROT` leg therefore buys less multiplier for the same hit probability, which is exactly a low κ. The standing rule keeps `*PROT` on every YES player prop; the marginal record in section 7 prices that honestly by using the twin's mid.

### 4.2 Solo against same-game legs

This is the rule's central flag: independent legs are the ones to add.

Unique placed legs asked at 80¢+, `*PROT` excluded:

| Period | Solo: n, hit − ask (SE) | Stacked: n, hit − ask (SE) |
|---|---|---|
| To Nov 30 | 157, +2.6 (2.5) | 1,939, +0.2 (0.7) |
| Dec 1–14 | 300, −4.2 (1.7) | 1,258, +0.2 (0.9) |
| Dec 15–25 | 162, −3.0 (1.1) | 1,882, +0.1 (0.6) |
| **All** | **619, −2.1 (1.3)**, ask 0.881, hit 0.859 | **5,079, +0.2 (0.4)**, ask 0.891, hit 0.893 |

Solo minus stacked: −2.3 points, z ≈ −1.7. Solo legs were worse in both December folds and better in the first. The gap is composition, and it is one sport:

| Sport group | Solo: n, dates, hit − ask (SE) | Stacked: n, dates, hit − ask (SE) |
|---|---|---|
| NCAAB | 338, 13, −4.6 (1.7) | 184, 9, +1.6 (1.8) |
| NBA, NHL, NFL, NCAAF, MLB | 281, 32, +0.8 (2.0) | 4,895, 39, +0.1 (0.4) |
| The same five sports at 90¢+ | 84, 23, −3.8 (3.5) | 2,378, 36, +0.2 (0.4) |

NCAAB solo legs are single spread and total legs, one per game, and they ran under their ask. Outside NCAAB the flag shows nothing: +0.8 against +0.1. Within the five sports, solo NBA legs ran −0.9 (3.2) on 132 legs and solo NHL legs +4.1 (3.2) on 125. CLA-175, run in parallel on a panel graded through Dec 26, reports the same split (no effect overall, opposite signs in NCAAB and the rest).

Of 1,000 solo ticket-leg rows, 407 are tail NO and 283 total YES legs, the two game-level classes. Within class the sign is not consistent (ticket-leg rows at 80¢+):

| Class | Solo: n, hit − ask (SE) | Stacked: n, hit − ask (SE) |
|---|---|---|
| NO ceilings | 157, +4.4 (3.0) | 5,212, 0.0 (0.7) |
| Standard YES props | 60, +0.9 (5.8) | 2,078, +0.3 (0.9) |
| Tail NO | 407, −2.4 (2.3) | 740, −1.5 (2.4) |
| Total YES floors | 283, −3.6 (4.4) | 409, +1.2 (2.8) |
| Team YES | 78, −2.1 (8.9) | 122, +6.5 (2.2) |
| Protected floors | 15, +8.0 (3 dates) | 1,258, −6.0 (0.7) |

By number of legs from the same game on the ticket (80¢+ rows): one, −1.3 (1.4), n = 1,000; two, +1.3 (1.3), 1,339; three, +1.8 (1.9), 748; four or five, −2.0 (1.1), 1,804; six or more, −1.1 (0.4), 5,928. No trend.

Conclusion: the maker's same-game surcharge is a price for correlation between legs, and CLA-104 already measured that correlation as near zero between different players. It carries no information about whether a single leg hits. Independence should be chosen for price, never as a safety signal.

### 4.3 Walk-forward calibration test

Three forecasts on 7,282 unique placed legs over 41 test dates (Nov 1 – Dec 25): the ask; the ask plus an expanding class-by-band offset `Σ(hit − ask) ÷ (n + 200)`; the same with solo/stacked added to the cell.

| Set | n | Dates | Ask | Hit | Brier: ask | + class offset | + class and solo/stacked | Change against ask (SE) |
|---|---|---|---|---|---|---|---|---|
| All | 7,282 | 41 | 0.857 | 0.853 | 0.1181 | 0.1181 | 0.1181 | +0.00001 (0.00012); −0.00001 (0.00010) |
| 80¢+ | 6,011 | 38 | 0.890 | 0.885 | 0.0994 | 0.0994 | 0.0994 | +0.00004 (0.00011); +0.00002 (0.00010) |
| **90¢+** | 2,905 | 35 | 0.929 | 0.923 | 0.0708 | 0.0707 | 0.0707 | −0.00006 (0.00012); −0.00004 (0.00012) |
| NO ceilings 90¢+ | 1,591 | 22 | 0.931 | 0.932 | 0.0630 | 0.0631 | 0.0631 | +0.00008 (0.00009) |
| Tail NO 90¢+ | 232 | 16 | 0.924 | 0.931 | 0.0641 | 0.0642 | 0.0643 | +0.00011 (0.00007) |
| Standard YES 90¢+ | 585 | 26 | 0.928 | 0.925 | 0.0692 | 0.0694 | 0.0693 | +0.00013 (0.00010) |
| Protected floors 90¢+ | 266 | 5 | 0.932 | 0.876 | 0.1100 | 0.1085 | 0.1085 | −0.00142 (0.00097) |
| Total YES floors 90¢+ | 184 | 18 | 0.926 | 0.886 | 0.1022 | 0.1020 | 0.1024 | −0.00020 (0.00031) |

A "pays for itself" flag (walk-forward probability at or above the ask) did not sort outcomes: at 80¢+ flagged legs ran −0.4 (0.5) against their ask (n = 3,619), unflagged −0.8 (1.0) (n = 2,392); at 90¢+ −0.5 (0.5) (n = 2,208) against −1.0 (1.7) (n = 697).

No row improves on the ask by more than its standard error except protected floors, where the offset recovers 1.3% of the Brier score on five dates and is explained by the twin-price effect above.

### 4.4 Tracked candidate universe: the ask overstates, the mid does not

17,868 tracked legs asked at 80¢+ (Dec 3–25, 20 dates).

| Band | n | Ask | Mid | Hit | Hit − ask (SE) | Hit − mid (SE) | κ at ask | Brier ask / mid |
|---|---|---|---|---|---|---|---|---|
| 80–85¢ | 3,617 | 0.821 | 0.812 | 0.811 | −1.0 (0.8) | −0.1 (0.7) | 0.94 | 0.1531 / 0.1530 |
| 85–90¢ | 4,684 | 0.871 | 0.862 | 0.862 | −0.9 (0.5) | +0.1 (0.5) | 0.93 | 0.1184 / 0.1183 |
| 90–95¢ | 5,420 | 0.920 | 0.910 | 0.913 | −0.7 (0.3) | +0.3 (0.3) | 0.91 | 0.0794 / 0.0794 |
| 95–98¢ | 2,483 | 0.960 | 0.949 | 0.946 | −1.3 (0.4) | −0.2 (0.4) | 0.75 | 0.0506 / 0.0504 |
| 98¢+ | 1,664 | 0.985 | 0.972 | 0.971 | −1.4 (0.6) | −0.1 (0.6) | 0.53 | 0.0282 / 0.0279 |

At 90¢+ by sport and side: NBA NO 2,676 legs, 93.0% against 93.7¢ ask and 92.8¢ mid; NBA YES 955, 91.1% against 92.5¢ and 91.6¢; NHL points NO 516, 92.1% against 92.4¢ and 91.5¢; NCAAB NO 3,717, 94.0% against 95.1¢ and 93.9¢; NCAAB YES 1,703, 93.1% against 94.2¢ and 93.0¢.

The buyer pays about one cent of half-spread on every leg regardless of its price. One cent is 10% of the miss probability of a 90¢ leg and most of the miss probability of a 99¢ leg. That is why κ falls from 0.94 to 0.53 as the ask rises.

### 4.5 Mid-based efficiency, out of sample

`kappa_mid = ln(ask) ÷ ln(mid)` uses only the pregame book. Legs asked at 90¢+ (n = 9,567):

| `kappa_mid` bucket | n | Ask | Mid | Hit | Hit − ask (SE) | Hit − mid (SE) | Predicted κ | Realized κ |
|---|---|---|---|---|---|---|---|---|
| Below 0.60 | 1,148 | 0.985 | 0.968 | 0.968 | −1.7 (0.7) | 0.0 (0.7) | 0.476 | 0.474 |
| 0.60 – 0.80 | 2,632 | 0.959 | 0.946 | 0.949 | −1.0 (0.4) | +0.4 (0.4) | 0.745 | 0.809 |
| 0.80 – 0.90 | 3,164 | 0.930 | 0.919 | 0.919 | −1.1 (0.6) | 0.0 (0.6) | 0.859 | 0.862 |
| 0.90 – 0.95 | 2,623 | 0.919 | 0.914 | 0.913 | −0.6 (0.5) | 0.0 (0.5) | 0.932 | 0.931 |

NBA and NHL only (n = 4,147): predicted 0.50 / 0.75 / 0.86 / 0.93, realized 0.38 / 0.69 / 0.98 / 0.92. NCAAB only: predicted 0.47 / 0.74 / 0.86 / 0.93, realized 0.51 / 0.87 / 0.79 / 0.95. The ordering holds in the pooled set and at both ends in each subset; the two middle buckets swap inside each subset.

No tracked leg had `kappa_mid` at or above 0.95, so no leg at 90¢+ paid for itself at the ask even at full credit.

**Build-order test.** One ticket per slate from NBA props and NHL points asked at 90¢+ (17 slates with enough legs), adding legs in a fixed order until the posted multiple reaches the target. Posted multiple is held equal, so the only difference is which legs supply it.

| Target | Order | Legs (median) | Mean ask | Hit | Misses per ticket | Expected survival at mids | Alive | At most one miss |
|---|---|---|---|---|---|---|---|---|
| 20x | Highest ask first | 73 | 0.961 | 0.951 | 3.71 | 2.3% | 0 of 17 | 0 of 17 |
| 20x | Highest `kappa_mid` first | 30 | 0.908 | 0.903 | 3.06 | 4.0% | 1 of 17 | 3 of 17 |
| 20x | Lowest ask first (still 90¢+) | 29 | 0.904 | 0.908 | 2.77 | 3.8% | 2 of 17 | 3 of 17 |
| 5x | Highest ask first | 49 | 0.968 | 0.958 | 2.12 | 11.6% | 0 of 17 | 4 of 17 |
| 5x | Highest `kappa_mid` first | 16 | 0.903 | 0.898 | 1.71 | 17.1% | 2 of 17 | 7 of 17 |
| 5x | Lowest ask first (still 90¢+) | 16 | 0.901 | 0.895 | 1.53 | 16.7% | 3 of 17 | 9 of 17 |

Each leg in the highest-ask build is safer (95.1% against 90.3%), yet the ticket is less likely to survive, because it needs 2.4 times as many legs to reach the same multiple and pays the half-spread on each. This does not conflict with "prioritise hit probability over quote EV": the comparison is survival of the whole ticket at an equal payout. Caveats: legs were not de-duplicated by player or game, expected survival assumes independence, and 17 slates cannot separate the two efficient orders.

### 4.6 Dec 26 forward holdout

One date after every fitted number above (CLA-171 extract, no clustered error possible).

| Group | n | Ask | Hit |
|---|---|---|---|
| All 90¢+ | 181 | 0.932 | 0.939 |
| All 80¢+ | 341 | 0.894 | 0.862 |
| Protected floors 90¢+ / 80¢+ | 110 / 192 | 0.943 / 0.905 | 0.918 / 0.849 |
| NO ceilings 90¢+ / 80¢+ | 46 / 85 | 0.913 / 0.882 | 0.978 / 0.894 |
| Total NO 80¢+ | 13 | 0.901 | 13 of 13 |
| Spread NO 80¢+ | 14 | 0.860 | 0.786 |
| 98¢+ | 23 | 0.985 | 23 of 23 |

Same picture: NO ceilings at or above the ask, protected floors under it.

---

## 5. Ticket level: what one leg did to real tickets

### 5.1 Misses per ticket and pivotal legs

527 graded core-sport tickets, $1,292.14 staked.

| Misses | Tickets | Stake | Payout face | Median legs |
|---|---|---|---|---|
| 0 | 10 | $25.07 | $201 | 22 |
| 1 | 39 | $85.73 | $4,547 | 18 |
| 2 | 49 | $171.64 | $23,979 | 16 |
| 3 or more | 429 | $1,009.70 | $444,549 | 30 |

Of 16,465 graded ticket-legs, 2,839 missed. A miss was the only miss on its ticket 39 times (1.4%) and one of exactly two misses 98 times (3.5%).

| Class of the missed leg | Ticket-legs | Misses | Only miss on the ticket | One of exactly two |
|---|---|---|---|---|
| NO ceilings | 7,010 | 901 | 9 | 54 |
| Standard YES props | 3,790 | 763 | 17 | 17 |
| Protected floors | 1,653 | 291 | 5 | 4 |
| Tail NO | 1,612 | 275 | 3 | 5 |
| Team YES | 1,312 | 402 | 1 | 10 |
| Total YES floors | 1,088 | 207 | 4 | 8 |

On tickets of this length the realized effect of one leg on the win rate is small in absolute terms: removing any single leg could have turned at most 39 of 517 losing tickets.

### 5.2 Remove-one-leg rules, fixed in advance

383 tickets with every leg priced ($578.80 staked; 7 with no miss, 42 with at most one). Each rule drops one leg chosen without outcome information.

| Rule | Tickets with no miss | With at most one miss | Dropped leg: mean ask | Dropped leg: miss rate |
|---|---|---|---|---|
| As placed | 7 | 42 | | |
| Drop the lowest-ask leg | 11 | 54 | 0.728 | 29.5% |
| Drop the highest-ask leg | 9 | 45 | 0.903 | 7.0% |
| Drop the lowest-ask `*PROT` leg, else the lowest ask | 11 | 53 | 0.732 | 31.6% |
| Drop the lowest-ask leg of the most-stacked game | 13 | 53 | 0.747 | 25.3% |
| A random leg (expectation) | 9.7 | 49.9 | | |

Dropping the lowest-ask leg saves 4 one-miss tickets against 2.7 expected from a random leg; with 35 one-miss tickets that is not distinguishable from chance. The dropped legs missed about as often as their asks say (29.5% against 27.2% implied; 7.0% against 9.7%). No class of leg is cheaper to remove than its price. In dollars, the seven winners paid $59.06 as placed; with the lowest-ask leg removed and full credit lost, the eleven winners would have paid $50.85. The stacked-game rule's $934.78 comes from one ticket and is not evidence.

### 5.3 One more leg under one-miss protection

With one miss allowed, survival is `S1 = P(misses ≤ 1) = Πp · (1 + s)`, `s = Σ q_i/p_i`. Adding a leg with miss probability `q` gives

`S1_new ÷ S1 = 1 − q·λ`, with `λ = s ÷ (1 + s) = P(exactly one miss) ÷ P(at most one miss)`.

So protection discounts the survival cost of an added leg by the share of surviving tickets that still hold their free miss.

| Ticket before the leg | Zero-miss survival | One-miss survival | λ |
|---|---|---|---|
| 5 legs at 93% | 69.6% | 95.8% | 0.27 |
| 10 legs at 95% | 59.9% | 91.4% | 0.34 |
| 16 legs at 95% | 44.0% | 81.1% | 0.46 |
| 16 legs at 90% | 18.5% | 51.5% | 0.64 |
| 30 legs at 93% | 11.3% | 36.9% | 0.69 |
| 30 legs at 90% | 4.2% | 18.4% | 0.77 |
| 50 legs at 93% | 2.7% | 12.7% | 0.79 |

On the 527 real tickets, 39 of the 49 with at most one miss had exactly one, so realized λ was 0.80. On tickets as long as the ones placed, protection removes only about a fifth of an added leg's survival cost. What the one-miss collection charges for that is not in any readable file.

---

## 6. Dabble 16-leg slips

A Dabble slip is always exactly 16 legs and pays from a fixed table, so there is no quote to move and no leg to add. The only marginal operation is a swap.

54 fully graded slips over 28 dates (CLA-111 walk-forward extract): none hit all 16; 2 missed one leg, 5 two, 7 three, 7 four, 6 five and 27 six or more. Mean leg miss rate 34.5% against 36.4% predicted by the walk-forward engine.

| Leg within the slip | Engine probability | Missed |
|---|---|---|
| Lowest engine probability | 0.601 | 35.2% |
| Highest engine probability | 0.671 | 29.6% |
| Lowest builder-model probability | 0.600 (model) | 42.6% |
| Slip average | 0.636 | 34.5% |

The weakest leg by the engine missed no more often than the average leg, so swapping it would not have helped; the builder model's weakest leg did miss more (42.6%, n = 54; that is 8.1 points above the average, 1.2 standard errors). In the two one-miss slips the lowest-probability leg was the miss once. A swap from 0.60 to the slip average raises the all-16 probability by 5.8% of itself. Nothing here supports a change to Dabble selection; CLA-111 and CLA-088 remain the references.

---

## 7. Implementable output

### 7.1 Decisions

| Item | Decision | Why |
|---|---|---|
| Independent-versus-same-game status as a hit-rate or calibration input | **Reject** | Section 4.2, 4.3: no gain, sign unstable |
| "Pays for itself" flag from class offsets | **Reject** | Section 4.3: does not sort outcomes |
| Full-credit rule (leg pays 1/ask) for tickets at 20x posted or more | **Reject** | Section 3.2: error 0.34 – 2.14 log units |
| Full-credit rule below 20x posted | **Keep** (already assumed by the builder) | MAE 0.044; beats a fitted line |
| Credit by posted region, `breakeven_p`, `margin_pp` | **Shadow** | Halves the price error; level drifted on Dec 26 |
| `kappa_mid` and κ-first build order | **Shadow** | Out-of-sample bucket match; 17 slates is too few for a live rule |
| `lambda_one_miss` | **Shadow, accounting only** | Exact identity; one-miss prices unobserved |
| Same-game surcharge of 0.057 log units | **Shadow, price note; never compounded across legs** | One game, n = 8; direction confirmed in history, size contradicted on real stacked tickets |

Nothing in this brief removes, blocks or reorders a leg in production.

### 7.2 Thresholds (shadow labels)

| Label | Condition | Evidence |
|---|---|---|
| `WIDE_QUOTE` | ask − bid above 5¢ | CLA-125 quote-width trap |
| `MAKER_CHECK` | ask at or above 99¢ | GB-145: best maker absent on a 100¢ leg and on 4 of 12 same-game adds |
| `ADD_INEFFICIENT` | `kappa_mid` below 0.60 | Realized κ 0.47, n = 1,148 |
| `ADD_REVIEW` | `kappa_mid` 0.60 to 0.85 | Realized κ 0.81 – 0.86 |
| `ADD_OK` | `kappa_mid` at or above 0.85 | Realized κ 0.86 – 0.93 |
| `crosses_knee` | the leg takes the ticket from below 20x posted to 20x or more | 0.17 log-unit level step |
| `margin_pp` negative | `p_hat` below `breakeven_p` | Section 3.3 table |

### 7.3 Pseudocode

```
for each candidate leg L against ticket T (one book read for all legs):
    u        = -sum(ln(ask_i) for i in T)
    du       = -ln(ask_L)
    credit   = 1.00 if u < ln 20 else 0.946 if u < ln 300 else 0.579 if u < ln 3000 else 0.187
    dq       = credit * du
    if L.game in games(T):        dq -= 0.057
    if u < ln 20 <= u + du:       dq -= 0.17
    p_hat    = min(mid_L, ask_L)                  # *PROT YES: min with the standard twin's mid
    kappa    = ln(ask_L) / ln(p_hat)
    s        = sum((1 - p_i) / p_i for i in T);  lam = s / (1 + s)
    record   = {dq, breakeven_p = exp(-dq), margin_pp = 100 * (p_hat - exp(-dq)),
                kappa_mid = kappa, dln_surv_std = ln(p_hat),
                dln_surv_one_miss = ln(1 - (1 - p_hat) * lam), label}

build order (shadow comparison only):
    eligible = legs passing every standing rule and every existing gate
    sort eligible by kappa_mid descending, then ask descending
    add legs until posted >= the rung's posted target; stop there
```

Standing rules sit in the eligibility step, ahead of any ordering: `*PROT` on every YES player prop, Protected Picks on, no NCAAB on Kalshi tickets, and exposure caps. When a safer ceiling rung is at its cap the next candidate is a different player's rung, never a tighter rung on the same player (CLA-101: 92.1% against 73.9%).

### 7.4 Prototype

`research/claude_architect/reports/CLA-176_scripts/cla176_marginal_leg.py`: standard library only, functions `marginal_record`, `kappa_mid`, `lambda_one_miss`, `build_order`, and `selftest` with three golden values from this report (κ 0.465 for a 98.5¢ ask over a 96.8¢ mid; break-even 0.9529 for a 92¢ leg on a 512x ticket; λ 0.64 for 16 legs at 90%). **Not executed.** Run `python3 -I cla176_marginal_leg.py selftest` first.

### 7.5 Shadow-output schema

One JSON line per candidate leg per built ticket, proposed path `research/shadow/marginal_leg/<slate date>.jsonl` (not created by this brief).

| Field | Type | Meaning |
|---|---|---|
| `schema` | string | `marginal_leg_shadow.v1` |
| `ts_utc`, `slate`, `ticket_tag`, `rung` | string | When, which slate, which ticket and rung |
| `ticker`, `side`, `series`, `game`, `sport`, `leg_class` | string | The leg |
| `ask`, `bid`, `mid`, `width`, `twin_mid` | number | Same-read book; `twin_mid` only for `*PROT` YES |
| `base_legs`, `base_posted`, `region` | number, string | Ticket before the leg |
| `same_game`, `crosses_knee` | boolean | Price flags |
| `credit_hat`, `dln_posted`, `dln_quote_hat`, `naive_gain_pct`, `gain_hat_pct` | number | Predicted price effect |
| `p_hat`, `breakeven_p`, `margin_pp`, `kappa_mid` | number | Leg efficiency |
| `lambda_one_miss`, `dln_surv_std`, `dln_surv_one_miss` | number | Survival effect |
| `label` | string | Section 7.2 |
| `quote_before`, `quote_after`, `best_maker_before`, `best_maker_after`, `n_quotes_after` | number, string | Filled only when the order-authorised placer re-quotes; research workers may not send RFQs |
| `result` | 0, 1 or null | Filled at grading |
| `stake_usd`, `payout_usd` | number | Dollars for the built ticket |

### 7.6 Promotion criteria (fixed now)

| Rule | Promote when | Kill when |
|---|---|---|
| P1 credit table | 15 or more new slates and 150 or more new quotes at 20x posted or above; walk-forward MAE of `dln_quote_hat` levels at most 0.30 log units and below the full-credit rule in each region; below 20x the full-credit MAE stays at most 0.05 | MAE above 0.45 for two consecutive weeks, or the 20–300x slope leaves 0.80–1.00 |
| P2 `kappa_mid` | 30 or more new dates; realized κ within 0.10 of predicted in every bucket with 500 or more legs, NBA, NHL and NFL each reported; and same-slate, same-target ticket pairs show fewer misses per ticket for κ-first than highest-ask-first with a date-clustered z of 2 or more | Bucket order inverts in the pooled set, or mid minus hit exceeds 1.5 points at 90¢+ |
| P3 same-game hit-rate flag | Stays rejected unless solo minus stacked hit-minus-ask reaches 2 points with z at least 2.5 on 30 or more dates, in the direction the rule claims | n/a |
| P4 `*PROT` YES probability | 12 or more distinct dates and 1,000 or more unique legs with the twin's mid captured at placement; hit minus twin mid within ±1.5 points | Hit minus twin mid below −3 points with z at least 2.5: escalate to the placer, do not auto-tighten |
| P5 one-miss pricing | First 30 one-miss collection quotes logged with every leg's same-second ask; then compare paid discount with `λ` | n/a |

Promotion means "show in the pre-bet audit as an advisory line". A blocking gate needs a separate brief.

---

## 8. Pre-bet and post-mortem audit hooks

**Pre-bet (advisory lines, shadow):**

1. Legs labelled `ADD_INEFFICIENT`, with the multiplier each adds and the survival it costs. Example line with made-up numbers: "NO over 241.5, ask 98¢, mid 96.5¢: adds 2.0% of payout, costs 3.5% of survival."
2. Ticket totals: posted multiple, predicted quote, share of log-posted coming from legs at 97¢ and above, ticket κ (`Σ ln ask ÷ Σ ln mid`). In the build test, ticket κ was 0.79 for the highest-ask build and 0.94 for the κ-first build.
3. Any leg added after the ticket passed 300x posted, with its `breakeven_p`.
4. `MAKER_CHECK` legs: re-quote and confirm the best maker is still present before accepting.

**Post-mortem (per dead ticket):**

1. Pivotal status of each missed leg: only miss, one of two, or neither. Section 5.1 gives the base rates (1.4% and 3.5% of misses).
2. For only-miss tickets: the leg's label, `kappa_mid` and `margin_pp` at placement, and the payout that removing it would have left (payout × ask at full credit).
3. Running tally of realized κ by label, to feed promotion rule P2.

---

## 9. Verified, inferred, not verified

**Verified by a jq pass in this session**

- Every table in sections 3.2–3.5, 4, 5 and 6, from the files in section 1.2.
- The break-even table, the λ table and the three golden values in the prototype's self-test.
- `1MISS` appears in no row of `data/real_kalshi_combos.jsonl`.

**Taken from earlier briefs, not re-derived**

- GB-145 same-second credits (CLA-076 extract; I summarised its fields, I did not rebuild them from the raw RFQ files).
- The continuous payout curve and the price floor (CLA-079).
- `*PROT` twin pricing and the 123-of-123 outcome match (CLA-171).
- Safer rung on another player against a tighter rung on the same player (CLA-101).
- Leg asks in the ticket panel are the logged `side_ask`; they were not checked against a quote tape.

**Inferred**

- That the half-spread explains the low κ of near-certain legs. The data fit (hit equals mid in every bucket), but spreads were read at the last pregame snapshot, not at placement.
- Why NCAAB solo game-level legs ran 4.6 points under their ask. The split by sport is measured; the cause is not (CLA-103 found NCAAB model probabilities overconfident where they sit above the mid).

**Not verified, or not testable here**

- Credit under the one-miss (Protected Picks) collection.
- Whether leg order within a ticket changes the quote (no file varies it).
- NFL, NCAAF and MLB at 90¢+: 230, 30 and 0 priced placed legs; no tracked legs.
- Tail totals for NBA and NHL in the candidate universe: the tracker holds none, so tail NO evidence is placed legs only (232 at 90¢+).
- The Python prototype's behaviour.

---

## 10. Standing-rule check

- Scope: NBA, NFL, NHL, NCAAB, NCAAF, MLB only. The soccer rows of the GB-145 table were not used.
- Protected Picks stays on for every Kalshi parlay and `*PROT` stays mandatory on every YES player prop. No recommendation here drops a `*PROT` leg; its lower efficiency is recorded, not acted on.
- A capped safer ceiling rung is replaced by a different player's rung, never by a tighter rung.
- Dabble slips stay at exactly 16 legs; section 6 proposes no change.
- True hit probability and calibration came first: the headline tests are hit rate, Brier score and realized survival. Quote effects are reported as accounting.
- Stakes and payouts are in dollars.
- No database, no RFQ, no order, no production edit, no commit, no push. Files written: this report and four files under `CLA-176_scripts/`.
