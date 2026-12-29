# CLA-160 — Walk-forward validation: bench depth and continuity

Worker 2, Claude Architect. Written 2026-12-27. Research only: no production file was edited, no database was opened, no order or RFQ was sent.

Catalog entry tested: `NCAAB-02 Bench depth and continuity` in `research/discovery/niche_micro_stats_catalog.md:87` (KenPom `height27.csv`: `Bench`, `Continuity`, `Exp`). The claim there is that short benches amplify foul-trouble and fatigue risk, and that the two columns help 90%+ protected YES floors and blow-up vetoes. I tested that claim on NCAAB, and ran the bench-depth half on real NBA Kalshi legs because that is where our placed star floors are.

---

## 1. Verdict

**Reject bench depth and roster continuity as probability inputs. Keep two narrow flags in shadow. Change nothing live.**

| Item | Verdict | Evidence in one line |
|---|---|---|
| NCAAB bench depth (as-of bench share, players at 10+ minutes) on tail totals, alt spreads and real Kalshi lines | **Reject** | 141 walk-forward tests on as-of features: 2 improved Brier at z ≤ −2, 9 worsened at z ≥ 2 |
| NCAAB roster continuity on the same legs | **Reject as an input** | No walk-forward Brier gain on any family (best z = −0.15 on the one family with a visible gradient) |
| NCAAB bench depth and continuity on player floors and NO ceilings | **Reject** | 84 tests: 3 improved at z ≤ −2, 6 worsened; the three gains are on minutes floors (0.1–0.2% of base Brier) and one NO-ceiling cell (0.02%) |
| KenPom `Bench`, `Continuity`, `Exp` snapshot columns | **Reject for any backtest; not needed live** | One 2026-12-26 snapshot. Free as-of twins match at r = 0.81 (`Bench`) and 0.95 (`Continuity`). 28 vendor tests: 0 improved, 5 worsened |
| NBA team bench depth on real Kalshi player legs | **Reject as an input** | 48 tests: 3 improved at z ≤ −2, 5 worsened |
| Shadow flag A: NBA deep-bench team, YES points/rebounds floors of 30+ minute players | **Shadow, veto candidate** | 93 real legs priced 90%+ hit 79.6% against a 91.4% mid; found after slicing, 11 teams, team-clustered z about −2.0 on the wider cell |
| Shadow flag B: NCAAB pair where both teams return 22%+ of last season's minutes, YES Over tail legs | **Shadow, weak** | Synthetic legs 94.3% against 95.7% predicted (gap to unflagged: z ≈ −2.5 in November, −1.3 in December); real legs 89.5% against a 92.4% mid (z = −2.1), gap to unflagged z ≈ −1.2 |

Across all 301 distinct walk-forward tests, 8 improved Brier at z ≤ −2 and 25 worsened it at z ≥ 2. Chance alone gives about 7 on each side. Adding these features to a probability is more likely to hurt than help at today's sample sizes.

No stake, rung, gate or ticket rule changes. Dollars at risk are unchanged. The two flags are written to a shadow file and graded; section 9 gives the promotion bars.

What the numbers do and do not cover:

- NCAAB real legs are Kalshi moneyline, spread and total legs only. The tracked panel has no NCAAB player props, so NCAAB "star floors" were tested on box-score floor rungs, not on priced contracts.
- The NBA panel has no `*PROT` tickers. Flag A is evidence about ordinary YES floors priced 90%+, which is the closest thing on disk to a protected floor.
- The graded Dabble table has no NCAAB legs (NBA 523, NHL 451, NFL 109, NCAAF 6). No Dabble test was run.
- NBA roster continuity was not tested. Last season's NBA player-team minutes are not readable here (section 2.3).
- NFL, NHL, MLB and NCAAF were not tested; the catalog entry is a college-basketball one.

---

## 2. Data and constraints

### 2.1 How the work was run

The parallel runner refuses Python and DuckDB, and the parquet files are zstd-compressed, so `data/cbb/participation.parquet`, `player_box_*.parquet` and the Odds API closing parquet were not read. Everything below was computed with single-line `jq` programs over JSON, JSONL and CSV. Programs and extracts are in `research/claude_architect/reports/CLA-160_scripts/` (section 11).

One background fit was stopped at its 10-minute cap after three of four tail families; the fourth family was re-run and completed. Two repeat runs of player-leg subsets also completed; their 64 overlapping rows match the full run exactly.

### 2.2 Sources

| Source | Rows | Used for |
|---|---|---|
| `CLA-069_scripts/game_feats_2027.jsonl` (from 2,757 ESPN summaries in `data/cbb/summaries`) | 2,746 games, Nov 1–Dec 23 2026; 2,226 D1 against D1; 2,225 with a DraftKings close | Per-game bench minutes, team minutes, players at 10+ minutes, scores, close |
| `data/cbb/roster_continuity_snapshots.json` | 119 timestamped receipts, 727 team ids | As-of roster continuity |
| `data/cbb/roster_continuity_2027.csv` | 727 teams | Prior-season minutes, used only to mask non-D1 ids |
| `CLA-051_scripts/kenpom_wide_2026-12-26.jsonl` | 365 teams | Vendor `Bench`, `Continuity`, `Exp` for twin validation and the leak comparison |
| `CLA-085_scripts/ncaab_wf_legs.jsonl` | 26,080 line-relative tail legs with out-of-sample baseline probabilities | Tail-total and alt-spread boosters |
| `CLA-090_scripts/legs_fl.jsonl` | 11,889 tracked Kalshi NCAAB legs joined (Dec 3–23, 706 games, 19 dates) | Real 90%+ legs |
| `CLA-083_scripts/ncaab_pg.jsonl` | 17,291 player-games with strictly prior 10-game windows | Floors, NO ceilings, minutes floors |
| `CLA-053_scripts/box_rows.jsonl` and `nba_panel_box.jsonl` | 7,606 NBA box rows (344 games); 13,215 real Kalshi NBA legs (Dec 3–25, 17 dates) | NBA bench depth on real legs |

