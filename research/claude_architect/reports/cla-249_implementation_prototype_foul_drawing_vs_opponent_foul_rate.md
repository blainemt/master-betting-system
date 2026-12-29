# CLA-249 — Implementation prototype: foul drawing vs opponent foul rate (catalog row NCAAB-01)

Written 2026-12-27 (PT). Research, spec and prototype only. Nothing here touches production code, a database, a trading API or a running process. Every file written sits in `research/claude_architect/reports/CLA-249_scripts/`.

## Executive summary

1. **A working Python prototype now exists and was executed.** `CLA-249_scripts/foul_matchup.py` (625 lines) turns ESPN summaries into as-of foul-matchup features, a shadow feed (schema `cla249.ncaab01.v1`) and a post-mortem file. 29 unit tests pass. Its game feature matches the CLA-159 table at r = 0.990 on all 1,730 games, above the 0.98 bar CLA-159 set.
2. **Verdict unchanged: zero-dollar shadow log only.** The feed carries `stake_impact_usd: 0.0`, `p_adjust: 0.0` and `veto: false` on every row, and a validator refuses any row that does not.
3. Walk-forward on this season (1,736 lined D1 games, 44 dates): Brier improved in 0 of 32 cells at z ≤ −2 and got worse in 3. Real Kalshi NCAAB legs at 90¢+ show the same tercile pattern CLA-159 found (NO Over +6.5 points in whistle-heavy games, z 2.7) with no Brier gain.
4. **New evidence from three earlier seasons** (parquet box scores were readable this session; 15,313 lined D1 games, 414 dates). The tail-total lead shrinks from about +5 points to about +1 (NO Over +20: +1.2, z 1.8; +25: +0.9, z 1.9; +30: +0.6, z 1.6). The spread lead vanishes (0.01 points of margin per SD, t 0.2). The team-floor lead vanishes (−0.3 points, z −1.1).
5. **Recommendation:** retire CLA-159's hypotheses H2 (foul edge on spreads) and H3 (team floors) now. Keep H1 (tail totals) in the log under its original test, expecting it to fail: at the earlier-season effect size the test passes about 4% of the time.
6. The pre-bet audit already blocks every NCAAB leg on a Kalshi ticket (`research/preflight/prebet_audit.py:1091-1095`, "CoS-037 ban"). No field here can reach a Kalshi ticket while that stands.
7. Post-mortem use is the part that works today. Free-throw points explain 17% of the variance of a total's miss against the close; 27% of NO Over +20 busts were mainly free-throw driven.
8. Nothing changes for Protected Picks, `*PROT` on YES player props, the 16-leg Dabble slip, rung caps or stakes.
9. Limits: no NCAAB game after Dec 23 is on disk, so there is no fresh forward date; earlier-season tests use box-score legs against a hit-rate baseline, not priced legs; no priced NCAAB player leg exists on disk.

---

## 1. What ran and what did not

| Item | Status |
|---|---|
| `python3` with `pandas` and `pyarrow` | **Ran** this session (it was refused in the CLA-159 session). All numbers in this report come from the executed Python files listed in §10 |
| Unit tests | `python3 -m unittest test_foul_matchup.py`: **29 tests, OK** (0.12 s) |
| Stage 1 extraction | 2,757 ESPN summaries → `games249.jsonl` in 16 s |
| Backtest, three-season replication, post-mortem replay | Ran; outputs saved as JSON |
| Shadow feed | Written for a replayed slate (Dec 23, 10 games) and for a two-game example slate dated Dec 28 |
| Live wiring | **None.** No production file was edited. No schedule file for future NCAAB slates is on disk; the feed takes one through `--slate` (§4) |
| Databases | None opened. Inputs are JSON, JSONL and parquet files |

## 2. Scope and relation to CLA-159

The topic is catalog row NCAAB-01 (`research/discovery/niche_micro_stats_catalog.md:86`): team offensive free-throw rate against opponent defensive free-throw rate, plus opponent fouls per possession from free box scores. CLA-159 validated it on one season with inline `jq` and left an unexecuted Python sketch. This brief implements that spec, checks parity, and extends the test to earlier seasons.

| Source | Use |
|---|---|
| `data/cbb/summaries/*.json` (2,757 ESPN summaries, Nov 1–Dec 23 2026, all final) | Team box, player box, DraftKings line from `pickcenter`, Division I flag from `team.groups.parent.id == "50"` |
| `data/cbb/team_box_2023..2027.parquet`, `closing_lines.parquet`, `games.parquet` | Earlier-season replication (§7.5) |
| `CLA-159_scripts/tg159.jsonl` | Parity reference (1,730 games) |
| `CLA-119_scripts/kal_tot2.jsonl`, `CLA-090_scripts/legs_fl.jsonl` | Real Kalshi NCAAB total and spread legs, Dec 3–23, with last pregame ask and mid |

The KenPom snapshot in `data/_guardian_paid_feeds/kenpom/` is not used as a feature. One snapshot scored against earlier games leaks each game's result (CLA-119 measured that leak). The box-score twin reproduces the KenPom `FTRate` columns at r = 0.95 (CLA-069).

## 3. Feature definitions

All sums run over a team's final games on **strictly earlier Eastern dates** of the same season. `L` is the league rate over all earlier games. Constants are at `foul_matchup.py:36-53`.

### 3.1 Team and game

