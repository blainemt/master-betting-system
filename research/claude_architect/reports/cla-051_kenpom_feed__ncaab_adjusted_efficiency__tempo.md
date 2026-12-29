# CLA-051: KenPom feed — NCAAB adjusted efficiency, tempo and four factors feature blueprint

- **Author:** Claude Architect (Worker 3), 2026-12-26 PT. Research and spec only. No production code, database, daemon or order was touched.
- **Scope:** audit the KenPom files, define leak-free features, map them to moneyline, spread and total legs, quantify upset risk for heavy favourites, and deliver the column dictionary, team-name crosswalk, module skeleton, tests and backtest job spec.

## 0. Read this first

**Python and DuckDB were refused in this runner.** Every number marked [M] was computed with `jq` on two inputs: the six KenPom CSVs, and the 2,757-game table that CLA-044 extracted from ESPN summaries (`CLA-044_scripts/analysis_2027.jsonl`: DraftKings close, final score, as-of tempo). No parquet file was read.

| Label | Meaning |
|---|---|
| **[M]** | Measured in this run with `jq` |
| **[V]** | Read from a file or a prior report |
| **[C]** | Hand arithmetic on [M] or [V] inputs |
| **[H]** | Hypothesis or design, not evidence |
| **[U]** | From memory, not verified here |

**Verdict.** The feed is clean and joins to all 365 teams, but it is a single snapshot taken after every game on disk, so nothing here is a backtest and no edge is claimed. Against the DraftKings close, no KenPom style or roster field separated heavy-favourite upsets (40 upsets in 753 games). The only cells that did were the ones contaminated by look-ahead.

Three premises in the brief do not hold today:

| Brief asked for | What is on disk |
|---|---|
| Strength of schedule | **Not in the feed.** Rebuilt here from our schedule plus the snapshot (§6.4) |
| Luck | **Not in the feed.** Rebuilt here two ways (§6.5) |
| As-of snapshots | **One snapshot** (2026-12-26 17:25Z). The as-of store is designed in §5; history needs a ticket (§10) |

---

## 1. Bottom line

1. **Six files, 365 teams, 125 data columns, all checksums valid.** 62 of the 125 are rank columns and should not be features. Defects found: `DFP` is `NULL` in all rows, one `NA` (West Florida `Continuity`), `StlRate` is a fraction while every other rate is a percentage, and one team name is truncated at 22 characters [M].
2. **Using this snapshot on past games creates a large fake edge.** Its margin prediction has residual SD 10.77 against the close's 11.75 on the same 2,233 games [M]. That is 16% of the close's residual variance "explained", all of it look-ahead [C]. Any backtest that shows a gain near this size has a leak.
3. **KenPom and the close agree closely.** Correlation 0.951 on the margin and 0.849 on the total; the gap has SD 3.9 points on the margin and 5.9 on the total [M].
4. **Heavy favourites are honestly priced.** Power-de-vigged favourites at 85%+ won 94.7% against 94.6% fair (n = 753, 40 upsets) [M]. The weak band is 85–90%: 22 upsets in 149 (85.2% against 87.6% fair).
5. **No snapshot field separates those upsets beyond price.** Of 24 tercile splits (72 cells), the only cells beyond |z| = 2 are the two for "KenPom margin minus market", which is look-ahead (§7.5). Underdog 3PA rate and tempo show nothing.
6. **Three leads are worth a registered test, none is evidence.** Favourites with high turnover rate, high 3PA rate, or low experience ran 1.5–2.1 pp under fair (z between −1.0 and −1.5) [M].
7. **Tempo cuts both ways, and builders must know which conditioning they use.** At a fixed efficiency gap a slow game raises upset risk (11.7% against 9.5% at a 20-point gap). At a fixed point spread it lowers it (9.6% against 11.9%) [C]. The market quotes points, so the second applies to a priced leg.
8. **The raw-versus-adjusted ratio is not a usable SOS proxy.** It correlates 0.71 with true schedule strength but its error SD (4.8) equals the signal SD (4.9), and it has the wrong sign against team quality [M]. Compute SOS from the schedule instead.
9. **Luck is rebuildable and the market version needs no KenPom.** Actual minus expected win rate has SD 0.078 (KenPom-based) and 0.103 (market-based); the two correlate 0.90 [M].
10. **A real backtest has two routes:** KenPom's dated archive if the subscription exposes it [U], or as-of ratings rebuilt from our own box scores for 2023-24 to 2025-26. Forward capture starts now either way (§10).

---

## 2. Feed audit

### 2.1 Files [V][M]

Source: `data/_guardian_paid_feeds/kenpom/2026-12-26/`, manifest `captured_at_utc` 2026-12-26T17:25:38Z (09:25 PT). CoS-100 validated SHA256, byte count, row count and schema for all six [V].

| File | Rows | Columns | Content |
|---|---:|---:|---|
| `summary27.csv` | 365 | 16 | Tempo, offensive and defensive efficiency, raw and adjusted; `AdjEM` |
| `offense27.csv` | 365 | 10 | Four factors, offence |
| `defense27.csv` | 365 | 10 | Four factors, defence (same column names as offence) |
| `misc27.csv` | 365 | 35 | Shooting splits, 3PA rate, assist, steal, block, non-steal turnover rates |
| `height27.csv` | 365 | 52 | Height by position, experience, bench, continuity, points and rebounds by position |
| `pointdist27.csv` | 365 | 14 | Share of points from FT, 2P, 3P; offence and defence |

Keys are `Season` (2027 in every row) and `TeamName`. No duplicate team, 365 names in each file [M].

### 2.2 What the feed does not contain

| Missing | Consequence | Fix |
|---|---|---|
| Strength of schedule (`SOS`, `OppO`, `OppD`, non-conference SOS) | Cannot read schedule strength | Rebuild from `data/cbb/schedule_*.parquet` and the as-of snapshot (§6.4) |
| `Luck`, wins, losses | Cannot read luck | Rebuild (§6.5) |
| Games played, conference, date | No sample size for shrinkage | Our schedule file; the game table gives 8 to 16 D1 games per team through Dec 23, median 12 [M] |
| Dated history | No backtest | §10 |
| Home-court values, game predictions | Site effect must be fitted | §6.2 |
| Player rows | No injury adjustment | Out of scope |

### 2.3 Data quirks that will break a naive loader [M]

| # | Quirk | Handling |
|---|---|---|
| Q1 | `offense27` and `defense27` use identical column names | Prefix `off_` / `def_` at load |
| Q2 | `misc27.DFP` is the string `NULL` in all 365 rows | Drop the column |
| Q3 | `height27.Continuity` and `RankContinuity` are `NA` for West Florida | Parse to null; never coerce to 0 |
| Q4 | `StlRate` and `OppStlRate` are fractions (0.056–0.181); all other rates are percentages | Multiply by 100 at load. Check: `off_TOPct = 100·OppStlRate + NSTRate` holds to 1e-13 on all rows |
| Q5 | `Texas A&M Corpus Chris` is cut at 22 characters | Alias table (§4) |
| Q6 | `Season` is quoted in two files and bare in four | Cast to int |
| Q7 | Rank direction differs by column (1 = fastest tempo, lowest `AdjDE`, lowest offensive TO%, highest forced TO%) | Do not use ranks. Recompute z-scores from values inside each snapshot |
| Q8 | `Continuity` minimum is 0.0 for real teams | 0 is a value, not a missing marker |