### 2.3 What could not be built

- **NBA roster continuity.** `data/nba_factors/summary_slim/*.json` (2025-26) has plays but no box score, so last season's team for each player is not available without parsing play participants. The `newteam` field in `CLA-058_scripts/pg2.jsonl` marks in-season team changes only (11 player-games).
- **A four-season NCAAB test.** Seasons before 2026-27 are parquet only.

---

## 3. Feature definitions

All features use only games with an Eastern game date strictly before the game being predicted.

### 3.1 Bench depth (NCAAB and NBA)

For team *t* before game *g*, over prior games *h*:

| Field | Definition | Minimum history |
|---|---|---|
| `bench_share_raw` (`bsh`, `r`) | Σ minutes of non-starters ÷ Σ team minutes, all prior games | 3 games (NCAAB), 5 (NBA) |
| `bench_share_comp` (`bshc`, `b`) | Same ratio, restricted to prior games decided by 12 points or fewer (NCAAB: also D1 against D1) | 2 such games (NCAAB), 3 (NBA) |
| `n10_comp` (`n10c`, `n`) | Mean count of players with 10+ minutes in those competitive games (NBA: all prior games) | as above |

The competitive-game restriction exists because CLA-069 showed the raw prior mean is inflated by November blowouts. Measured here on 1,596 competitive D1 team-games:

| Version | Correlation with the bench share actually played | Mean error |
|---|---|---|
| `bench_share_comp` | 0.52 | −0.7 pp |
| `bench_share_raw` | 0.49 | −5.2 pp |

The raw version over-forecasts bench minutes in a competitive game by 5.2 points; the competitive version is unbiased.

### 3.2 Roster continuity (NCAAB)

`roster_continuity` = returning share of 2025-26 minutes among current roster ids, as stored in `roster_continuity_snapshots.json`. As-of rule:

1. Drop any receipt whose values sum to 1 or less. One receipt (2026-12-03T06Z) is all zeros.
2. Keep the first fetch time of each distinct `sha256`. That leaves 24 versions.
3. For a game on Eastern date *d*, use the latest version fetched before *d* 15:00 UTC (10:00 ET).
4. Games before 2026-11-04 get null. Nothing is backfilled, as `data/cbb/README.md` requires.
5. Null for ids with fewer than 3,000 prior-season minutes in the CSV (non-D1 or missing). 365 ids pass.

There is no receipt between Nov 4 and Nov 28, so Nov 4–28 games use the Nov 4 version. That costs little: among D1 teams the Nov 4 and latest versions correlate 0.988, and only 10 teams moved by more than 5 points between Nov 4 and Nov 28.

Seventeen D1 ids carry exactly zero. I did not check whether those are full roster turnovers or id mismatches.

### 3.3 Game-level combinations

For a game with favourite F and underdog D (favourite from the DraftKings close): `cmin` = min of the two continuities, `csum`, `cdif` = F − D; `bsum`, `bdif` on `bench_share_comp`; `rsum`, `rdif` on `bench_share_raw`; `nsum`, `ndif` on `n10_comp`. Real spread and moneyline legs use the named team against its opponent (`cT`, `cO`, `bT`, `bO`, differences). Team names matched an ESPN id on 5,681 of 5,744 real spread and moneyline legs.

### 3.4 Twin validity against KenPom

| Vendor column (2026-12-26) | Free twin | Correlation | Teams |
|---|---|---|---|
| `Bench` | Season-to-date raw bench share | 0.806 | 365 |
| `Bench` | As-of raw share entering the team's last game | 0.794 | 365 |
| `Bench` | As-of raw share at mid-season | 0.702 | 365 |
| `Bench` | Competitive-game share | 0.746 | 365 |
| `Continuity` | Repo continuity, Nov 4 version | 0.952 | 364 |
| `Continuity` | Repo continuity, latest version | 0.955 | 364 |

Levels differ (vendor `Bench` mean 33.2% against 35.7%; vendor `Continuity` mean 22.0 against 26.7), so thresholds must be set on the twin, not copied from KenPom. Continuity is nearly independent of bench depth (r = −0.08) and weakly related to `Exp` (0.26).

Coverage: of 5,492 team-games, 3,915 have a raw bench share, 3,201 a competitive one and 4,606 a continuity value. Of 2,225 lined games, 2,073 have both continuities and 1,248 both competitive bench shares.

---

## 4. Test design

**Harness.** The offset-logit walk-forward from CLA-143 (`q03_wf_harness.jq`), extended to skip rows with a missing feature. Dates are cut into four chronological blocks. For each of the last three blocks, the earlier blocks are the training set:

- baseline `p0` = logistic(logit(base) + a0), intercept refit on training rows;
- candidate `p1` = logistic(logit(base) + a + c·z), where z is the feature standardised on training rows and c carries a unit ridge penalty.

