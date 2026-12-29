# CLA-094: Evolving-Hockey and KenPom integration for NHL and NCAAB tail legs

- **Author:** Claude Architect (Worker 6), 2026-12-26 PT. Research, specification and prototype only.
- **Method:** every number marked [M] was computed in this session with single-line `jq` on the feed CSVs and on JSON extracts saved by earlier briefs. Python, DuckDB and awk are refused in this runner, so no parquet file was read and **the Python prototype was written but not executed**.
- **Rule notes:** no SQLite database opened, no production file edited, no daemon touched, no order or RFQ, no network call, no commit. Files written: this report and `CLA-094_scripts/` beside it.
- **Labels:** **[M]** measured here; **[R]** read from a repo file or an earlier report; **[C]** arithmetic on M or R values; **[H]** design proposal; **[P]** assumed value.

## 0. Read this first

**The two feeds are clean and fully joinable, but each folder holds one snapshot (2026-12-26, 09:25 PT), so no feed column can be backtested. I tested leak-free stand-ins ("twins") built from our own box scores instead. One existing booster filter is supported by its twin, two are not, and no KenPom-style feature improves the NCAAB tail-leg table.**

1. **Coverage is complete.** Evolving-Hockey: 3 files, 1,591 rows, 32 teams, no empty cell. KenPom: 6 files, 365 teams; all 2,233 lined NCAAB games on disk have both teams once the ESPN-id crosswalk is used (a plain name match gets 1,908) (§2).
2. **The NHL booster builder already reads Evolving-Hockey in three places** (`research/live_snipe/tail_total_boosters.py`, BP-88): a team xG veto, a top-5-of-slate xG veto and a dual-backup goalie veto (§3).
3. **The two xG vetoes remove a lot and their twin separates nothing.** On the snapshot the 0.05 cut refuses 26.0% of all team pairs, and the top-5 rule refuses 48.6% of games on slates with more than five games. On tonight's 11-game slate the two rules refuse the same five games. The shot-volume twin of the top-5 rule: refused games hit NO Over 9.5 at 92.78%, kept games at 92.36% (2,595 games, three seasons). The vendor number itself correlates 0.21 with a team's actual goals per game, in-sample (§3.2, §4.2, §4.3).
4. **The dual-backup veto is supported, on a small sample.** With the builder's own rule applied as-of (starter's games under half of the team's busiest goalie, both teams), 118 games hit NO Over 9.5 at 86.4% against 93.1% for the other 2,732 (z = 2.1), and averaged 0.61 more goals. The gap shrinks each season (81.6%, 87.5%, 95.2%) and about a dozen cells were examined, so this is a reason to keep the veto, not a new edge (§4.4).
5. **The goalie veto has a hole.** The vendor file has no row for a goalie with one game. Eight goalies (seven starts) are missing this season, and the builder labels a missing starter "unknown", which never triggers the veto. The least established goalies are the ones that slip through (§3.3).
6. **Goalie quality is the one Evolving-Hockey number worth a place in the probability ranking.** Its twin was already tested in CLA-084 (worst third 92.85% against best third 96.41% on NO Over 10.5) [R]. The vendor value and our own goalie number correlate 0.77 to 0.79 (§4.5).
7. **KenPom adds nothing we can verify.** Twins of expected pace, tempo mismatch, efficiency gap and model-minus-spread were tested walk-forward on six tail legs: 24 comparisons, none better than the line-relative table by 2 standard errors, two worse. Heavy favourites (85%+) won 94.69% against 94.63% priced, and no twin tercile separates the upsets (§5.3, §5.4).
8. **The adjusted KenPom columns are the vendor's real content and cannot be twinned.** Raw efficiency margin explains 86% of `AdjEM` variance; the rest is opponent adjustment (SD 6.7 points per 100 possessions). Only a dated archive or forward logging can test it (§5.2).
9. **Deliverables:** exact feature definitions (§4.1, §5.1), the filter tier for each feature (§6), a shadow-output schema (§7), a prototype extractor with a self-test against the numbers here (§8), promotion and demotion criteria with the sample each needs (§9), and six tickets (§10).

**No edge over the market is claimed anywhere in this report.** The odds parquet is unreadable in this runner, so nothing here was compared with a price.

---

## 1. Scope and standing rules

- Sports: NHL and NCAAB only, both inside the six core sports. Nothing here touches soccer, tennis, UFC or any other sport.
- Every Kalshi parlay keeps Protected Picks enabled, and `*PROT` stays mandatory on every YES player prop. The features below apply to game-level legs and to goalie-dependent player legs; they change neither rule.
- Dabble slips are always exactly 16 legs. A feature can change which legs are chosen, never how many.
- Exposure: when a safer rung is at its exposure cap, switch to a different player (for a game-level booster, a different game). Do not drop to a tighter rung on the same player or game. This is why the size of the eligible pool matters in §3.2.
- Ranking uses the true hit probability and its calibration, not quote EV. Stakes are in dollars.
- Leak rule: a snapshot may be attached to a leg only if its `captured_at_utc` is earlier than the decision time. Backtests use chronological walk-forward splits with cut points from earlier data only.
- The owner's BP-85 rule (both NHL starters CONFIRMED, not before T−90) is untouched [R].

---

## 2. Inventory, coverage and missingness

### 2.1 Files [R: manifests; M: checks]

One snapshot folder per feed, both captured `2026-12-26T17:25:38Z` (09:25 PT). The manifest says `append_only: true`; no second date exists yet.

