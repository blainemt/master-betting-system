# CLA-960 — Walk-Forward Validation: Niche Models & Reverse-Engineered Sharp Accounts (pass 4)

Chief Quant & Pre-Live Auditor (Claude), serial runner. Written 2026-12-30, 7:12–7:40 AM PT. Research, spec and shadow prototype only. No bet, RFQ, order, production edit, daemon change, git action or SQLite / `-wal` / `-shm` file. Scope: NBA, NFL, NHL, NCAAB, NCAAF, MLB.

Reference: `research/discovery/external_models_gap_audit_2026-12-23.md`, section "Niche Models & Reverse-Engineered Sharp Accounts" (lines 45–62; queue item EXT-003 at line 67).

## Executive summary

1. **Verdict: REJECT all four recipe families as probability offsets. 0 promotions.** The tight Kalshi mid stays the leg probability of record.
2. This pass ran in Python for the first time on this topic. It scored 27 walk-forward arms on 179,000 graded pre-game leg rows (112,000 distinct contracts) from four panels (tracker Dec 3–26, period markets Nov 6–Dec 26, MLB strikeout ladder Mar–Sep, placed legs Dec 1–26). No game dated Dec 27 or later was read.
3. **"88M" entry band (50–70c):** takers lost 1.4% to 2.5% of stake at 50–70c on 26,146 period-market legs and were flat on 2,419 tracker legs. The wallet's claimed +15% to +31% does not exist here. A walk-forward band shift is worse than the mid in all 6 arms.
4. **Becker / CEPR "NO beats YES":** at equal mid, NO-side favourites beat YES-side favourites in only 3 of 9 cells, none significant. A walk-forward side shift is null in all 6 arms.
5. **Swisstony rule with our model as the fair price, and edge-nba isotonic recalibration:** both lose to the mid out of sample (isotonic is worse in 9 of 9 arms; t +3.3 on period markets). Ranking a 16-leg slate by model edge cuts leg hit rate from 96.6% to 93.1%.
6. **One shadow lead (S960-1):** NCAAB YES-side legs at mid 95c+ (favourite to win, favourite to clear a low spread rung, total over a low rung) hit 98.7% on 624 legs against a 96.6 mid and 97.7 ask (8 misses, 21.5 expected at the mid). It survives a pre-game leak check and a first-quote test, but it was found after the fact, fails on the period-market panel, and its walk-forward t of −3.0 does not clear the bar for 27 arms. Shadow log and a sealed forward test only.
7. **Second, weaker lead (S960-2):** NCAAB spread and total legs at mid 90c+ where the model is 3+ pp above the mid hit +1.95 pp over the mid (682 legs; walk-forward t −2.1). The sign flips at 85–90c. Shadow only.
8. **The surviving lead from pass 3 (S658-1, NBA props with the book above the Kalshi mid) still cannot be tested as-of.** The per-book update stamp in the prop parquet is a refresh stamp (median 0.3 min before the snapshot), so it cannot separate old prices from new ones. Game-line snapshots do give a true as-of book line for 71% to 100% of December games; the join spec is in section 6.
9. Protected floors: placed `*PROT` YES legs at 90–96c hit 85.9% against a 92.3c ask (263 legs); at 96c+ they went 83 of 83. No recipe changes that picture. The 96c+ rule stands.

---

## 1. What earlier passes settled and what is new here

| Brief | What it tested | Result |
|---|---|---|
| CLA-194 (pass 1) | 50–70c band, sub-30c exclusion, NCAAB book gap on game lines | Rejected; mid stays |
| CLA-284 | Sportsbook prop prices joined to 7,926 NBA/NHL prop legs | Book loses to the mid; close is look-ahead |
| CLA-382, 473, 565 | Leg rules, post-mortem, cross-sport transfer | Model-edge selection harmful; band and width filters null |
| CLA-658 (pass 3) | Recipes against live book prices, news, in-game state | Null, except lead S658-1 (NBA props, calibrated book close ≥ mid + 3 pp: z −2.6, look-ahead) |

New in this pass:

- **Python ran.** Earlier passes used inline `jq` only, so isotonic fits, Newton slopes and date-clustered errors on 179,000 leg rows were out of reach.
- **Two panels this topic had never been scored on:** the Kalshi period-market panel (83,621 markets, both sides, quotes 2 h or more before the game) and the MLB strikeout ladder (12,543 legs, 184 dates).
- **Becker's side asymmetry** tested directly at equal mid on three panels.
- **Ticket-level readout** of each recipe on 16-leg and 6-leg slates.
- **The sportsbook parquet read directly** to check whether an as-of book price exists (section 6).

Several extracts the earlier passes relied on are no longer on disk: `CLA-185_scripts/featx.jsonl`, `CLA-285_scripts/legs_book_nba.jsonl`, `CLA-284_scripts/book_props_*.jsonl` and `stages/joined.jsonl`. S658-1 could therefore not be re-scored from its own files.