| Field | Definition |
|---|---|
| `poss` | FGA − ORB + TOV + 0.475·FTA (box formula, `possessions`, line 62) |
| `ftr_o(S)` | (Σ FTA + 120·L_ftr) / (Σ FGA + 120) |
| `ftr_d(S)` | same with opponents' FTA and FGA against S |
| `pfr(S)` | (Σ fouls committed + 150·L_pfr) / (Σ opponent possessions + 150) |
| `dfr(S)` | (Σ opponent fouls + 150·L_pfr) / (Σ own possessions + 150) |
| `ft_add(S,O)` | `ftr_o(S) + ftr_d(O) − L_ftr` |
| `ft_mult(S,O)` | `ftr_o(S) · ftr_d(O) / L_ftr` (the catalog's multiplicative form) |
| `foul_add(S,O)` | `dfr(S) + pfr(O) − L_pfr` |
| `gfoul` | `foul_add(home) + foul_add(away)`: game whistle matchup |
| `gft` | `ft_add(home) + ft_add(away)` |
| `dft_home`, `dft_fav` | `ft_add(home) − ft_add(away)`; the same value signed to the closing favourite |
| `gfoul_tercile`, `gfoul_cuts` | Thirds of `gfoul` over earlier D1-vs-D1 games; null until 150 exist. Cuts on Dec 27: 0.4986 / 0.5445 |
| `exp_ftr_*` | Walk-forward line: intercept + slope · `ft_add`, fitted on (matchup, realised FTA/FGA) pairs from earlier dates; before 300 pairs exist, `L_ftr + 0.6·(ft_add − L_ftr)` |
| `exp_fta_*` | `exp_ftr · prior FGA per game · level`, where `level` = Σ realised FTA / Σ raw expectation on earlier dates (0.933 on Dec 27) |

Features are null, and the row is still written, when either team has fewer than 3 earlier games.

Two things the CLA-159 sketch did not have:

- **Slope calibration.** Raw `ft_add` over-reaches. Across thirds it runs 0.274 / 0.357 / 0.451 while realised FTA/FGA runs 0.307 / 0.354 / 0.416, a pass-through of about 0.6.
- **Level calibration.** FTA/FGA and FGA are negatively related within a game, so rate × attempts overstates the count.

With both, expected free-throw attempts by third are 18.2 / 20.6 / 23.4 against realised 17.8 / 20.2 / 23.3 (bias −0.29, mean absolute error 6.2 per team-game). Uncalibrated, the thirds were 16.7 / 21.4 / 26.6. These expectations feed the post-mortem only.

### 3.2 Player

Rows are written for players with 6+ earlier games and 22+ mean minutes (`player_rows`, line 285).

| Field | Definition |
|---|---|
| `fta36`, `pf36` | 36 · Σ FTA / Σ minutes; 36 · Σ fouls / Σ minutes |
| `drawer_class` | `HI` if `fta36` ≥ 5.0, `LO` if < 2.5, else `MID` |
| `opp_ftr_d_index` | `ftr_d(opponent) / L_ftr` |
| `pm` | `fta36 · opp_ftr_d_index` (CLA-159's interaction term) |
| `exp_fta` | shrunk rate per minute × mean minutes × (1 + 0.5·(index − 1)); rate = (Σ FTA + 120·league rate) / (Σ minutes + 120) |
| `mean_min`, `mean_pts`, `sd_pts`, `last10_pts`, `ft_share_pts` | Context for the builder and the post-mortem |
| `player_key` | Letters-only lower-case name, the join key CLA-237 used for Dabble |

Expected attempts by third of the opponent index: HI drawers 4.13 / 4.48 / 4.95 against realised 4.06 / 4.47 / 4.85; LO drawers 1.71 / 1.87 / 2.01 against 1.64 / 1.76 / 1.97.

## 4. Prototype walkthrough

`foul_matchup.py` has four stages behind one command-line entry point (`main`, line 571). Run from the scripts folder.

```
python3 foul_matchup.py extract    --summaries <repo>/data/cbb/summaries --out games249.jsonl
python3 foul_matchup.py walk       --games games249.jsonl --out feat249.jsonl
python3 foul_matchup.py state      --games games249.jsonl --cutoff 2026-12-27 --out team_state_20261227.jsonl
python3 foul_matchup.py feed       --games games249.jsonl --slate-date 2026-12-28 \
                                   --slate slate_example_20261228.jsonl --out shadow_ncaab01_example_20261228.jsonl
python3 foul_matchup.py postmortem --feed shadow_ncaab01_20261223.jsonl --games games249.jsonl \
                                   --out postmortem_ncaab01_20261223.jsonl
```

How leakage is prevented (`walk`, line 367; `_walk_until`, line 400):

```
for each Eastern date, in order:
    score every game of the date from the state as it stood before the date
    then, for each final game of the date: state.absorb(game, its matchup block)
```

`State.absorb` (line 195) is the only writer. It adds box sums, appends `gfoul` to the tercile history and adds the (matchup, realised rate) pairs to the calibration sums. A game never sees itself or a same-date game. `state_asof(games, cutoff)` (line 392) uses games dated before the cutoff only, and `feed` builds its state with the slate date as the cutoff.

Slate input. With `--slate`, the feed reads one JSON line per upcoming game: `id`, `tip_utc`, `home{id,abbr,name}`, `away{…}`, optional `d1`, `close_total`, `close_spread_home`. Team ids are ESPN ids. Without `--slate`, it replays the games in `games249.jsonl` on that date from the state before the date, which reproduces what a pregame run would have written.

Run time: extraction 16 s for 1.9 GB of summaries; every other stage under 3 s.

## 5. Unit tests

`test_foul_matchup.py`, 29 tests, synthetic fixtures except the parity test.

| Group | What is asserted |
|---|---|
| Arithmetic (5) | Shrinkage formula; possession formula; drawer thresholds at 5.0 and 2.5; tercile boundaries and nulls; name key |
| Matchup (7) | Hand-computed `ftr_o`, `ftr_d`, `ft_add`, `ft_mult`, `foul_add`, `gfoul`, `gft`, `dft_home`; foul rates divide by the correct side's possessions; nulls under 3 games; unknown team; the calibration line recovers an exact intercept 0.1 and slope 0.5; calibration pairs come only from games that had features when scored |
| No leak (5) | Changing a date's box scores leaves that date's features byte-identical and changes the next date's; first three dates have no features; `state_asof` excludes the cutoff date; non-final games never update the state; cuts need 150 earlier games |
| Feed and schema (9) | Every row passes `validate_row`; every row has $0.00 impact, zero probability adjustment, `action: none`; consumer block (Dabble count 16, veto false, edge side, `dft_fav` sign); player rows exclude a 10-minute bench player, carry `prot_required_on_yes: true` and the expected-attempt formula; a feed generated after tip is flagged; a state that contains the slate date is flagged `ASOF_NOT_BEFORE_SLATE`; a non-zero stake impact fails validation; post-mortem identity (free-throw part + field part = total miss); ungraded without a box |
| ESPN parsing (3) | A 01:00 UTC tip maps to the previous Eastern date; box and player fields; non-D1 and missing line; bad header |
| Parity (1) | Against `CLA-159_scripts/tg159.jsonl`: at least 1,700 games joined, r(`gfoul`) ≥ 0.98, r(`ft_add`) ≥ 0.995 |

Parity detail: 1,730 of 1,730 reference games joined, all on the same Eastern date. r(`gfoul`) = 0.9904, r(`ft_add` home) = 0.9978, mean `gfoul` 0.5205 against 0.5220. The difference is the possession count: CLA-159 used play-by-play possessions, this prototype uses the box formula. The largest single-game `ft_add` difference is 0.071; I did not trace it (CLA-069 dropped 11 games with under 40 play-by-play possessions, which changes a few teams' sums).

## 6. Shadow-output schema

One JSONL file per slate, `shadow_ncaab01_<YYYYMMDD>.jsonl`, written before first tip. Two row types share a header.

### 6.1 Common header (every row)

| Key | Type | Meaning |
|---|---|---|
| `schema` | string | `cla249.ncaab01.v1` |
| `feature_version` | string | `cla249_v1` |
| `sport` | string | `ncaab` (the only sport this feed covers) |
| `row_type` | string | `game` or `player` |
| `generated_at_utc`, `slate_date`, `tip_utc` | string | Timestamps; `slate_date` is the Eastern date |
| `espn_event_id` | string | Join key for games. The forward-tracker extracts carry the same id as `gid` |
| `shadow_only` | bool | Always `true` |
| `stake_impact_usd` | number | Always `0.0` |
| `p_adjust` | number | Always `0.0` |
| `action` | string | Always `none` |

### 6.2 Game row

Header plus: `home_id`, `away_id`, `home_abbr`, `away_abbr`, `home_name`, `away_name`, `d1`, `neutral`, `close_total`, `close_spread_home`, `asof_max_game_date`, `n_prior_home`, `n_prior_away`, `league_ftr`, `league_pfr`, `home{g, last_day, ftr_o, ftr_d, pfr, dfr, ft_pct, fga_pg, poss_pg}`, `away{…}`, `ft_add_home/away`, `ft_mult_home/away`, `foul_add_home/away`, `gfoul`, `gft`, `dft_home`, `dft_fav`, `exp_ftr_home/away`, `exp_fta_home/away`, `exp_fta_level`, `exp_ftr_source`, `gfoul_tercile`, `gfoul_cuts`, `n_cut_games`, `consumer`, `audit`, `graded`.

Example (the Dec 28 example slate, values rounded):

```json
{"schema":"cla249.ncaab01.v1","row_type":"game","sport":"ncaab","slate_date":"2026-12-28",
 "espn_event_id":"EXAMPLE-1","home_id":"222","away_id":"305","asof_max_game_date":"2026-12-23",
 "n_prior_home":13,"n_prior_away":13,"league_ftr":0.3398,"league_pfr":0.2489,
 "home":{"ftr_o":0.3260,"ftr_d":0.2977,"pfr":0.2380,"dfr":0.2556,"ft_pct":0.752,"fga_pg":59.4,"g":13},
 "away":{"ftr_o":0.3508,"ftr_d":0.3022,"pfr":0.2431,"dfr":0.2725,"ft_pct":0.783,"fga_pg":57.4,"g":13},
 "ft_add_home":0.2884,"ft_add_away":0.3087,"foul_add_home":0.2498,"foul_add_away":0.2616,
 "gfoul":0.5114,"gft":0.5972,"dft_home":-0.0203,"dft_fav":-0.0203,
 "exp_ftr_home":0.3114,"exp_ftr_away":0.3243,"exp_fta_home":17.3,"exp_fta_away":17.4,
 "exp_ftr_source":"walk_forward_fit","gfoul_tercile":1,"gfoul_cuts":[0.4986,0.5445],
 "close_total":141.5,"close_spread_home":-9.5,
 "consumer":{"parlay_builder":{"h1_no_over_tiebreak":false,"h2_foul_edge_side":"away","use":"log_only"},
             "dabble_16":{"leg_count_required":16,"use":"log_only"},
             "prebet_audit":{"veto":false,"use":"log_only"}},
 "audit":{"asof_ok":true,"state_age_days":5,"generated_before_tip":true,"flags":[]},
 "shadow_only":true,"stake_impact_usd":0.0,"p_adjust":0.0,"action":"none","graded":null}
```

### 6.3 Player row

Header plus: `side`, `team_id`, `team_abbr`, `opp_id`, `opp_abbr`, `athlete_id`, `player`, `player_key`, `g`, `last_day`, `mean_min`, `mean_pts`, `sd_pts`, `last10_pts`, `fta36`, `pf36`, `ft_share_pts`, `drawer_class`, `opp_pfr`, `opp_ftr_d`, `opp_ftr_d_index`, `pm`, `exp_fta`, `team_ft_add`, `prot_required_on_yes` (always `true`), `audit{asof_ok, flags}`.

### 6.4 Audit block and flags

| Flag | Raised when | Suggested audit status |
|---|---|---|
| `FEATURES_NULL_UNDER_3_GAMES` | Either team has fewer than 3 earlier games | UNVERIFIED |
| `NO_TERCILE_CUTS_UNDER_150_GAMES` | Fewer than 150 earlier D1 games with features | UNVERIFIED |
| `ASOF_NOT_BEFORE_SLATE` | The state includes a game dated on or after the slate | UNVERIFIED, and the row must not be scored later |
| `STATE_STALE_OVER_14_DAYS` | Newest game in the state is more than 14 days old | UNVERIFIED |
| `GENERATED_AFTER_TIP` | `generated_at_utc` is not before `tip_utc` | UNVERIFIED |

No flag maps to BLOCK. The feed never vetoes a leg.

### 6.5 How each reader uses it

| Reader | Join | Fields read | What it may do with them |
|---|---|---|---|
| Kalshi parlay builder (`research/live_snipe/select_combo.py`, `tail_total_boosters.py`) | `espn_event_id` | `gfoul_tercile`, `consumer.parlay_builder.*`, `audit` | Copy into the ticket's shadow log. No change to legs, probabilities or dollars. Protected Picks stays enabled; `*PROT` stays on every YES player prop. `tail_total_boosters.py` has no NCAAB branch (0 matches for `ncaab`, `cbb` or `NCAAMB` in its 1,281 lines today) |
| Dabble 16-leg builder (`research/dabble16_daily/`) | `player_key` + `team_abbr` + `slate_date` | `drawer_class`, `exp_fta`, `pm`, `opp_ftr_d_index`, `mean_min` | Copy beside each NCAAB player leg. The slip stays exactly 16 legs; `leg_count_required: 16` is echoed so the builder can assert it. The daily scripts have no NCAAB handling today (0 matches in `select_2026-11-12.py`) |
| Pre-bet audit (`research/preflight/prebet_audit.py`) | `espn_event_id` | `audit.asof_ok`, `audit.flags`, `generated_before_tip`, `state_age_days` | Record UNVERIFIED when a flag is present, PASS otherwise. Never BLOCK on this feed. The audit already blocks NCAAB legs on Kalshi tickets at lines 1091-1095 |
| Post-mortem | `espn_event_id` | The whole game row | `foul_matchup.py postmortem` (§6.6) |

Rung-cap rule, unchanged: if a safer ceiling rung is at its exposure cap, switch to a different player. The feed lists every rotation player of both teams in a game, so the alternates are in the same file; it gives no reason to take a tighter rung.

### 6.6 Post-mortem row (`cla249.ncaab01.pm.v1`)

Per graded game: `home{…}` and `away{…}` with `fta`, `fga`, `ftm`, `pf`, `pts`, `real_ftr`, `exp_ftr`, `ft_add`, `ftr_surprise_z`, `exp_fta`, `fta_surprise`, `exp_ftm`, `ft_pts_surprise`, `tag`; then `total`, `total_minus_close`, `ft_pts_surprise_total`, `field_pts_part`, `miss_driver`, `home_margin_minus_spread`, `foul_edge_side_covered`.

- `ftr_surprise_z` = (realised FTA/FGA − `exp_ftr`) / 0.150. Tag `WHISTLE_HIGH` at z ≥ 1.5, `WHISTLE_LOW` at z ≤ −1.5.
- Exact identity: `total_minus_close = ft_pts_surprise_total + field_pts_part`, where the free-throw part is made free throws minus expected makes (expected attempts × the team's prior free-throw percentage).
- `miss_driver` is set when the total missed the close by 10+ points: `free_throws` if the free-throw part has the same sign as the miss and is at least half of it, otherwise `field_scoring_or_pace`.

## 7. Backtest

### 7.1 Design

`backtest249.py` scores every cell chronologically with an expanding window; nothing from a date is used on that date.

1. Baseline `p0`: the cell's hit rate over earlier dates (150+ earlier rows) for box-score legs; the last pregame Kalshi mid for real legs.
2. Tercile cuts from the feature's values on earlier dates only.
3. `p1` = `p0` + the mean of (hit − `p0`) in that tercile on earlier dates, shrunk with 100 pseudo-rows.
4. Reported: hit rate by third, the top-minus-bottom gap in (hit − `p0`) with a date-clustered standard error, the gap's z in each half of the dates, Brier(`p1`) against Brier(`p0`) with a date-clustered standard error, and reliability bins.

This is the same harness as CLA-159's `wf`, ported to Python. Sample: 1,736 lined D1-vs-D1 games on 44 dates with both teams at 3+ earlier games; 8,488 player-games (prior mean 8+ points); 5,918 Kalshi total legs and 5,306 Kalshi spread legs under 5¢ wide. The spread side inferred from the ticker reproduces the recorded result on 5,251 of 5,306 legs (99.0%).

### 7.2 Stage one: the matchup predicts the whistle, and the line has it

| Check (3,472 team-games) | Value |
|---|---:|
| r(`ft_add`, realised FTA/FGA) | 0.323 |
| r(`ft_mult`, realised FTA/FGA) | 0.328 |
| r(`foul_add`, opponent fouls per possession) | 0.325 |
| r(`ft_add`, points − implied team total) | 0.010 |
| Residual SD of FTA/FGA around `ft_add` | 0.154 |

| `ft_add` third | Team-games | Realised FTA/FGA | FTA | Expected FTA | Points − implied total |
|---|---:|---:|---:|---:|---:|
| Bottom | 1,157 | 0.307 | 17.8 | 18.2 | +0.04 |
| Middle | 1,157 | 0.354 | 20.2 | 20.6 | +0.06 |
| Top | 1,158 | 0.416 | 23.3 | 23.4 | +0.32 |

These reproduce CLA-159 §3 (0.325 / 0.330 / 0.326 / 0.011) from an independent implementation.

### 7.3 Walk-forward scoreboard, this season

Gap = top third minus bottom third of the feature, in points of (hit − baseline). Brier change is with the feature minus without; negative is better.

**Box-score legs (1,571 scored games on 37 dates after burn-in; team cells 3,250 on 39 dates)**

| Cell | Hit | Hit by third | Gap | z | z halves | Brier without → with | Change (z) |
|---|---:|---|---:|---:|---|---|---|
| NO Over +15, `gfoul` | 82.2% | 78.4 / 81.5 / 86.6 | +8.3 | 3.6 | 2.8 / 2.2 | 0.14637 → 0.14597 | −0.00041 (−0.8) |
| NO Over +20 | 88.6% | 85.6 / 88.8 / 91.3 | +5.7 | 3.5 | 1.6 / 4.5 | 0.10111 → 0.10099 | −0.00012 (−0.5) |
| NO Over +25 | 93.1% | 91.1 / 93.6 / 94.4 | +3.3 | 2.7 | 1.3 / 2.4 | 0.06471 → 0.06472 | +0.00001 (0.1) |
| NO Over +30 | 95.9% | 94.4 / 96.0 / 97.2 | +2.8 | 3.2 | 1.1 / 3.2 | 0.03976 → 0.03972 | −0.00004 (−0.5) |
| YES Over −20 | 89.7% | 90.5 / 89.8 / 88.8 | −1.6 | −0.9 | −0.4 / −0.9 | 0.09285 → 0.09319 | +0.00033 (1.3) |
| YES Over −25 | 94.2% | 94.6 / 94.0 / 94.1 | −0.5 | −0.4 | 0.2 / −0.8 | 0.05464 → 0.05480 | +0.00016 (2.2) |
| YES Over −30 | 96.9% | 96.9 / 96.9 / 97.0 | +0.2 | 0.2 | −0.2 / 0.5 | 0.02970 → 0.02979 | +0.00008 (1.5) |
| NO underdog +12, `dft_fav` | 83.8% | 80.6 / 84.8 / 86.1 | +5.5 | 2.5 | 2.3 / 1.1 | 0.13581 → 0.13563 | −0.00017 (−0.5) |
| NO underdog +15 | 89.8% | 88.3 / 90.6 / 90.3 | +1.8 | 1.2 | 1.2 / 0.4 | 0.09225 → 0.09237 | +0.00012 (0.4) |
| NO favourite +15 | 89.0% | 89.5 / 89.3 / 88.1 | −1.4 | −0.9 | −0.7 / −0.6 | 0.09814 → 0.09829 | +0.00015 (1.5) |
| Team floor −15, `ft_add` | 93.2% | 92.1 / 93.7 / 93.7 | +1.6 | 1.6 | −0.1 / 2.4 | 0.06371 → 0.06378 | +0.00007 (1.2) |
| Team NO ceiling +15 | 92.8% | 92.3 / 93.6 / 92.5 | +0.2 | 0.1 | −0.2 / 0.3 | 0.06689 → 0.06701 | +0.00012 (1.7) |

**Player proxies (no priced NCAAB player leg exists on disk; rungs are ratios of the prior scoring mean)**

| Cell | Player-games / dates | Hit | Hit by third | Gap | z | Brier change (z) |
|---|---|---:|---|---:|---:|---|
| Floor 25%, all, opponent FT rate allowed | 8,338 / 32 | 92.9% | 92.6 / 93.0 / 93.2 | +0.6 | 0.8 | +0.00007 (1.8) |
| Floor 25%, HI drawers, opponent foul rate | 2,662 / 29 | 93.8% | 93.6 / 93.1 / 94.9 | +1.3 | 0.9 | +0.00017 (1.6) |
| Floor 35%, HI drawers | 2,662 / 29 | 90.0% | 89.9 / 89.0 / 91.3 | +1.3 | 0.7 | +0.00033 (2.3) |
| NO ceiling 200%, HI drawers | 2,662 / 29 | 97.3% | 95.8 / 98.0 / 98.4 | +2.5 | 3.5 | −0.00003 (−0.6) |
| Breakout 150%, HI drawers | 2,662 / 29 | 12.1% | 13.0 / 11.9 / 11.2 | −1.8 | −1.3 | +0.00020 (1.7) |

The NO-ceiling gradient runs against the hypothesis (more whistles should mean more breakouts). CLA-159 §6.5 showed it disappears with the spread controlled: starters of heavy favourites sit against weak, foul-prone teams.

**Real Kalshi legs, width under 5¢, baseline = last pregame mid**

| Cell | Legs / dates | Hit | Mid | Hit by third (n) | Gap vs mid | z | z halves | Brier mid → with feature (z) |
|---|---|---:|---:|---|---:|---:|---|---|
| Total NO Over, all asks | 2,274 / 17 | 86.8% | 85.8% | 86.2 (838) / 86.7 (679) / 87.6 (757) | +1.3 | 0.5 | 0.4 / 0.3 | 0.10990 → 0.11098 (1.7) |
| Total NO Over, ask ≥ 90¢ | 883 / 14 | 91.6% | 92.3% | 89.5 (333) / 89.3 (262) / 96.2 (288) | +6.5 | 2.7 | 2.4 / 1.2 | 0.07637 → 0.07626 (−0.3) |
| Total NO Over, one leg per game, mid ≥ 90¢ (the H1 test cell) | 315 / 12 | 90.8% | 91.4% | 90.4 (115) / 86.7 (90) / 94.5 (110) | +3.7 | 1.5 | 0.6 / 1.6 | 0.08278 → 0.08273 (−0.2) |
| Total YES Over, all asks | 3,243 / 17 | 80.0% | 80.1% | 82.5 (1,143) / 79.6 (1,024) / 77.6 (1,076) | −5.5 | −2.1 | −1.2 / −1.5 | 0.14739 → 0.14780 (0.8) |
| Total YES Over, ask ≥ 90¢ | 913 / 16 | 92.3% | 92.3% | 95.0 (319) / 90.0 (279) / 91.7 (315) | −3.4 | −2.3 | −0.9 / −6.0 | 0.06997 → 0.07013 (0.9) |
| Spread, ask ≥ 90¢, signed foul edge | 2,596 / 17 | 95.1% | 94.8% | 94.1 (829) / 95.3 (928) / 95.8 (839) | +1.5 | 1.1 | 1.0 / 0.6 | 0.04603 → 0.04614 (1.4) |
| Spread, all asks | 5,128 / 18 | 84.6% | 84.3% | 83.0 (1,680) / 84.3 (1,818) / 86.4 (1,630) | +2.3 | 1.2 | 0.5 / 1.6 | 0.11011 → 0.11056 (2.1) |
| Spread NO, ask ≥ 90¢ | 1,911 / 16 | 95.1% | 94.9% | 94.5 (634) / 95.4 (656) / 95.5 (621) | +0.7 | 0.4 | −0.2 / 0.7 | 0.04553 → 0.04570 (1.8) |

Totals across all 32 cells: Brier better at z ≤ −2 in **0**, worse at z ≥ 2 in **3**, mean change +0.00013.

Why a tercile gap at z 3 produces no Brier gain: if the three thirds truly differed by ±2.8 points on an 88% leg, knowing that perfectly would lower Brier by about 0.0005. The date-clustered standard error of the Brier change is 0.0002–0.0004 on 1,571 games, and the expanding correction captures only part of the gain. The Brier test on one season is underpowered for an effect this size; §7.5 is the stronger check.

### 7.4 Calibration

Reliability on real legs at ask ≥ 90¢ (mean probability against hit rate):

| Cell | Probability | 0.80–0.90 | 0.90–0.95 | 0.95–1.00 |
|---|---|---|---|---|
| Total NO Over (883 legs) | Mid | n 161: 89.0% vs 89.4% | n 543: 91.9% vs 91.5% | n 179: 96.6% vs 93.9% |
| | With feature | n 269: 88.0% vs 89.2% | n 421: 92.4% vs 91.0% | n 193: 96.9% vs 96.4% |
| Total YES Over (913 legs) | Mid | n 117: 89.1% vs 88.9% | n 637: 92.0% vs 91.4% | n 159: 96.1% vs 98.7% |
| | With feature | n 165: 88.5% vs 89.7% | n 591: 92.3% vs 91.7% | n 157: 96.5% vs 97.5% |
| Spread (2,596 legs) | Mid | n 123: 89.1% vs 88.6% | n 992: 92.6% vs 92.1% | n 1,481: 96.7% vs 97.6% |
| | With feature | n 154: 89.0% vs 89.6% | n 1,033: 92.8% vs 92.3% | n 1,409: 97.0% vs 97.7% |

The mid is calibrated within about one point in every bin except the top total NO bin (96.6% priced, 93.9% hit, 179 legs). The feature version moves legs between bins without a consistent improvement.

Box-score NO Over legs, predicted against realised by third of `gfoul`:

| Leg | Baseline | With feature, by third | Hit, by third |
|---|---:|---|---|
| NO Over +25 | 93.5% | 91.7 / 93.1 / 93.3 | 91.1 / 93.6 / 94.4 |
| NO Over +30 | 96.4% | 95.3 / 95.9 / 96.5 | 94.4 / 96.0 / 97.2 |

### 7.5 Three earlier seasons (new)

`multiseason249.py` rebuilds the same features from `data/cbb/team_box_*.parquet` and scores the box-score cells with one chronological walk-forward across seasons. Team state resets each season; tercile cuts and corrections carry forward, so each season is scored with what was known before it. Lines are the `explicit_close` rows of `data/cbb/closing_lines.parquet` (19,140 rows; lowest `priority` per game). Season 2022-23 has no lines and contributes nothing.

| Season | Final games with a box | Lined D1 games scored |
|---|---:|---:|
| 2023-24 | 6,240 | 4,978 (4,824 after burn-in) |
| 2024-25 | 6,286 | 5,272 |
| 2025-26 | 6,299 | 5,217 |
| 2026-27 (to Dec 23) | 2,756 | 1,738 |

The 2026-27 row agrees with the summary-based build (1,736 games), a second parity check on a different source.

**H1, tail totals: NO Over, top minus bottom third of `gfoul` (points of hit rate; z)**

| Leg | 2023-24 | 2024-25 | 2025-26 | Three earlier seasons pooled (15,313 games, 414 dates) | 2026-27 | Hit by third, pooled earlier |
|---|---|---|---|---|---|---|
| NO Over +15 | +0.8 (0.6) | +1.0 (0.8) | +0.7 (0.5) | **+0.4 (0.6)** | +6.0 (2.2) | 81.6 / 81.7 / 82.1 |
| NO Over +20 | +1.9 (1.8) | +1.5 (1.4) | +1.0 (0.8) | **+1.2 (1.8)** | +4.8 (2.5) | 87.9 / 88.2 / 89.1 |
| NO Over +25 | +1.2 (1.5) | +0.2 (0.2) | +2.2 (2.1) | **+0.9 (1.9)** | +1.9 (1.3) | 92.4 / 92.7 / 93.4 |
| NO Over +30 | +1.2 (1.8) | −0.4 (−0.7) | +1.8 (2.0) | **+0.6 (1.6)** | +1.1 (1.0) | 95.4 / 95.5 / 96.0 |
| YES Over −20 | +0.7 (0.7) | −0.3 (−0.3) | +0.2 (0.2) | +0.2 (0.3) | +0.3 (0.2) | 90.3 / 89.9 / 90.4 |
| YES Over −25 | +0.3 (0.4) | +0.4 (0.5) | +0.6 (0.7) | +0.4 (0.9) | +1.2 (0.8) | 94.8 / 94.5 / 95.1 |

Walk-forward Brier on the three earlier seasons: 0 of 15 cells better at z ≤ −2, 5 worse at z ≥ 2. NO Over +20: 0.10216 → 0.10221 (z 1.0); +25: 0.06641 → 0.06644 (z 1.3); +30: 0.04173 → 0.04175 (z 1.4).

Reading: the direction of H1 repeats in 11 of 12 season-rung cells, so the thinner right tail in whistle-heavy matchups is probably real. Its size is about one point of hit rate, a fifth of what this season showed. One point on a 93% leg is not a usable tie-break, and the YES Over side shows nothing.

**H2, spreads: closing-favourite margin minus closing spread, per SD of `dft_fav`**

| Season | Games | Points per SD | t |
|---|---:|---:|---:|
| 2023-24 | 4,973 | −0.35 | −2.5 |
| 2024-25 | 5,272 | 0.00 | 0.0 |
| 2025-26 | 5,217 | +0.10 | 0.7 |
| 2026-27 | 1,738 | +0.68 | 2.7 |
| All | 17,200 | +0.01 | 0.2 |

Spread tail cells on the three earlier seasons: NO underdog +10 / +12 / +15 gaps −0.5 (z −0.6) / −1.2 (z −1.7) / −0.7 (z −1.3); NO favourite +10 / +12 / +15 gaps +0.3 / +0.3 / +0.4 (z under 1). This season's +0.56 points per SD (CLA-159 §6.3) does not replicate. The sign was negative in 2023-24.

**H3, team floors at −15, top minus bottom third of `ft_add`**

2023-24 +0.8 (z 1.7); 2024-25 −1.0 (z −2.2); 2025-26 −0.7 (z −1.2); pooled earlier seasons (30,730 team-games) **−0.3 (z −1.1)**; 2026-27 +2.2 (z 2.3). Not replicated.

### 7.6 Post-mortem replay (new)

`pm_summary249.py` grades all 1,736 lined D1 games of this season with the row a pregame run would have written.

| Measure | Value |
|---|---:|
| Team-games tagged `WHISTLE_HIGH` / `WHISTLE_LOW` | 7.0% / 4.3% |
| Games with either side `WHISTLE_HIGH` / `WHISTLE_LOW` | 13.1% / 8.2% |
| SD of the free-throw part of the total miss | 9.7 points |
| SD of total minus close | 16.8 points |
| r(free-throw part, total minus close) | 0.41 (17% of the variance) |

| Bust set | Games | Mean miss | Free-throw part | Field part | Mainly free-throw driven | Either side `WHISTLE_HIGH` | Either side `WHISTLE_LOW` |
|---|---:|---:|---:|---:|---:|---:|---:|
| NO Over +20 busts (total ≥ close + 20) | 198 | +29.8 | +8.2 | +21.6 | 26.8% | 21.2% | 3.5% |
| NO Over +25 busts | 117 | +35.0 | +8.7 | +26.3 | 21.4% | 17.9% | 4.3% |
| YES Over −20 busts (total ≤ close − 20) | 186 | −27.3 | −6.6 | −20.7 | 17.2% | 6.5% | 11.8% |
| YES Over −25 busts | 103 | −31.7 | −6.8 | −24.9 | 7.8% | 7.8% | 8.7% |

| `gfoul` third | Games | Mean total − close | Free-throw part | Field part | Mean absolute miss | Mean absolute free-throw part |
|---|---:|---:|---:|---:|---:|---:|
| Bottom | 514 | +1.50 | +0.12 | +1.38 | 13.7 | 7.5 |
| Middle | 520 | +1.47 | +0.05 | +1.43 | 13.3 | 7.4 |
| Top | 537 | −1.13 | −0.09 | −1.04 | 12.3 | 7.9 |

Reading:

- A tail-total bust is about three quarters shooting and pace, one quarter free throws. An unusual whistle is 1.6 times as common in NO Over +20 busts as overall (21.2% against 13.1%), so the tag has descriptive value in a loss review.
- The free-throw expectation is unbiased within every third (+0.12 / +0.05 / −0.09 points). This season's better NO Over record in the top third came from field scoring landing 2.4 points lower against the close, not from fewer surprise free throws. That is a reason to doubt a whistle mechanism behind this season's H1 gap.
- The team with the foul edge covered the closing spread in 51.6% of 1,736 games.

## 8. What this means for each pipeline

| Pipeline | Finding | Action |
|---|---|---|
| 90%+ protected star floors | No priced NCAAB player leg on disk. Box proxies: no gain; a HI drawer gains 0.8 attempts across opponent thirds | None. `*PROT` stays mandatory on every YES player prop; player rows echo `prot_required_on_yes: true` |
| Right-tail breakouts | Breakout rate 13.0 / 11.9 / 11.2% across opponent foul thirds for HI drawers (z −1.3) | None |
| Tail-total boosters | NO Over about +1 point in the top third over three earlier seasons; +5 this season; no Brier gain anywhere | Log `gfoul_tercile` only. No NCAAB branch exists in the booster builder, and the audit blocks NCAAB on Kalshi |
| Extreme spread boosters | Foul edge worth 0.01 points per SD over 17,200 games | Retire H2 |
| Dabble 16-leg accuracy | No graded NCAAB Dabble legs on disk | Log player fields when NCAAB legs appear. Slips stay exactly 16 legs |
| Combo multiplier efficiency | No pricing gap against the mid in any real-leg cell | None |
| Pre-bet audit | Not a veto. Five freshness flags map to UNVERIFIED | Log the audit block |
| Post-mortem | Exact split of a total's miss into free-throw and field parts; whistle tags | Usable now for NCAAB total and spread loss reviews |

## 9. Promotion criteria

### 9.1 Gates for switching the shadow log on (no dollars at stake)

1. `python3 -m unittest test_foul_matchup.py` passes (29 of 29 today).
2. Parity with `CLA-159_scripts/tg159.jsonl` at r ≥ 0.98 for `gfoul` (0.990 today).
3. `validate_row` returns no problem for every row of the slate file.
4. A slate source exists. None is on disk today: `data/cbb/summaries` ends Dec 23 and holds final games only. The `--slate` JSONL is the interface a scheduler would fill.
5. On 20 consecutive slates the file is generated before first tip with `asof_ok: true` and no `GENERATED_AFTER_TIP` flag.

### 9.2 Statistical gates for any use beyond logging

Evaluated only on slate dates after 2026-12-23. `promotion_check` in `backtest249.py` (line 117) implements the four checks.

| ID | Hypothesis | Status after this brief | Gate |
|---|---|---|---|
| H1 | Top-third `gfoul` games have a thinner right tail than the Kalshi mid prices | **Keep logging; expected to fail** | CLA-159 §8.3 unchanged: one NO Over leg per game at mid ≥ 0.90, width under 5¢; gap ≥ +3.0 points against the mid; date-clustered z ≥ 2.5; same sign in both halves; Brier z ≤ −2; 600 legs in each outer third. Added: the gap must survive a control for the closing total and spread, and the CoS-037 Kalshi NCAAB ban must have been lifted by its owner, otherwise there is no ticket to apply it to |
| H2 | The team with the foul edge covers more often than the mid prices | **Retire** (my recommendation) | Three earlier seasons: 0.01 points per SD, t 0.2, sign negative in 2023-24 |
| H3 | Team-total floors at −15 hit more in good free-throw matchups | **Retire** (my recommendation) | Three earlier seasons: −0.3 points, z −1.1. No priced team-total leg exists either |
| P1 | Player `pm` or `drawer_class` moves a priced floor or ceiling | **No test possible** | Needs 300+ graded priced NCAAB player legs per flagged class before any test is written |

Dry run of the H1 and H2 checks on this season's in-sample legs (not a promotion test): H1 fails on z (1.5), Brier and sample (110–115 legs per outer third against 600); H2 fails on z (1.1) and Brier.

Chance that H1 passes its own gate (my arithmetic, normal approximation): with 600 legs per outer third at a 92% base the gap's standard error is about 1.6 points, so z ≥ 2.5 needs a gap near +3.9. If the true gap is the earlier-season +1.2, that happens about 4% of the time. If it is this season's +3.7, about 45%. The earlier-season figure is a box-score gap at +20 against a hit-rate baseline, so the mapping to a gap against the mid is approximate.

Stop rule (CLA-159's, kept): at 30 new slate dates, drop H1 if its signed estimate is negative or |z| is under 1.

If H1 ever passed, the first use would be a tie-break between two NCAAB NO Over legs at the same ask and distance. It would not veto, change leg counts, add dollars or justify a tighter rung, and Protected Picks would stay enabled on the ticket.

## 10. Verified, not verified, limits

Verified this session by running the code:

- Every number in §3, §5, §6 and §7.
- The as-of property, by test (`TestNoLeak`) and by construction (`walk`, `absorb`).
- `research/preflight/prebet_audit.py:1091-1095` blocks NCAAB legs on Kalshi tickets (file is 1,567 lines; last commit 093b45bf6, 2026-12-26).
- No `ncaab`, `cbb` or `NCAAMB` string in `research/live_snipe/tail_total_boosters.py` (1,281 lines as read at about 7:30 AM PT; other agents edit that file).

Not verified:

- That ESPN's `pickcenter` total and spread are the DraftKings close and not an earlier line (same caveat as CLA-159).
- The earlier-season lines: `closing_lines.parquet` rows are ESPN-served closes from several providers, taken at lowest `priority`; not audited against a book.
- The Division I flag for earlier seasons: a team counts as D1 if `games.parquet` gives it a conference id.
- The cause of the largest single-game parity difference (0.071 in `ft_add`).
- No fresh forward date: no NCAAB game after Dec 23 is on disk, and CLA-119 found Dec 27's four games unlined.

Limits:

- Earlier-season tests are box-score legs against an expanding hit-rate baseline, not priced Kalshi legs. They bound the size of the effect; they do not show what the mid already prices.
- Real legs cover Dec 3–23 only, on 12–18 dates per cell.
- `PRIOR_SLOPE` 0.6, `FTR_RESID_SD` 0.150, `PL_OPP_PASS` 0.5 and `PL_K_MIN` 120 were set from this season's data. They affect post-mortem expectations only, never a probability.
- Player results are ratio-rung proxies.
- About 120 cells were examined across both runs; roughly 6 at |z| ≥ 2 are expected by chance if independent, and nested rungs are not independent.

## 11. Files

`research/claude_architect/reports/CLA-249_scripts/`:

| File | What it is |
|---|---|
| `foul_matchup.py` | The prototype: extract, walk, state, feed, postmortem; `validate_row`; constants |
| `test_foul_matchup.py` | 29 unit tests |
| `backtest249.py` | Walk-forward harness (`wf`, `cdiff`, `cbrier`, `calib`, `rep`, `promotion_check`) and this season's cells |
| `multiseason249.py` | Earlier-season replication from parquet box scores |
| `pm_summary249.py`, `print_cal249.py` | Season post-mortem replay; reliability and season-count printer |
| `games249.jsonl` | Stage 1 output: 2,757 games with team box, player box, line, D1 flag |
| `feat249.jsonl` | One as-of feature row per game with realised box |
| `team_state_20261227.jsonl` | League row plus 397 team rows (rates as of Dec 27), for pairing any upcoming game |
| `shadow_ncaab01_20261223.jsonl` | Replayed feed: 10 game rows (9 with features) and 85 player rows |
| `postmortem_ncaab01_20261223.jsonl` | Graded rows for that slate (9 of 10 graded) |
| `slate_example_20261228.jsonl`, `shadow_ncaab01_example_20261228.jsonl` | Slate-input example (made-up pairing and line, real team states) and its feed |
| `backtest249.json`, `multiseason249.json`, `pm_summary249.json` | Full results behind §7 |
| `README.md` | Commands and field notes |

A `__pycache__` folder was created there by the test run.