Identities verified on all 365 rows [M]: `AdjEM = AdjOE − AdjDE` within 0.001; `HgtEff = (Hgt5 + Hgt4)/2` within 0.01; `Off_1 + Off_2 + Off_3` in [99.71, 100.00]; `Pts1..Pts5` sum in [99.74, 100.01]; `OR1..OR5` sum in [99.57, 100.02]. League means: `AdjOE` 107.7009, `AdjDE` 107.7009, `AdjTempo` 68.4269, raw `OE` 106.74, raw `Tempo` 69.05.

---

## 3. Column dictionary

Quantiles are over the 365 teams of this snapshot [M]. "Use" codes: **M** mean model, **V** variance or upset-risk modifier, **R** roster prior, **X** do not use. Every `Rank*` / `*Rank` column is **X** and is omitted from the tables.

### 3.1 `summary27.csv`

| Column | Unit | min / 10% / 50% / 90% / max | Use | Note |
|---|---|---|---|---|
| `Tempo` | possessions per 40 min, raw | 61.7 / 65.6 / 68.7 / 73.1 / 78.1 [V] | X | Use `AdjTempo` |
| `AdjTempo` | possessions per 40 min, opponent-adjusted | 61.2 / 65.2 / 68.1 / 72.0 / 77.9 | M, V | `AdjTempo − Tempo` median −0.65 |
| `OE`, `DE` | points per 100 possessions, raw | `OE` 75.3 … 139.2 [V] | X | Inputs to nothing; kept for audit |
| `AdjOE` | points per 100, adjusted | 85.6 / 97.0 / 107.4 / 118.7 / 133.5 | M | SD 8.18 |
| `AdjDE` | points per 100 allowed, adjusted; lower is better | 89.1 / 97.9 / 109.0 / 115.3 / 121.4 | M | SD 6.73 |
| `AdjEM` | `AdjOE − AdjDE` | −30.1 / −16.0 / −2.4 / +19.8 / +38.4 | M | SD 13.59; 35 teams at +20 or more, 39 at −15 or less |

### 3.2 `offense27.csv` and `defense27.csv` (loaded as `off_*`, `def_*`)

| Column | Definition | Offence 10% / 50% / 90% | Defence 10% / 50% / 90% | Use | r with `AdjEM` (off / def) |
|---|---|---|---|---|---|
| `eFGPct` | (FGM + 0.5·3PM)/FGA, % | 44.6 / 51.4 / 56.3 | 45.8 / 51.1 / 55.8 | M | +0.75 / −0.69 |
| `TOPct` | turnovers per 100 possessions | 14.8 / 17.7 / 21.3 | 14.7 / 17.5 / 21.3 | M, V | −0.53 / +0.39 |
| `ORPct` | offensive rebound % of available | 25.3 / 31.5 / 38.2 | 26.9 / 31.6 / 37.2 | M | +0.60 / −0.55 |
| `FTRate` | FTA/FGA, % | 27.2 / 35.3 / 43.7 | 27.9 / 35.6 / 45.0 | M, V | +0.29 / −0.29 |

These are raw season-to-date ratios, not opponent-adjusted (CLA-025 K3) [V].

### 3.3 `misc27.csv`

| Column | Definition | 10% / 50% / 90% | Use |
|---|---|---|---|
| `FG2Pct`, `FG3Pct`, `FTPct` | shooting % | `FG3Pct` 28.3 / 33.2 / 37.7; `FTPct` 65.4 / 71.3 / 76.6 | M (2P), V (3P, heavy shrink), V (FT, late-game) |
| `OppFG2Pct`, `OppFG3Pct`, `OppFTPct` | allowed | `OppFG3Pct` 29.4 / 33.2 / 37.4 | M (2P); `OppFG3Pct` is mostly noise; `OppFTPct` X |
| `FG3Rate`, `OppFG3Rate` | 3PA/FGA, % | 33.8 / 40.8 / 47.8; 35.4 / 40.7 / 46.5 | V |
| `BlockPct`, `OppBlockPct` | blocks per opponent 2PA, % [U] | 6.1 / 9.6 / 13.6 | R |
| `ARate`, `OppARate` | assists per made FG, % | 46.4 / 53.6 / 62.2 | X (style descriptor) |
| `StlRate`, `OppStlRate` | steals per possession, **fraction** | 0.075 / 0.099 / 0.129 | V after ×100 |
| `NSTRate`, `OppNSTRate` | non-steal turnovers per 100 possessions | 5.9 / 7.7 / 9.7 | X (sums into `TOPct`) |
| `DFP` | `NULL` everywhere | — | X |

### 3.4 `height27.csv`

| Column | Definition | 10% / 50% / 90% | Use | r with `AdjEM` |
|---|---|---|---|---|
| `Size` | average height, inches [U: minutes-weighted] | 76.5 / 77.4 / 78.6 | R | +0.51 |
| `Hgt5` … `Hgt1` | height at C, PF, SF, SG, PG relative to the D1 average at that position, inches | `Hgt5` −1.5 / −0.1 / +1.7 | R | — |
| `HgtEff` | `(Hgt5 + Hgt4)/2` | −1.2 / −0.1 / +1.4 | R | +0.55 |
| `Exp` | experience in years [U: minutes-weighted] | 0.70 / 1.35 / 2.26 (min 0.04, max 2.98) | R, V | +0.64 |
| `Bench` | bench share of minutes, % | 25.8 / 33.4 / 40.2 | R | −0.07 |
| `Pts5` … `Pts1` | share of team points by position, % | `Pts5` 13.6 / 18.4 / 24.0 | X | — |
| `OR5` … `OR1`, `DR5` … `DR1` | share of team rebounds by position, % | `OR5` 25.3 / 34.3 / 45.2 | X | — |
| `Continuity` | share of minutes from returning players, % | 1.9 / 20.2 / 43.2 (max 75.2; one null) | R, V | +0.23 |

`HgtEff` relates to play as expected: +0.38 with `BlockPct`, +0.41 with offensive `ORPct`, −0.41 with `OppFG2Pct` [M]. `Exp` and `Continuity` correlate only 0.26, so they are separate inputs.

### 3.5 `pointdist27.csv`

| Column | Definition | 10% / 50% / 90% | Use |
|---|---|---|---|
| `Off_1`, `Off_2`, `Off_3` | share of own points from FT / 2P / 3P, % | `Off_3` 25.3 / 32.3 / 38.9; `Off_1` 15.7 / 19.7 / 23.8 | V |
| `Def_1`, `Def_2`, `Def_3` | same, points allowed | — | V |

These are functions of `FG3Rate`, `FG3Pct`, `FG2Pct`, `FTRate`, `FTPct` (CLA-010 identity test) [V]. Use them as a cross-check, not as extra features.