## 2. Data, splits and method

| Panel | Source file | Legs used | Dates | Quote time | Filter |
|---|---|---:|---|---|---|
| Tracker (`trk`) | `CLA-951_scripts/p951.jsonl` | 28,866 | Dec 3–26 (22) | tip − 60 min | two-sided quote, width ≤ 5c, all prices |
| Period markets (`per`) | `CLA-939_scripts/per939_raw.jsonl` | 133,950 (66,975 markets × 2 sides) | Nov 6–Dec 26 (49) | ≥ 2 h before game | same |
| MLB K ladder (`mlb`) | `CLA-952_scripts/u_mlb.jsonl` | 12,543 | Mar 25–Sep 27 (184) | last pre-game quote | favoured side, mid ≥ 0.80 |
| Placed (`plc`) | `CLA-952_scripts/u_plc.jsonl` | 3,932 | Dec 1–26 | placement | ask ≥ 0.80, score = ask |

- Tracker composition matters for reading the tables: its FLOOR and CEIL legs are NBA and NHL player props, and its TAIL and ML legs are NCAAB spreads, totals and winners. The tracker holds no NBA, NHL or NFL full-game line legs.
- **Seal.** `wf_recipes.py` asserts that the latest date in every panel is before 2026-12-27. The builders of these extracts filtered on the ticker date before joining results (`CLA-951_scripts/build_panel.py:18` sets `SEAL = '2026-12-27'`). The sportsbook parquet holds prices only.
- **Walk-forward.** Dates are processed in order. A leg's adjustment uses only strictly earlier dates of its own panel; the first five dates are training only. Additive shifts are shrunk with 200 pseudo-legs.
- **Scoring.** `dBrier` = Brier of the adjusted probability minus Brier of the mid, on out-of-sample legs. Negative is better than the mid. Standard errors are clustered by date unless stated.
- **Counts for the multiple-testing ledger:** 27 walk-forward arms (6 band, 6 side, 4 edge-slope subsets, 9 isotonic, 2 isolated cells) and about 170 descriptive cells in this run. With 27 arms the 5% family bar is about |t| 3.1 (near 3.7 with 16 date clusters). The program bar for promotion is a forward t of 3.0 on unseen dates.

Programs: `CLA-960_scripts/wf_recipes.py`, `wf_followup.py`, `wf_f3.py`, `leak_check.py`; outputs in the matching `*_results.json` and `*_stdout.txt` files.

## 3. Results by recipe

### 3.1 "88M" entry band: buy at 50–70c, never below 30c

Taker result by ask band (buy at the ask, hold to settlement):

| Ask band | Tracker legs | Hit | Ask | Hit − ask | Return on stake | Period legs | Hit | Ask | Hit − ask | Return on stake |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| < 30c | 11 | 9.1 | 25.3 | −16.2 | −64.0% | 37,998 | 14.6 | 16.1 | −1.5 | −9.6% |
| 30–50c | 275 | 47.3 | 43.9 | +3.4 | +7.6% | 26,750 | 37.7 | 39.1 | −1.4 | −3.6% |
| 50–60c | 602 | 55.7 | 55.3 | +0.3 | +0.6% | 12,268 | 53.0 | 54.4 | −1.3 | −2.5% |
| 60–70c | 1,817 | 64.9 | 65.3 | −0.4 | −0.6% | 13,878 | 63.7 | 64.6 | −0.9 | −1.4% |
| 70–80c | 6,207 | 75.1 | 74.7 | +0.3 | +0.5% | 13,201 | 73.4 | 74.4 | −1.0 | −1.4% |
| 80–90c | 9,106 | 84.3 | 84.9 | −0.7 | −0.8% | 13,983 | 83.8 | 84.9 | −1.1 | −1.3% |
| 90–95c | 6,113 | 91.3 | 92.0 | −0.7 | −0.8% | 9,933 | 90.5 | 92.0 | −1.6 | −1.7% |
| 95c+ | 4,735 | 95.7 | 97.0 | −1.3 | −1.3% | 5,939 | 94.4 | 96.2 | −1.8 | −1.9% |

- Against the **mid**, no band differs from zero on the period panel (largest gap 0.39 pp, SE 0.45). On the tracker the 70–80c band is +1.17 pp (SE 0.45, z 2.6), which is one of 16 cells and does not repeat on the period panel (+0.33, SE 0.51).
- The claimed +15.2% (50–60c) and +31.1% (60–70c) are absent: −2.5% and −1.4% on 26,146 period legs, +0.6% and −0.6% on 2,419 tracker legs.
- The sub-30c exclusion holds (−9.6% on 37,998 period legs), and the loss is the spread: the mid gap there is −0.15 pp (SE 0.37).

Walk-forward band shift against the mid:

| Arm | Legs | Dates | dBrier | SE | t |
|---|---:|---:|---:|---:|---:|
| Tracker, all prices | 22,149 | 17 | +0.00002 | 0.00003 | 0.5 |
| Tracker, 50–70c | 2,192 | 17 | +0.00021 | 0.00020 | 1.0 |
| Tracker, 90c+ | 7,044 | 17 | +0.00001 | 0.00001 | 0.7 |
| Period, all prices | 123,690 | 44 | +0.00003 | 0.00002 | 1.4 |
| Period, 50–70c | 24,326 | 44 | +0.00003 | 0.00002 | 1.4 |
| Period, 90c+ | 11,768 | 44 | +0.00002 | 0.00006 | 0.3 |

All six are on the wrong side of zero. **Reject.**

**Multiplier efficiency (measured, no rule change).** The spread cost per unit of log-multiplier is far lower in the middle of the price range: on the period panel a taker pays about 3.2% of stake per e-fold of payout at 60–70c, 20% at 90–95c and 49% at 95c+ (tracker: 1.3%, 9.5%, 44%). This is the rational core of the wallet's band preference. It is a statement about quoted spreads on single legs, not about hit rate, and combo tickets fill at RFQ prices that earlier briefs showed do not equal the product of asks (CLA-941, CLA-944). It does not change the construction rule, which puts hit probability first.

### 3.2 Becker / CEPR: YES-biased takers, so NO should beat YES

Favoured-side legs at equal mid, gap = hit − mid in pp (date-clustered SE):

| Panel | Band | YES legs | YES gap | NO legs | NO gap | NO − YES | z |
|---|---|---:|---:|---:|---:|---:|---:|
| Tracker | 80–90c | 3,326 | −0.44 (0.67) | 6,497 | +0.43 (0.46) | +0.87 (0.81) | 1.1 |
| Tracker | 90–95c | 1,840 | −0.36 (0.66) | 4,039 | +0.20 (0.30) | +0.56 (0.71) | 0.8 |
| Tracker | 95c+ | 624 | **+2.16 (0.45)** | 2,711 | +0.23 (0.43) | **−1.93 (0.56)** | −3.4 |
| Period | 80–90c | 4,183 | +1.42 (0.84) | 11,191 | −0.10 (0.59) | −1.52 (1.07) | −1.4 |
| Period | 90–95c | 2,635 | +0.15 (0.74) | 7,151 | −0.55 (0.38) | −0.69 (0.80) | −0.9 |
| Period | 95c+ | 164 | −2.84 (2.25) | 2,595 | −0.54 (0.51) | +2.30 (2.28) | 1.0 |
| MLB K | 80–90c | 2,707 | +0.08 (0.67) | 3,791 | −0.86 (0.58) | −0.93 (0.97) | −1.0 |
| MLB K | 90–95c | 1,488 | +0.88 (0.62) | 3,277 | −0.94 (0.50) | −1.83 (0.81) | −2.3 |
| MLB K | 95c+ | 55 | +0.91 (2.56) | 1,225 | −0.76 (0.57) | −1.66 (2.60) | −0.6 |

- The claimed direction (NO beats YES) appears in 3 of 9 cells, none above z 1.1. Six cells go the other way. On pre-game sports favourites the aggregate-flow asymmetry is not visible.
- Walk-forward side × band shift: tracker 80c+ dBrier +0.00003 (t 0.7), 90c+ −0.00000 (t −0.1); period +0.00004 (t 0.9) and +0.00004 (t 0.6); MLB +0.00003 (t 0.6) and 0.00000 (t 0.0). **Reject.**
- **Maker framing.** NO legs at mid 90c+: tracker 6,750 legs hit 94.18% against a 95.10 ask and 92.82 bid; period 9,746 legs hit 92.63% against 94.59 and 91.76. A taker loses 0.9 to 2.0 pp. A maker filled at the bid with no selection would gain 1.35 and 0.87 pp, which is an upper bound: CLA-658 measured shadow maker fills at 2.7 pp below the fill price (SE 2.0), and our tickets are RFQ combos that cannot rest per-leg bids. No change.

By leg class on the tracker (hit vs mid, pp):

| Class | 80–90c | 90–95c | 95c+ |
|---|---|---|---|
| YES player floors (NBA) | 1,986 legs, +0.08 (0.92) | 752, −0.50 (0.67) | 105, +1.12 (1.41) |
| NO player ceilings (NBA, NHL) | 4,298, +0.44 (0.53) | 2,294, +0.71 (0.63) | 786, −0.45 (0.71) |
| Spread and total tails (NCAAB) | 3,454, −0.13 (0.60) | 2,789, −0.37 (0.56) | 2,340, +0.83 (0.47) |
| Winners (NCAAB) | 85, −3.59 (4.34) | 44, −1.47 (3.74) | 104, 104 of 104 |

Every class is calibrated at the mid except the 95c+ NCAAB cells, which section 4 takes apart.

### 3.3 Swisstony rule with our model as the fair price

No as-of sportsbook prop price exists (section 6), so the "fair minus market ≥ 3 pp" rule was run with the production calibrated model probability `cp` as the fair price, on tracker legs at mid 85c+.

