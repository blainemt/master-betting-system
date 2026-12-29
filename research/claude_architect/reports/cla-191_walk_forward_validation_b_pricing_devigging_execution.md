# CLA-191 — Walk-Forward Validation: B. Pricing, Devigging & Execution

Claude Architect, Worker 4 · 2026-12-27 · research only (no bets, no RFQs, no database opened, no production file edited)

Reference: `research/discovery/external_models_gap_audit_2026-12-23.md`, section "B. Pricing, Devigging & Execution" (items 5–8).

---

## 1. Verdict

Section B of the gap audit lists four ideas. Each was tested chronologically on files on disk, against the benchmark that earlier briefs established as the one to beat: the tight Kalshi mid for priced legs, and a line-relative frequency table for tail totals.

| # | Idea (source) | Test | Result on 90%+ legs | Verdict |
|---|---|---|---|---|
| 5 | Treat the main line as the median, not the mean, then price alt rungs (Unabated) | MLB totals 2022–2025 (8,664 test games), NFL totals 2016–2026 (2,987), NBA prop ladders Dec 3–25 (3,780 outer rungs) | **MLB: a line-as-mean count model overstates NO-over ceilings by 2.31 pp (SE 0.34), every season.** The fix is calibrated (−0.03 pp). NFL: no difference. NBA props: both inversions lose to the rung's own mid | **Shadow** for MLB tail totals only; **reject** for NFL totals and NBA props; no-op for NBA, NCAAB, NCAAF totals; NHL untestable |
| 6 | Weight books that moved recently more heavily (Unabated) | MLB six-book closes, 4,673 games where some books moved and some did not; Kalshi quotes that never moved | Best weight on moved books 0.69 (SE 0.25), not different from equal weighting; walk-forward error change is zero. Unmoved Kalshi quotes are as calibrated as moved ones | **Reject** |
| 7 | Makers harvest a taker "optimism tax"; NO side is better in the tails (Becker, CEPR) | 9,339 tight-quote legs at 90–98c with bid and ask, by side; walk-forward side shift | No side effect at the mid (NO +0.36, YES +0.11 pp). The tax is the half-spread: legs hit 0.72 pp under the ask and 1.12 pp over the bid. A side shift loses to the plain mid in all four cells | **Reject** as a hit-rate feature; keep "score against the mid, never the ask" |
| 8 | Measure line moves in win-chance points; flag 3+ point and no-news moves (Monster.Bet) | 25,712 legs with first and last pregame quote; NBA moves split by injury-news events | After a 3+ point move the last mid is calibrated within noise; a move-bucket shift does not beat it. The no-news split points the predicted way but is 1.3 standard errors (65 legs) | **Reject** as a new feature; keep the existing re-price rule; log the news tag in shadow |

What this means for winning legs:

- **Tail-total boosters (MLB only).** A closing MLB total is a median: the mean final score sits 0.42 runs above it. Any count model centred on the line rates NO-over ceilings about 2.3 points too high among legs it puts at 90% or more. Taking the lower of the line-as-mean and price-anchored probabilities gives a 90%+ set that hits 92.36% against 92.28% claimed (12,912 legs), versus 91.34% against 92.54% for line-as-mean (17,784 legs). The live sharp-anchor formula has this error by construction: `research/live_snipe/prewarm_pool.py:893–897` fits a symmetric normal to the main-line price, so its mean equals the median. A sibling brief (CLA-188) scored that formula at −2.55 pp on MLB ceilings; this brief supplies the cause and a calibrated replacement. MLB is out of season, so this is a shadow check to have ready for 2027 (section 9, item 1).
- **Protected star floors and NO ceilings on player props.** Nothing in section B improves them. Re-deriving an outer rung from the near-50% rung is worse than reading the outer rung's own tight mid (Brier +0.00092, SE 0.00034, on 3,116 legs).
- **Dabble 16-leg slips.** No section B idea applies: Dabble offers one line per prop, and the engine's "less" legs are calibrated (+0.4 pp, SE 2.8, 756 legs).
- **Combo multiplier efficiency.** The measurable cost is the spread. Sixteen legs bought at the ask carry a payout multiple 0.84–0.87 of the same legs at the mid. On a $10 ticket of sixteen NO legs in the 90–95c band that is $31.39 quoted against $36.67 at mids, before any RFQ haircut.
- **Pre-bet and post-mortem audit.** Three fields are worth logging (section 8): the median-anchor gap for MLB totals, the move in probability points with a news tag, and the ticket's ask-over-mid product.

All sample sizes, bucket tables and standard errors are below. Standard errors are clustered by slate date unless a table says otherwise (MLB floors are also shown with four seasons as the clusters).

---

## 2. Scope, data and method

### 2.1 What the brief's topic contains

The topic is a section heading of the gap audit. That section holds four numbered hypotheses (items 5–8), so the brief was read as "validate each of the four". The audit also queues them for Freebuff as EXT-001 and EXT-003; no result for either appears in `research/freebuff_runs/MASTER_FINDINGS.md` as of this run.

### 2.2 Data used

| Source (all jq-readable extracts from earlier briefs) | Rows | Dates | Used for |
|---|---|---|---|
| `CLA-046_scripts/sbr_clean.jsonl`: MLB consensus and per-book closing totals with devigged over price, final score | 10,453 games | 2021-04-01 to 2025-08-16 | Items 5, 6 |
| `CLA-113_scripts/games_*.jsonl`: opening and closing totals, final totals, six sports | 16,734 games | see 3.1 | Item 5 |
| `CLA-053_scripts/nba_panel_box.jsonl`: Kalshi NBA prop legs with bid, ask, production forecast mean and SD, result | 13,215 legs | Dec 3–25, 2026 | Item 5 |
| `CLA-174_scripts/panel_ft.jsonl` + `panel_dec26.jsonl`: tracked Kalshi legs with own-side bid and ask, graded | 32,368 legs | Dec 3–26, 2026 | Items 6, 7 |
| `CLA-090_scripts/legs_fl.jsonl`: first, previous and last pregame quote per leg | 25,712 legs | Dec 3–25, 2026 | Item 8 |
| `CLA-114_scripts/ev.jsonl`: ESPN injury status events with times | 1,878 events | Nov–Dec 2026 | Item 8 |
| `CLA-097_scripts/ft_micro.jsonl`: quote history summary per leg | 32,773 legs | Dec 3–25, 2026 | Item 6 |
| `CLA-057_scripts/dataset_a_dedup.jsonl`: placed, settled Kalshi contracts | 2,998 at ask 0.90+ | Oct 21–Dec 25, 2026 | Item 7 |
| `CLA-111_scripts/wf_legs.jsonl`: graded Dabble legs with engine probability | 962 legs | Oct 21–Dec 25, 2026 | Item 5 |

Scope is the six core sports only. The Kalshi panels cover NBA props, NHL points and NCAAB lines; NCAAB is reported apart because Kalshi tickets do not take it.

### 2.3 Method

- **Chronological only.** Every fitted quantity uses earlier seasons (MLB, NFL) or earlier slate dates (Kalshi panels). MLB and NFL folds are expanding by season; Kalshi folds are expanding by date with a five-date warm-up.
- **Metrics.** Hit rate, mean claimed probability, their gap, Brier score (printed ×10⁻⁴), paired Brier difference, sample size. A negative Brier difference favours the first-named arm.
- **Errors.** Date-clustered: per-date sums, sandwich variance with a D/(D−1) factor.
- **"Tight" quotes.** Ask minus bid of 5c or less, following the width result of CLA-125 and CLA-174. Mids on wider quotes are not treated as probabilities.