---

## 4. Team-name crosswalk

### 4.1 Status [V][M]

`research/matchup_features/cos100_paid_feeds/normalized/2026-12-26/crosswalk_teams_2026-12-26.csv` maps **365 of 365** KenPom names to ESPN team ids: 339 by normalised name, 26 by alias. No ESPN id is used twice. All 2,234 D1-against-D1 games in the game table found both teams through it; the other 523 games have exactly one KenPom team (a non-D1 opponent) and none has zero [M].

90 of the 365 names differ from the ESPN name [M]. The patterns:

| Pattern | Count | Rule |
|---|---:|---|
| Ends in `St.` | 59 | `St.` at the end → `State` |
| `St.` or `Saint` elsewhere | 10 | Expand only `Cal St. Bakersfield` and `Cal St. Fullerton` (to "Cal State …"). Leave the other eight unchanged: Mount St. Mary's, Saint Joseph's, Saint Louis, Saint Mary's, Saint Peter's, St. Bonaventure, St. John's, St. Thomas |
| State suffix | 3 | `Loyola MD`, `Miami FL`, `Miami OH`; five Loyola/Miami names in total, match on the full string |
| Truncated | 1 | `Texas A&M Corpus Chris` (22 characters) |
| Alias | 26 | Table below |

### 4.2 Alias table (KenPom → ESPN id, ESPN name) [V]

| KenPom | ESPN id | ESPN name | KenPom | ESPN id | ESPN name |
|---|---:|---|---|---:|---|
| Albany | 399 | UAlbany | Miami FL | 2390 | Miami |
| American | 44 | American University | Mississippi | 145 | Ole Miss |
| Appalachian St. | 2026 | App State | Nebraska Omaha | 2437 | Omaha |
| CSUN | 2463 | Cal State Northridge | Penn | 219 | Pennsylvania |
| Cal Baptist | 2856 | California Baptist | Queens | 2511 | Queens University |
| Connecticut | 41 | UConn | SIUE | 2565 | SIU Edwardsville |
| FIU | 2229 | Florida International | Sam Houston St. | 2534 | Sam Houston |
| Grambling St. | 2755 | Grambling | Seattle | 2547 | Seattle U |
| IU Indy | 85 | IU Indianapolis | Southeast Missouri | 2546 | Southeast Missouri State |
| Illinois Chicago | 82 | UIC | Southeastern Louisiana | 2545 | SE Louisiana |
| LIU | 112358 | Long Island University | Tennessee Martin | 2630 | UT Martin |
| Louisiana Monroe | 2433 | UL Monroe | Texas A&M Corpus Chris | 357 | Texas A&M-Corpus Christi |
| Loyola MD | 2352 | Loyola Maryland | USC Upstate | 2908 | South Carolina Upstate |

### 4.3 Crosswalk contract

One table, `kp_team_xwalk`, keyed on `(season, kenpom_name)`:

| Column | Rule |
|---|---|
| `season`, `kenpom_name` | Exact vendor string, never edited |
| `espn_id` | Canonical key for every join. Required, unique within a season |
| `espn_name`, `odds_api_name`, `kalshi_code` | Display names per venue. CLA-044 Appendix A holds the ESPN-summary and Odds API variants [V] |
| `match_method` | `exact`, `rule`, `alias`. Fuzzy matching is not allowed |
| `valid_from`, `valid_to` | A row is dated, because teams are renamed and join D1 (West Florida is new this season) |

Failure rules: an unmapped KenPom name fails the load; a game side with no KenPom row gets null `kp_*` features and the flag `kp_missing_side`, never a default rating. D1 teams beat their non-D1 opponents in 521 of 523 games [M]; those games carry no line and are not legs.

---

## 5. As-of snapshots and leakage

### 5.1 Store

```
data/_guardian_paid_feeds/kenpom/<YYYY-MM-DD>/        # exists; immutable, one directory per capture
    summary27.csv … pointdist27.csv, manifest.json    # manifest carries captured_at_utc and sha256
research/matchup_features/kenpom/kp_team_asof.parquet  # derived: one row per (snapshot_id, espn_id)
```

`snapshot_id = captured_at_utc`. A directory is never rewritten. A second capture on the same date goes to `<date>T<HHMM>Z/`.

### 5.2 Eligibility rule

A snapshot `s` may feed game `g` at decision time `t` only if all hold:

| Rule | Statement |
|---|---|
| A1 | `s.captured_at_utc < t ≤ g.tip_utc` |
| A2 | `s` is the latest snapshot satisfying A1 |
| A3 | `t − s.captured_at_utc ≤ 3 days`; older than that the features are null (CLA-010 E3 decay applies between 1 and 3 days) [V] |
| A4 | The manifest SHA256 of every file matches at load |
| A5 | `s.Season` equals the season of `g` |

CoS-100's normalised files carry the stricter day rule `qualifies_for_target_date_ge = snapshot_date + 1` [V]. That rule is safe but drops same-day games. The capture ran at 09:25 PT; noon-ET tips (09:00 PT) precede it and are correctly excluded by A1. Moving the capture to 06:00 PT would make every same-day game eligible under A1 (ticket C51-02).

The 2026-12-26 snapshot is therefore valid for games tipping after 17:25:38Z on Dec 26 and for nothing earlier.

### 5.3 Size of the leak if the rule is broken [M]

All 2,234 D1 games from Nov 1 to Dec 23, scored with the Dec 26 snapshot:

| Predictor of home margin | Residual SD | Note |
|---|---:|---|
| DraftKings closing spread | 11.745 | n = 2,233 |
| Snapshot `AdjEM` formula with fitted site term (§6.2) | 10.768 | n = 2,234; **look-ahead** |

| Predictor of total | Residual SD |
|---|---:|
| DraftKings closing total | 16.753 |
| Snapshot formula | 14.816 (**look-ahead**) |

The snapshot "beats" the close by 16% of variance on margins and 22% on totals [C]. No honest pre-game model does that. These two numbers are the leak alarm: test LK-3 in §9 fails any run whose as-of residual SD falls below the close's.

### 5.4 Other leak paths

| Path | Guard |
|---|---|
| Vendor ratings blend a preseason prior early in the season and the weight decays [U] | Carry `season_day` as a covariate; never mix early-season and late-season coefficients without it |
| `Exp`, `Size`, `Bench` are minutes-weighted, so they move with rotation changes | Treat as as-of features like any other; do not backfill |
| League means (`Ē`, `T̄`) | Compute inside the same snapshot only |
| Z-scores | Mean and SD from the same snapshot only |
| Fitted constants (site term, slope, σ) | Fit on training folds; freeze before the test fold |

---

## 6. Feature blueprint

All features carry the prefix `kp_` and the snapshot id. Team-level features live in `kp_team_asof`; matchup features in `kp_matchup_features`, one row per game and decision time.

### 6.1 Team-level features