| Model − mid | Legs (85c+) | Hit | Mid | Gap (SE) | Legs (90c+) | Hit | Mid | Gap (SE) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| ≥ +3 pp | 1,310 | 90.38 | 90.12 | +0.26 (0.89) | 682 | 94.57 | 92.63 | **+1.95 (0.75)** |
| 0 to +3 | 7,678 | 91.60 | 91.26 | +0.34 (0.41) | 4,830 | 93.62 | 93.54 | +0.09 (0.39) |
| −3 to 0 | 3,144 | 91.89 | 91.64 | +0.25 (0.39) | 1,913 | 94.09 | 94.24 | −0.15 (0.46) |
| ≤ −3 pp | 2,658 | 92.17 | 91.97 | +0.20 (0.44) | 1,789 | 94.63 | 94.26 | +0.37 (0.41) |

- At 85c+ the four buckets are flat: the model's disagreement with the mid carries no information. Legs the model dislikes by 3+ pp hit at their mid, as CLA-950 found.
- By class at 90c+: YES floors +0 to +3 pp: 655 legs, −0.62 (0.95); NO ceilings +0 to +3: 2,521 legs, +0.71 (0.53). Nothing for props.
- Walk-forward capped-edge slope (logistic, offset = logit of mid, x = edge capped at ±3 pp): fold slopes run from −0.001 to +0.028 per pp and end at +0.003. dBrier +0.00003 on 11,281 legs (t 1.4), 0.00000 at 90c+ (t 0.1), +0.00015 on legs flagged ≥ +3 pp (t 1.7, worse). **Reject as an offset.**
- The +1.95 pp cell at 90c+ is all NCAAB spreads and totals. Section 4 treats it as post hoc lead S960-2.

### 3.4 edge-nba: isotonic recalibration plus an EV pick

Expanding isotonic fit of outcome on mid, refit before each date:

| Panel | All legs: dBrier (t) | Mid 90c+ | Mid 95c+ |
|---|---|---|---|
| Tracker | +0.00013 (1.6), 21,884 legs | +0.00006 (1.3) | +0.00004 (0.9) |
| Period | +0.00015 (**3.3**), 62,099 legs | +0.00010 (1.7) | +0.00017 (1.3) |
| MLB K | +0.00017 (1.8), 12,008 legs | +0.00011 (2.5) | +0.00011 (1.2) |

Worse than the mid in 9 of 9 arms. Legs the isotonic curve calls positive-EV at 90c+ (isotonic p ≥ ask): tracker 796 legs, 94.72% against a 94.87 ask; period 386 legs, 93.78% against 95.29; MLB 650 legs, 91.08% against 94.25 (−2.5 pp against the mid, z −2.2). The pick chases noise in the curve. **Reject.**

### 3.5 Ticket-level readout (tracker, legs at mid 90c+, at most two per game)

| Ranking arm | 16 legs: slates | Mean hits | Leg hit % | All 16 hit | 6 legs: slates | Leg hit % | All 6 hit |
|---|---:|---:|---:|---:|---:|---:|---:|
| Highest mid | 20 | 15.45 | 96.56 | 14 | 21 | 96.03 | 17 |
| Highest model p | 20 | 15.50 | 96.88 | 13 | 21 | 96.03 | 16 |
| Largest model − mid | 20 | 14.90 | **93.12** | **7** | 21 | 96.03 | 16 |
| Highest mid, model ≥ mid only | 19 | 15.58 | 97.37 | 14 | 21 | 96.03 | 18 |
| Narrowest quote first | 20 | 15.45 | 96.56 | 10 | 21 | 96.03 | 16 |

- Ranking by edge is the one arm that clearly loses: 7 perfect 16-leg slates instead of 14.
- Ranking by mid or by model p is equivalent, and an edge filter adds 0.13 hits per slate (SD of hits about 0.9), which is noise.
- These slates use Kalshi-priced legs. Dabble posts its own lines, so this is a statement about ranking rules, not a Dabble hit-rate forecast.

### 3.6 Placed legs (score = ask)

| Class | 80–90c | 90–96c | 96c+ |
|---|---|---|---|
| `*PROT` YES floors | 290 legs, 81.0% vs 85.4 (−4.3, SE 1.0) | 263 legs, 85.9% vs 92.3 (**−6.4**, SE 0.6) | 83 legs, 83 of 83 |
| Standard YES props | 448, 84.2% vs 85.5 | 400, 89.3% vs 92.0 (−2.8, SE 2.1) | 5 of 5 |
| NO player ceilings | 1,038, 87.3% vs 85.9 (+1.4, SE 1.1) | 1,033, 93.3% vs 92.1 (+1.2, SE 0.7) | 35, 94.3% vs 96.9 |

The protected-floor shortfall under 96c is five to six placed slates deep and is not touched by any recipe here. Not verified on the tracker: `p951.jsonl` carries no ticker with `PROT` in it, so protected floors could only be scored on placed legs.