### 2.4 Constraints on this run

Python and DuckDB are refused in the research runner, so all numbers come from inline `jq` (programs in `CLA-191_scripts/README.md`). The Odds API parquet is zstd-compressed and unreadable here, which removes sportsbook prop lines and per-book timestamps from every test. The prototype Python file was written but not executed.

---

## 3. Item 5 — median-to-mean inversion

### 3.1 Where the distinction can matter at all

If the market's main total is the median of the final score and a model centres its distribution on that number as if it were the mean, the error at a tail rung is roughly the normal density at that rung times the mean-minus-median gap in standard deviations. At a 90% rung the density is 0.175.

Final total minus closing total, by sport:

| Sport | Games | Dates | Mean line | Mean residual | Median residual | SD | Skew | Gap ÷ SD | Largest error at a 90% rung |
|---|---|---|---|---|---|---|---|---|---|
| MLB | 10,453 | Apr 2021–Aug 2025 | 8.45 | +0.417 | −0.115 | 4.39 | 0.75 | 0.121 | 2.1 pp |
| NFL | 3,256 | Sep 2015–Dec 2026 | 45.24 | +0.450 | −0.5 | 13.21 | 0.32 | 0.072 | 1.3 pp |
| NCAAB | 2,233 | Nov 1–Dec 23, 2026 | 148.93 | +0.031 | −0.5 | 16.75 | 0.32 | 0.032 | 0.6 pp |
| NCAAF | 309 | Oct 27–Dec 26, 2026 | 51.33 | +0.827 | +0.5 | 14.59 | 0.18 | 0.022 | 0.4 pp |
| NBA | 344 | Oct 20–Dec 25, 2026 | 226.31 | −0.186 | −0.5 | 17.41 | 0.07 | 0.018 | 0.3 pp |
| NHL | 139 | Nov 27–Dec 21, 2026 | 6.25 | +0.091 | +0.178 | 2.54 | 0.37 | — | not estimable (139 games) |

Reading: the idea has room to matter in MLB, a little in NFL, and none in basketball or college football totals. MLB and NHL lines are effective lines (number plus price) in this table.

### 3.2 MLB totals walk-forward

**Design.** Test seasons 2022, 2023, 2024, 2025; each uses all earlier seasons. Nine rung legs per game, defined relative to the consensus closing line L:

- Ceilings `c2…c6`: final total ≤ floor(L)+j. This is "NO Over floor(L)+j+0.5". For L = 8.5, `c6` is NO Over 14.5.
- Floors `f2…f5`: final total ≥ ceil(L)−j. For L = 8.5, `f5` is YES Over 3.5.

**Arms.** All count arms use a negative binomial with variance μ+αμ²; α is picked per fold by likelihood on earlier seasons (it came out 0.12 in every fold for every arm).

| Arm | Definition |
|---|---|
| A, line as mean | μ = L |
| B, line as median | μ solved so that P(total > L) = 0.50, pushes refunded |
| C, price anchored | μ solved so that P(total > L) equals the devigged over price |
| D, table | Earlier-season frequency of the same rung, by half-point versus integer line |
| E, price table | D split by over-price tercile, 100 pseudo-games toward D |
| F, lower of A and C | min(A, C) per leg |

Arms B and C put the mean 0.51–0.53 runs above the line (season averages 8.72–9.27 against 8.21–8.74). The observed mean residual is +0.42.

**Hit rate and mean claimed probability by rung (8,664 games each row, percent):**

| Rung | Hit | A mean | B median | C price | D table | E price table |
|---|---|---|---|---|---|---|
| c2 | 69.74 | 73.55 | 69.12 | 69.20 | 70.31 | 70.24 |
| c3 | 76.22 | 79.94 | 76.00 | 76.06 | 76.95 | 76.90 |
| c4 | 81.78 | 85.08 | 81.69 | 81.74 | 82.10 | 82.09 |
| c5 | 86.38 | 89.09 | 86.27 | 86.31 | 86.18 | 86.17 |
| c6 | 89.95 | 92.15 | 89.86 | 89.90 | 89.81 | 89.77 |
| f2 | 69.88 | 67.59 | 71.57 | 71.47 | 70.46 | 70.50 |
| f3 | 78.83 | 77.31 | 80.47 | 80.39 | 78.80 | 78.87 |
| f4 | 86.62 | 85.71 | 87.94 | 87.87 | 86.70 | 86.77 |
| f5 | 92.53 | 92.17 | 93.52 | 93.48 | 92.51 | 92.55 |

**Brier (×10⁻⁴) and paired differences (SE):**

| Rung | A | B | C | D | E | C − A | C − D |
|---|---|---|---|---|---|---|---|
| c2 | 2120.3 | 2106.1 | 2102.0 | 2108.3 | 2107.7 | −18.35 (4.68) | −6.33 (2.47) |
| c3 | 1822.6 | 1808.8 | 1807.5 | 1810.3 | 1811.8 | −15.12 (3.88) | −2.80 (2.17) |
| c4 | 1498.4 | 1487.6 | 1486.0 | 1488.5 | 1488.9 | −12.42 (3.05) | −2.52 (1.86) |
| c5 | 1181.4 | 1174.2 | 1172.9 | 1174.9 | 1174.7 | −8.58 (2.29) | −2.06 (1.52) |
| c6 | 907.0 | 902.2 | 901.2 | 903.0 | 902.8 | −5.79 (1.61) | −1.84 (1.23) |
| f2 | 2103.7 | 2101.2 | 2098.3 | 2102.3 | 2100.8 | −5.41 (4.11) | −3.96 (2.44) |
| f3 | 1663.0 | 1663.2 | 1661.9 | 1666.4 | 1665.7 | −1.11 (2.96) | −4.54 (2.53) |
| f4 | 1153.7 | 1154.3 | 1153.3 | 1157.9 | 1157.7 | −0.39 (1.72) | −4.61 (1.97) |
| f5 | 684.7 | 685.6 | 685.7 | 691.1 | 691.6 | +0.93 (0.87) | −5.42 (1.34) |

**Legs each arm rates 90% or higher:**

| Region | Arm | Legs | Hit % | Claimed % | Gap pp (SE) |
|---|---|---|---|---|---|
| Ceilings (NO over) | A line as mean | 9,758 | 89.95 | 92.26 | **−2.31 (0.34)** |
| | B line as median | 4,264 | 90.67 | 91.31 | −0.65 (0.48) |
| | C price anchored | 4,887 | 91.26 | 91.29 | −0.02 (0.41) |
| | D table | 3,773 | 91.47 | 91.00 | +0.47 (0.43) |
| | E price table | 3,612 | 91.00 | 91.20 | −0.20 (0.45) |
| | F lower of A and C | 4,886 | 91.26 | 91.29 | −0.03 (0.41) |
| Floors (YES over) | A line as mean | 8,026 | 93.04 | 92.88 | +0.15 (0.31) |
| | B line as median | 10,485 | 92.26 | 93.31 | **−1.06 (0.30)** |
| | C price anchored | 10,077 | 92.29 | 93.45 | **−1.16 (0.30)** |
| | D table | 8,664 | 92.53 | 92.51 | +0.03 (0.30) |
| | E price table | 7,782 | 92.44 | 92.87 | −0.42 (0.32) |
| | F lower of A and C | 8,026 | 93.04 | 92.88 | +0.15 (0.31) |
| Both | A line as mean | 17,784 | 91.34 | 92.54 | −1.20 (0.22) |
| | C price anchored | 14,964 | 91.95 | 92.74 | −0.79 (0.24) |
| | E price table | 11,394 | 91.99 | 92.34 | −0.35 (0.25) |
| | **F lower of A and C** | 12,912 | **92.36** | 92.28 | **+0.09 (0.25)** |