Reported per cell and feature: test legs, test dates, the three training coefficients, base Brier, Brier change `dB` (negative is better), its standard error clustered on date, and hit rate against `p0` by tercile of z for legs with `p0` ≥ 0.90.

**Baselines.**

| Leg set | Base probability |
|---|---|
| Synthetic tail legs | CLA-085 out-of-sample spread-banded prediction `p1` |
| Real Kalshi NCAAB legs | Last pregame mid, quotes 4¢ wide or tighter |
| NCAAB player legs | Window frequency (hits + 0.5) ÷ (games + 1) over the prior 10 games |
| Real Kalshi NBA legs | Mid, quotes under 5¢ wide |

**Cells.** Tail legs: NO Over, YES Over, NO favourite, NO underdog (four rungs each). Real NCAAB: market × side, plus an ask ≥ 0.88 subset. Player legs: points, rebounds and assists floors and NO ceilings with window probability ≥ 0.90, a minutes floor (minutes ≥ prior mean − 8), each also for players averaging 28+ minutes. NBA: four stats × side, plus an ask ≥ 0.88 subset.

**Reading the results.** With 301 tests, about 7 are expected at z ≤ −2 and 7 at z ≥ 2 from noise. A single-test Bonferroni bar is about |z| = 3.6. I treat a cell as a lead only if it also shows a dose-response in finer bands and holds on a later-date holdout.

---

## 5. Results

### 5.1 Game level: no volatility signal

2,225 lined NCAAB games. Correlations with the closing-line residuals are all near zero: `cmin` with |total residual| 0.030, with |margin residual| 0.014; `bsum` with total residual 0.017; `bdif` with margin residual 0.028; `cdif` with margin residual 0.034.

Total and margin residuals by tercile of `cmin` (cuts 0.095 and 0.218):

| `cmin` tercile | Games | SD total residual | Over by 25+ | Under by 25+ | SD margin residual | Favourite covers by 20+ | Underdog covers by 20+ |
|---|---|---|---|---|---|---|---|
| Low | 689 | 16.4 | 44 | 33 | 11.5 | 34 | 33 |
| Mid | 689 | 16.7 | 53 | 41 | 11.6 | 34 | 22 |
| High | 695 | 17.0 | 40 | 55 | 12.0 | 35 | 31 |

New rosters are not more volatile than returning ones. If anything the spread is slightly wider for high-continuity pairs, and those games produce more large unders (55 against 33). That under count is the origin of flag B.

By tercile of `bsum` (416 games each): mean total residual +0.2, −0.0, +1.5; SD 16.4, 16.7, 16.7; under by 25+ 28, 25, 15. Depth does not widen or narrow the distribution.

Bench share is tied to the spread: the underdog's raw share correlates +0.13 with the absolute spread. Any bench effect must be read with the spread held fixed, which the tail-leg baseline does.

### 5.2 NCAAB tail-total and alt-spread boosters (synthetic, line-relative)

25,984 legs joined; about 4,970 test legs per family on 30 test dates.

| Family | Legs at `p0` ≥ 0.90: hit / predicted | Feature | `dB` | z | Hit by tercile of feature (low / mid / high), `p0` ≥ 0.90 |
|---|---|---|---|---|---|
| NO Over | 95.5% / 94.9% (3,790) | `cmin` | +0.00005 | +0.9 | 95.9 / 94.8 / 95.6 |
| | | `bsum` | +0.00006 | +1.0 | 95.4 / 95.3 / 95.3 |
| | | `rsum` | −0.00019 | **−2.4** | 96.4 / 95.0 / 94.7 |
| | | `ndif` | −0.00007 | −2.1 | 94.8 / 95.0 / 96.1 |
| YES Over | 95.5% / 96.2% (4,410) | `cmin` | −0.00004 | −0.2 | 95.9 / 97.0 / 93.8 |
| | | `bsum` | +0.00002 | +0.4 | 94.3 / 95.2 / 95.7 |
| | | `rsum` | +0.00021 | +1.3 | 95.5 / 96.3 / 94.3 |
| | | `ndif` | +0.00018 | +2.7 | 94.4 / 95.7 / 94.9 |
| NO favourite | 96.3% / 96.4% (4,229) | `cmin` | +0.00003 | +1.1 | 96.5 / 95.3 / 96.9 |
| | | `bsum` | +0.00088 | +2.1 | 97.2 / 96.0 / 97.2 |
| | | `nsum` | +0.00086 | **+3.4** | 97.4 / 96.0 / 97.0 |
| | | `ndif` | +0.00026 | +3.1 | 97.1 / 96.8 / 96.4 |
| NO underdog | 98.3% / 97.2% (3,625) | `cmin` | +0.00009 | +0.8 | 98.6 / 98.5 / 97.9 |
| | | `bsum` | +0.00001 | +0.0 | 98.4 / 97.5 / 97.8 |
| | | `cdif` | +0.00016 | +2.0 | 97.8 / 98.3 / 99.0 |

Base Brier is 0.045–0.056, so the best gain (`rsum` on NO Over) is 0.3% of base. Across the 52 as-of tests, 2 improved at z ≤ −2 and 8 worsened at z ≥ 2. The worsening cases share a pattern: a large coefficient in the first training block that shrinks later (`nsum` on NO favourite: −0.65, −0.28, −0.12). A model fitted in November would have been wrong by December.