## 4. Two post hoc cells

Both were found by reading the tables above, so both are leads, not results.

### 4.1 S960-1: NCAAB YES-side legs at mid 95c+

These are "no upset" legs: the favourite wins, the favourite clears a low spread rung, or the total clears a low rung. The NO-side 95c+ legs are the opposite kind ("no blowout", "no extreme over").

| Cut (tracker, tip − 60) | Legs | Games | Hit | Mid | Ask | Gap vs mid (SE) |
|---|---:|---:|---:|---:|---:|---:|
| All YES-side legs at 95c+ | 624 | 351 | 98.72 | 96.56 | 97.67 | +2.16 (0.45) |
| NCAAB winner | 104 | 104 | 100.0 | 97.57 | 98.08 | +2.43 |
| NCAAB spread YES | 214 | 137 | 99.07 | 96.83 | 97.91 | +2.24 (0.57) |
| NCAAB total YES | 201 | 145 | 98.51 | 96.03 | 97.57 | +2.48 (0.83) |
| NBA YES floors | 105 | 74 | 97.14 | 96.02 | 96.98 | +1.12 (1.41) |
| Dec 3–14 | 324 | 186 | 99.07 | 96.53 | 97.74 | +2.54 (0.61) |
| Dec 15–26 | 300 | 165 | 98.33 | 96.59 | 97.59 | +1.74 (0.67) |
| One leg per game and class | 460 | 351 | 98.70 | 96.75 | 97.79 | +1.94 (0.59) |
| NCAAB NO-side tails at 95c+ (comparison) | 1,925 | 628 | 97.19 | 96.69 | 98.03 | +0.51 (0.54) |

- Misses: 8 observed, 21.5 expected at the mid, 14.5 expected at the ask. Against the mid the cell is strong (game-clustered z 4.8). Against the ask it is weak (8 against 14.5).
- By quote width: 1c wide 229 legs, 99.56% against a 97.67 ask; 2c 169 legs, 98.22%; 3c 113 legs, 99.12%; 4c 84 legs, 97.62% against 98.01; 5c 29 legs, 96.55% against 98.62. The lift is in quotes 3c wide or less.
- Walk-forward: the (YES, 95c+) shift learned on earlier dates averages +1.29 pp and cuts Brier by 0.00039 on 505 test legs over 17 dates (SE 0.00013, **t −3.03**).
- **Leak check** (`leak_check.py`, tracker file `CLA-781_scripts/g781.jsonl`, NCAAB YES legs, last quote before tip − 30 min): 560 legs hit 98.39% against a 96.63 mid (+1.76, SE 0.61; 9 misses). Every last quote is at least 44.7 minutes before tip (0 of 560 negative). Selecting on the **first** logged quote, a median 4.9 hours before tip: 398 legs, 98.99% against a 96.57 mid (4 misses, 13.7 expected). At 3 h or more before tip: 287 legs, 99.30%. Only 10 of 560 legs rose 5c or more after their first quote. This is not an in-play quote leak.
- Slates built only from these legs, one per game: 6-leg slates 99.12% leg hit, 18 of 19 perfect; the other 95c+ legs give 95.0%, 15 of 20. 16-leg slates: 99.22%, 7 of 8 perfect, against 97.22%, 11 of 18.

Why it is not promoted:

1. It was chosen after seeing 170 cells. Among 27 walk-forward arms, t −3.03 with 17 date clusters does not clear the family bar (about 3.7).
2. It fails on the other panels: period-market YES favourites at 95c+ hit 92.68% against a 95.52 mid (164 legs, −2.84, SE 2.25); MLB K floors +0.91 (SE 2.56, 55 legs).
3. Part of it is arithmetic. Near the top of the book the ask cannot pass 99c, so a 96/99 quote on a 99% leg has a 97.5 mid. The NO-side 95c+ legs do not show the same lift, though, so compression is not the whole story.
4. It is one sport, one month, 22 dates. Hypothesis, not verified: NCAAB heavy favourites and low total rungs are under-priced because makers use a symmetric distribution on a right-skewed total and under-weight favourite strength in mismatches.

The width cut (≤ 3c) in the frozen label was chosen from the width table above, which makes the label doubly post hoc. Frozen label S960-1: NCAAB, market in {winner, spread, total}, side YES, mid ≥ 0.95, width ≤ 3c. On the tracker it marks 414 legs that hit 99.52% (2 misses) against a 96.82 mid.

### 4.2 S960-2: model 3+ pp above the mid on NCAAB tails at 90c+