**Reliability buckets (claimed % → hit %, legs):**

| Bucket | A ceilings | C ceilings | A floors | C floors | E ceilings | E floors |
|---|---|---|---|---|---|---|
| under 80 | 74.9 → 71.1 (12,337) | 73.0 → 73.3 (18,671) | 71.2 → 73.2 (15,409) | 73.5 → 72.0 (12,903) | 73.5 → 73.0 (17,346) | 73.8 → 73.5 (15,473) |
| 80–85 | 82.2 → 78.6 (8,691) | 82.5 → 82.4 (8,746) | 82.5 → 84.2 (5,582) | 82.5 → 81.4 (5,068) | 82.4 → 82.1 (9,768) | 83.4 → 83.7 (4,597) |
| 85–90 | 87.7 → 84.8 (12,534) | 87.5 → 87.5 (11,016) | 87.4 → 88.0 (5,639) | 87.5 → 86.2 (6,608) | 87.5 → 87.6 (12,594) | 88.1 → 88.1 (6,804) |
| 90–93 | 91.8 → 89.4 (7,537) | 91.1 → 91.1 (4,579) | 91.4 → 91.0 (4,292) | 91.7 → 90.0 (4,601) | 91.2 → 91.0 (3,612) | 91.9 → 91.8 (3,896) |
| 93–96 | 93.9 → 91.9 (2,211) | 93.6 → 93.2 (308) | 94.1 → 95.1 (3,045) | 94.4 → 93.6 (4,285) | — | 93.9 → 93.1 (3,886) |
| 96+ | 96.3 → 100 (10) | — | 96.9 → 96.8 (689) | 96.9 → 96.3 (1,191) | — | — |

**Stability by season (ceilings rated 90%+):**

| Season | A legs | A gap pp (SE) | C legs | C gap pp (SE) |
|---|---|---|---|---|
| 2022 | 2,812 | −1.93 (0.64) | 1,542 | +0.45 (0.77) |
| 2023 | 2,308 | −2.57 (0.67) | 1,023 | −0.25 (0.79) |
| 2024 | 2,743 | −2.61 (0.70) | 1,376 | −0.13 (0.83) |
| 2025 | 1,895 | −2.11 (0.73) | 946 | −0.39 (0.91) |

Floors under arm F by season: +1.26 (0.53), −1.77 (0.67), +1.36 (0.52), −0.95 (0.79). The pooled gap is zero, but single seasons move by more than their sampling error. MLB floor rungs therefore carry a season-level uncertainty of roughly 1.5 points that no arm here removes.

**What the MLB result says.**

1. The line-as-mean error at ceilings is real, large for this band, and the same sign in all four seasons. In the 90–93% bucket, legs claimed at 91.8% hit 89.4%.
2. Anchoring to the over price fixes ceilings exactly and gives the best Brier at every ceiling rung (C − A is 3.6 to 4.1 standard errors at each).
3. The same anchoring overshoots at floors by about 1.1 points. The negative binomial is too narrow for MLB totals: the real left tail matches the lower mean and the real right tail matches the higher mean. Likelihood picks α from the centre of the distribution and does not see this.
4. The lower of A and C is calibrated on both sides and raises the realized hit rate of the 90%+ set from 91.34% to 92.36%.
5. The plain table (D) is calibrated at the level but scores worse than C because it ignores how the spread of outcomes widens with the line. Splitting the table by price (E) adds nothing to D (E − D between −1.5 and +1.6 ×10⁻⁴ across the nine rungs, all within 1.3 SE).

**Two further anchors, to check that the floor overshoot is the shape and not the size of the shift.**

- Arm G, mean offset: μ = L + the mean of (final − line) over earlier seasons (0.39–0.43 runs by fold).
- Arm H, corrected price anchor: arm C's mean minus its earlier-season average excess over the final score (0.08–0.12 runs).

| Region | Arm | Legs rated 90%+ | Hit % | Claimed % | Gap pp (SE) |
|---|---|---|---|---|---|
| Ceilings | G mean offset | 5,633 | 90.86 | 91.29 | −0.43 (0.40) |
| Ceilings | H corrected price | 5,689 | 90.88 | 91.50 | −0.62 (0.39) |
| Floors | G mean offset | 9,748 | 92.34 | 93.34 | −1.00 (0.31) |
| Floors | H corrected price | 9,388 | 92.70 | 93.47 | −0.76 (0.30) |
| Both | G | 15,381 | 91.80 | 92.59 | −0.79 (0.23) |
| Both | H | 15,077 | 92.01 | 92.72 | −0.71 (0.24) |
| Both | F lower of A and C | 12,912 | 92.36 | 92.28 | +0.09 (0.25) |

Giving the count model the right mean still leaves floors about a point high, so one mean with one α cannot fit both tails. Arm F remains the only count-model rule that is calibrated on both sides.

**A caution on floors.** The date-clustered errors above treat seasons as exchangeable, and at floors they are not. Floor gaps for legs rated 90%+ swing by season for every arm together:

| Season | A line as mean | C price anchored | D table |
|---|---|---|---|
| 2022 | +1.26 | −0.46 | +1.58 |
| 2023 | −1.77 | −2.53 | −2.17 |
| 2024 | +1.36 | −0.01 | +1.30 |
| 2025 | −0.95 | −2.13 | −0.80 |
| Mean (four-season SE) | −0.02 (0.79) | −1.28 (0.62) | −0.02 (0.89) |

The ranking is steadier than the levels: arm C's set runs 0.8 to 1.7 pp further below its claim than arm A's in each season (mean 1.26, four-season SE 0.20). So at floors the choice of the lower probability is well supported, the absolute level is known only to about ±0.8 pp, and any MLB floor rung carries a season-level swing of roughly 1.5 pp that none of these arms removes. The ceiling result has no such problem: arm A's four season gaps are −1.93, −2.57, −2.61, −2.11.

**Golden example** (L = 8.5, even price, 2025 fold): NO Over 14.5 is 91.45% under A, 88.99% under C, 88.81% under D. YES Over 3.5 is 90.76% under A, 92.35% under C, 91.67% under D.

### 3.3 NFL totals walk-forward

Test seasons 2016–2026, 2,987 games, ten rungs per game (7, 10, 14, 17, 21 points either side of the closing total). No price is on disk for NFL totals, so arm C is absent. Arm B puts the mean 1.09 points above the line; the observed mean residual is +0.45.