### 5.3 Real Kalshi NCAAB legs

Tight-quote legs: 380 moneyline, 5,029 spread, 5,191 total. Test legs at `p0` ≥ 0.90 and hit against mid:

| Cell | Legs | Hit | Mid | Hit by tercile of `cmin` | Hit by tercile of `bsum` |
|---|---|---|---|---|---|
| Spread NO | 1,547 | 96.0% | 95.3% | 94.6 / 96.9 / 96.9 | 96.6 / 95.5 / 94.7 |
| Spread YES | 282 | 97.5% | 95.4% | 97.4 / 99.0 / 95.6 | 100 / 94.3 / 96.2 |
| Total NO (NO Over) | 691 | 90.7% | 93.7% | 92.5 / 87.6 / 91.3 | 92.9 / 92.9 / 87.4 |
| Total YES (YES Over) | 423 | 93.4% | 92.9% | 91.4 / 97.2 / 91.4 | 96.4 / 91.5 / 91.1 |
| Moneyline YES | 88 | 97.7% | 95.6% | 97.4 / 95.2 / 100 | 95.2 / 100 / 94.1 |

Across 89 tests (9 cells with enough legs; 13 features on spread and moneyline cells, the 6 symmetric ones on totals), none improved Brier at z ≤ −2. The best was `bmin` on NO Over, `dB` −0.0015 on a base of 0.120, z = −1.2. One worsened at z ≥ 2. Mean z across the 89 tests is +0.77: the typical feature made the probability slightly worse.

NO Over at 90%+ ran 3.0 points under its mid in these test folds regardless of bench or continuity. That is a baseline fact about the cell and the features do not explain it.

### 5.4 NCAAB player floors and NO ceilings

Base rates first, because they frame everything else. A perfect prior window is not a 90% floor:

| Family | Legs | Realised hit | Window probability |
|---|---|---|---|
| Points floor | 920 | 83.7% | 93.8% |
| Rebounds floor | 985 | 85.4% | 93.9% |
| Assists floor | 770 | 90.4% | 94.0% |
| Minutes floor | 7,530 | 90.3% | 94.0% |
| Points NO ceiling (lowest qualifying rung) | 12,897 test | 94.4% | — |
| Rebounds NO ceiling | 12,802 test | 94.3% | — |
| Assists NO ceiling | 13,290 test | 96.4% | — |

Feature results (own-team `b`, `r`, `n`, continuity `c`; opponent `ob`, `oc`):

| Family | Feature | `dB` | z | Hit by tercile (low / mid / high) |
|---|---|---|---|---|
| Minutes floor | `r` raw bench share | −0.00012 | **−2.3** | 88.8 / 90.8 / 92.1 |
| | `n` | −0.00007 | −1.7 | 88.6 / 90.9 / 91.5 |
| | `b` competitive bench share | +0.00006 | +1.6 | 89.6 / 90.5 / 91.1 |
| | `c` continuity | +0.00002 | +0.3 | 89.1 / 90.7 / 91.4 |
| Minutes floor, 28+ minute players | `r` | −0.00019 | −2.2 | 88.0 / 90.3 / 93.0 |
| | `b` | +0.00012 | +1.0 | 90.1 / 89.6 / 91.2 |
| Points floor | `b` | −0.00006 | −0.4 | 86.8 / 82.2 / 85.4 |
| | `c` | +0.00052 | +1.3 | 87.6 / 82.2 / 85.7 |
| Points floor, 28+ minute players | `b` | +0.00014 | +0.3 | 88.1 / 84.5 / 86.2 |
| | `c` | +0.00011 | +0.3 | 88.4 / 84.5 / 86.4 |
| Rebounds floor | `b` | +0.00133 | +3.0 | 86.3 / 86.4 / 84.3 |
| | `n` | +0.00207 | **+4.1** | 86.7 / 85.0 / 86.1 |
| Assists floor | `b` | +0.00026 | +1.1 | 90.5 / 92.5 / 90.8 |
| Points NO ceiling | `c` | −0.00001 | −2.2 | 94.8 / 94.5 / 93.8 |
| Rebounds NO ceiling | `c` | −0.00001 | −1.4 | 94.5 / 94.6 / 93.8 |
| Assists NO ceiling | `c` | +0.00001 | +0.3 | 96.6 / 96.4 / 96.1 |

Three things follow.

1. **The CLA-069 minutes-floor result replicates, and its cause is the reference.** Deeper raw bench share raises the minutes-floor hit rate by 3.3 points from bottom to top tercile (5.0 points for 28+ minute players). Measured in competitive games only, the gradient falls to 1.5 points and the Brier change turns positive. That is what CLA-069 predicted in its job F03: the raw prior mean is deflated on teams that sat starters in blowouts, so their floor is easier. Bench depth is a correction to our minutes reference. It is not a factor to price.
2. **Stat floors do not respond.** The short-bench hypothesis (stars play more, floors are safer) and the fatigue hypothesis (short benches fade) both predict a gradient in points, rebounds or assists floors. There is none, and on rebounds the fitted term made things materially worse.
3. **High-continuity teams break NO ceilings about one point more often** (93.8% against 94.8% on points), same sign on all three stats. The Brier gain is 0.02% of base. Too small to act on.

Across 84 tests: 3 improved at z ≤ −2, 6 worsened at z ≥ 2.