| Cut | Legs | Games | Hit | Mid | Gap vs mid (SE) |
|---|---:|---:|---:|---:|---:|
| All flagged, mid 90c+ | 682 | 442 | 94.57 | 92.63 | +1.95 (0.75 by date, 0.98 by game) |
| Spread | 321 | 307 | 94.08 | 92.35 | +1.73 (1.35) |
| Total | 354 | 255 | 95.20 | 92.88 | +2.31 (0.99) |
| YES side, 90–95c | 294 | 213 | 94.56 | 92.31 | +2.24 (0.87) |
| NO side, 90–95c | 325 | 298 | 94.46 | 92.39 | +2.08 (1.21) |
| Dec 3–14 / Dec 15–26 | 392 / 290 | | 94.64 / 94.48 | 92.60 / 92.66 | +2.04 (1.16) / +1.83 (0.93) |
| Same flag at mid 85–90c | 628 | 443 | 85.83 | 87.39 | **−1.56 (1.40)** |
| Unflagged NCAAB tails, YES 90–95c | 1,044 | 603 | 91.86 | 92.07 | −0.21 (1.17) |

- 15 of 19 dates are positive. By width the lift is +1.15, +4.31 and +2.03 pp at 1c, 2c and 3c and zero at 4c and 5c.
- Walk-forward flag shift: +1.21 pp mean shift, dBrier −0.00032 on 531 flagged legs over 14 dates (SE 0.00016, t −2.08).
- It does not stack with S960-1: the 52 legs carrying both labels hit 94.23% against a 95.30 mid.
- The sign flip one band lower, the t of 2.1 and the game-clustered z of 2.0 put this below S960-1. It also sits against CLA-950, where `min(model, mid)` lost to the plain mid in NCAAB. Frozen label S960-2: NCAAB spread or total, mid ≥ 0.90, model − mid ≥ 0.03, width ≤ 3c (480 tracker legs, 95.42% against 92.65).

## 5. Impact by leg class

| Target | What this pass measured | Effect of the recipes |
|---|---|---|
| 90%+ legs (all) | Tracker 10,848 legs with ask 90c+: hit within 0.4 pp of the mid; period 15,872 legs within 0.25 pp | None. 0 of 27 arms beats the mid at the family bar |
| Protected star floors | Placed `*PROT` YES: 85.9% at 90–96c, 83 of 83 at 96c+ | None. 96c+ rule stands. Tracker cannot score protected series |
| Right-tail breakouts | Not tested: no recipe in this section prices a breakout rung | — |
| NO ceilings | Tracker 90–95c +0.71 (0.63), 95c+ −0.45 (0.71); placed 90–96c +1.2 (0.7) | Side shift null; model edge null |
| Tail-total and spread boosters | NCAAB NO-side tails 95c+ calibrated (+0.5, SE 0.5). YES-side 95c+ lead S960-1 | Shadow only |
| Dabble 16-leg accuracy | Top 16 by mid: 96.6% leg hit, 14 of 20 perfect | Edge ranking costs 3.4 pp; do not rank by edge |
| Combo multiplier efficiency | Spread cost per e-fold: 1–3% at 60–70c, 10–20% at 90–95c, 44–49% at 95c+ | Informational; RFQ prices differ from ask products |
| Pre-bet and post-mortem audit | Shadow labels and a quote-after-tip check in the prototype | Section 7 |

## 6. Can the sportsbook "fair" be made as-of?

S658-1 is the only lead from this topic that reached pass 4, and it rests on a book snapshot taken after the Kalshi quote. Three facts, all verified by reading `data/odds_api_historical/` with `probe_event_odds.py` and `wf_followup.py f1`:

1. **Prop snapshots.** `event_odds/sport=nba/kind=close` (85 events, tips Dec 16–27 UTC) is taken a median 4.4 minutes before tip. `kind=open` is 12 to 24 hours before tip and holds main player-prop lines only (no `player_*_alternate` markets), so it covers almost no 90%+ prop rung.
2. **The per-book stamp does not help.** `build_book_props.py:72` carries `market_last_update` into each book entry. That stamp sits a median 0.3 minutes before the snapshot (90th percentile 1.7, 99th 5.5). It records the last refresh, not the last price change, so "book price unchanged since before the Kalshi quote" cannot be recovered. S658-1 stays untestable on props until alt-prop snapshots are logged at quote time.
3. **Game-line snapshots are usable as-of.** `game_snapshots/sport=*/snap_*.parquet` is pulled about 4 minutes before each tip block and lists every upcoming game, so a pull for an early game is a stamped line for later games.

| Sport (Dec 2026) | Events | As-of line 60–180 min before tip | Any as-of line ≥ 60 min | Total move to last pre-tip pull: SD, share ≥ 1 pt | Spread move: SD, share ≥ 1 pt | Home win-probability move: SD, share ≥ 2 pp |
|---|---:|---:|---:|---|---|---|
| NBA | 182 | 77.5% | 95.6% | 0.90 pts, 34% | 0.66 pts, 16% | 1.60 pp, 14% |
| NHL | 188 | 71.3% | 97.9% | 0.12, 0% | 0.45, 2% | 1.32 pp, 12% |
| NFL | 61 | 85.2% | 100% | 0.26, 2% | 0.40, 6% | 0.96 pp, 8% |
| NCAAB | 383 | 100% | 100% | 0.86, 29% | 0.43, 10% | 0.72 pp, 4% |
| NCAAF | 36 | 83.3% | 97.2% | 0.37, 7% | 0.84, 17% | 1.52 pp, 13% |