| Rung | Hit % | A mean | B median | D table | B − A Brier ×10⁻⁴ (SE) |
|---|---|---|---|---|---|
| c7 | 71.71 | 72.90 | 70.24 | 72.22 | +0.77 (4.13) |
| c10 | 78.00 | 79.23 | 77.00 | 78.16 | −0.89 (3.25) |
| c14 | 85.47 | 85.92 | 84.25 | 86.04 | +0.52 (2.22) |
| c17 | 89.69 | 89.72 | 88.42 | 90.05 | +1.01 (1.55) |
| c21 | 93.47 | 93.42 | 92.55 | 93.56 | −0.30 (0.94) |
| f7 | 70.77 | 68.85 | 72.02 | 70.37 | −3.06 (5.45) |
| f10 | 79.14 | 77.29 | 80.05 | 78.40 | −3.10 (4.57) |
| f14 | 88.01 | 86.62 | 88.65 | 86.85 | −2.61 (2.80) |
| f17 | 92.53 | 91.81 | 93.27 | 92.00 | −0.70 (1.81) |
| f21 | 95.98 | 96.33 | 97.13 | 95.58 | +0.81 (0.94) |

Legs rated 90%+: A 9,985 legs, hit 93.36 vs 93.80 claimed (−0.44, SE 0.28); B 10,112 legs, 93.40 vs 94.01 (−0.61, SE 0.29); D 10,314 legs, 93.37 vs 93.28 (+0.09, SE 0.27).

No Brier difference exceeds one standard error. The median-anchored count model over-corrects (its implied gap is more than twice the observed one), and the table is the calibrated arm. **Reject for NFL totals; keep line-relative tables** (the CLA-086 approach).

### 3.4 NBA player-prop ladders (protected floors and NO ceilings)

Sportsbook prop lines are unreadable in this runner, so the "main line" was taken from Kalshi itself: within each player-game-stat ladder, the rung whose YES mid is nearest 50%.

**Design.** 4,924 ladders in the panel; 3,025 have three or more rungs; those with a rung on each side of 50% yield 3,780 outer-rung legs on 17 dates. The distribution is negative binomial with dispersion taken from the production forecast's own mean and SD for that player and stat (pre-game information). Two anchors:

- `pq`, quantile anchored: μ solved so the model reproduces the near-50% rung's mid.
- `pa`, line as mean: the interpolated 50% line used directly as μ.

The quantile anchor puts the mean 0.31 higher on average (points +0.74, assists +0.21, rebounds +0.20, threes +0.15). Both are scored on rungs outside the bracketing pair, against the outer rung's own mid (`mid`) and the production calibrated probability (`cp`).

**Outer rungs with own mid 0.90+:**

| Side | Legs | Hit % | mid | cp | pq | pa | Brier mid | Brier cp | Brier pq | Brier pa | pq − mid (SE) | pa − mid (SE) | pq − pa (SE) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| YES floors | 580 | 92.76 | 92.90 | 93.33 | 91.82 | 90.38 | 672.5 | 672.5 | 677.0 | 680.9 | +4.47 (3.97) | +8.42 (5.30) | −3.96 (3.33) |
| NO ceilings | 1,747 | 93.70 | 93.36 | 93.85 | 90.90 | 92.24 | 590.4 | 591.3 | 599.6 | 594.2 | +9.19 (5.38) | +3.82 (2.29) | +5.37 (3.56) |

**By quote width (own mid 0.85+):**

| Width | Legs | Hit % | Ask | mid | cp | pq | pa | pq − mid (SE) | pa − mid (SE) |
|---|---|---|---|---|---|---|---|---|---|
| 3c or less | 3,116 | 92.04 | 92.31 | 91.52 | 91.94 | 89.44 | 90.05 | **+9.16 (3.37)** | **+6.36 (1.78)** |
| 4–5c | 191 | 91.62 | 94.36 | 92.23 | 93.75 | 89.91 | 91.02 | +11.79 (7.13) | −5.96 (8.16) |
| 6c or more | 62 | 90.32 | 95.31 | 91.38 | 94.65 | 89.84 | 90.72 | +4.83 (18.46) | +3.34 (13.49) |

**Reliability buckets (claimed % → hit %, legs):**

| Bucket | mid | cp | pq | pa |
|---|---|---|---|---|
| 85–90 | 87.8 → 88.7 (1,042) | 87.9 → 87.3 (966) | 87.8 → 92.5 (1,218) | 87.7 → 90.4 (1,438) |
| 90–93 | 91.6 → 92.6 (1,192) | 91.5 → 92.7 (1,070) | 91.4 → 92.5 (957) | 91.6 → 93.2 (888) |
| 93–96 | 94.4 → 93.9 (814) | 94.4 → 93.6 (1,014) | 94.2 → 94.4 (625) | 94.4 → 93.9 (637) |
| 96+ | 96.6 → 95.6 (321) | 97.0 → 95.4 (389) | 96.8 → 95.9 (73) | 97.0 → 97.1 (170) |

Legs each arm rates 90%+: `pq` 1,655 legs, hit 93.35 vs 92.70; `pa` 1,695 legs, 93.86 vs 93.17; `cp` 2,473 legs, 93.49 vs 93.56; `mid` 2,327 legs, 93.47 vs 93.25. No set hits more often than the mid's own set.

**Reading.**

- On tight quotes the outer rung's mid beats both inversions (2.7 and 3.6 standard errors). The inversions are underconfident on outer rungs: legs they put at 85–90% hit 90–92%.
- Median versus mean anchoring moves the answer by a third of a unit of the mean. Neither wins: the quantile anchor is slightly better on floors and slightly worse on ceilings, each by about 1.2–1.5 standard errors.
- On 62 legs with quotes 6c or wider, the inversions (89.8–90.7%) sat nearer the realized 90.3% than `cp` (94.65%) or the ask (95.31%). That is too few legs to act on, and it restates the known width trap. It is logged as a shadow field, nothing more.

**Reject for NBA props wherever the rung has a tight quote.** Protected YES floors keep their `*PROT` requirement; this test changes nothing about them. `*PROT` series have no bid history on disk, so the tight-mid benchmark reaches them only through the standard twin's quote.

### 3.5 Dabble

Dabble offers one line per prop, so there is no alt rung to re-price. The only place a mean-for-median error could show is a tilt between "more" and "less" at the main line. On 962 graded legs (39 dates): "less" 756 legs hit 66.5% against 66.1% claimed (+0.44, SE 2.78); "more" 206 legs hit 65.0% against 59.1% (+5.93, SE 2.97). The "more" gap is two standard errors on one of several cuts and runs the wrong way for a line-as-mean error, which would overrate "more". Nothing here changes how the sixteen legs of a slip are chosen.

### 3.6 Item 5 verdict

- **MLB tail totals: promote to shadow** as an audit check (section 8.1). Do not gate tickets on it until the production MLB total model has been inspected and the 2027 criteria in section 8.5 are met.
- **NFL totals, NBA props: reject.**
- **NBA, NCAAB, NCAAF totals: no-op** (gap worth 0.3–0.6 pp at most).
- **NHL totals: untestable** from 139 lined games.

---

## 4. Item 6 — recency-of-move book weighting

### 4.1 MLB, six retail books

Per-book timestamps are not readable, so "moved" was defined against the consensus opening total: a book has moved when its closing effective total (number plus price, 0.105 probability per run) differs from the consensus open by 0.15 runs or more. Games need three usable books (a book more than one run from the book median is dropped as a likely in-game price).

- 10,407 games; all books moved in 4,582, none in 1,152, **split in 4,673**.
- In split games the moved-book mean and the unmoved-book mean differ by 0.217 runs on average.
- Squared error against the final total, unmoved minus moved: **+0.025 runs² (SE 0.034)**. Equal weighting minus moved-only: −0.007 (SE 0.018). The outcome variance is about 19.3 runs².
- Best weight on the moved-book mean: **0.688 (SE 0.252)**. That is 2.7 standard errors above zero (unmoved books alone are worse) and 0.7 above one half. Equal weighting corresponds to the share of books that moved, which varies by game, so the direct comparison in the line above is the cleaner one.
- By season the weight is 0.71, 0.43, 0.52, 0.83, 1.26.