| Feature | Formula | Channel |
|---|---|---|
| `kp_adj_em`, `kp_adj_oe`, `kp_adj_de`, `kp_adj_tempo` | Direct | M |
| `kp_off_efg`, `kp_off_to`, `kp_off_or`, `kp_off_ftr`; `kp_def_*` | Direct | M |
| `kp_3par`, `kp_opp_3par`, `kp_pts3_share` | `FG3Rate`, `OppFG3Rate`, `Off_3` | V |
| `kp_fg3_pct_post` | `(n·FG3Pct + 35·lg)/(n + 35)`; `n` = D1 games from our schedule | V |
| `kp_ft_pct`, `kp_stl_pct` | `FTPct`; `100·StlRate` | V |
| `kp_exp`, `kp_continuity`, `kp_hgt_eff`, `kp_size`, `kp_bench` | Direct; `kp_continuity` nullable | R |
| `kp_z_*` | `(x − mean)/SD` within the snapshot | scaling |
| `kp_sos_em`, `kp_sos_n` | §6.4 | M |
| `kp_luck_mkt`, `kp_luck_kp` | §6.5 | V |
| `kp_n_games` | D1 games final before the snapshot, from our schedule | shrinkage |

### 6.2 Matchup core

```
T̄, Ē         = mean AdjTempo, mean AdjOE of the same snapshot          # 68.4269, 107.7009 today
kp_poss      = AdjTempo_A + AdjTempo_B − T̄
kp_ppp_A     = AdjOE_A + AdjDE_B − Ē                                    # points per 100 possessions
kp_m0        = kp_poss · (AdjEM_A − AdjEM_B) / 100                      # neutral-site margin
kp_margin    = a_site · site + b · kp_m0                                # site = +1 home, 0 neutral
kp_total     = kp_poss · (kp_ppp_A + kp_ppp_B) / 100 + c_T
kp_sigma_M   = σ0 · sqrt(kp_poss / T̄)
kp_p_win_A   = Φ(kp_margin / kp_sigma_M)
kp_margin_gap = kp_margin − market_margin ;  kp_total_gap = kp_total − market_total
```

The additive form above and the multiplicative form of CLA-010 §5.2 are interchangeable: residual SD 10.768 against 10.772, and they differ by 0.05 possessions on the golden pair [M].

In-sample values of the constants, all contaminated by look-ahead and listed only as starting points [M]:

| Constant | In-sample | Comment |
|---|---:|---|
| `a_site` | 4.27 points | The market's own site term against the same formula is 4.34 (0.28 on neutral courts). Both are inflated: home teams in November and December are mostly the stronger side, so rating compression loads onto the intercept. Prior for the as-of fit: 3.5 [U] |
| `b` | 1.23 | Realised margins are 23% wider than the formula. The close is 5% wider (slope 1.054). Do not assume `b = 1` |
| `c_T` | +1.43 points | Formula totals run low; against the close the formula is 1.40 lower |
| `σ0` | 10.77 in-sample; use 11.75 (close residual) until fitted as-of | |

### 6.3 Four-factor, style and roster matchup terms

```
ff_x_A        = off_x_A + def_x_B − lg_x          for x in {efg, to, or, ftr}     # expected rate for A's offence
ff_x_edge     = ff_x_A − ff_x_B                                                     # 4 mean features
f3_AB         = logit⁻¹( logit(FG3Rate_A) + logit(OppFG3Rate_B) − logit(lg) )
kp_lnk_M, kp_lnk_T = CLA-025 §3.4 SD multipliers from tempo, f3, FT rate            # variance channel
exp_gap, hgt_eff_gap, continuity_gap = fav − dog
fav_to, fav_3par, fav_ft_pct, dog_3par, dog_fg3_pct_post                            # upset-risk candidates
```

The four-factor terms use raw rates. With 8 to 16 games per team and very uneven schedules, they need the opponent adjustment of CLA-025 §4.2 before they can add to `kp_margin`; until then they are diagnostics. `AdjOE` and `AdjDE` already contain all four factors, so the edges are a decomposition of the margin, not new information.

### 6.4 Strength of schedule (not in the feed)

Definition, as-of: `kp_sos_em(team, s) = mean AdjEM in snapshot s of the D1 opponents the team has played before s`. Split into home, away, neutral counts.

Measured on the game table with the Dec 26 snapshot [M]:

| Quantity | Value |
|---|---|
| Schedule SOS, min / 10% / 50% / 90% / max | −9.7 / −5.4 / +0.2 / +6.8 / +15.1; SD 4.92 |
| Correlation with own `AdjEM` | +0.35 |
| Ratio proxy `Ē·(DE/AdjDE − OE/AdjOE)`, min / 50% / max | −14.3 / 0.0 / +31.4; SD 6.75 |
| Proxy against schedule SOS | r = 0.71, slope 0.97, error SD 4.77 |
| Proxy correlation with own `AdjEM` | **−0.34** (opposite sign) |
| Examples | Arkansas Pine Bluff: schedule +10.1, proxy +31.4. Syracuse: schedule −3.4, proxy −14.3 |

The proxy mixes schedule strength with the vendor's site adjustment and prior blending, and its error is as large as the signal. **Do not ship the proxy.** The schedule version costs one join and is exact.

Use: SOS is a confidence input, not a mean input (`AdjEM` is already schedule-adjusted). A team whose rating rests on a schedule far from its next opponent's level carries more rating uncertainty: `kp_sos_mismatch = |AdjEM_opp − kp_sos_em|`.

### 6.5 Luck (not in the feed)

```
kp_luck_kp  = (wins − Σ Φ(kp_margin_g / 11)) / games          # vendor-style; uses snapshot ratings
kp_luck_mkt = (wins − Σ p_close_g) / games                    # power-de-vigged closing probability; no KenPom needed
```

Measured through Dec 23 [M]: `kp_luck_kp` SD 0.078, 10%/90% −0.098/+0.101, range −0.250 (Harvard, 1–10) to +0.212 (Central Arkansas, 6–4). `kp_luck_mkt` SD 0.103. Correlation between the two 0.90.

`kp_luck_mkt` is leak-free by construction (each term was priced before its game) and is the one to ship. Hypothesis H4 (§10): teams with high luck are over-rated by win-loss-driven markets. Prior 15%; the closing line already ignores record.

### 6.6 Mapping to legs

| Leg | Base probability | KenPom features | Direction prior | Status |
|---|---|---|---|---|
| Moneyline favourite | Power-de-vigged close (CLA-044 §3.2) [V] | `kp_p_win`, `kp_margin_gap`, `exp_gap`, `fav_to`, `fav_3par`, `kp_luck_mkt` | Gap against the favourite lowers p | Shadow haircut or veto only |
| Spread favourite, main and alt | Student-t about the close, scale from CLA-025 | `kp_margin_gap` (mean), `kp_lnk_M` (scale) | Higher `kp_lnk_M` widens the ladder | Shadow |
| Total over / under | Student-t about the closing total | `kp_total_gap` (mean), `kp_lnk_T`, `kp_poss` | Market prices tempo fully (CLA-044: slope −0.04 ± 0.16) [V] | Diagnostic |
| Team total | Derived from total and spread | `kp_ppp_A · kp_poss` | — | Diagnostic |
| Any leg, side without a KenPom row | Market only | null | — | Flag `kp_missing_side` |