The as-of line is a median 64 minutes before tip, which lines up with the tracker's tip − 60 quote. With the NBA spreads fitted in CLA-768 (total SD 17.96, margin SD 14.56), one point of line move is worth about 1.0 pp on a 90% total tail and 1.2 pp on a 90% spread tail. A typical last-hour move is therefore under 1 pp and 7% of NBA games move 2 points or more. For game lines, a 3 pp close-based gap is mostly not late movement. Not verified: the same bound for player props, where late moves follow minutes and status news and are likely larger.

**As-of test spec (not run: no team-name map from Kalshi game codes to Odds API events was built in this session).**

```
for each Kalshi game-line leg L (spread / total rung) with quote time q = tip - 60 min:
    S = latest game_snapshot row set for L.event with snapshot_ts <= q        # as-of
    require lead = tip - snapshot_ts in [60, 180] min and >= 4 US books
    line = median point across books; sd = fitted SD for sport and market
    p_book = Phi((line - strike) / sd) on our side                            # translator
    gap = p_book - mid
walk forward by date: p' = sigmoid(logit(mid) + b * clip(gap, +-3 pp)), b from earlier dates
report dBrier vs mid at mid >= 0.90, date-clustered; buckets gap >= +3, 0..3, -3..0, <= -3
```

The tracker's only full-game line legs are NCAAB, so this test runs first on NCAAB (383 events, Dec 14–24).

## 7. Deliverables

### 7.1 Feature definitions and thresholds

| Feature | Definition | Threshold | Status |
|---|---|---|---|
| `p_leg` | (bid + ask) / 2 of the leg's own side, two-sided quote, width ≤ 5c | — | Probability of record (standing) |
| `offset_band`, `offset_side`, `offset_model_edge`, `offset_isotonic` | Recipe adjustments from sections 3.1–3.4 | Fixed at 0 | Rejected |
| `model_edge_pp` | 100 × (model p − mid) | Logged; never a ranking key | Rank by edge rejected (section 3.5) |
| `S960_1_NCAAB_YES95` | NCAAB; market winner, spread or total; side YES; mid ≥ 0.95; width ≤ 3c | — | Shadow lead |
| `S960_2_MODEL_GE3_AT90` | NCAAB spread or total; mid ≥ 0.90; model − mid ≥ 0.03; width ≤ 3c | — | Shadow lead |
| `PROT_YES_UNDER_96` | `*PROT` YES leg with ask < 0.96 | — | Standing-rule reminder |
| `QUOTE_AFTER_TIP` | quote_ts > tip_ts | — | Audit block for any backtest row |
| `R_SUB30_ASK`, `R_BAND_50_70` | Ask < 0.30; ask in [0.50, 0.70) | — | Telemetry |

### 7.2 Prototype and shadow schema

`CLA-960_scripts/cla960_shadow.py`, schema `cla960.sharp_recipe_wf.v1`. It was executed in this run: its self-test read 31,060 graded tracker legs and reproduced the label counts above (414 and 480), and three assertions passed.

```
{"schema": "cla960.sharp_recipe_wf.v1", "leg_id": str, "sport": str, "market": str, "side": "yes"|"no",
 "p_leg": float|null, "width_c": int|null, "lead_min": float|null, "scorable": bool,
 "offset_band": 0.0, "offset_side": 0.0, "offset_model_edge": 0.0, "offset_isotonic": 0.0,
 "model_edge_pp": float|null, "s960_1": bool, "s960_2": bool, "labels": [str]}
```

Pseudocode of the decision path:

```
mid = (bid + ask) / 2;  w = round(100 * (ask - bid))
if sport not in core six            -> OUT_OF_SCOPE_SPORT, stop
if quote one-sided or w > 5         -> not scorable, stop
if quote_ts > tip_ts                -> QUOTE_AFTER_TIP, stop
p_leg = mid                         # no recipe moves it
label S960_1 if ncaab and line market and side == yes and mid >= 0.95 and w <= 3
label S960_2 if ncaab and line market and mid >= 0.90 and model_p - mid >= 0.03 and w <= 3
label PROT_YES_UNDER_96 if is_prot and side == yes and ask < 0.96
```

The layer writes labels only. It does not gate, rank, price or size anything, and it keeps Protected Picks, `*PROT` on YES props and the 16-leg Dabble rule untouched.

### 7.3 Sealed forward test (registered before any Dec 27+ result is read)