Walk-forward (weight from earlier seasons, clipped to 0–1), equal-weight squared error minus weighted:

| Test season | Weight used | Games | Change runs² (SE) |
|---|---|---|---|
| 2022 | 0.71 | 1,162 | −0.051 (0.022) |
| 2023 | 0.53 | 1,064 | +0.033 (0.015) |
| 2024 | 0.53 | 947 | +0.010 (0.015) |
| 2025 | 0.59 | 739 | +0.012 (0.018) |

Game-weighted, the four seasons net to −0.0015 runs². Even the full-sample weight would shift the consensus by about 0.04 runs, which is under 0.5 pp at the median and about 0.2 pp at a 90% rung.

### 4.2 Kalshi quotes that have not moved

Tight legs with mid 0.90+, from the quote-history summary:

| Group | Class | Legs | Hit % | Mid % | Gap pp (SE) |
|---|---|---|---|---|---|
| NBA + NHL | ask moved since first quote | 2,536 | 92.9 | 92.9 | +0.02 (0.59) |
| NBA + NHL | unmoved for 6+ hours | 487 | 94.0 | 93.6 | +0.43 (1.02) |
| NBA + NHL | changed at the last quote | 2,826 | 93.4 | 93.0 | +0.34 (0.51) |
| NBA + NHL | same as previous quote | 1,066 | 92.7 | 93.2 | −0.49 (0.72) |
| NCAAB | moved | 4,094 | 93.6 | 93.6 | +0.09 (0.45) |
| NCAAB | unmoved for 6+ hours | 879 | 97.4 | 96.7 | +0.68 (0.77) |

A quote that has not moved is as good a probability as one that has. (One NCAAB cell, legs with a short quote history, ran +1.19 pp, SE 0.36, on 617 legs. It is one of ten cells, is not the hypothesis under test, and NCAAB is off Kalshi tickets; it is noted and not used.)

### 4.3 Verdict

**Reject.** Moved books are informative, as expected, but not more than an equal-weight consensus already captures, and the largest plausible effect on a 90% leg is a fifth of a point. The untested part is true per-book move times, which need the parquet.

---

## 5. Item 7 — maker edge and the taker "optimism tax"

### 5.1 Calibration by side and price, tight quotes (Dec 3–26)

NBA + NHL:

| Side | Mid band | Legs | Hit % | Ask | Mid | Bid | Hit − mid (SE) | Hit − ask (SE) | Hit − bid (SE) |
|---|---|---|---|---|---|---|---|---|---|
| NO | 50–80 | 3,954 | 73.0 | 73.0 | 72.2 | 71.4 | +0.77 (0.75) | −0.04 (0.74) | +1.58 (0.75) |
| NO | 80–90 | 4,484 | 85.6 | 86.1 | 85.3 | 84.4 | +0.33 (0.53) | −0.51 (0.54) | +1.16 (0.53) |
| NO | 90–95 | 2,433 | 92.6 | 93.1 | 92.2 | 91.3 | +0.36 (0.55) | −0.54 (0.56) | +1.26 (0.54) |
| NO | 95–98 | 856 | 96.0 | 97.1 | 96.1 | 95.0 | −0.02 (0.76) | −1.08 (0.73) | +1.03 (0.79) |
| YES | 50–80 | 2,217 | 74.1 | 74.5 | 73.7 | 72.8 | +0.45 (0.96) | −0.38 (0.97) | +1.28 (0.94) |
| YES | 80–90 | 2,108 | 85.4 | 85.9 | 85.0 | 84.2 | +0.41 (0.83) | −0.45 (0.84) | +1.28 (0.82) |
| YES | 90–95 | 796 | 92.1 | 92.8 | 92.0 | 91.2 | +0.11 (0.62) | −0.69 (0.62) | +0.91 (0.63) |
| YES | 95–98 | 98 | 94.9 | 97.1 | 96.1 | 95.0 | −1.15 (2.14) | −2.19 (2.16) | −0.11 (2.12) |

NCAAB (reported apart):

| Side | Mid band | Legs | Hit % | Ask | Mid | Hit − mid (SE) | Hit − ask (SE) |
|---|---|---|---|---|---|---|---|
| NO | 90–95 | 1,813 | 92.1 | 93.5 | 92.3 | −0.18 (0.61) | −1.41 (0.62) |
| NO | 95–98 | 1,708 | 97.3 | 97.8 | 96.5 | +0.84 (0.39) | −0.48 (0.41) |
| NO | 98+ | 330 | 97.6 | 99.0 | 98.1 | −0.56 (0.82) | −1.42 (0.84) |
| YES | 90–95 | 1,173 | 91.9 | 93.4 | 92.1 | −0.19 (1.17) | −1.47 (1.17) |
| YES | 95–98 | 462 | 98.1 | 97.4 | 96.3 | +1.80 (0.80) | +0.61 (0.82) |

Pooled 90–98c: NBA + NHL 4,183 legs on 19 dates, hit − mid **+0.20 (0.41)**, hit − ask **−0.72 (0.41)**, hit − bid **+1.12 (0.41)**. NCAAB 5,156 legs: +0.33 (0.42), −0.94 (0.43), +1.60 (0.42).

The NO-minus-YES difference at the mid in the 90–95 band is about +0.25 pp with a standard error near 0.8 (the two cells share dates, so this is approximate). There is no side effect to exploit.

The tracker holds no own-side quote below 10c, so the longshot-YES cell of the Becker study cannot be scored directly. Its complement, NO at 90–98c, is what a parlay leg actually is, and it is calibrated to the mid.

### 5.2 Walk-forward side shift

Each side's earlier-date mean of (hit − mid) at 0.90+, shrunk by n/(n+200), added to the mid:

| Cell | Test legs | Dates | Hit % | Mid % | Shifted % | Brier mid | Brier shifted | Difference ×10⁻⁴ (SE) |
|---|---|---|---|---|---|---|---|---|
| NBA + NHL, NO | 2,692 | 14 | 93.80 | 93.32 | 93.02 | 581.60 | 582.07 | +0.46 (0.51) |
| NBA + NHL, YES | 775 | 13 | 92.26 | 92.42 | 92.35 | 712.53 | 712.96 | +0.43 (0.25) |
| NCAAB, NO | 2,809 | 14 | 95.12 | 94.76 | 94.93 | 457.07 | 457.31 | +0.24 (0.29) |
| NCAAB, YES | 1,287 | 15 | 94.41 | 93.69 | 93.87 | 518.26 | 519.07 | +0.81 (1.25) |

The shift is worse than the plain mid in all four cells.

Dec 26 alone (one date, tight, 90–98c): NO 261 legs hit 95.0% against a 93.2% mid; YES 67 legs hit 92.5% against 92.4%.

### 5.3 Placed contracts, Oct 21–Dec 25 (asks only)