---

## 7. Upset risk for heavy favourites

"Heavy favourite" means a power-de-vigged closing probability of 0.85 or more, unless stated.

### 7.1 Structure [C]

`P(upset) = Φ(−z)`, `z = kp_margin / σ`. Two facts follow.

**Sensitivity to σ.** At a 95% favourite (`z` = 1.645), 5% more SD gives `Φ(−1.567)` = 5.86%: upset risk rises 17% for a 5% change in SD. Heavy favourites are the legs most exposed to a variance error.

**Tempo has opposite signs under the two conditionings.** Margin mean scales with possessions `N`; SD scales with `√N`.

| Held fixed | Slow game, N = 62.4 | Median, N = 68.4 | Fast game, N = 76.1 |
|---|---:|---:|---:|
| Efficiency gap of 20 per 100, neutral court | 11.7% | 10.7% | 9.5% |
| Point spread of 13.7 (same game at the median) | 9.6% | 10.7% | 11.9% |

A KenPom rating gap is the first row. A posted spread is the second. A builder that reads "slow game, more upset risk" off KenPom and applies it to a priced spread has the sign wrong.

### 7.2 Model grid [C]

`P(upset)` for the favourite at home / neutral / on the road, with `σ = 11·√(N/68.4)`, site term 3.5 and `b = 1`. This is a prior shape; §7.4 shows realised rates were lower in-sample.

| `AdjEM` gap per 100 | N = 62.4 | N = 68.4 | N = 76.1 |
|---:|---|---|---|
| 5 | 26.4 / 38.3 / 51.4% | 26.5 / 37.8 / 50.3% | 26.5 / 37.2 / 49.0% |
| 10 | 17.7 / 27.6 / 39.7% | 17.4 / 26.7 / 38.1% | 16.9 / 25.6 / 36.2% |
| 15 | 11.1 / 18.7 / 28.9% | 10.6 / 17.6 / 26.9% | 9.9 / 16.3 / 24.8% |
| 20 | 6.4 / 11.7 / 19.6% | 5.9 / 10.7 / 17.7% | 5.3 / 9.5 / 15.6% |
| 25 | 3.5 / 6.9 / 12.5% | 3.1 / 6.0 / 10.8% | 2.6 / 5.1 / 9.0% |
| 30 | 1.7 / 3.7 / 7.4% | 1.5 / 3.1 / 6.1% | 1.2 / 2.5 / 4.8% |

Site matters more than tempo: at a 20-point gap, moving the favourite from home to the road triples the risk (5.9% to 17.7%). The `AdjEM` SD across teams is 13.6, so a random pairing has a gap SD of about 19 per 100 [C]. That is why 41% of lined games carry an 85%+ favourite (CLA-044) [V].

### 7.3 Measured, by market band [M]

| Fair probability (power de-vig) | n | Upsets | Hit rate | Fair | Difference |
|---|---:|---:|---:|---:|---:|
| 0.85–0.90 | 149 | 22 | 85.2% | 87.6% | −2.4 pp |
| 0.90–0.94 | 154 | 13 | 91.6% | 92.2% | −0.6 pp |
| 0.94–0.97 | 136 | 4 | 97.1% | 95.9% | +1.2 pp |
| 0.97+ | 314 | 1 | 99.7% | 98.6% | +1.1 pp |
| **All 0.85+** | **753** | **40** | **94.7%** | **94.6%** | +0.1 pp |

No band differs from fair by two standard errors: z = −0.9, −0.3, +0.7 and +1.7 from the lowest band up [C]. Ten 85–90% legs hit together 20.2% of the time at the realised rate against 26.6% at the fair rate [C]; that band is where a working veto would pay most.

### 7.4 Measured, by KenPom margin band — look-ahead [M]

Favourite defined by the sign of `kp_margin`. The snapshot postdates every game, so these rates are optimistic.

| `|kp_margin|` | n | Favourite wins | Win rate | `Φ(m/11)` |
|---|---:|---:|---:|---:|
| 0–3 | 432 | 231 | 53.5% | 55.4% |
| 3–6 | 360 | 220 | 61.1% | 65.6% |
| 6–10 | 411 | 327 | 79.6% | 75.6% |
| 10–14 | 273 | 249 | 91.2% | 86.0% |
| 14–18 | 228 | 220 | 96.5% | 92.5% |
| 18–24 | 223 | 221 | 99.1% | 97.1% |
| 24+ | 307 | 307 | 100% | 99.4% |

At 10 points or more: 1,031 games, 34 upsets (3.3%). At 18 or more: 530 games, 2 upsets [C]. The market equivalent, a closing spread of 18+, went 567 of 570 (CLA-044) [V]. Above 6 points the favourite wins more often than `Φ(m/11)` says, consistent with `b` = 1.23.

### 7.5 Do KenPom fields separate upsets beyond price? [M]

753 heavy favourites split into terciles of each field (251 per cell). Each cell shows hit rate minus mean fair probability, in pp. A cell's standard error is about 1.3–1.6 pp.