### 5.5 The vendor snapshot

Run on the same tail legs, the KenPom columns give 28 tests with none improved at z ≤ −2 and 5 worsened at z ≥ 2 (`Bench` difference on NO underdog +2.3; `Continuity` sum and `Exp` sum on NO Over +2.6 and +2.7). The snapshot's look-ahead does not manufacture a gain here, unlike the efficiency columns in CLA-085 and CLA-119. That is because `Continuity` barely moves in-season and `Bench` is only weakly tied to results. It still must not be used in a backtest, and it adds nothing the free twins lack.

### 5.6 NBA: team bench depth on real Kalshi player legs

13,215 legs joined to an as-of team state (mean 19 prior team games; state is 2.6 days old on average); 12,524 have quotes under 5¢ wide.

48 walk-forward tests: 3 improved at z ≤ −2, 5 worsened at z ≥ 2. Hit rate at `p0` ≥ 0.90 by tercile of the team's competitive bench share, test folds only:

| Cell | Low bench | Mid | Deep bench |
|---|---|---|---|
| Points YES | 90.7% (43) | 91.2% (34) | **75.0% (36)** |
| Rebounds YES | 93.4% (106) | 98.7% (77) | 89.8% (118) |
| Assists YES | 90.8% (76) | 93.1% (58) | 93.7% (79) |
| Threes YES | 89.5% (38) | 87.8% (49) | 95.6% (45) |
| Points NO | 92.9% (140) | 92.1% (152) | 94.0% (199) |
| Rebounds NO | 94.1% (152) | 93.1% (159) | 94.3% (230) |
| Assists NO | 96.5% (142) | 88.7% (97) | 94.2% (156) |
| Threes NO | 95.3% (214) | 92.7% (165) | 93.1% (262) |

NO ceilings show nothing. Among YES floors, points and rebounds are weaker on deep-bench teams, assists are flat and threes go the other way. Section 6.3 examines the points and rebounds cells.

### 5.7 Tally

| Leg set | Features | Tests | Improved, z ≤ −2 | Worsened, z ≥ 2 | Any improvement | Mean z |
|---|---|---|---|---|---|---|
| NCAAB synthetic tail legs | as-of | 52 | 2 | 8 | 8 | +0.91 |
| NCAAB synthetic tail legs | vendor snapshot | 28 | 0 | 5 | 6 | +0.73 |
| NCAAB real Kalshi legs | as-of | 89 | 0 | 1 | 12 | +0.77 |
| NCAAB player legs | as-of | 84 | 3 | 6 | 16 | +0.65 |
| NBA real Kalshi legs | as-of | 48 | 3 | 5 | 14 | +0.48 |
| **All** | | **301** | **8** | **25** | **56** | |

The most favourable z anywhere is −2.45. Nothing approaches the 3.6 bar.

---

## 6. The four leads, examined

### 6.1 Raw bench share and NO Over — rejected

The only tail-leg improvement (`rsum`, z = −2.4) fails the finer-band check. NO Over at close + 25 by quintile of `rsum` over 1,728 games: 95.1%, 92.8%, 95.7%, 88.7%, 93.9%. The damage is in the fourth quintile and the fifth is fine. An as-of top-quintile flag gives 91.9% (161 games) against 93.0% (1,350). It appears in December only and only at spreads of 10 or more. The competitive-game version of the same feature shows nothing (95.4 / 95.3 / 95.3). The raw share is acting as a noisy blowout-history proxy, and the pattern is a threshold artefact.

### 6.2 Minutes floors — a projection fix, already owned by CLA-069

Covered in 5.4. No leg decision depends on it. The recommendation is the one CLA-069 made: compute a player's minutes reference from competitive games, then retire bench depth as a feature.

### 6.3 Flag A: NBA deep-bench teams and YES points/rebounds floors — shadow

Real legs with ask ≥ 0.90 and quotes under 5¢ wide.

Finer bands of the team's competitive bench share, points and rebounds YES combined:

| Bench share | Legs | Teams | Hit | Mid |
|---|---|---|---|---|
| under 0.33 | 157 | 8 | 93.6% | 91.7% |
| 0.33–0.35 | 67 | 7 | 97.0% | 91.5% |
| 0.35–0.37 | 139 | 9 | 95.0% | 91.2% |
| 0.37–0.39 | 68 | 9 | 88.2% | 91.3% |
| 0.39–0.41 | 103 | 8 | 85.4% | 91.4% |
| 0.41 and over | 49 | 4 | 83.7% | 90.9% |

There is a step near 0.37–0.38 and a decline above it, which is what a real effect looks like and what the raw-bench lead in 6.1 lacked.

Holdout. The threshold (0.38, the 67th percentile of legs before Dec 15) was applied to Dec 15–25:

| Stat, Dec 15–25 | Flagged: legs, hit, mid | Residual ± SE (date-clustered) | Unflagged: legs, hit, mid |
|---|---|---|---|
| All four YES stats | 204, 89.7%, 91.5% | −1.8 ± 1.2 pp | 405, 92.6%, 91.7% |
| Points | 24, 75.0%, 91.1% | −16.1 ± 6.3 pp | 73, 90.4%, 91.0% |
| Rebounds | 88, 92.0%, 91.4% | +0.6 ± 2.6 pp | 160, 94.4%, 91.7% |
| Assists | 59, 88.1%, 92.0% | −3.9 ± 3.3 pp | 105, 93.3%, 92.8% |
| Threes | 33, 97.0%, 91.0% | +6.0 ± 2.9 pp | 67, 89.6%, 91.0% |