| Group | Side | Ask band | Contracts | Dates | Hit % | Ask % | Hit − ask (SE) |
|---|---|---|---|---|---|---|---|
| Five sports ex-NCAAB | NO | 90–95 | 1,311 | 24 | 92.5 | 92.1 | +0.45 (0.71) |
| | YES | 90–95 | 809 | 34 | 89.5 | 92.0 | −2.51 (1.44) |
| | NO | 95–98 | 305 | 18 | 95.1 | 95.9 | −0.86 (0.78) |
| | YES | 95–98 | 174 | 22 | 97.1 | 95.8 | +1.36 (1.38) |
| | YES | 98+ | 46 | 7 | 95.7 | 98.3 | −2.70 (2.96) |
| NCAAB | YES | 90–95 | 107 | 9 | 86.9 | 92.2 | −5.27 (3.56) |

Placed YES legs at 90–95c ran 2.5 points under the ask while placed NO legs met it. The sign flips in the 95–98c band, and the tracked universe in 5.1 shows no side effect. This is how our own selection behaved on YES legs in that band, which earlier briefs already recorded, and is not evidence of a venue-wide YES bias.

### 5.4 What the tax costs a ticket

Half-spread on tight NBA + NHL quotes, and the mid-product over ask-product for sixteen such legs:

| Side | Mid band | Legs | Half-spread pp | 16-leg mid ÷ ask product |
|---|---|---|---|---|
| NO | 80–90 | 4,484 | 0.84 | 0.855 |
| NO | 90–95 | 2,433 | 0.90 | 0.856 |
| NO | 95–98 | 856 | 1.05 | 0.840 |
| YES | 80–90 | 2,108 | 0.87 | 0.850 |
| YES | 90–95 | 796 | 0.80 | 0.871 |
| YES | 95–98 | 98 | 1.04 | 0.842 |

In dollars: sixteen NO legs at the band averages (ask 93.1c, mid 92.2c) price a $10 ticket at $31.39 by the product of asks and $36.67 by the product of mids. The $5.28 difference is the spread alone. It does not vary by side, and it is slightly larger above 95c.

### 5.5 Verdict

**Reject as a leg-selection or calibration feature.** The measured "optimism tax" on our legs is the half-spread and nothing more. Resting at the bid would be worth up to 1.1 points of price per leg only if fills carried no adverse selection, which cannot be tested without fills, and parlay tickets are priced by RFQ with Protected Picks on, not by resting single-leg orders. The durable rule is the existing one: a leg's probability is its tight mid, the ask overstates it by 0.7–0.9 points, and the audit should show both.

---

## 6. Item 8 — win-chance-point line moves

On Kalshi a cent is a probability point, so the unit change is cosmetic there. The substantive claims are that moves of three points or more matter and that moves without news behave differently.

### 6.1 Hit rate by first-to-last move (legs whose last mid is 0.90+)

| Sport | Move pp | Legs | Hit % | First mid | Last mid | Hit − last (SE) | Hit − first (SE) |
|---|---|---|---|---|---|---|---|
| NBA | −3 or more | 17 | 94.1 | 94.9 | 91.4 | +2.68 (5.17) | −0.76 (5.13) |
| NBA | −3 to −1 | 433 | 92.6 | 94.0 | 92.6 | −0.01 (1.27) | −1.41 (1.27) |
| NBA | flat | 1,616 | 93.9 | 93.5 | 93.5 | +0.37 (0.39) | +0.42 (0.40) |
| NBA | +1 to +3 | 810 | 92.6 | 91.6 | 93.1 | −0.46 (0.71) | +1.02 (0.70) |
| NBA | +3 or more | 116 | 88.8 | 88.1 | 92.5 | −3.67 (3.29) | +0.73 (3.15) |
| NHL | −3 to −1 | 100 | 90.0 | 93.3 | 91.9 | −1.85 (3.36) | −3.27 (3.38) |
| NHL | flat | 248 | 92.7 | 92.4 | 92.3 | +0.40 (2.10) | +0.37 (2.11) |
| NHL | +1 to +3 | 48 | 93.8 | 90.4 | 91.7 | +2.07 (2.10) | +3.40 (2.06) |
| NCAAB | −3 or more | 29 | 100 | 94.8 | 91.3 | +8.74 (all hit) | +5.22 (all hit) |
| NCAAB | −3 to −1 | 668 | 91.9 | 94.3 | 92.9 | −1.02 (0.76) | −2.40 (0.76) |
| NCAAB | flat | 2,769 | 94.9 | 94.4 | 94.4 | +0.44 (0.50) | +0.50 (0.51) |
| NCAAB | +1 to +3 | 1,229 | 94.0 | 93.1 | 94.6 | −0.59 (0.86) | +0.87 (0.86) |
| NCAAB | +3 or more | 126 | 94.4 | 87.1 | 92.8 | +1.60 (2.72) | +7.38 (3.03) |

(NHL cells of four legs and one leg at ±3 or more are omitted.)

Legs selected when the **first** mid was 0.90+ and that then fell three points or more: NBA 91 legs hit 86.8% against a first mid of 92.3% (−5.47, SE 3.90) and a last mid of 87.2% (−0.42, SE 3.96); NCAAB 96 legs hit 84.4% against 92.3% (−7.97, SE 5.56) and 87.8% (−3.47, SE 5.66). The move passes through to the hit rate about one for one, and the last mid has absorbed it. This repeats the CLA-090 and CLA-113 finding on a 90%+ cut.

### 6.2 Walk-forward move-bucket shift against the last mid

| Group | Bucket | Test legs | Hit % | Mid % | Brier difference ×10⁻⁴ (SE) |
|---|---|---|---|---|---|
| NBA + NHL | −3 to −1 | 367 | 92.92 | 92.41 | +2.15 (3.65) |
| NBA + NHL | flat | 1,490 | 93.62 | 93.42 | +0.33 (0.47) |
| NBA + NHL | +1 to +3 | 718 | 92.62 | 92.99 | +0.41 (0.36) |
| NBA + NHL | +3 or more | 91 | 90.11 | 92.41 | −0.52 (6.80) |
| NCAAB | −3 to −1 | 420 | 91.67 | 93.02 | −0.57 (1.16) |
| NCAAB | flat | 1,988 | 95.37 | 94.53 | +0.42 (0.42) |
| NCAAB | +1 to +3 | 920 | 94.02 | 94.64 | +0.53 (0.73) |
| NCAAB | +3 or more | 105 | 93.33 | 92.79 | +3.25 (8.15) |

No bucket with a usable sample beats the mid. (Cells with fewer than 20 legs are omitted.)

### 6.3 News versus no-news moves (NBA, last mid 0.80+)

A move is tagged "news" when any ESPN status event for a player in that game falls between the leg's first and last quote. 64% of moves of three points or more carry the tag (447 of 696).

| Tag | Move pp | Legs | Games | Hit % | First mid | Last mid | Hit − last (SE) | Hit − first (SE) |
|---|---|---|---|---|---|---|---|---|
| news | −3 or more | 162 | 50 | 82.1 | 89.0 | 84.8 | −2.70 (3.42) | −6.90 (3.40) |
| news | flat | 1,868 | 64 | 89.6 | 89.0 | 89.0 | +0.56 (0.56) | +0.59 (0.55) |
| news | +3 or more | 285 | 57 | 84.9 | 82.4 | 87.0 | −2.07 (2.55) | +2.47 (2.63) |
| no news | −3 or more | 65 | 26 | 89.2 | 89.3 | 85.3 | +3.95 (3.70) | −0.11 (3.66) |
| no news | flat | 1,627 | 83 | 88.9 | 89.0 | 89.1 | −0.12 (0.63) | −0.07 (0.64) |
| no news | +3 or more | 184 | 42 | 84.2 | 82.6 | 86.9 | −2.61 (2.59) | +1.67 (2.61) |