| Field (favourite = F, underdog = D) | Low | Mid | High | Leak |
|---|---:|---:|---:|---|
| As-of expected possessions (CLA-044 `n_hat`) | −0.1 | −0.6 | +0.8 | none |
| KenPom possessions | −0.6 | +0.1 | +0.6 | mild |
| D `FG3Rate` | +0.1 | 0.0 | 0.0 | mild |
| D `FG3Pct` | +0.9 | −1.4 | +0.6 | moderate |
| F `OppFG3Rate` | +1.6 | −0.4 | −1.1 | mild |
| F `FG3Rate` | +1.3 | +0.9 | **−2.1** (z −1.5) | mild |
| F offensive `TOPct` | **+2.2** (z +1.7) | −0.5 | **−1.5** (z −1.0) | mild |
| F `FTPct` | −1.0 | −0.6 | +1.8 (z +1.3) | mild |
| F `Exp` | **−1.9** (z −1.2) | +1.0 | +1.0 | low |
| `Exp` gap, F − D | −1.8 | +1.9 | +0.1 | low |
| F `Continuity` | −0.8 | +1.8 | −0.9 | low |
| `HgtEff` gap, F − D | −0.1 | −0.4 | +0.6 | low |
| F `Bench` | +0.8 | −0.6 | −0.1 | low |
| D offensive `TOPct` | −0.8 | +0.9 | 0.0 | mild |
| F defensive `FTRate` | +1.7 | −2.6 | +1.0 | mild; not monotone |
| D `AdjEM` | −0.6 | +0.9 | −0.2 | **high** |
| F `AdjEM` | −2.8 (z −1.6) | +1.3 | +1.6 | **high** |
| `kp_margin` − market spread (favourite's view) | **−4.8** (z −3.7) | +0.6 | **+4.3** (z +2.8) | **high** |

Also flat: D `Exp`, D `Continuity`, F forced `TOPct`, D `ORPct`, and both SOS proxies.

Readings:

- **The only strong cells are the look-ahead ones.** When the snapshot puts the favourite 2.5 points or more below the market, the favourite won 90.8% against 95.6% fair (23 upsets in 251). The snapshot already contains those upsets. This row is the fake edge of §5.3 seen through win rates, and it is the single most important number to re-measure as-of.
- **Underdog three-point volume shows nothing** (13, 13 and 14 upsets by tercile). The common belief that a three-heavy underdog is the upset profile is not visible beyond price in 753 games.
- **Tempo shows nothing beyond price**, with a leak-free tempo.
- **Three weak leads** all describe the favourite: high turnover rate, high 3PA rate, low experience. Each is 1.5–2.1 pp under fair in the bad tercile. With 72 cells, three or four beyond |z| = 2 are expected by chance and none of these reaches it.
- **Height does nothing** beyond price.

Power [C]: a tercile needs a 4.0 pp deviation for 80% power at n = 251, which would nearly double its upset rate. Detecting a 1.5 pp shift needs about 1,780 games per tercile, 5,300 heavy favourites, almost three seasons at about 1,900 per season. One season cannot confirm any of these leads.

### 7.6 What builders should do now

| Rule | Basis |
|---|---|
| U1. Base probability for a favourite leg is the power-de-vigged close. KenPom never raises it | §7.3, §7.5 |
| U2. Log, in shadow, a veto flag when `kp_margin_gap ≤ −2.5` for a heavy favourite under an as-of snapshot. Count what it would have removed | The look-ahead cell is −4.8 pp; the as-of value is unknown and likely much smaller |
| U3. Log, in shadow, `fav_to`, `fav_3par`, `kp_exp` terciles for every heavy-favourite leg | Leads in §7.5 |
| U4. Apply tempo to upset risk only through the SD multiplier at a fixed spread (higher `N`, higher risk) | §7.1 |
| U5. Never use a snapshot for a game that tipped before its capture | §5.3 |

---

## 8. Module skeleton

Research path `research/matchup_features/kenpom/kenpom_features.py`. Pure functions, no production imports, no database, no network.

```python
"""KenPom as-of features for NCAAB legs. Research only (CLA-051)."""
from __future__ import annotations
import hashlib, json, math
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path
import pandas as pd

FILES = {"summary": "", "offense": "off_", "defense": "def_", "misc": "", "height": "", "pointdist": ""}
FRACTION_COLS = ("StlRate", "OppStlRate")          # Q4: fractions in the feed, percentages everywhere else
DROP_COLS = ("DFP",)                                # Q2
MAX_AGE = timedelta(days=3)                         # A3

@dataclass(frozen=True)
class Snapshot:
    path: Path
    captured_at_utc: datetime
    season: int
    teams: pd.DataFrame                             # one row per team, espn_id index

class LeakError(AssertionError): ...

def list_snapshots(root: Path) -> list[tuple[datetime, Path]]:
    """Read every <root>/<date>/manifest.json; return (captured_at_utc, dir) sorted ascending."""

def load_snapshot(path: Path, xwalk: pd.DataFrame) -> Snapshot:
    """Verify sha256 and data_rows against the manifest (A4). Parse the six CSVs:
    prefix offense/defense columns; 'NULL' and 'NA' -> NaN; drop DROP_COLS and all rank columns;
    multiply FRACTION_COLS by 100; cast Season to int; assert one season; assert 1:1 join on
    TeamName across files; map TeamName -> espn_id via xwalk and fail on any unmapped name."""

def select_asof(snaps: list[tuple[datetime, Path]], decision_ts: datetime, tip_utc: datetime) -> Path | None:
    """Latest snapshot with captured_at_utc < decision_ts <= tip_utc and age <= MAX_AGE (A1-A3).
    Returns None when nothing qualifies. Raises LeakError if decision_ts > tip_utc."""

def league_constants(teams: pd.DataFrame) -> dict:
    """Mean AdjOE, AdjTempo and per-column mean/SD, from this snapshot only."""

def team_features(snap: Snapshot, schedule_before: pd.DataFrame) -> pd.DataFrame:
    """Section 6.1. schedule_before holds only games final before snap.captured_at_utc; asserted.
    Adds kp_n_games, kp_sos_em, kp_luck_mkt, shrunk FG3Pct, z-scores."""

def matchup_core(a: pd.Series, b: pd.Series, lg: dict, site: int, params: dict) -> dict:
    """Section 6.2. site: +1 if a is home, 0 neutral, -1 if a is away.
    params: a_site, b, c_T, sigma0 fitted on training folds and frozen."""
    poss = a.AdjTempo + b.AdjTempo - lg["T"]
    m0 = poss * (a.AdjEM - b.AdjEM) / 100.0
    margin = params["a_site"] * site + params["b"] * m0
    total = poss * (a.AdjOE + b.AdjDE + b.AdjOE + a.AdjDE - 2 * lg["E"]) / 100.0 + params["c_T"]
    sigma = params["sigma0"] * math.sqrt(poss / lg["T"])
    return {"kp_poss": poss, "kp_m0": m0, "kp_margin": margin, "kp_total": total,
            "kp_sigma_M": sigma, "kp_p_win_A": norm_cdf(margin / sigma)}

def matchup_style(a: pd.Series, b: pd.Series, lg: dict) -> dict:
    """Section 6.3: ff_*_edge, f3_AB, exp_gap, hgt_eff_gap, continuity_gap (NaN-safe)."""

def upset_features(core: dict, style: dict, market: dict) -> dict:
    """Section 7: favourite side from the market; kp_margin_gap, upset_p_kp, upset_p_mkt, veto flags U2-U3."""

def norm_cdf(z: float) -> float:
    return 0.5 * (1.0 + math.erf(z / math.sqrt(2.0)))

def build_matchup_features(games: pd.DataFrame, root: Path, xwalk: pd.DataFrame, params: dict) -> pd.DataFrame:
    """One row per (game_id, decision_ts). Null kp_* and kp_missing_side when a side has no row
    or no snapshot qualifies. Writes snapshot_id and feature_age_hours on every row."""
```

Output columns of `kp_matchup_features`: `game_id, decision_ts, tip_utc, snapshot_id, feature_age_hours, kp_missing_side, kp_poss, kp_m0, kp_margin, kp_total, kp_sigma_M, kp_p_win_home, kp_margin_gap, kp_total_gap, ff_efg_edge, ff_to_edge, ff_or_edge, ff_ftr_edge, f3_home, f3_away, kp_lnk_M, kp_lnk_T, exp_gap, hgt_eff_gap, continuity_gap, fav_side, fav_to, fav_3par, fav_ft_pct, dog_3par, upset_p_kp, upset_p_mkt, veto_gap, params_sha`.

---

## 9. Tests

### 9.1 Loader and integrity

| ID | Test | Pass rule |
|---|---|---|
| LD-1 | Manifest check | SHA256 and `data_rows` match for all six files; a one-byte change fails |
| LD-2 | Shape | 365 rows; 125 data columns before dropping; no duplicate `TeamName`; one `Season` |
| LD-3 | Prefixing | `off_eFGPct` and `def_eFGPct` both present and different (Abilene Christian 52.2887 and 56.1261) |
| LD-4 | Nulls | `DFP` dropped; West Florida `kp_continuity` is NaN, not 0; no other NaN |
| LD-5 | Units | `kp_stl_pct` between 5 and 19; `abs(off_TOPct − (OppStl% + NSTRate)) < 1e-9` on every row |
| LD-6 | Identities | `AdjEM = AdjOE − AdjDE` within 0.001; `HgtEff = (Hgt5+Hgt4)/2` within 0.011; `Off_1+Off_2+Off_3` within 0.3 of 100 |
| LD-7 | Ranks | No rank column reaches the feature table |
| LD-8 | Ranges | `AdjTempo` in [55, 85]; `AdjOE`, `AdjDE` in [75, 145]; rates in [0, 100] |

### 9.2 Crosswalk

| ID | Test | Pass rule |
|---|---|---|
| XW-1 | Coverage | 365 of 365 mapped; `espn_id` unique |
| XW-2 | Hazards | The ten `St.`/`Saint` names of §4.1 map to their own ids; `Miami FL` ≠ `Miami OH`; `Texas A&M Corpus Chris` → 357 |
| XW-3 | New name | A name absent from the crosswalk raises; nothing is fuzzy-matched |
| XW-4 | Game join | Every D1-against-D1 game finds two rows; a non-D1 side yields null features and `kp_missing_side` |

### 9.3 Leakage

| ID | Test | Pass rule |
|---|---|---|
| LK-1 | Capture before decision | `captured_at_utc < decision_ts ≤ tip_utc` on every row; 0 violations |
| LK-2 | Dec 26 fixture | With only today's snapshot, a game tipping 2026-12-26T17:00Z gets nulls; one tipping 18:00Z gets features; one on Dec 30 gets nulls (age > 3 days) |
| LK-3 | Leak alarm | On any evaluation set, the residual SD of `kp_margin` is not below the closing spread's. If it is, the run aborts (§5.3: 10.77 against 11.75 is the leaked signature) |
| LK-4 | Truncation replay | Rebuild features for 200 random games with all later snapshot directories hidden; values are bitwise equal |
| LK-5 | Schedule inputs | `team_features` raises if any schedule row has `final_utc ≥ captured_at_utc` |
| LK-6 | Constants | `params_sha` on test-fold rows equals the hash frozen before the fold opened |
| LK-7 | Placebo | Shuffle snapshots across dates within team: coefficient on `kp_margin_gap` falls to within noise of zero |

### 9.4 Golden numbers [M]

Snapshot 2026-12-26; `Ē` = 107.7009369863, `T̄` = 68.4268506849; `a_site` = 0, `b` = 1, `c_T` = 0, `σ0` = 11, neutral court.

| Pair (A, B) | `kp_poss` | `kp_m0` | `kp_total` | `kp_p_win_A` (σ fixed at 11) |
|---|---:|---:|---:|---:|
| Illinois, Abilene Christian | 75.4272 | 33.6112 | 174.8867 | 0.9989 |
| Abilene Christian, Air Force | 76.0641 | 2.3254 | 171.6624 | 0.5837 |

Multiplicative-form cross-check for the same pairs: possessions 75.3801 and 76.0130; margins 34.3122 and 2.2779; totals 175.7526 and 171.4290. Tolerance 1e-3. Row checks: Illinois `AdjEM` 38.4311 (rank 1), Air Force `AdjTempo` 76.4982 (rank 2), Abilene Christian `AdjEM` −6.13.

Behavioural tests: swapping A and B flips the sign of `kp_m0` and leaves `kp_total` unchanged; `kp_p_win_A + kp_p_win_B = 1` on a neutral court; raising `kp_poss` at a fixed `kp_margin` lowers `kp_p_win` for the favourite.

---

## 10. Backtest job spec

### 10.1 Data routes

| Route | Source | What it can test | Status |
|---|---|---|---|
| R-A Forward | Daily snapshots from 2026-12-27 | Everything, on real as-of KenPom values | Needs daily capture (C51-01); about 3,470 lined games remain this season (CLA-025) [V] |
| R-B Vendor archive | KenPom dated ratings (`AdjEM`, `AdjOE`, `AdjDE`, `AdjTempo` by date) [U: availability and terms unverified] | Core efficiency and tempo features on 2023-24 to 2025-26 | C51-03 checks whether the subscription includes it. No scraping outside the terms |
| R-C Rebuilt | As-of ratings from our own box scores (`cbb_efficiency_v1`, CLA-025 §4) | Feature forms, not KenPom's numbers | Data on disk; needs Python |

### 10.2 Job

```yaml
job: cla051_kenpom_asof_backtest
mode: research_offline            # no DB, no orders, no network
inputs:
  snapshots: data/_guardian_paid_feeds/kenpom/*/          # R-A; R-B archive under kenpom_archive/ if granted
  games:     data/cbb/games.parquet
  closes:    data/cbb/closing_lines.parquet               # one provider close per game, moneyline + spread + total
  xwalk:     kp_team_xwalk
decision_ts: tip_utc - 30min (forward) | close snapshot (history)
folds:
  F1: {train: 2023-24, test: 2024-25}                     # R-B or R-C only
  F2: {train: 2023-24..2024-25, test: 2025-26}
  F3: {range: 2026-11-01..2026-12-26, status: burned}     # snapshot postdates it; many prior studies scored it
  F4: {train: through 2026-12-26, test: 2026-12-27.., status: sealed}
fit_on_train_only: [a_site, b, c_T, sigma0, shrink_k, logit_coefs]
baselines:
  B0: power-de-vigged closing moneyline; Student-t about closing spread and total
  B1: B0 + site, season_day, neutral
models:
  K1: logit(p_fav) = logit(p_B1) + g1 * kp_margin_gap / sigma
  K2: K1 + g2*fav_to_z + g3*fav_3par_z + g4*exp_gap_z      # registered leads of section 7.5
  KT: total residual mean = h1 * kp_total_gap
endpoints_primary:
  E1: log loss, heavy favourites (p_B0 >= 0.85), K1 - B1
  E2: margin residual about the close regressed on kp_margin_gap (slope g)
  E3: total residual about the close regressed on kp_total_gap (slope h)
endpoints_secondary: [reliability by band 0.85-0.90/0.90-0.94/0.94-0.97/0.97+, veto U2 removed-leg hit rate, CLV]
inference: bootstrap by ET date, 2000 draws; Holm across E1-E3
leak_tests: [LK-1, LK-3, LK-4, LK-5, LK-6, LK-7]           # all must pass before any score is read
outputs: [kp_matchup_features.parquet, preds.parquet, metrics.json, prereg_sha.txt]
```

### 10.3 Hypotheses registered here [H]

| ID | Statement | Prior |
|---|---|---:|
| H1 | Slope `g` of the margin residual on as-of `kp_margin_gap` is above 0 | 20% |
| H2 | K1 lowers log loss on heavy favourites against B1 | 15% |
| H3 | A favourite-side lead of §7.5 (`fav_to`, `fav_3par`, `kp_exp`) keeps its sign and clears Holm in F1 and F2 | 10% each |
| H4 | High `kp_luck_mkt` teams under-perform the close as favourites | 15% |
| H5 | Slope `h` on `kp_total_gap` is above 0 | 10% |
| H6 | Veto U2 removes legs that hit at least 3 pp below the legs it keeps, as-of | 25% |

The priors are low because the close already agrees with KenPom at r = 0.95 and CLA-044 found the close absorbs tempo and line moves fully [V].

### 10.4 Power [C]

- **E2.** The gap has SD 3.86 points and the margin residual 11.75. Detecting that 10% of the gap is real (`g` = 0.10, effect SD 0.39 points) needs `(2.8 × 11.75 / 0.386)²` ≈ 7,260 games. F1 plus F2 hold about 11,460. F4 alone (3,470 games) detects `g` ≥ 0.145.
- **E1 and veto.** A full season has about 1,900 heavy favourites with a moneyline (753 in 53 slate days, scaled to 5,700 lined games). A 3 pp gap between a vetoed third and the kept two thirds needs about 670 vetoed legs, that is 2,000 heavy favourites. A full season gives about 640 vetoed legs and the rest of this season about 390. F1 or F2 alone nearly reaches it; F4 alone does not.
- **Leads of §7.5.** A 1.5 pp tercile shift needs about 5,300 heavy favourites. F1, F2 and F4 together hold about 5,000, so even the pooled test is marginal.

### 10.5 Gates and kill rules

| Gate | Requirement |
|---|---|
| G0 | All §9 tests pass; LK-3 passes on every fold; event join ≥ 99% of D1 games |
| G1 | E2 slope interval above 0 in F1 and F2 (R-B or R-C), same sign in F4 |
| G2 | E1 log-loss interval below 0 pooled, point-negative in each fold; reliability by band no worse than B1 |
| Ship (veto only) | G0–G2, then U2 may remove legs in shadow builders; it may never add or upweight a leg |
| Kill | `g` interval includes 0 in both historical folds → archive `kp_margin_gap` as a pricing input; keep the loader for calibration diagnostics. LK-3 failure after a score is read → fold burned |

---

## 11. Tickets

| P | ID | Owner | Size | Deliverable | Acceptance |
|---|---|---|---|---|---|
| P0 | C51-01 | Guardian | S | Daily KenPom capture into dated directories; never overwrite | Seven consecutive days; each manifest validates. Same ask as C25-05 [V] |
| P0 | C51-02 | Guardian | S | Move capture to about 06:00 PT, before the earliest tips | Every same-day game satisfies A1 |
| P0 | C51-03 | Owner | S | Check whether the subscription exposes dated historical ratings, and under what terms | Yes/no with the endpoint or page named; if yes, pull 2023-24 to 2025-26 into `kenpom_archive/` |
| P0 | C51-04 | Guardian | S | Add the main ratings export (SOS, non-conference SOS, luck, record, conference) to the capture | New file in the manifest; SOS and luck reconcile to §6.4–6.5 within 1.0 and 0.03 |
| P0 | C51-05 | Ops | S | Give parallel workers a Bash allow-list for Python and DuckDB (same as C25-01) | A worker runs a parquet query |
| P1 | C51-06 | OpenCode | M | `kenpom_features.py` per §8 with tests LD, XW, LK-1, LK-2, LK-5 and the golden numbers | All pass on the 2026-12-26 snapshot |
| P1 | C51-07 | OpenCode | S | `kp_team_xwalk` with dated rows and the Odds API and Kalshi name columns | XW-1 to XW-4; 100% of the 373 harvested Odds API events join |
| P1 | C51-08 | Freebuff | M | Route R-C: as-of ratings from box scores, three seasons; fidelity against the Dec 26 snapshot | Spearman ≥ 0.97 on `AdjEM` and tempo on the capture date; LK-3 and LK-4 pass |
| P1 | C51-09 | Freebuff | M | E2 and E3 on F1 and F2 (R-B if granted, else R-C) | Slopes with date-clustered intervals; PREREG hash precedes the run |
| P1 | C51-10 | Freebuff | M | E1, reliability by band and the U2 veto count on F1 and F2 | §10.5 G2 table |
| P2 | C51-11 | Freebuff | S | F4 PREREG and forward logger: per heavy-favourite leg, `kp_margin_gap`, `fav_to`, `fav_3par`, `kp_exp`, outcome | Hash committed before the first scored game; no scoring before 1,500 logged legs |
| P2 | C51-12 | OpenCode | S | Shadow sidecar `ncaab_kp_upset.json` per slate (`game_id, fav_side, upset_p_mkt, upset_p_kp, veto_gap, snapshot_id`) | Schema test; builders log what U2 would have removed. No live wiring |

Order: C51-01 to C51-05 today; C51-06 and C51-07; C51-08; C51-09 and C51-10; C51-11 runs from the first day C51-01 delivers.

---

## 12. Limits

- **Every game-level number that uses a KenPom value is in-sample and look-ahead**, because the only snapshot postdates every game. §7.4, §7.5 and the constants in §6.2 describe the snapshot; they do not forecast.
- **One book, one partial season.** The close is DraftKings as reported by ESPN, for 53 slate days. The game table and its de-vig are CLA-044's; I did not re-derive them.
- **40 upsets.** §7.5 has 72 cells and no correction; it can rule out only effects of about 4 pp per tercile.
- **Units marked [U]** (`Size` and `Exp` weighting, `BlockPct` denominator) are from memory. The scales were checked against the data; the exact definitions were not checked against vendor documentation.
- **The vendor archive in route R-B is unverified.** If it does not exist or the terms forbid it, the historical test runs on rebuilt ratings and says nothing about KenPom's own numbers.
- **`a_site` = 4.27 is inflated** by rating compression in a home-favourite-heavy schedule; do not reuse it.
- **No Python ran.** The module in §8 is a skeleton that has never executed. The `jq` programs for the join and the upset splits are saved; the profile and team-level programs were run inline and are described in the scripts README, not saved verbatim.

## Appendix: reproduction

Files under `research/claude_architect/reports/CLA-051_scripts/`:

| File | Content |
|---|---|
| `q01_build_wide.jq` | Joins the six CSVs and the CoS-100 crosswalk into one row per team |
| `kenpom_wide_2026-12-26.jsonl` | Its output: 365 rows, 130 keys. Regenerable |
| `q02_upset_splits.jq` | Joins the wide table to CLA-044's game table; fit statistics (§5.3, §6.2), KenPom bands (§7.4), tercile splits (§7.5) |
| `README.md` | Commands, and the definitions behind §3, §6.4 and §6.5 |

Inputs read: `data/_guardian_paid_feeds/kenpom/2026-12-26/*`, `data/_guardian_paid_feeds/manifest_2026-12-26.json`, `research/matchup_features/cos100_paid_feeds/` (crosswalk CSV, run notes), `research/claude_architect/reports/CLA-044_scripts/analysis_2027.jsonl`, and reports CLA-010, CLA-025, CLA-044. No SQLite database was opened.