Points holds on the later dates. Rebounds does not: the December-wide rebounds gap came from the earlier half.

Team clustering, all dates, points and rebounds at bench share ≥ 0.38: 200 legs on 11 teams, residual to mid −5.8 ± 2.9 pp (z = −2.0). Unflagged: 383 legs on 21 teams, +3.1 ± 1.0 pp. Eight of the 11 flagged teams ran under their mids (Boston 18 of 22 against 20.3 expected, Golden State 29 of 35 against 32.0, Utah 12 of 18 against 16.4, Milwaukee 10 of 14 against 12.7, Indiana 9 of 11 against 10.2, and three by under one leg); Memphis, New Orleans and Oklahoma City ran over. Only 4 of 21 unflagged teams ran under.

Split by the player's prior mean minutes (`mmean` in the panel):

| | Flagged team | Unflagged team |
|---|---|---|
| 30+ minutes | 79.6% of 93 (mid 91.4%) | 93.3% of 254 (mid 91.4%) |
| under 30 minutes | 90.7% of 107 (mid 91.1%) | 96.9% of 129 (mid 91.6%) |

The shortfall sits on high-minute players, which is the protected-star-floor population.

Why this is shadow and not a veto:

- The cell (points and rebounds, YES, 30+ minutes, 0.38) was chosen after looking at 48 tests and several slices. The honest effective sample is 11 teams over 15 dates.
- The four-stat holdout residual is −1.8 ± 1.2 pp. Threes went the other way.
- No `*PROT` ticker is in the panel.
- The mechanism is a guess: deep-rotation teams manage star minutes more, and several flagged teams (Golden State, Boston, Milwaukee) rest or cap stars. If that is the cause, the minutes projection should already carry it, and the right fix belongs there.

If it is real, the size matters. Replacing one flagged 30+ minute floor (0.796 observed) with an unflagged one (0.933 observed) multiplies the all-hit probability of any ticket carrying it by 1.17.

### 6.4 Flag B: NCAAB high-continuity pairs and YES Over — weak shadow

YES Over legs (total at least close − k) with base probability ≥ 0.90, by `cmin`:

| `cmin` | Synthetic legs | Games | Hit | Predicted | Residual ± SE |
|---|---|---|---|---|---|
| under 0.05 | 1,150 | 344 | 97.5% | 95.8% | +1.7 ± 0.6 pp |
| 0.05–0.10 | 747 | 224 | 95.4% | 95.8% | −0.3 ± 1.3 |
| 0.10–0.16 | 1,067 | 316 | 97.3% | 95.7% | +1.5 ± 0.6 |
| 0.16–0.22 | 691 | 206 | 95.2% | 95.7% | −0.5 ± 1.5 |
| 0.22–0.30 | 987 | 293 | 94.5% | 95.7% | −1.2 ± 0.9 |
| 0.30 and over | 780 | 232 | 94.0% | 95.7% | −1.7 ± 1.2 |

Flag = `cmin` ≥ 0.22. November: flagged 94.0% (730 legs), unflagged 97.1% (1,544), gap −3.0 pp, z ≈ −2.5. December: 94.5% (1,037) against 96.2% (2,111), gap −1.7 pp, z ≈ −1.3. Same sign in both months.

Real Kalshi YES-total legs at ask ≥ 0.90: flagged 89.5% of 306 (168 games) against a 92.4% mid, residual −2.9 ± 1.4 pp. Unflagged 92.1% of 642 against 92.2%, residual −0.1 ± 2.0. The flagged-minus-unflagged gap is −2.8 pp with a standard error near 2.4.

The mirror leg does not pay for the idea: NO Over in flagged games is +0.3 ± 0.7 pp on synthetic legs and −0.2 ± 2.7 on real ones.

Why it stays shadow: the walk-forward logit term gave no Brier gain (z = −0.15) despite a stable coefficient (−0.35, −0.44, −0.29 per SD), the real-leg gap is about one standard error, the December real legs sit inside the December synthetic games so they are not independent confirmation, and it is one cell from 52.

---

## 7. Impact by priority area

| Priority | Finding | Action |
|---|---|---|
| Protected star floors (`*PROT` YES) | NCAAB: no effect on points, rebounds or assists floors. NBA: flag A, unconfirmed and not measured on `*PROT` tickers | Shadow flag A on every NBA YES points and rebounds floor, `*PROT` included. `*PROT` stays mandatory on every YES player prop |
| Right-tail breakouts and NO ceilings | NCAAB high-continuity teams break ceilings about 1 point more often; NBA NO legs flat | None |
| Extreme tail-total and alt-spread boosters | No as-of feature beats the line-relative table on synthetic or real legs | None. Flag B logged on NCAAB YES Over candidates |
| Dabble 16-leg accuracy | No NCAAB legs in the graded table; NBA Dabble legs not joined | Log flag A on NBA Dabble points and rebounds More legs. Slips stay at exactly 16 legs. If flag A is real, one flagged star floor cuts a 16-of-16 chance by about 14% |
| Combo multiplier efficiency | No probability change, so no change in multiplier per unit of true hit probability | None |
| Pre-bet audit | Three new numeric fields and two booleans per candidate leg | Add to the shadow sidecar only (section 8.3) |
| Post-mortem | Tag every graded miss with the two flags so the evidence accrues without a new study | Add the two booleans to miss attribution |