Two patterns, neither established:

- Falls with no news reverted (legs hit their first mid, +3.95 above the last) while falls with news continued (−2.70 below the last). The difference is 6.6 points with a standard error near 5.0, on 65 no-news legs in 26 games. This is the direction the source claims.
- Rises of three points or more under-hit the last mid by 2–4 points in every cut (−3.67 on 116 legs at 0.90+; −2.07 and −2.61 in the two news cells). The cuts overlap, so they are one observation, about 1.2 standard errors.

### 6.4 Verdict

**Reject as a new feature.** The three-point threshold does not mark a region where the last mid is wrong, and a bucket shift does not help. The rule that already exists stands and is confirmed on 90%+ legs: a leg chosen on an earlier price must be re-qualified on the current tight mid, and a fall of three points or more since selection means it no longer meets a 90% floor on average. The news tag and the rise flag go into the shadow log with explicit promotion thresholds (section 8.5).

---

## 7. Effect on the brief's priorities

| Priority | Section B effect | Basis |
|---|---|---|
| Protected star floors (`*PROT` YES) | None. Keep `*PROT` on every YES player prop; rate the leg by the standard twin's tight mid | 3.4: inversions lose to the mid on YES floors (+4.5 and +8.4 ×10⁻⁴) |
| Right-tail breakouts / NO ceilings on props | None. The rung's own tight mid is the best probability on disk | 3.4: NO ceilings, mid 93.36 vs hit 93.70; inversions 90.9–92.2 |
| Independent extreme tail-total boosters | MLB only: a line-as-mean probability is 2.3 pp high on NO-over ceilings. Use the lower of the two anchors or a line-relative table. No change in the other five sports | 3.2, 3.3, 3.1 |
| Dabble 16-leg accuracy | None | 3.5 |
| Combo multiplier efficiency | The spread costs 13–16% of the payout multiple over sixteen legs, the same on both sides. No side or book-weighting trick recovers it | 5.4 |
| Pre-bet and post-mortem audit | Three fields to log in shadow | Section 8 |

Standing rules are unaffected and are assumed by everything below: six core sports only, Protected Picks on for every Kalshi parlay, `*PROT` on every YES player prop, Dabble slips of exactly sixteen legs, and when a safer ceiling rung is at its exposure cap the builder switches to a different player instead of taking a tighter rung.

---

## 8. Implementable specification (shadow only)

Prototype: `research/claude_architect/reports/CLA-191_scripts/cla191_pricing_audit_proto.py` (not executed in this runner; golden values to assert are in the scripts README).

### 8.1 Feature definitions

**M1. Median-anchor gap (MLB total legs).**

- Inputs, all pre-game: consensus main total `L` (median across books, as `tail_total_boosters.py` already reads it), devigged over price `p_over`, the leg's rung, the model probability `model_p`.
- `p_mean_anchor` = negative binomial tail with μ = L, α = 0.12.
- `p_price_anchor` = same with μ solved so that P(total > L) = `p_over` (22 bisection steps on 3–20 runs; pushes refunded on integer lines).
- `p_ref` = min(`p_mean_anchor`, `p_price_anchor`).
- `median_anchor_gap_pp` = 100 × (`model_p` − `p_ref`). The same gap is computed for the live sharp anchor (`sharp_p`, the output of `normal_tail_under`) as `sharp_anchor_gap_pp`.
- α is refit each season on all earlier seasons by likelihood over the grid 0.03–0.20.

**M2. Line-relative table (cross-check for M1).** Frequency of the same rung offset in all earlier games, keyed by half-point versus integer line; refreshed daily from settled games only. Report it beside `p_ref` with its cell count.

**M3. Move in probability points.** `move_pp` = 100 × (current tight mid − mid at selection). `news_in_window` = any ESPN status event for either team between the two quotes. Buckets: ≤ −3, −3 to −1, flat, +1 to +3, ≥ +3.

**M4. Spread cost.** Per leg, ln(ask ÷ mid) on tight quotes; per ticket, the product of mids over the product of asks, and its dollar value at the ticket stake.

### 8.2 Thresholds

| Flag | Condition | Shadow action |
|---|---|---|
| `MODEL_ABOVE_MEDIAN_ANCHOR` | MLB total leg, `median_anchor_gap_pp` ≥ 2.0 | Log; show `p_ref` beside `model_p` |
| `SHARP_ABOVE_MEDIAN_ANCHOR` | MLB total leg, `sharp_anchor_gap_pp` ≥ 2.0 | Log; show `p_ref` beside `sharp_p` |
| `MOVE_3PP_REPRICE` | \|`move_pp`\| ≥ 3.0 since selection | Log; the existing re-price rule already applies |
| `UP3_WATCH` | NBA leg, `move_pp` ≥ 3.0, current mid ≥ 0.90 | Log only |
| `NO_NEWS_FALL_WATCH` | NBA leg, `move_pp` ≤ −3.0, `news_in_window` false | Log only |
| `NO_TIGHT_QUOTE` | ask − bid > 5c, or no bid | Log; mid-based fields left null |

None of these blocks or alters a ticket.

### 8.3 Pseudocode

```
for leg in ticket_candidates:                      # before RFQ, after the existing gate
    require leg.sport in {nba, nfl, nhl, ncaab, ncaaf, mlb}
    tight = leg.bid is not None and 0 <= leg.ask - leg.bid <= 0.05
    mid   = (leg.ask + leg.bid) / 2 if tight else None

    if leg.sport == "mlb" and leg.is_game_total and main_total is known:
        p_a   = nb_tail(mu = L,                         alpha = ALPHA, rung)
        p_c   = nb_tail(mu = solve_mu(L, p_over, ALPHA), alpha = ALPHA, rung)
        p_ref = min(p_a, p_c)
        p_tab = line_table.prob(L, rung)               # earlier games only
        if 100 * (leg.model_p - p_ref) >= 2.0: flag MODEL_ABOVE_MEDIAN_ANCHOR

    if mid is not None and leg.mid_at_selection is not None:
        move = 100 * (mid - leg.mid_at_selection)
        if abs(move) >= 3.0: flag MOVE_3PP_REPRICE
        if leg.sport == "nba" and move >= 3.0 and mid >= 0.90: flag UP3_WATCH
        if leg.sport == "nba" and move <= -3.0 and not news_in_window: flag NO_NEWS_FALL_WATCH

    write shadow row (8.4)

ticket.mid_over_ask_product = exp(sum(ln(mid / ask) over tight legs))
ticket.spread_cost_dollars  = stake * (1 / prod(mid) - 1 / prod(ask))     # reported, never acted on
```

If a flagged ceiling leg is later dropped by a promoted version of this check and the next-safer rung for that player is at its exposure cap, the replacement is a different player or game, never a tighter rung on the same player.

### 8.4 Shadow output schema

One JSON line per candidate leg, appended to `research/shadow/cla191_pricing_audit/<slate_date>.jsonl`:

| Field | Type | Meaning |
|---|---|---|
| `asof_utc` | string | When the row was built (before the RFQ) |
| `ticker`, `sport`, `side` | string | Leg identity; `*PROT` tickers kept as placed |
| `leg_class` | string | `floor_yes`, `ceiling_no`, `tail_total_no`, `tail_total_yes` |
| `ask`, `bid`, `mid` | number or null | Own-side quote; `mid` null unless tight |
| `model_p` | number | Probability the builder used |
| `sharp_p` | number or null | Live sharp-anchor probability, when the pool attached one |
| `main_line`, `main_p_over_novig` | number or null | MLB totals only |
| `p_mean_anchor`, `p_price_anchor`, `p_line_table`, `line_table_n` | number or null | M1 and M2 |
| `first_mid`, `move_pp`, `move_bucket`, `news_in_window` | mixed | M3 |
| `flags` | list of strings | From 8.2 |
| `action` | string | Always `shadow_only` |
| `result` | 0, 1 or null | Filled by the post-mortem join after settlement |

Ticket-level companion row: `ticket_id`, `stake_dollars`, `n_legs`, `n_tight`, `mid_over_ask_product`, `spread_cost_dollars`.

Post-mortem use: join `result`, then report hit − `model_p` and hit − `p_ref` for flagged and unflagged legs by week, with date-clustered errors.

### 8.5 Promotion criteria

| Item | Promote from shadow to an audit WARN when | Promote from WARN to BLOCK when | Retire when |
|---|---|---|---|
| `MODEL_ABOVE_MEDIAN_ANCHOR` (MLB); `SHARP_ABOVE_MEDIAN_ANCHOR` on the same terms against `sharp_p` | 300+ graded flagged legs with `model_p` ≥ 0.90 on 30+ slate dates in 2027; flagged legs hit at least 2.0 pp under `model_p` at 2 date-clustered SE; unflagged legs within ±1.0 pp | A further 300 flagged legs on 30 dates repeat it, and the 90%+ set after removing flagged legs hits at least 1.0 pp more than before | Flag fires on under 2% of MLB total legs for 30 dates (the production model is already median-consistent) |
| `UP3_WATCH` (NBA) | 400+ flagged legs on 30+ dates; hit − mid ≤ −2.0 pp at 2 SE | Not proposed | 400 legs with \|hit − mid\| under 1.0 pp |
| `NO_NEWS_FALL_WATCH` (NBA) | 300+ flagged legs on 30+ dates; hit − mid ≥ +2.0 pp at 2 SE, and news falls not above the mid | Not applicable (it would re-admit legs, which needs its own brief) | 300 legs with hit − mid under +1.0 pp |
| Recency book weights, side shift | Not in shadow; rejected | — | — |

For scale: under the measured MLB gap (−2.31 pp, per-leg SD about 0.30), 300 legs give a standard error near 1.7 pp unclustered, so the first threshold is a minimum and one full MLB month is the realistic window.

### 8.6 Why the MLB check matters in dollars

Three MLB NO-over legs that a line-as-mean model rates at 92.26% each are claimed to win together 78.5% of the time; at the realized 89.95% they win 72.8%. On an illustrative $10 sixteen-leg ticket quoted at $31.39 and believed to win 30% of the time, expected payout falls from $9.42 to $8.73, about $0.69 per ticket, from those three legs alone. (Illustration from the pooled gap, not a measured ticket result.)

---

## 9. Relation to sibling briefs, limitations and open items

Two briefs on the same audit note finished while this one ran. Their results were read after this brief's tests were complete and are consistent with them:

| Topic | This brief | Sibling |
|---|---|---|
| MLB tail totals | Line-as-mean count model −2.31 pp on ceilings; cause is a 0.42-run mean-over-median gap; lower of two anchors calibrated | CLA-188: live normal formula −2.55 / +3.16 pp (ceilings / floors); a walk-forward negative binomial with a +0.44-run mean bias −0.06 / −0.29 |
| NBA median inversion | Both inversions lose to the rung's own mid; they are underconfident on outer rungs | CLA-189: readings tie on floors, neither beats the mid; market ladders are tighter than the production dispersion |
| NO versus YES at 90c+ | +0.25 pp difference at the mid, SE about 0.8 | CLA-188: 0.6 pp, SE 0.7, sign flips by band; CLA-189: +0.5 ± 0.8 |
| 3+ point moves | Last mid calibrated; news split 1.3 SE | CLA-189: last mid calibrated after no-news moves |

One difference to note: CLA-188's bias-shifted negative binomial is calibrated on MLB floors (−0.29), while the closest arm here (G) is −1.00. The rung sets differ (86,649 legs there, 77,976 here) and floors move by about ±1.5 pp between seasons, so the two are within season-level error of each other. It is a further reason to treat the floor side as unsettled.

Limitations and open items:

1. **Which production numbers carry the MLB error.** Two were read (file state at about 02:07 PT on Dec 27; other agents edit these files):
   - The live sharp anchor, `prewarm_pool.py:863` and `893–897`: `normal_tail_under` sets `mu = main_line − sd × Φ⁻¹(p_under_main)` with `TOTAL_SD["mlb"] = 4.3` and returns a normal tail. The anchor is a priced median, which is right; the shape is symmetric, so the mean is not lifted above it. This is the line-as-mean error of section 3.2 in a normal instead of a negative binomial. CLA-188 measured it on its own MLB leg set at −2.55 pp on ceilings and +3.16 pp on floors; that figure was not re-derived here.
   - The booster builder, `tail_total_boosters.py:330–334`: `hit_prob` takes `p_cal` or `model_p` from upstream. That upstream MLB total model was not inspected, so whether `model_p` carries the same error is unknown. The CLA-121 prototype, which keys tails on the gap to the line and the main-total price, is median-consistent by construction.
   The 2.31 pp figure in this report is for a generic line-as-mean count model, not a measurement of either production number.
2. **MLB data ends 2025-08-16** and comes from a consensus cache known to contain a few percent in-game prices; lines outside 5.5–13 and prices outside 0.30–0.70 were dropped.
3. **No sportsbook prop lines were readable.** The Unabated method blends book medians; the NBA test used the near-50% Kalshi rung as a stand-in. A cross-book test needs the parquet.
4. **NHL totals** have 139 lined games; the idea is untested there.
5. **Item 6 has no per-book timestamps.** "Moved" is measured against the consensus open, so a book that simply opened elsewhere counts as moved.
6. **Item 7 has no fills and no trade tape.** Maker fills, adverse selection and the sub-10c YES cell are untested.
7. **Item 8 news tags** come from ESPN status snapshots only and cover NBA only.
8. **Kalshi panels span 17–20 slate dates** in December 2026. NFL, NCAAF and MLB have almost no priced Kalshi legs at 0.90+ on disk.
9. **Several cuts were examined.** Isolated cells at about two standard errors (Dabble "more" legs, NCAAB short-history quotes, NCAAB 95–98c) are reported and not used.
10. **The Python prototype has not been run.** Its arithmetic mirrors the jq programs; the README lists golden values to assert first.

---

## 10. Files

- Report: `research/claude_architect/reports/cla-191_walk_forward_validation_b_pricing_devigging_execution.md`
- Scripts and outputs: `research/claude_architect/reports/CLA-191_scripts/`
  - `README.md`: programs, field guides, golden values, traps
  - `mlb_nb_wf2.jsonl` (77,976 rung legs, arms A–E), `mlb_nb_wf3.jsonl` (same legs, arms A, C, G, H), `mlb_nb_wf.jsonl` (first run), `nfl_nb_wf.jsonl` (29,870), `nba_ladder_inv.jsonl` (3,780)
  - `cla191_pricing_audit_proto.py` (not executed)

No production code was edited, no database was opened, nothing was committed or pushed, and no order or RFQ was created.