| Feed | File | Rows | Columns | Grain |
|---|---|---:|---:|---|
| Evolving-Hockey | `EH_gar_sk_stats_regular_2026-12-26.csv` | 759 | 18 | skater × team stint, goals above replacement |
| | `EH_rapm_sk_stats_ev_regular_2026-12-26.csv` | 755 | 15 | skater × team stint, even-strength RAPM per 60 |
| | `EH_gar_gl_stats_regular_2026-12-26.csv` | 77 | 16 | goalie × team stint |
| KenPom | `summary27.csv` | 365 | 16 | team: tempo, efficiency, raw and adjusted |
| | `offense27.csv`, `defense27.csv` | 365 each | 10 | team four factors |
| | `misc27.csv` | 365 | 35 | shooting splits, 3PA rate, steals, blocks |
| | `height27.csv` | 365 | 52 | height, experience, bench, continuity |
| | `pointdist27.csv` | 365 | 14 | share of points by shot type |

### 2.2 Evolving-Hockey [M]

| Check | Result |
|---|---|
| Field counts | Every row has its header's width (15, 16 or 18) |
| Empty, `NA`, `NULL` cells | 0 |
| Non-numeric value cells | 0 |
| Seasons | `26-27` only |
| Teams | 32; four use dotted codes (`L.A`, `S.J`, `T.B`, `N.J`) |
| Names with a parenthesised position | `Elias Pettersson (D)` VAN, `Erik Gustafsson (D)` L.A, `Daniil Tarasov (G)` DET |
| Goalies | 77 rows, 76 people (one two-team stint) |
| Smallest goalie row | 2 games, 54.9 even-strength minutes, 55 unblocked shots |
| Thin goalie samples | 13 rows under 200 unblocked even-strength shots, 23 under 400 |
| Tandems | In 16 of 32 teams the busiest goalie has under 60% of the minutes |

Join to our own goalie logs (`CLA-060_scripts/goalie_games.jsonl`, 84 goalies with ice time, 600 games to Dec 22):

- 75 of 76 vendor goalies match on a letters-only name. The 76th is `Daniil Tarasov (G)`; stripping the parenthesis makes it 76 of 76.
- Games played agree exactly for 74 of the 75 and differ by one for the other, so the vendor `GP` is appearances and the snapshot runs through game 600.
- **Eight goalies in our logs have no vendor row.** Each has exactly one appearance (seven starts, one relief): Reimer and S. Martin (NYR), Sogaard (TBL), Kolosov (PHI), Sergeev (CGY), M. Murray (NSH), George (LAK), Black (FLA). The export appears to drop goalies below two games.
- Not in the capture at all [R: CLA-049 §1.2]: individual xG, shot rates, goals saved above expected, power-play and penalty-kill ice time, any team table.

### 2.3 KenPom [M]

| Check | Result |
|---|---|
| Teams | 365 in each file, no duplicate |
| Value columns | 125, of which 62 are ranks [R: CLA-051 §1] |
| Null columns | `DFP` is `NULL` in all 365 rows |
| Other missing cells | 2 (`Continuity` and its rank for West Florida, string `NA`) |
| Unit quirk | `StlRate` and `OppStlRate` are fractions; every other rate is a percentage [R: CLA-051 §2.3] |
| Crosswalk to ESPN ids | 365 of 365 (339 by normalised name, 26 by alias) [R: CoS-100 crosswalk in `CLA-051_scripts/kenpom_wide_2026-12-26.jsonl`] |
| Lined games with both teams | **2,233 of 2,233** (CLA-085 matched 1,908 with no alias table) |
| Division I games with both teams | 2,234 of 2,234, through Dec 23 |
| Games per team behind the numbers | 8 minimum, 12 median, 16 maximum |
| Teams idle since Dec 16 | 8 |
| Not in the feed | strength of schedule, luck, record, games played, dated history, player rows [R: CLA-051 §2.2] |

### 2.4 What one snapshot allows

A snapshot taken on Dec 26 contains every earlier game's result. Joining it to those games leaks: CLA-085 measured a correlation of 0.49 between the KenPom-implied total minus the close and the total residual, all of it leak [R]. So this report does three things instead:

1. Measures what the feed values look like today and how the booster code uses them (§3).
2. Measures how closely our own as-of numbers track the feed values on the snapshot date (fidelity, §4.2, §5.2).
3. Tests the as-of twins walk-forward (§4.3, §4.4, §5.3, §5.4).

A twin result is evidence about the idea, not about the vendor column. Where the twin tracks the vendor number poorly, that is stated.

---

## 3. How the feeds reach the booster filters today

### 3.1 The hooks [R: `research/live_snipe/tail_total_boosters.py`, 1,281 lines, commit `e5fe9f6c9`, unmodified in the working tree at 8:19 PM PT]

| Hook | Code | What it computes | What it does |
|---|---|---|---|
| Team xG | `load_evolving_hockey_xg`, lines 500–536 | Per team, the ice-time-weighted mean of skater RAPM `xGF/60` and `xGA/60`; the pair value is the sum of both columns over both teams | `check_nhl_xg`, lines 870–896: refuse when the pair value exceeds 0.05 (`NHL_XG_RAPM_MAX_COMBINED`); also refuse the five highest pair values on a slate of more than five games. Missing data refuses (fail-closed) |
| Goalie role | `load_goalie_roles`, lines 463–497 | Per goalie, `starter` if `GP` is at least 0.50 of the team's highest `GP`, else `backup` | `check_nhl_goalies`, lines 769–793: refuse when both starters are `backup` |
| Snapshot choice | both loaders | The slate date's folder; otherwise the last folder by name | No capture-time or age check |

There is no NCAAB branch in the builder and no KenPom reader. CLA-085 found every NCAAB tail leg is refused by the pre-placement gate [R], so KenPom features are shadow-only today. `research/live_snipe/prewarm_pool.py:62` also names the feed folder; it was not audited here.

`xGA/60` is signed so that a negative value is good defence [R: CLA-049 §2.1]. The pair value is therefore an event level: strong offence and weak defence both raise it.

### 3.2 What the xG veto does on the snapshot [M]