Standing rules are unaffected: Protected Picks stays enabled on every Kalshi parlay; if a safer ceiling rung is at its exposure cap the builder switches to a different player and does not drop to a tighter rung; stakes stay in dollars and none change. If flag A is ever promoted, a flagged floor is replaced by a different player's `*PROT` floor. It is never replaced by removing protection or by moving to a tighter rung on the same player.

---

## 8. Implementation spec (shadow only)

### 8.1 Thresholds

| Name | Rule | Fires on |
|---|---|---|
| `flag_nba_deep_bench_star_floor` | NBA; team `bench_share_comp` ≥ 0.38 with 3+ competitive prior games and 5+ prior games; leg is YES points or YES rebounds; player prior mean minutes ≥ 30 | 93 of 583 points and rebounds YES legs at ask ≥ 0.90 in the panel (16%) |
| `flag_ncaab_hi_continuity_pair_yes_over` | NCAAB; both teams `roster_continuity` ≥ 0.22 from a version fetched before 10:00 ET on game day; leg is YES Over on the game total | 306 of 948 real YES Over legs at ask ≥ 0.90 (32%) |

Both write to the shadow file only. Neither blocks, re-prices or re-sizes anything.

### 8.2 Prototype

Saved as `CLA-160_scripts/cla160_bench_continuity_shadow.py`. It was **not executed** (Python is refused in the runner); the `jq` programs in the scripts README are what produced every number in this report. Core logic:

```python
COMP_MARGIN = 12            # competitive game: decided by <= 12
NBA_DEEP_BENCH = 0.38       # bench_share_comp threshold, flag A
NBA_STAR_MIN = 30.0         # prior mean minutes, flag A
NCAAB_HI_CONT = 0.22        # both teams, flag B
D1_PRIOR_MIN = 3000         # mask for non-D1 ids

def team_game_row(players, margin, d1_both=True):
    """players: iterable of (is_starter, minutes) for one team in one finished game."""
    tm = sum(m for _, m in players)
    bm = sum(m for s, m in players if not s)
    return {"bm": bm, "tm": tm, "n10": sum(1 for _, m in players if m >= 10),
            "comp": d1_both and abs(margin) <= COMP_MARGIN}

def bench_state(prior_rows, min_all, min_comp):
    """prior_rows: team_game_row dicts for games strictly before the prediction time."""
    comp = [r for r in prior_rows if r["comp"]]
    out = {"bench_games": len(prior_rows), "bench_comp_games": len(comp),
           "bench_share_raw": None, "bench_share_comp": None, "n10_comp": None}
    if len(prior_rows) >= min_all:
        out["bench_share_raw"] = sum(r["bm"] for r in prior_rows) / sum(r["tm"] for r in prior_rows)
    if len(comp) >= min_comp:
        out["bench_share_comp"] = sum(r["bm"] for r in comp) / sum(r["tm"] for r in comp)
        out["n10_comp"] = sum(r["n10"] for r in comp) / len(comp)
    return out

def continuity_asof(versions, prior_minutes, team_id, cutoff_iso):
    """versions: [{'fetched_at', 'sha256', 'teams'}], any order. cutoff_iso: game date + 'T15:00' (UTC)."""
    if prior_minutes.get(team_id, 0) < D1_PRIOR_MIN:
        return None, None
    ok = [v for v in versions if sum(v["teams"].values()) > 1 and v["fetched_at"] < cutoff_iso]
    if not ok:
        return None, None
    v = max(ok, key=lambda x: x["fetched_at"])
    return v["teams"].get(team_id), v["fetched_at"]

def flags(sport, market, side, bench_share_comp, player_mean_min, cont_a, cont_b):
    a = (sport == "nba" and side == "yes" and market in ("player_points", "player_rebounds")
         and bench_share_comp is not None and bench_share_comp >= NBA_DEEP_BENCH
         and player_mean_min is not None and player_mean_min >= NBA_STAR_MIN)
    b = (sport == "ncaab" and side == "yes" and market == "total"
         and cont_a is not None and cont_b is not None and min(cont_a, cont_b) >= NCAAB_HI_CONT)
    return {"flag_nba_deep_bench_star_floor": a, "flag_ncaab_hi_continuity_pair_yes_over": b}
```

Minimum history: NCAAB `min_all=3, min_comp=2`; NBA `min_all=5, min_comp=3`.

### 8.3 Shadow-output schema

One JSON line per candidate leg, appended at pre-bet time; the last four fields are filled at grading.