| Item | S960-1 | S960-2 |
|---|---|---|
| Frozen definition | Section 7.1, quote at tip − 60 min | Section 7.1, same quote |
| Window | NCAAB games Dec 27, 2026 – Jan 17, 2027 | same |
| Minimum sample | 300 legs, 150 games, 10 dates | 300 legs, 150 games, 10 dates |
| Forecast | Hit 98.5% against a mid near 96.8; frozen shift +1.3 pp | Hit 94.0% against a mid near 92.6; frozen shift +1.2 pp |
| Pass | dBrier of (mid + frozen shift) vs mid with game-clustered t ≤ −3.0, **and** hit rate above the mean ask | same |
| Kill | Forward gap vs mid below +0.5 pp, or t above −1.0 at the minimum sample | same, or negative gap at 85–90c persists and 90c+ gap halves |

### 7.4 Promotion criteria

Nothing here reaches a live ticket, a Dabble slip or model code without Blaine's yes. A lead needs, in order: the sealed forward test passed at t ≥ 3.0 on unseen dates; a paper test on single contracts; an entry in the multiple-testing ledger counting every version (this run: 27 arms, about 170 cells; proposed entry in `CLA-960_scripts/multiple_testing_ledger.jsonl`); and one untouched holdout kept after promotion.

## 8. Verdict table

| # | Recipe (gap-audit line) | Verdict | Evidence |
|---|---|---|---|
| 1 | 88M entry band 50–70c (line 48) | **Reject** | −1.4% to −2.5% taker return on 26,146 legs; 6 of 6 walk-forward arms worse |
| 2 | 88M sub-30c exclusion (line 48) | Already practice | −9.6% on 37,998 legs; loss is the spread |
| 3 | 88M probe-then-maker cascade (line 48) | **Reject** (not executable on RFQ combos) | Maker upper bound +0.9 to +1.4 pp, offset by measured adverse selection |
| 4 | Swisstony fair − market ≥ 3 pp (line 49) | **Reject** as offset; as-of book test specified | Model-as-fair flat at 85c+; slope arm t +1.4 |
| 5 | Becker NO-over-YES asymmetry (line 50) | **Reject** | 3 of 9 cells in the claimed direction; 6 of 6 arms null |
| 6 | edge-nba isotonic + EV (line 53) | **Reject** | 9 of 9 arms worse; EV pick −2.5 pp on MLB |
| 7 | S658-1 NBA props, book ≥ mid + 3 pp | **Stays rank-only**; untestable as-of | Refresh stamp only; source files gone |
| 8 | S960-1 NCAAB YES-side 95c+ | **Shadow**, sealed test | +2.2 pp vs mid, walk-forward t −3.0, fails on period panel |
| 9 | S960-2 NCAAB model ≥ mid + 3 pp at 90c+ | **Shadow**, sealed test | +1.95 pp, walk-forward t −2.1, sign flips at 85–90c |

## 9. Verified, hypothesised, not verified

**Verified in this run (programs executed, outputs on disk):** every table in sections 3, 4 and 6; the seal assertion; the leak check; the prototype self-test.

**Hypotheses:** the mechanism behind S960-1 (symmetric pricing of skewed NCAAB totals, under-weighted favourite strength); that prop late moves are larger than game-line late moves.

**Not verified:**

- S658-1 itself: its input extracts are gone and no as-of prop price exists.
- Protected floors on the tracker panel (no `PROT` tickers in `p951.jsonl`).
- The as-of game-line test of section 6 (spec only).
- NFL and NCAAF legs: neither the tracker nor the period panel holds any, so every result is NBA, NHL, NCAAB or MLB.
- Whether S960-1 holds on Dabble's NCAAB lines.
- The tracker's first five dates are training-only, so walk-forward tests cover Dec 9–26.

**Limitations:** 22 tracker dates give few clusters; date-clustered t values near 3 are fragile. The two tracker extracts disagree on the NCAAB part of the S960-1 cell (519 legs and 5 misses at the tip − 60 quote; 560 legs and 9 misses at the last quote before tip − 30), so the gap against the mid is somewhere between +1.8 and +2.4 pp and the cell rests on single-digit miss counts. Period-market YES and NO legs of one market are mirror images, so period cells are not independent across sides.

## 10. Files

All under `research/claude_architect/reports/CLA-960_scripts/`:

| File | Content |
|---|---|
| `wf_recipes.py`, `wf_recipes_results.json`, `wf_recipes_stdout.txt` | Recipes R1–R5 and the placed-leg readout |
| `wf_followup.py`, `wf_followup_results_f1.json`, `wf_followup_results_f2.json` | As-of snapshot coverage (f1); isolated walk-forward of the two cells (f2) |
| `wf_f3.py`, `wf_f3_results.json` | Overlap, width, one-per-game and slate cuts |
| `leak_check.py`, `leak_check_stdout.txt` | Pre-game and first-quote check for S960-1 |
| `probe_event_odds.py`, `probe_snap.py` | Sportsbook parquet layout probes (prices only) |
| `cla960_shadow.py` | Shadow layer, executed self-test |
| `multiple_testing_ledger.jsonl` | Proposed ledger entry (not appended to the program ledger by this worker) |
| `README.md` | How to rerun, check values, traps |