Team value (the builder's number), 32 teams: mean +0.0067, SD 0.0413.

| Lowest five | Value | Goals per game, both sides | | Highest five | Value | Goals per game, both sides |
|---|---:|---:|---|---|---:|---:|
| EDM | −0.0814 | 6.31 | | ANA | +0.0511 | 7.21 |
| DAL | −0.0464 | 5.83 | | BUF | +0.0528 | 6.54 |
| OTT | −0.0445 | 5.95 | | WSH | +0.0781 | 6.85 |
| MIN | −0.0407 | 6.21 | | CGY | +0.0795 | 6.11 |
| LAK | −0.0401 | 6.49 | | CAR | +0.0993 | 6.11 |

- Five teams exceed 0.05 on their own, so any game involving one of them needs an opponent below zero to pass.
- Over all 496 possible pairs: mean +0.013; 10th, 50th and 90th percentiles −0.061, +0.011, +0.090. **129 pairs (26.0%) exceed the 0.05 cut.**
- The value is not centred and is a per-skater mean, not a five-skater sum, so 0.05 has no natural meaning. It sits 0.63 pair standard deviations above the pair mean [C].
- **Tonight (Dec 26, 11 games):** five games exceed 0.05 and the same five are the slate's top five, so the two rules refuse 5 of 11 before any other filter (§4.7).

### 3.3 Defects found [R against M]

| # | Finding | Evidence | Consequence |
|---|---|---|---|
| D1 | A starter with no vendor row is labelled `unknown`, and `unknown` never counts toward the dual-backup veto (`_goalie_role`, lines 759–766) | Eight goalies with one game have no row; seven starts this season | The veto fails open for debutants and emergency starters |
| D2 | No capture-time or age check on the snapshot | Fallback is "last folder by name" | A stale file is used silently if the daily capture stops; a regrade of an old slate would read a later snapshot |
| D3 | The xG vetoes have no supporting evidence and remove a large share of games | §3.2, §4.2, §4.3 | Fewer eligible games; under the exposure rule this pushes boosters toward whatever games remain |
| D4 | Comment and constant disagree at line 43 (`0.50` in code, "40%" in the comment) | Read directly | The twin test in §4.4 used 0.50, the value in force |
| D5 | Vetoed games leave no graded record | No shadow writer in the module | The veto can never be evaluated forward unless refused candidates are logged with their outcome (§7) |

The parenthesised goalie name (`Daniil Tarasov (G)`) is **not** a defect in production: `_norm_name` (lines 160–164) already strips parentheses. It did break a naive name key in this session, so the prototype strips it too.

---

## 4. NHL: feature map and evidence

### 4.1 Feature definitions

From `EH_rapm_sk_stats_ev_regular_*.csv` (team features) and `EH_gar_gl_stats_regular_*.csv` (goalie features). `w_i` is a skater's even-strength `TOI`; sums run over a team's rows; a bar is the league ice-time-weighted mean.

| Feature | Definition | Use |
|---|---|---|
| `eh_ev_pair_bp88` | Σ over both teams of `Σ w_i·(xGF/60_i + xGA/60_i) / Σ w_i` | Replica of the builder's number, for audit |
| `eh_ev_rank_on_slate` | Rank of the above among the slate's games, 1 = highest | Replica of the top-5 rule |
| `eh_evt5_pair` | Σ over both teams of `5·[(xGF − x̄GF) + (xGA − x̄GA)]`, each term the team's weighted mean | Centred five-skater version, in xG per 60 |
| `eh_cf5_ca5_pair` | Same with `CF/60` and `CA/60` | Shot-volume version; `CA` converts to unblocked shots at 0.917 [R: CLA-049 §2.4] |
| `eh_*_gp_share` | Goalie `GP` ÷ highest `GP` on his team | Role input |
| `eh_*_role` | `starter` if share ≥ 0.50, `backup` below, **`absent` when the named starter has no row** | `absent` counts as backup (fixes D1) |
| `eh_max_gp_share` | Higher of the two starters' shares | Banded check of the dual-backup cell |
| `q_shr` (per goalie) | `(EVD_GAR − L·FA_EV) / (FA_EV + 4,200)`, with `L = ΣEVD_GAR / ΣFA_EV = 0.005904` [M] | Goals saved per unblocked even-strength shot relative to average, shrunk [R: CLA-049 §3.2 for the 4,200] |
| `eh_gq_pair` | `q_shr` of away starter + `q_shr` of home starter; higher is better | Goalie-quality flag input |
| `eh_min_fa_ev` | Smaller `FA_EV` of the two starters | Sample-size guard |
| `fa60_ev` (per goalie) | `60·FA_EV / TOI_EV` | Workload for saves legs |

### 4.2 Fidelity: does the vendor number track what happened? [M]

Thirty-two teams, 34 to 40 games each, whole season to date on both sides (so these are in-sample ceilings):

| Vendor team value | Our number | Correlation |
|---|---|---:|
| xG event (`xGF/60 + xGA/60`, the builder's value) | Goals per game, both sides | **0.21** |
| xG event | Shots on goal per game, both sides | 0.49 |
| Corsi event (`CF/60 + CA/60`) | Shots on goal per game, both sides | 0.74 |
| Goals event (`GF/60 + GA/60`) | Goals per game, both sides | 0.71 |
| (our shots per game) | Goals per game, both sides | 0.19 |

- Teams ranked by the builder's value and cut into thirds averaged 6.27, 6.34 and 6.44 goals per game. That is 0.17 goals between the low and high thirds, with the leak in its favour.
- The team with the highest value (CAR) is at 6.11 goals per game, below the league mean; its value comes from offence (+0.149) with good defence (−0.049).

Goalies (59 with at least 300 unblocked shots): vendor quality per shot against our raw save-rate difference, r = 0.77; both shrunk, r = 0.79. The SD of the shrunk vendor value is 0.0012 goals per unblocked shot, about 0.04 goals per game at 33 shots [C], which matches CLA-049's "a goalie swap is worth 0.04 goals for the median team" [R].

### 4.3 Walk-forward twin of the xG vetoes [M]

Twin: `evt` = both teams' as-of average of total shots on goal per game (both sides), each shrunk with 10 games at the running league mean. Table: `CLA-094_scripts/nhl_twin.jsonl`, 3,223 games (2024-25, 2025-26, 2026-27 to Dec 22). The twin correlates 0.49 with the vendor xG value, so it is a partial stand-in.

**Top-5-of-slate rule** (needs no cut points; all three seasons). 252 of 428 slates have more than five games; they hold 2,595 games and the rule refuses 1,260 of them (48.6%).

| | Games | NO Over 9.5 hit % | Busts | NO Over 10.5 hit % |
|---|---:|---:|---:|---:|
| Refused (top five by twin) | 1,260 | 92.78 | 91 | 95.48 |
| Kept | 1,335 | 92.36 | 102 | 95.13 |

Difference on 9.5: +0.4 ± 1.0 points in favour of the **refused** games.

**Level cut** (test seasons 2025-26 and 2026-27, 1,740 games; cut points from earlier seasons; both teams with five earlier games):

| Bin by earlier-season terciles | Games | NO Over 9.5 hit % | NO Over 10.5 hit % |
|---|---:|---:|---:|
| Low | 1,223 | 92.80 | 95.01 |
| Middle | 384 | 92.71 | 94.53 |
| High | 133 | 93.23 | 94.74 |

- Brier score for the Over 9.5 probability: tercile table 0.06677, base rate 0.06669; difference +0.00009 ± 0.00010 (date-clustered). No gain.
- A cut at the earlier seasons' 74th percentile (the share the 0.05 rule refuses today) flagged only 88 test games, because league shot volume fell each season (mean twin 113.7, 111.5, 109.7). Those 88 hit 95.45% against 92.68% for the rest. **A fixed level threshold drifts; a within-slate rank does not.** The builder's 0.05 is a fixed level on a number that moves with the season.

CLA-084 did find a signal in recent goals (lowest third of last-10 totals 94.81% against 91.81% for the highest, z = 2.6) [R]. Shot volume and the xG event level are different quantities from that, and neither twin shows it.

### 4.4 Walk-forward twin of the dual-backup veto [M]

Twin: the builder's rule computed as-of. Share = the starter's appearances this season before the game ÷ the largest such count on his team; unknown until that largest count reaches 5. Both shares are known for 2,850 games.

| Higher of the two shares | Games | Over 9.5 busts | NO Over 9.5 hit % | NO Over 10.5 hit % |
|---|---:|---:|---:|---:|
| Under 0.25 | 17 | 1 | 94.1 | 100.0 |
| 0.25 to 0.50 | 101 | 15 | **85.1** | 87.1 |
| 0.50 to 0.75 | 183 | 11 | 94.0 | 95.6 |
| 0.75 to 1.00 | 2,549 | 177 | 93.1 | 95.7 |
| **Both under 0.50 (the veto)** | **118** | **16** | **86.44** | **88.98** |
| All others | 2,732 | 188 | 93.12 | 95.68 |

- Veto cell against the rest: 6.7 points on 9.5 (z = 2.1), 6.7 on 10.5 (z = 2.3), 10.3 on 8.5 (72.88% against 83.13%, z = 2.5). Mean total 6.77 goals against 6.16.
- The 95% interval for the 9.5 cell is 79.1% to 91.5% [C].
- The cut is not a threshold artefact: the band just above it (0.50 to 0.75) is normal at 94.0%.
- By season the cell hit 81.6% (9 busts in 49), 87.5% (6 in 48) and 95.2% (1 in 21). The rest hit 93.6%, 93.2% and 91.7%. The effect is carried by the first two seasons.
- One backup shows nothing: by the lower of the two shares the hit rates are 92.8%, 91.8%, 93.9% and 92.9%.
- The veto cell has worse goalies on the CLA-084 quality number (0.2065 against 0.2007, about 0.65 SD), so part of this is goalie quality.
- About a dozen cells were examined in §4.3 and §4.4. One at z ≈ 2 is expected by chance roughly one time in three [C]. CLA-084's related test (neither starter the rolling No.1, 570 games) gave −2.0 ± 1.5 points [R].

**Reading:** keep the veto. It costs 3.7% of games and the only evidence available points the right way. It is not strong enough to price: do not treat a non-vetoed game as safer than the base table says.

### 4.5 Goalie quality [R, with M fidelity]

CLA-084 tested the as-of twin (`gq`, the two starters' shrunk goals against per shot) on 1,740 walk-forward games: NO Over 10.5 hit 96.41% in the best third and 92.85% in the worst (z = 2.8); on 9.5 the gap is 1.7 points (z = 1.2). A walk-forward logistic model did not beat the base rate on Brier score (−0.0001 ± 0.0002) [R]. The vendor value tracks our goalie number at r = 0.77 to 0.79 (§4.2), so it can be logged beside the twin and compared forward. It does not replace it: the twin has a three-season record and the vendor value has none.

### 4.6 Goalie-dependent legs other than totals

| Leg family | Feed feature | Expected size | Status |
|---|---|---|---|
| NO Over 9.5 / 10.5 (KXNHLTOTAL) | `eh_gq_pair`, roles | §4.4, §4.5 | Veto (roles), red flag (quality) |
| Goalie saves | The goalie's own `fa60_ev` (league level 40.0 unblocked shots per 60 [R: CLA-049 §2.2]) and the opponent's `cf5` for shot generation. Shots on goal and saves are not in the feed | Not tested | Shadow log only |
| Skater points, goals, shots against a goalie | Opposing `q_shr` | 0.3 points on the commonly logged NO 2+ points leg; 0.7 on a moneyline [R: CLA-049 §0] | Too small to act on; shadow log only |
| YES player props | Same | Same | `*PROT` stays mandatory; no change |

### 4.7 Worked example: tonight's slate through the features [M]

Snapshot captured 09:25 PT; first puck drop 15:00 PT, so the snapshot is eligible for all 11 games. Goalies and statuses are from `research/nhl/near_tip/nhl_near_tip_2026-12-26.json`. All 22 named goalies have a vendor row.

| Game | Pair value | Slate rank | Over 0.05 | Away role (share) | Home role (share) | `eh_gq_pair` |
|---|---:|---:|---|---|---|---:|
| PIT@CAR | +0.1362 | 1 | yes | starter (1.00) | starter (1.00) | +0.0004 |
| CBJ@WSH | +0.1047 | 2 | yes | starter (0.95) | starter (1.00) | −0.0009 |
| NJD@BUF | +0.0674 | 3 | yes | starter (1.00) | starter (0.67) | +0.0027 |
| VAN@CGY | +0.0657 | 4 | yes | starter (1.00) | starter (1.00) | +0.0003 |
| NYI@BOS | +0.0635 | 5 | yes | starter (0.54) | **backup (0.44)** | +0.0019 |
| DET@NSH | +0.0325 | 6 | no | **backup (0.37)** | starter (1.00) | +0.0012 |
| WPG@MIN | −0.0011 | 7 | no | starter (1.00) | starter (1.00) | +0.0024 |
| UTA@LAK | −0.0232 | 8 | no | starter (1.00) | starter (0.71) | +0.0001 |
| TOR@MTL | −0.0261 | 9 | no | starter (0.95) | starter (0.65) | +0.0021 |
| VGK@SJS | −0.0344 | 10 | no | starter (0.95) | starter (0.59) | +0.0009 |
| TBL@FLA | −0.0362 | 11 | no | starter (1.00) | starter (1.00) | +0.0016 |

No dual backup tonight. The xG rules refuse five games; the goalie rule refuses none. This is a statement about the rules, not a forecast of these games.

---

## 5. NCAAB: feature map and evidence

### 5.1 Feature definitions

`f` is the favourite, `d` the underdog, a bar is the mean over the 365 teams of the snapshot (`AdjTempo` 68.4269, `AdjOE` 107.7009 [R: CLA-051 §2.3]).

| Feature | Definition | Leg families it speaks to |
|---|---|---|
| `kp_pace_exp` | `AdjTempo_f · AdjTempo_d / T̄` | Tempo-driven totals: NO Over line + 25/30/35, YES Over line − 25/30 |
| `kp_tempo_mismatch` | `|AdjTempo_f − AdjTempo_d|` | Same |
| `kp_total` | `kp_pace_exp · (AdjOE_f·AdjDE_d + AdjOE_d·AdjDE_f) / (Ē · 100)` | Same |
| `kp_total_gap` | `kp_total − closing total` | Same |
| `kp_em_gap` | `AdjEM_f − AdjEM_d` | Favourites: NO favourite + 20/25, NO underdog by over 10.5/15.5/20.5, favourite moneyline 85%+ |
| `kp_margin` | `kp_pace_exp · (AdjOE_f·AdjDE_d − AdjOE_d·AdjDE_f) / (Ē · 100)`, plus 3.3 when the favourite is at home, minus 3.3 when the underdog is, 0 on a neutral floor [R: CLA-085 §6.3] | Same |
| `kp_margin_gap` | `kp_margin − closing spread` (spread = points the favourite gives) | Same |
| `kp_fav_to`, `kp_dog_forced_to` | `off_TOPct` of the favourite, `def_TOPct` of the underdog | Favourite upset risk (lead from CLA-051 and CLA-085) |
| `kp_3par_sum`, `kp_ftr_sum` | `FG3Rate_f + FG3Rate_d`; `off_FTRate_f + off_FTRate_d` | Total variance |
| `kp_fav_exp`, `kp_fav_continuity` | `Exp`, `Continuity` of the favourite | Favourite upset risk |

Loader rules [R: CLA-051 §2.3]: drop every rank column and `DFP`; read `NA` and `NULL` as null, never 0; prefix the four-factor files `off_` and `def_`; multiply the two steal rates by 100; join on ESPN id through the crosswalk, never on the display name.

### 5.2 Fidelity: what a twin can and cannot stand in for [M]

| Pair | Correlation (365 teams) |
|---|---:|
| Our season pace (mean possessions per 40 over Division I games) vs `Tempo` | 0.972 |
| Our season pace vs `AdjTempo` | 0.928 |
| `Tempo` vs `AdjTempo` (inside the feed) | 0.959 |
| Raw `OE − DE` vs `AdjEM` | 0.928 |
| `OE` vs `AdjOE`; `DE` vs `AdjDE` | 0.949; 0.906 |

- The opponent adjustment moves a team's margin by 6.67 points per 100 possessions (SD), against an `AdjEM` SD of 13.59 [R for the latter]. About 14% of `AdjEM` variance is not in the raw margin [C].
- The tempo adjustment is small: SD 0.89 possessions.
- CLA-061 showed our box sums reproduce the feed's raw rates at r ≥ 0.9993 [R]. So twins cover the raw columns well, the tempo column closely and the adjusted efficiency columns only in part. **A null twin result does not clear or condemn the adjusted columns.**

### 5.3 Walk-forward twins on tail totals and NO favourite legs [M]

Source: `CLA-061_scripts/feat.jsonl` (2,233 lined games, as-of features). Six weekly test blocks from Nov 15. For each block the tercile cut points and the per-tercile hit rates come only from games before the block; the tercile rate is shrunk toward the pooled rate with 50 pseudo-games. Baseline: the pooled line-relative rate from the same training games (CLA-085's table). Pace and mismatch have 1,630 test games; the two efficiency features need four earlier games per team and 150 training games, leaving 983 test games in four blocks.

Twins: `pace` = expected possessions (`nhat`); `mis` = |tempo difference|; `emg` = raw efficiency-margin gap; `mgap` = `emg · pace / 100 − closing spread`.

Hit % by tercile (low / middle / high), then Brier difference × 10⁴ (feature table minus baseline; negative is better) ± date-clustered SE:

| Leg | `pace` (754 / 443 / 433) | `mis` (227 / 505 / 898) | `emg` (282 / 299 / 402) | `mgap` (362 / 320 / 301) |
|---|---|---|---|---|
| NO Over + 25 | 93.9 / 91.0 / 93.5; +0.8 ± 0.5 | 93.0 / 91.1 / 94.1; **+2.0 ± 0.9** | 93.3 / 90.3 / 96.3; −3.3 ± 2.1 | 93.9 / 94.1 / 92.7; +2.2 ± 2.7 |
| NO Over + 30 | 95.9 / 95.3 / 96.5; +0.4 ± 0.4 | 94.7 / 94.5 / 97.0; +1.1 ± 0.6 | 95.4 / 92.6 / 97.8; +0.6 ± 1.3 | 95.6 / 96.3 / 94.7; +0.3 ± 0.5 |
| YES Over − 25 | 94.3 / 94.1 / 93.5; +0.6 ± 1.0 | 93.4 / 92.7 / 95.0; −1.2 ± 1.2 | 92.9 / 94.7 / 93.8; +0.1 ± 1.8 | 93.1 / 95.6 / 92.7; +2.8 ± 1.6 |
| YES Over − 30 | 97.1 / 97.7 / 95.4; −0.2 ± 0.7 | 96.5 / 96.8 / 96.9; +0.4 ± 0.5 | 96.5 / 97.7 / 96.0; +0.2 ± 1.0 | 95.9 / 97.5 / 96.7; +0.6 ± 0.7 |
| NO favourite + 20 | 95.5 / 94.8 / 93.3; +0.8 ± 1.2 | 94.3 / 95.5 / 94.4; **+1.2 ± 0.6** | 96.1 / 93.3 / 94.8; −0.5 ± 1.4 | 94.8 / 95.3 / 94.0; +0.7 ± 0.8 |
| NO favourite + 25 | 98.1 / 97.7 / 96.8; 0.0 ± 0.5 | 99.1 / 97.4 / 97.4; −0.1 ± 0.2 | 97.9 / 97.0 / 97.8; +0.2 ± 0.6 | 98.1 / 97.5 / 97.0; +0.3 ± 0.5 |

Baseline Brier scores on the 1,630 games: NO Over + 25 0.0652, + 30 0.0394; YES Over − 25 0.0560, − 30 0.0309; NO favourite + 20 0.0500, + 25 0.0228. Realised against baseline-predicted: NO Over + 25 93.01% against 93.86%; NO favourite + 20 94.72% against 95.38% (the same figures as CLA-085 §5.6, which confirms the legs are defined the same way).

Reading:

- **24 comparisons: none improves on the baseline by 2 SE. Two are worse by 2 SE** (tempo mismatch on NO Over + 25 and on NO favourite + 20).
- The best case is the efficiency gap on NO Over + 25 (−3.3 ± 2.1, 1.6 SE). Its high tercile is the blowout games, which CLA-085 already found at 96.4% through the closing spread (spread 25 or more) [R]. It restates the spread.
- Fast expected pace goes with more NO favourite + 20 busts (6.7% against 4.5%, z = 1.5), the same direction CLA-085 saw. It is not significant and does not improve the Brier score.
- Tempo is priced: no pace tercile moves a total leg.

### 5.4 Heavy favourites on the moneyline [M]

Baseline: the power-de-vigged closing probability `p`. Favourites at `p ≥ 0.85`: 753 games, won 94.69% against 94.63% priced (CLA-051 found the same [R]).

Walk-forward by twin tercile (cut points and shifts from earlier heavy favourites; won % / priced %):

| Twin | Test games | Low | Middle | High | Brier, price | Brier, price + tercile shift | Difference ± SE |
|---|---:|---|---|---|---:|---:|---:|
| `pace` | 471 | 93.4 / 94.0 | 95.0 / 93.8 | 95.1 / 94.2 | 0.0513 | 0.0515 | +0.00016 ± 0.00013 |
| `emg` | 303 | 91.8 / 90.9 | 96.0 / 93.4 | 95.8 / 95.9 | 0.0477 | 0.0480 | +0.00024 ± 0.00025 |
| `mgap` | 303 | 98.6 / 97.1 | 95.9 / 94.0 | 90.9 / 91.5 | 0.0477 | 0.0478 | +0.00008 ± 0.00044 |

No tercile departs from its price by more than sampling error, and every adjusted Brier score is slightly worse. For a priced favourite leg, the price is the probability.

By-product, not investigated further: over all 2,065 favourites with a moneyline, the favourite won 73.46% against 75.94% priced (z = −2.6); the shortfall is entirely below 85% (61.3% against 65.2% on 1,312 games [C]). Tail legs sit above 85%, where the price is exact, so this does not affect the boosters. It deserves its own check before any favourite leg under 85% leans on the de-vigged price.

### 5.5 What this leaves for KenPom

The fields that carry something our box scores cannot rebuild are `AdjOE`, `AdjDE`, `AdjEM` and, to a small degree, `AdjTempo`. They are worth logging every day from now. They are not worth a filter until a dated archive or about ten weeks of forward rows exist (§9).

---

## 6. How the features feed the booster filters [H]

### 6.1 Tier of each feature

| Tier | Meaning | NHL | NCAAB |
|---|---|---|---|
| **Gate** | Refuses the leg | Existing and unchanged: BP-85 goalie confirmation; rung 9.5 or higher; consensus total ≤ 6.0; ask and model floors [R]. New for feed data: snapshot captured before the decision and no older than 36 h, else feed features are null | Existing gate refuses every NCAAB tail leg [R] |
| **Veto with twin support** | Refuses; evidence points the right way | `flag_dual_backup`, with `absent` counted as backup (D1) | none |
| **Red flag** | Demotes in ranking; does not refuse | Goalie quality: the as-of `gq` rule from CLA-084 §7.2 [R] stays the trigger; `eh_gq_pair` is logged beside it | none |
| **Shadow only** | Logged with the outcome; no effect | `eh_ev_pair_bp88`, `eh_ev_rank_on_slate`, `eh_evt5_pair`, `eh_cf5_ca5_pair`, `eh_min_fa_ev`, `fa60_ev` | every `kp_*` field |
| **Existing veto without support** | In production today; owner's decision | `nhl_high_event_xg` and `nhl_top5_shootout_matchup` (§3.2, §4.3) | none |

### 6.2 Probability rule

- The hit probability used for ranking and sizing is the base table: CLA-084 §7.3 for NHL totals and CLA-085 §8.3 for NCAAB [R]. **No paid-feed feature changes that probability until it passes §9.**
- A game that passes the xG vetoes is not safer than the table says. The twin shows no difference between passed and refused games.
- A dual-backup game, if it were ever allowed, should be carried at 86% on NO Over 9.5 (interval 79% to 92%), not 93%.

### 6.3 What a mislabelled leg costs, in dollars [C]

Adding an independent booster with hit probability `h` at ask `a` multiplies a ticket's expected return by `h / a`. Take a $20 ticket that pays $100 and wins 30% of the time: expected return $30.00.

| Booster | `h` | Ask | Payout becomes | Expected return | Change |
|---|---:|---:|---:|---:|---:|
| Ordinary NO Over 9.5 | 0.930 | 92¢ | $108.70 | $30.33 | +$0.33 |
| Dual-backup game, priced the same | 0.864 | 92¢ | $108.70 | $28.19 | −$1.81 |

The 92¢ ask is CLA-084's "about fair" level [R]. Whether the market already lowers the ask in dual-backup games is unknown here; the consensus-total gate would catch part of it.

### 6.4 Why the unsupported vetoes are not free

They do not raise the hit rate (§4.3), and on a big slate they halve the pool. Under the exposure rule a capped game is replaced by a different game, not a tighter rung, so a smaller pool means the replacement is more often a game carrying a goalie flag or a thin price. Recommendation to the owner and Bet Placer: keep the two xG rules running for now, log every refused game with its outcome (D5), and apply the demotion test in §9.3. This report changes no production file.

---

## 7. Shadow-output schema [H]

One JSON line per candidate leg at decision time, appended to `research/shadow/paid_feed_features/<sport>_<slate-date>.jsonl`; graded in place after settlement by filling `outcome` and `graded_utc`. **Refused candidates are written too**, with their refusal reasons, or the vetoes can never be scored.

| Field | Type | Note |
|---|---|---|
| `schema` | string | `cla094.v1` |
| `sport` | `nhl` or `ncaab` | |
| `game_id`, `ticker`, `side`, `rung` | string, string, string, number | Passed through from the candidate |
| `decision_utc` | ISO time | When the candidate was built |
| `ask`, `bid`, `p_base` | number | Quote and base-table probability at decision time |
| `gate_reasons` | list of strings | Every reason the builder refused the leg; empty if eligible |
| `snapshot_id` | string | `<source>:<folder date>` |
| `snapshot_captured_utc`, `snapshot_age_h`, `snapshot_stale` | ISO time, number, bool | Stale above 36 h |
| `features_eligible` | bool | False when stale or no earlier snapshot exists |
| NHL: `eh_ev_pair_bp88`, `eh_ev_rank_on_slate`, `eh_slate_games`, `eh_evt5_pair`, `eh_cf5_ca5_pair` | number | §4.1 |
| NHL: `eh_away_role`, `eh_home_role`, `eh_away_gp_share`, `eh_home_gp_share`, `eh_max_gp_share` | string, number | Roles: `starter`, `backup`, `absent`, `unnamed` |
| NHL: `eh_gq_pair`, `eh_gq_cut_low`, `eh_min_fa_ev` | number | Cut = lower-third point of pair sums of the 32 busiest goalies in the snapshot |
| NHL: `twin_gq`, `twin_sc10`, `twin_evt` | number | As-of twins from our own data, same game |
| NHL flags: `flag_eh_high_event`, `flag_eh_top5`, `flag_dual_backup`, `flag_goalie_absent`, `flag_goalie_quality_low` | bool | Logged, not applied by the logger |
| NCAAB: `kp_matched`, `kp_pace_exp`, `kp_tempo_mismatch`, `kp_total`, `kp_total_gap`, `kp_em_gap`, `kp_margin`, `kp_margin_gap`, `kp_fav_to`, `kp_dog_forced_to`, `kp_3par_sum`, `kp_ftr_sum`, `kp_fav_exp`, `kp_fav_continuity` | bool, number | §5.1 |
| NCAAB: `twin_pace`, `twin_mis`, `twin_emg`, `twin_mgap` | number | As-of twins, same game |
| `outcome` | 0, 1 or null | 1 = leg hit |
| `final_total`, `final_margin`, `went_ot` | number, number, bool | Filled at grading |
| `graded_utc` | ISO time | |

NCAAB tercile flags are not stored. They are computed at analysis time from earlier rows, the way §5.3 does, so a cut point never uses later games.

---

## 8. Prototype [H; not executed]

`CLA-094_scripts/cla094_paid_feed_features.py` (standard library only).

| Function | Does |
|---|---|
| `pick_snapshot(source, decision_utc)` | Latest folder whose manifest capture time is before the decision; returns age and a stale mark; never a later folder (fixes D2) |
| `eh_team_table(dir)` | Per team: `ev_bp88` (the builder's number) and the centred five-skater sums |
| `eh_goalie_table(dir)` | Per goalie stint: share, role, `q_shr`, `fa60_ev`; league constant; quality cut |
| `goalie_features(table, team, name)` | Lookup with the parenthesis-safe name key; a named starter with no row is `absent` (fixes D1) |
| `nhl_shadow_rows(games, snap, decision)` | §7 NHL fields and flags, including slate rank |
| `kenpom_table(dir)` | Wide team table with the loader rules of §5.1 |
| `ncaab_features(...)`, `ncaab_shadow_rows(...)` | §5.1 fields through the ESPN-id crosswalk |
| `selftest()` | 19 checks against numbers measured here |

Golden values in the self-test [M]: no snapshot is returned for a decision time before capture; 32 teams; CAR `ev_bp88` 0.0993 and EDM −0.0814; team mean 0.006712; 129 of 496 pairs above 0.05; 77 goalie rows; league constant 0.005904; 55 starters; Tarasov found on DET; Reimer `absent` on NYR; 365 KenPom teams; league `AdjTempo` 68.4269 and `AdjOE` 107.7009; no `DFP` and no rank column; West Florida `Continuity` null; Air Force steal rate between 5 and 20.

Because the file could not be run here, treat a failing self-test as a defect in the prototype, not in the numbers. The exact `jq` programs behind every table are in `CLA-094_scripts/README.md`.

---

## 9. Promotion and demotion criteria [H; sample sizes C]

### 9.1 Stages

| Stage | Effect | Entry test |
|---|---|---|
| 0 → 1: shadow logging | None | Prototype self-test passes; 14 consecutive daily snapshots captured before 10:00 PT; team coverage ≥ 98% and named-starter coverage ≥ 95% on each slate |
| 1 → 2: ranking tie-break | Orders otherwise equal candidates | ≥ 300 graded shadow rows for the leg family with the feature present; flagged-minus-unflagged bust gap has the twin's sign with one-sided z ≥ 1.64; no calibration bin of 200+ legs off by more than 1.5 points |
| 2 → 3: red flag with its own probability row | Demotes; changes `p` | Brier score of the flagged table beats the base table by ≥ 2 date-clustered SE; same sign in both halves of the sample; busts printed by finer band on both sides of the cut show no threshold artefact |
| 3 → 4: veto | Refuses | Flagged bust rate at least 1.5 times the unflagged rate, 97.5% lower bound of the gap above zero, and the owner's sign-off |

A feature is judged on hit rate, calibration and Brier score. Quote EV is not a criterion at any stage.

### 9.2 What the remaining season can and cannot show

Smallest bust-rate gap detectable with 80% power at one-sided 5%:

| Test | Sample to season end [P] | Detectable gap | Twin estimate |
|---|---|---:|---:|
| NHL xG 0.05 veto on NO Over 9.5 | 712 games; 185 refused, 525 kept | 5.6 points | 0 |
| NHL dual backup | about 26 games | 13 points | 6.7 |
| NHL dual backup, two more seasons | about 75 games | 7.7 points | 6.7 |
| NHL goalie-quality thirds on 10.5 | 237 per third | 4.9 points | 3.6 [R] |
| NCAAB tercile flag on NO Over + 25 | about 3,000 lined games | 2.4 points | under 1 |
| NCAAB tercile flag on NO favourite + 20 | same | 2.1 points | 2.2 (pace) |
| NCAAB heavy-favourite flag | about 990 games | 3.8 points | under 1 |

The NHL feed features cannot be confirmed forward this season. The only route with power is an archive: prior-season final tables from Evolving-Hockey applied to the following season (ticket T2). NCAAB has the volume for a forward answer by early March.

### 9.3 Demotion test for the existing xG vetoes

After 400 graded NHL candidates with the refusal logged: if refused games do not hit NO Over 9.5 at least 1 point less often than kept games, recommend to the owner that both xG rules become shadow flags. With 712 games left, at about 50 a week, this reaches 400 in late February [P].

---

## 10. Tickets

| # | Ticket | Owner | Why |
|---|---|---|---|
| T1 | Keep the daily capture of both folders before 09:30 PT; alert when no new folder exists by 10:00 PT | Guardian | One snapshot is not a history; every forward test starts from the second day |
| T2 | One-off pull of Evolving-Hockey prior-season final tables (same three exports, 2023-24 to 2025-26) and, if the subscription has them, the goalie standard and team tables | Guardian | The only powered test of the NHL features (§9.2); CLA-049 §10 lists the exports [R] |
| T3 | KenPom dated ratings archive, if the subscription exposes it | Guardian | Tests the adjusted columns (§5.2); CLA-051 §10 [R] |
| T4 | Booster builder: count a starter with no vendor row as a backup (D1); add the capture-time and 36-hour age check (D2); fix the line 43 comment (D4) | Bet Placer | Small, fail-closed changes; no threshold moves |
| T5 | Booster builder: write every evaluated candidate, refused or not, to the §7 shadow file (D5) | Bet Placer | Without it §9.3 cannot run |
| T6 | Run the prototype self-test, then schedule the shadow logger after the T−90 goalie refresh (NHL) and at slate build (NCAAB) | Freebuff or CoS | Starts stage 1 |

---

## 11. Limits

- Nothing was compared with a market price. The odds parquet cannot be read in this runner.
- The Python prototype was not executed. Its self-test encodes the measured values so that a first run checks it.
- Twins are stand-ins. The shot-volume twin tracks the vendor xG value at only r = 0.49, and no twin exists for opponent-adjusted efficiency.
- The dual-backup result rests on 118 games and 16 busts, weakens by season and was one of about a dozen cells examined.
- The NCAAB tests cover Nov 15 to Dec 23 of one season, mostly non-conference play.
- The vendor's definitions of `GP`, the two-game floor and the RAPM ice-time floor are inferred from the files, not from vendor documentation.
- The remaining-season game counts in §9.2 are estimates.
- Line numbers refer to `tail_total_boosters.py` as committed in `e5fe9f6c9`; other agents edit production files during the day, so re-check before acting on them.