| Field | Type | Note |
|---|---|---|
| `ts_utc` | string | When the row was written |
| `sport` | string | `nba` or `ncaab` |
| `event_id` | string | ESPN game id |
| `leg_ticker` | string | Kalshi ticker, or the Dabble leg key |
| `book` | string | `kalshi` or `dabble` |
| `market`, `side`, `rung` | string, string, number | |
| `is_prot` | bool | True when the ticker is a `*PROT` market |
| `player`, `team_id`, `opp_team_id` | string | `player` null on game legs |
| `tip_utc` | string | |
| `ask`, `bid`, `mid`, `model_p` | number | As quoted at write time |
| `player_mean_min` | number | Prior mean minutes used by the projection |
| `bench_share_raw`, `bench_share_comp`, `n10_comp` | number or null | Section 3.1 |
| `bench_games`, `bench_comp_games` | int | History counts |
| `opp_bench_share_comp` | number or null | |
| `roster_continuity`, `opp_roster_continuity` | number or null | NCAAB only |
| `continuity_version_ts` | string or null | `fetched_at` of the version used |
| `feature_asof_utc` | string | Latest game end that entered the bench state |
| `flag_nba_deep_bench_star_floor` | bool | |
| `flag_ncaab_hi_continuity_pair_yes_over` | bool | |
| `shadow_only` | bool | Always true |
| `placed`, `stake_usd` | bool, number | Stake in dollars; 0 when not placed |
| `result`, `actual`, `settled_ts`, `grade_source` | string, number, string, string | Filled at grading |

### 8.4 Three cautions for whoever wires this

1. `roster_continuity_snapshots.json` contains an all-zero receipt (2026-12-03T06Z). A reader that takes "latest before tip" without the sum check would have zeroed every team for about seven hours.
2. Do not use `bench_share_raw` for anything. It carries a 5.2-point upward bias and tracks blowout history.
3. KenPom `Bench` and `Continuity` are on a different scale from the twins. The thresholds above apply to the twins only.

---

## 9. Promotion and kill criteria

Forward window starts 2026-12-27. Residual means hit rate minus mean mid, quotes under 5¢ wide, ask ≥ 0.90.

| Candidate | Promote when all hold | Retire when |
|---|---|---|
| Flag A as a pre-bet veto on NBA YES points and rebounds floors | 150+ flagged legs on 20+ slate dates and 8+ teams; flagged residual ≤ −4.0 pp with team-clustered z ≤ −2.5; unflagged residual within ±2.0 pp; same sign in both halves of the window; and 60+ flagged `*PROT` legs with residual ≤ −3.0 pp | Flagged residual above −1.5 pp at 150 legs, or the minutes projection is changed to a competitive-game reference and the gap closes |
| Flag B as a veto on NCAAB YES Over boosters | 300+ flagged real legs on 25+ dates; flagged residual ≤ −2.5 pp with date-clustered z ≤ −2.5; unflagged residual within ±1.5 pp; holds in conference play (January onward) | Flagged residual above −1.0 pp at 300 legs |
| Bench share, `n10` or continuity as a term in any leg probability | Walk-forward Brier gain of at least 1% of base on real legs with z ≤ −3, and no cell worsened at z ≥ 2 | Already fails. No re-test before the real-leg sample doubles (about February 2027) |

A promoted flag A changes which player's floor is selected. It does not change dollars per ticket.

---

## 10. Limits

- One season, 53 days of NCAAB and 17 slate dates of real NBA legs. November NCAAB is non-conference play; conference play may differ.
- NCAAB continuity uses one version for Nov 4–28. Three opening days have none.
- Synthetic tail legs are line-relative rungs on the DraftKings close, not Kalshi contracts. Real NCAAB legs cover Dec 3–23 only and share games with the December synthetic legs.
- NCAAB player legs are box-score rungs with no market price, so "floor" there means a window-frequency floor.
- The NBA bench state was built from 344 of the season's games (the summary folder is incomplete in late November), so some team states are a few games stale.
- Tercile and band tables in sections 5.1, 6.3 and 6.4 use pooled cut points and are descriptive. The walk-forward rows in 5.2–5.6 and the Dec 15–25 holdout in 6.3 are the out-of-sample evidence.
- Standard errors are clustered on date (team where stated). Legs from one game or one team are correlated, so unclustered counts overstate precision.
- I did not test interactions (bench depth × foul trouble, × back-to-back, × spread). CLA-069 tested the foul interaction on NCAAB and rejected it.

---

## 11. Files

All under `research/claude_architect/reports/CLA-160_scripts/`.

| File | Rows | Content |
|---|---|---|
| `README.md` | | Programs and field guide |
| `cont_versions.jsonl` | 24 | Distinct continuity versions with first fetch time, all-zero receipt removed |
| `cont_csv.jsonl` | 727 | Current continuity and prior-season minutes per team id |
| `tg_feat.jsonl` | 2,746 | NCAAB game table: close, scores, favourite side, as-of bench and continuity for both teams, realised bench minutes |
| `legs_wf.jsonl` | 25,984 | Synthetic tail legs with as-of and vendor features |
| `legs_kal.jsonl` | 11,889 | Real Kalshi NCAAB legs with team-oriented features |
| `legs_pl.jsonl` | 140,943 | NCAAB player floor, NO-ceiling and minutes-floor legs (28+ minute copies included) |
| `legs_nba.jsonl` | 13,215 | Real Kalshi NBA legs with as-of team bench state |
| `res_wf.jsonl`, `res_wf2.jsonl` | 66 + 26 | Tail-leg harness output. The first run was stopped at the cap and ends in one truncated line (read it with `jq -R 'try fromjson catch empty'`); the second run finishes YES Over and repeats six NO Over rows |
| `res_kal.jsonl`, `res_pl.jsonl`, `res_nba.jsonl` | 89, 84, 48 | Harness output |
| `res_pl_floors.jsonl`, `res_pl_ceil.jsonl` | 48, 16 | Repeat runs of subsets; all 64 overlapping rows match `res_pl.jsonl` exactly |
| `cla160_bench_continuity_shadow.py` | | Prototype, not executed |
