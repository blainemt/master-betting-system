# CLA-165 scripts and reproduction notes

Everything in the CLA-165 report was computed with single-line `jq` programs over JSON and JSONL files.
`python3` and `duckdb` are refused in the research runner, so the per-start CSW tables
(`research/freebuff_runs/fbq529_work/sc_agg/pg_2023..2026.parquet`, zstd) were not opened.

## Files here

- `cla165_csw_walkforward_proto.py`: the single-feature walk-forward the report asks for. **Never executed.**
- This README: the programs behind each table.

## Inputs (all read-only)

| Short name | Path |
|---|---|
| F833 | `research/freebuff_runs/fbq833_rt_mlb2027_pitcher_k_batter_power_right_tail_ceiling_yes_data_gate.json` |
| F529 | `research/freebuff_runs/fbq529_mlb_custom_whiff_tunneling_umpire_zone_k_alt_ladder.json` |
| WFB | `research/claude_architect/reports/CLA-070_scripts/wf_buckets.jsonl` (the MLB specialist's walk-forward buckets, flattened by CLA-070) |
| SC | `research/claude_architect/reports/CLA-070_scripts/sc_slim.jsonl` and `r_csw_starters.json` (one day of pitches, 2025-07-04) |

## Programs

Run each from the repository root. `jq -s` must come before the program text; a program placed before `-s` was refused.

1. Lock zone by season, with and without the pitch-level bundle (report section 3):

```
jq -s -c '[.[] | select(.stat=="k" and (.v=="full" or .v=="v2nolu") and (.band=="90-95" or .band=="95-100") and ((.side=="yes" and .k < 4) or (.side=="no" and .k > 6)))] | group_by([.v, .yr, .side]) | map({v: .[0].v, yr: .[0].yr, side: .[0].side, n: (map(.n)|add), pred: ((map(.n*.pred)|add)/(map(.n)|add)*10000|round/10000), hit: ((map(.n*.hit)|add)/(map(.n)|add)*10000|round/10000), miss: (map(.n*(1-.hit))|add|round)})' WFB
```

Miss counts are rebuilt as n × (1 − hit) from hit rates stored to four decimals, so each is within about one leg of the true count.

2. Fold-by-fold change from K_BASE to K_CEILING (section 4): for each fold in `F833.k_folds`, difference `brier_model` and `logloss_model` between `models.K_CEILING.outcome_rungs` and `models.K_BASE.outcome_rungs` at rungs 5 to 10.

3. Real 2026 Kalshi legs by rung (section 5): `F833.k_market.by_k_line`; fields `hit_rate`, `mean_ask`, `mean_mid`, `brier_mid`, `brier_p_yes_K_BASE`, `brier_p_yes_K_CEILING`. The NO ask is derived as `1 − (2·mean_mid − mean_ask)`.

4. High-CSW cell and its price-matched placebo (section 6): `F833.k_market.candidate_cells.high_csw_high_rung` and `F833.k_market.placebo.high_csw_high_rung`. Cut-offs are in `F833.k_market.feature_thresholds_prior_2023_2025.p_csw_l5` (40th and 60th percentile of 2023 to 2025).

5. Interaction sweep (section 7): `F833.k_sweep`, rows with a `fold`.

6. First pass through the order against the rest of the start (section 8):

```
jq -s -c 'def csw: (map(select(.d=="called_strike" or .d=="swinging_strike" or .d=="swinging_strike_blocked"))|length); def ks: (map(select(.ev=="strikeout" or .ev=="strikeout_double_play"))|length); def bf: (map(select(.ev!=""))|length); def corr(f; g): (map(f) | add/length) as $mx | (map(g) | add/length) as $my | (map((f-$mx)*(g-$my)) | add) as $sxy | (map((f-$mx)*(f-$mx)) | add) as $sxx | (map((g-$my)*(g-$my)) | add) as $syy | $sxy / (($sxx*$syy)|sqrt); (map(select(.league != null))[0].starters | map(.sp + "_" + .gp)) as $st | [ .[] | select(.league == null) | select((.pit + "_" + .gp) as $k | any($st[]; . == $k)) ] | group_by(.pit + "_" + .gp) | map( . as $g | ($g | map(select(.tto=="1"))) as $a | ($g | map(select(.tto!="1"))) as $b | {n1: ($a|length), c1: ($a|csw), k1: ($a|ks), bf1: ($a|bf), n2: ($b|length), c2: ($b|csw), k2: ($b|ks), bf2: ($b|bf)}) | map(select(.bf2 > 0)) | {n: length, r_csw1_k2rate: corr(.c1/.n1; .k2/.bf2), r_k1rate_k2rate: corr(.k1/.bf1; .k2/.bf2), r_csw1_csw2: corr(.c1/.n1; .c2/.n2)}' r_csw_starters.json sc_slim.jsonl
```

## Parquet column names (from footers, values not read)

- `sc_agg/pg_*.parquet`: game_pk, pitcher, game_date, p_throws, pitches, swing, whiff, called, inzone, oz_pitch, oz_called, iz_pitch, iz_called, pa, k, bb, hbp, bbe, hard, barrel, xwoba, wden, velo_fb. `whiff` includes foul tips and missed bunts (`fetch_statcast_agg.py` line 14).
- `box_starters_*.parquet`: game_pk, pitcher_id, name, side, team_id, gamesStarted, is_probable_starter, battersFaced, strikeOuts, numberOfPitches, strikes, balls, outs, inningsPitched, hits, runs, earnedRuns, homeRuns, baseOnBalls, intentionalWalks, hitBatsmen, wildPitches, airOuts, groundOuts.
- `games_*.parquet`: game_pk, official_date, game_utc, season, game_type, game_number, double_header, day_night, status, home, away, home_id, away_id, home_sp, away_sp, home_sp_id, away_sp_id, home_lineup, away_lineup, home_score, away_score, line_score, hp_ump, hp_ump_id, venue, venue_id, wx_condition, wx_temp_f, wx_wind.
- `kalshi_k_quotes.parquet`: ticker, event_ticker, game_pk, title, yes_sub_title, strike_type, floor_strike, result, open_time, close_time, tip_ts, quote_ts, yes_bid_pre, yes_ask_pre, min_yes_bid_pre, min_yes_ask_pre, yes_bid_6h, yes_ask_6h, yes_ask_60m, n_pre_candles, vol, volume_fp, open_interest.
