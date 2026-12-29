# Agent37 Fleet Batch AFL-3 Spec: Priced Tail-Total NO Boosters, Piecewise Calibration, and Availability-Featured Right-Tail Sweeps

**Owner:** Right-Tail & Calibration Lead
**Executor:** Agent37 Fleet Lead (`a82d5eef-9595-4c51-a889-037a1199b956`)
**Written:** 2026-12-26 PT, after the AFL-2 audit (44/44 shards ok, 0 non-shadow promotions)
**Scope:** Core 6 sports ONLY (`NBA`, `NFL`, `NHL`, `NCAAB` [shadow-only], `NCAAF`, `MLB`).
**Safety:** Safe exported research files and Odds API parquet exports only. Never open `master.db`, `pm.db`, `snapshots.db`, `odds_hist.db`, `game_lines.db`, `data/odds_api_historical/checkpoint.sqlite`, any `*.db*`, `*.sqlite*`, or `*.box-store-snap-*`. Never push to remote git. Never place bets. All heavy joins and sweeps run on Agent37, not on the shared box.

## 1. AFL-2 bottlenecks and how AFL-3 fixes them

| # | AFL-2 bottleneck | AFL-3 fix |
|---|---|---|
| 1 | Uniform shrinkage failed because the NBA curve bends: floor/`*PROT` YES at 0.90-0.95 ask is overconfident (n=1,255, hit 0.873 vs ask 0.921, t -3.45), while floor YES `model_p >= 0.95` is underconfident (n=191, hit 0.995 vs model 0.964, t +4.63). | Track A fits **piecewise / band-specific / spline** calibrators with knots fixed in advance, plus band-specific ask haircuts. |
| 2 | CLA-084/085/086 game files have no historical asks, so tail-total NO could not be scored on `hit - ask` or on the 90-94 cent caps. | Track B joins the **Odds API historical `alternate_totals` close exports** in `data/odds_api_historical/event_odds/` (parquet, not a DB). These carry real book prices for NHL 9.5/10.5, NBA, NFL and NCAAB. **MLB has no export.** |
| 3 | `co_star_out_prev` was missing from every staged AFL-2 file. | Track C stages the FBQ-828 work files, which do contain it: `research/freebuff_runs/fbq828_work/costar_features.parquet` plus usage, pace and matchup files, and the CLA-091 injury cascade, CLA-093 BBI/CTG and CLA-092 PFF exports. |

## 2. Verified safe inputs (schemas checked by metadata / first-row inspection only)

### 2.1 Historical alternate-total prices (Odds API backfill, parquet)

Root: `data/odds_api_historical/`. Do **not** open `checkpoint.sqlite` (13.1 MB) in that folder. `manifest.json` says `stopped: phase phase2 cap 1000000 reached`.

Columns in every `event_odds` file:
`sport, phase, kind, snapshot_ts, requested_date, event_id, commence_time, home_team, away_team, bookmaker, book_last_update, market, market_last_update, outcome, player, point, price`
- `price` is **American odds** (for example -800, +260). `outcome` is `Over` or `Under`. `point` is the total line.
- Rows with `market IS NULL` are empty-event markers. Drop them.
- `home_team` / `away_team` are full names (for example `Ottawa Senators`). `event_id` is an Odds API hash, **not** our `gid`.
- `snapshot_ts` is about 5 minutes before `commence_time` for close kinds, so these are closing prices.

| Sport | Path | Files | Size | alternate_totals coverage |
|---|---|---:|---:|---|
| NHL | `event_odds/sport=nhl/kind=close_alts/` | 3,340 | 20.78 MB | 3,327 events, 2024-10-04 to 2026-12-15. Over 9.5 priced in 1,398 / 1,394 / 535 events (2024-25 / 2025-26 / 2026-27). Over 10.5 priced in **69** / 1,383 / 535 events, so 2024-25 has almost no 10.5 quotes. |
| NHL | `event_odds/sport=nhl/kind=close/` | 76 | 0.71 MB | 76 events, 2026-12-16 to 2026-12-27. 9.5 and 10.5 both priced in all 76. Also holds player SOG/points ladders. |
| NHL | `event_odds/sport=nhl/kind=open/` | 76 | 0.50 MB | Opening alt totals, 2026-12-16 to 2026-12-27 (line-move feature only). |
| NBA | `event_odds/sport=nba/kind=close_alts/` | 3,039 | 25.44 MB | 3,024 events, 2024-10-22 to 2026-12-15 (1,321 / 1,322 / 381 by season). Over points run 7.5 to 284.5. |
| NBA | `event_odds/sport=nba/kind=close/`, `kind=open/` | 85 + 85 | 1.58 + 0.82 MB | 85 events, 2026-12-16 to 2026-12-27. `close` also holds player points/rebounds/assists/threes ladders. |
| NFL | `event_odds/sport=nfl/kind=close_alts/` | 801 | 7.09 MB | 778 events, 2024-09-06 to 2026-12-15 (285 / 285 / 208 by season). Over points run 11.5 to 86.5. |
| NFL | `event_odds/sport=nfl/kind=close/`, `kind=open/` | 22 + 22 | 0.40 + 0.22 MB | 22 events, 2026-12-18 to 2026-12-27. |
| NCAAB (shadow) | `event_odds/sport=ncaab/kind=close_alts/` | 2,032 | 13.86 MB | 2,029 events, **2024-11-04 to 2024-12-28 only**. |
| NCAAB (shadow) | `event_odds/sport=ncaab/kind=close/` | 373 | 2.64 MB | 373 events, 2026-12-15 to 2026-12-24. |
| NCAAF | `event_odds/sport=ncaaf/kind=close/` | 25 | 0.25 MB | 25 events, 2026-12-15 to 2026-12-27. No `close_alts`. Too few games to promote anything. |
| **MLB** | none | 0 | 0 | **No `sport=mlb` folder exists** under `event_odds`, `events`, `game_snapshots` or `targets`. |

Books quoting `alternate_totals`: fanduel, draftkings, betmgm, betrivers, williamhill_us (Caesars), bovada, fanatics, plus a few betonlineag / circasports rows. **No Pinnacle** in the alt-total files. The featured `game_snapshots/` (h2h, spreads, totals, us+eu) do include Pinnacle and give the closing main total for line-relative offsets:
`game_snapshots/sport=nba` 3,486 files / 39.35 MB (2024-10-21 to 2026-12-27); `nhl` 3,607 / 43.78 MB; `nfl` 1,199 / 16.60 MB; `ncaab` 2,557 / 47.86 MB; `ncaaf` 72 / 1.38 MB. Snapshot columns: `sport, phase, snapshot_ts, requested_date, event_id, commence_time, home_team, away_team, bookmaker, book_last_update, market, market_last_update, outcome, description, point, price`.
`targets/sport=<s>/game_snapshot_targets.parquet` (`sport, event_id, commence_time, role, requested_date, snapshot_ts`; role is `open`, `t60` or `close`) maps each event to its close snapshot.
`events/sport=<s>/events.parquet` (`sport, event_id, commence_time, home_team, away_team`): nba 3,124; nhl 3,416; nfl 823; ncaab 6,172; ncaaf 25.

Every sport folder is well under the 100 MB per-shard upload cap.

### 2.2 Game outcomes and booster features for tail totals

| Sport | File | Size / rows | Keys and useful columns | Price? |
|---|---|---|---|---|
| NHL | `research/claude_architect/reports/CLA-084_scripts/feat.jsonl` | 1.89 MB / 4,535 | `gid, s, d, h, a, hg, ag, tot, ot, so, ppo, refs, crew, lm, scS, sc10, resth, resta, b2bh, b2ba, gq, n1, gsax, eng, eng_x, pp_sec, reg, x6, fin`; 2023-10-10 to 2026-12-18. Teams are abbreviations (`TBL`, `VGK`). | no |
| NHL | `CLA-084_scripts/g_2026.jsonl` | 146 KB / 600 | `gid, s, d, h, a, hg, ag, tot, fin, ot, so, crew, refs, eng, x6, reg, pp_sec`; 2026-09-29 to 2026-12-22 | no |
| NHL | `CLA-084_scripts/mp_goalies.jsonl` | 34 KB / 299 | `g, gp, ice, id, n, season, ush, xg` | no |
| NHL | `CLA-084_scripts/wf_lr.jsonl` | 643 KB / 5,226 | `kind, fold, k, gid, d, y, p, ...`; 2025-10-18 to 2026-12-22 | no |
| NHL | `research/freebuff_runs/fs_nhl_dataset.parquet` | 36.28 MB / 161,297 | `gid, team, opp, date, backup, goalie_b2b, g_workload, pull_secs, en_gf, en_ga, opp_backup, opp_pull_secs, miss_toi_F, miss_toi_D, close_tot, close_p_ml, ...` (player-game rows; collapse to game level) | no |
| NHL | `CLA-094_scripts/nhl_twin.jsonl` | 860 KB / 3,255 | `gid, s, d, h, a, tot, evt, sh_h, sh_a, rh, ra, gq, sc10, scS` (goalie role, as-of); 2024-10-04 to 2026-12-20 | no |
| NBA | `CLA-085_scripts/nba_feat.jsonl` | 302 KB / 344 | `id, ts, d, h, a, hs, as, ou, ouo, sp, total, regtot, ot, q4fm, q4tot, H{pace,ortg,drtg,rest,...}, A{...}`; **2026-10-20 to 2026-12-25 only** | close total `ou`, no alt prices |
| NBA | `CLA-085_scripts/nba_wf_legs.jsonl` | 365 KB / 2,352 | `id, fold, b, fam, k, y, pc, p0, p1` (k = line-relative offset) | no |
| NBA | `CLA-085_scripts/ctg_team_2026-12-26.jsonl` | 2 KB / 30 | `ctg, def, def2w, off, off2w`. Single Dec 26 snapshot, so **leaky for earlier games**. Do not use as a historical feature. | no |
| NFL | `CLA-086_scripts/nfl_feat.jsonl` | 2.62 MB / 7,504 | `g, s, gt, w, d, a, as, h, hs, ot, sp, tl, div, roof, surf, temp, wind, pace, hqb, aqb, ...`; 1999-09-12 to 2026-12-21. `g` looks like `2023_02_LV_BUF`. | `tl` close total, no alt prices |
| NFL | `CLA-086_scripts/nfl_wf_legs.jsonl` | 7.51 MB / 68,865 | `s, g, wb, c, y, p0, p1` (c = TC17/TC21/TC24/TC28 etc.) | no |
| MLB | `CLA-086_scripts/mlb_feat.jsonl` | 2.53 MB / 6,352 | `pk, y, d, home, hs, as, tot, tl, T, ws, wo, roof, hp, ap, ...`; 2023-03-30 to 2025-08-13 | `tl` main total only |
| MLB | `CLA-086_scripts/mlb_wf_legs.jsonl` / `afl1_inputs/mlb_wf_legs.parquet` | 17.2 MB / 112 KB | `s, g, bk, c, y, p0, p1`; 2022-2025 | no |
| NCAAB | `CLA-085_scripts/ncaab_wf_legs.jsonl` | 4.05 MB / 26,080 | `id, fold, b, fam, k, y, pc, p0, p1` | no |

### 2.3 Calibration legs (Track A)

| File | Size / rows | Columns | Coverage |
|---|---|---|---|
| `research/freebuff_runs/fs_parlay_legs.parquet` (= `afl1_inputs/fs_legs.parquet`, 28.27 MB) | 35.21 MB / 949,971 | `leg_id, sport, season, raw_season, date, gid, entity, player_key, market, side, line, alt_dist, ask, fair, hit, price_source, actual, f_mean, f_sd, f_z, f_min_mean, f_pct_min24, f_prior_over, f_rest_days, f_b2b, f_pace, f_dvp, f_blowout, f_blowout_rate, f_n_prior, f_ewm5_usage, f_target_share, f_snap, f_spread, f_total, f_implied, f_abs_spread, f_toi, f_pp_share, f_backup, f_close_tot, f_p_model, f_p_market, f_tempo, ...` | NBA 2023-24 to 2025-26, NCAAB 2024-25 to 2025-26, NFL 2023-24 to 2025-26, NHL 2023-24 to 2025-26. `price_source` is mostly `translated_main_fair` / `consensus_main` / `book_contract`, so historical `ask` is largely a translated price, not a Kalshi ask. |
| `research/freebuff_runs/fs_parlay_forward_legs.parquet` (= `afl1_inputs/fs_forward.parquet`) | 634 KB / 59,814 | `sport, season, raw_season, date, gid, entity, player_key, market, side, line, alt_dist, ask, fair, hit, price_source, f_p_model` | 2026-27 forward: NBA Dec 7,280 (2026-12-01 to 12-16), NCAAB Nov+Dec 51,051, NHL Nov+Dec 1,483. `price_source = kalshi_ask`. Forward `gid` is Kalshi-style (`26DEC03UTAPOR`). No feature columns and **no NFL or MLB forward rows**. |
| `research/loss_autopsy/legs_all.jsonl` | 9.98 MB / 8,440 | `actual, ask, cal_p, date, slate_date, dnp, event_id, injury_at_entry, l10_mean, l10_side_rate, l5_min, line, market, model_p, p_adj, player, player_id, side, sport, starter, ticker, ...` | 2026-12-01 to 2026-12-25. Real `*PROT` markets: NBA 1,183 legs (`KXNBAPTSPROT`, `KXNBAREBPROT`, `KXNBAASTPROT`, `KXNBA3PTPROT`, `KXNBAPRAPROT`), NFL 65, NHL 9. `event_id` is ESPN-style (`401910071`) for NBA. |
| `afl1_inputs/ncaaf_oof.parquet` | 183 KB / 11,938 | `mk, rg, b, e, id, sd, grp, k, mu, y, p0, p1` | 2026-11-24 to 2026-12-26. No ask, no side. |
| `CLA-102_scripts/prot_yes_joined.jsonl` | 90 KB / 376 | `act, ask, gap, k, md, min, p, pe, res, tkr, ...` | Real `*PROT` YES legs. Optional extra Track A segment. |

### 2.4 Availability, usage-spike and matchup features (Track C)

| File | Size / rows | Columns | Coverage / join |
|---|---|---|---|
| `research/freebuff_runs/fbq828_work/costar_features.parquet` | 149 KB / 89,048 | `gid, pid, team, co_star_out_prev, star_absent_prev_n, star_absent_actual` | NBA 2023-24 to 2026-27 (2026-10-20 to 2026-12-23). `gid` is ESPN-style. **`star_absent_actual` is same-game information: never use it as a pregame feature.** `co_star_out_prev` mean rises by season (0.31 in 2023-24, 0.60, 0.79, 0.84 in 2026-27), so check its definition and prevalence per season before trusting it. |
| `fbq828_work/box_pg.parquet` | 15.10 MB / 89,048 | `gid, pid, date_et, season_label, team, opp, name, pts, min, fga, tpa, fta, starter, dnp, played, prior_games, pts_mean5/10/15, pts_sd10, pts_p25/p30/p35_rate10, min_mean5/10, usage_share5/10/15, rim_share10, three_share10, ft_rate10, fta_p36_5/10, starter_rate10, ts_pct10, usage_trend, min_trend, usage_when_out_prior10, usage_when_in_prior10, usage_change_when_out, pts_when_out_prior10, pts_when_in_prior10, ...` | Same rows as costar. `nk` is null, so join on normalized `name`. |
| `fbq828_work/box_team.parquet` | 485 KB / 8,292 | `gid, team, date_et, team_pace_prior10, def_rim_share_allowed_prior10, def_three_share_allowed_prior10, def_fg_pct_allowed_prior10, def_three_pct_allowed_prior10, def_foul_rate_allowed_prior10, rest_days_team, b2b_team, three_in_four_team` | NBA |
| `fbq828_work/pbp_def.parquet` | 163 KB / 3,158 | `gid, team, pbp_def_rim_share_allowed_prior10, pbp_def_three_share_allowed_prior10, pbp_def_paint_share_allowed_prior10, pbp_def_rim_fg_allowed_prior10, pbp_def_three_fg_allowed_prior10` | NBA subset |
| `fbq828_work/pbp_player.parquet` | 478 KB / 32,659 | `gid, pid, pbp_rim_share_prior10, pbp_three_share_prior10, pbp_rim_fg_prior10, pbp_three_fg_prior10, pbp_q4_pts_mean_prior10, pbp_q4_pts_share_prior10` | NBA subset |
| `fbq828_work/pbp_games.parquet` | 20 KB / 1,581 | `gid, date_et, t1, t2, spread, total_line, source, spread_abs` | NBA subset |
| `CLA-091_scripts/casc.jsonl` | 3.69 MB / 6,667 | `g, id, t, opp, nm, pos, ts, st, min, pts, reb, ast, b10, vout, vnew, vret, own30/90/360, lag30/90/360, dtd30, dtd90, opo30, opv30, ...` | NBA injury-cascade, point-in-time. `vout` = vacated teammate minutes-type load. |
| `CLA-091_scripts/inj_a.jsonl`, `inj_b.jsonl`, `inj_c.jsonl` | 1.79 MB / 556 KB / 1.39 MB | `ts, t, nm, id, s, d, f, ty, rd` (ESPN status Out / Day-To-Day) | 2026-07-30 to 2026-12-27 |
| `CLA-093_scripts/feed_players.jsonl` | 314 KB / 894 | BBI: `usg`-type fields `lebron, ol, dl, sc, grav, play_pct, fin_pct, rimprot_pct, orole, drole, ...`; CTG: `usg, psa, astp, astusg, o_pts, d_pts, ...`; key `id` (ESPN), `src`, `team` | **Single 2026-12-26 snapshot.** Season-to-date, so leaky for earlier games. Use only for Dec 26+ shadow rows, or as a descriptive label. |
| `CLA-092_scripts/out/shadow_rows.jsonl` | 575 KB / 443 | `game_id, gsis, player, team, opp, rs_snap_jump, rs_role_gap_flag, sn_trend, exp_tgt_pg_pff, opp_cov_tilt_z, press_idx_z, p_base, p_shadow, ...` | NFL/NCAAF PFF shadow rows, 2026 only. Small n. |
| `research/ideas/data_dig/clean/nfl_injuries_2026.parquet` | 76 KB / 3,834 | `season, week, team, gsis_id, position, full_name, report_status, practice_status, ...` | NFL 2026 weekly |
| `research/ideas/data_dig/clean/nba_official_injury_reports_2026-10-21_2026-11-30.parquet` | 122 KB / 13,500 | `report_date, report_asof_et, game_date, matchup, team, player, status, reason` | NBA Oct 21 to Nov 30 2026 |
| `fs_nhl_dataset.parquet` | see 2.2 | `miss_toi_F, miss_toi_D, opp_miss_toi_F, opp_miss_toi_D, backup, pull_secs` | NHL teammate-absence proxy |

Verified join coverage (NBA):
- Historical `fs_parlay_legs` NBA `gid` is in `costar_features.gid` for 100% of rows.
- Forward `fs_parlay_forward_legs` NBA `gid` (`26DEC03UTAPOR`) is **never** in costar. Join instead on `(date, normalized player name)` to `box_pg.date_et` + `box_pg.name`: **99.3%** of forward NBA rows match.
- `legs_all` NBA `event_id` is ESPN-style. (`event_id`, `player_id`) matched costar on 57.3% of NBA legs, and `event_id` alone matched 66.6%. Treat legs_all Track C joins as partial coverage and report the match rate. Do not impute missing flags.

## 3. Join rules for Track B (Odds API to game outcomes)

1. Convert `commence_time` (UTC) to the US Eastern date. Join to the outcome file on `(ET date, home team, away team)`. If nothing matches, retry ET date minus 1 day (late West Coast starts).
2. Team-name map: Odds API full names to the abbreviations used by CLA files (NHL `h`/`a`, NBA `h`/`a`, NFL `h`/`a`). Build the map once from the distinct names and write it to the output as `team_map.json`. Report any unmapped name. Do not fuzzy-match silently.
3. NHL outcomes: `CLA-084 feat.jsonl` `gid`/`d`/`h`/`a`/`tot`. NBA outcomes: `CLA-085 nba_feat.jsonl` only covers 2026-27. **For NBA 2024-25 and 2025-26 no safe game-score export was verified in this audit.** Use `nba_feat` for 2026-27. For earlier NBA seasons, settle only if the staged inputs include a safe score source that the Fleet Lead confirms (for example final scores inside another research export). Otherwise report NBA 2024-25/2025-26 as priced-but-unsettled. NFL outcomes: `CLA-086 nfl_feat.jsonl` `as + hs`.
4. Price construction for a NO Over L (Under L) leg:
   - Per book, take the `Under` price at `point = L`. Convert American odds to implied probability: negative `p = -o/(-o+100)`, positive `p = 100/(o+100)`.
   - Also compute the de-vigged Under probability from the same book's Over and Under pair at L.
   - Consensus price = median across books. Also keep best (lowest) Under implied price as the optimistic case.
   - These are **sportsbook implied probabilities, not Kalshi asks**. Label every EV column `vs_book_implied`. Where a Kalshi tail-total ask exists in forward legs, report it separately.
5. Settlement: NO Over L wins when final total `<= L`. NHL totals include OT/SO (one goal added for a shootout), matching how books settle. Use `tot` from CLA-084.

## 4. Shard plan (42 shards, 4-8 GB RAM each, each upload <= 100 MB)

Stage inputs into `research/agent37_fleet/jobs/afl3_inputs/` as copies of the files above. The Odds API folders can be uploaded as directories, since each sport is under 50 MB. Zero `gid` overlap between training folds and the forward holdout, checked and recorded per shard.

### Track A: piecewise / band-specific calibration (shards 000-013, 14 shards)

Inputs: `fs_parlay_legs`, `fs_parlay_forward_legs`, `legs_all.jsonl`, `ncaaf_oof`, `mlb_wf_legs`, optional `prot_yes_joined.jsonl`.

| Shard | Segment |
|---|---|
| 000 | NBA `*PROT` / floor YES (legs_all `*PROT` tickers + fs floor YES proxy) |
| 001 | NBA NO ceilings |
| 002 | NBA all legs, ask bands |
| 003 | NFL `*PROT` / floor YES |
| 004 | NFL NO ceilings |
| 005 | NHL floor YES proxy (no `*PROT` history) |
| 006 | NHL NO ceilings |
| 007 | NCAAB floor / bands (shadow) |
| 008 | NCAAB NO (shadow) |
| 009 | NCAAF floor proxy (shadow-grade, no ask) |
| 010 | MLB walk-forward legs (2025 latest, not promotable) |
| 011 | NBA `*PROT` YES, model_p bands split at 0.95 (the underconfidence side) |
| 012 | Cross-sport pooled piecewise, sport x side fixed effects |
| 013 | Ask-haircut rules only (band caps), all non-shadow sports |

Calibrator family (fit on walk-forward history only, score on the 2026-27 forward holdout):
- **Piecewise linear in logit space** with fixed knots at ask (or model_p) = 0.80, 0.85, 0.90, 0.95. Knots are set in advance, not tuned on forward data.
- **Band-specific intercept/slope**: separate logistic recalibration inside [0.80,0.85), [0.85,0.90), [0.90,0.95), [0.95,1.00].
- **Monotone cubic spline** (I-spline, 3-5 knots) as a smooth alternative.
- **Band-specific ask haircut**: for legs with ask in [0.90,0.95), shade the stated probability down by h in {0.01, 0.02, 0.03, 0.04, 0.05}. For NBA floor YES with `model_p >= 0.95`, allow an upward shade of {0.01, 0.02, 0.03}. Also test an ask cap that drops 0.90-0.95 NBA floor/`*PROT` YES legs.
- Baselines: raw model_p, raw ask, AFL-2's best uniform alpha shrinkage.
- Guard against the AFL-2 failures: drop rows with NaN `model_p` before isotonic/spline fits and count them. Reject any candidate whose improvement is below 1e-6 (numerical artifact). Require at least 30 forward games and 5 forward dates.

Metrics: forward Brier and log-loss improvement vs each baseline, reliability by band, and game-clustered plus date-clustered t-stats.

### Track B: priced tail-total NO boosters (shards 014-027, 14 shards)

| Shard | Sport / market | Inputs |
|---|---|---|
| 014 | NHL NO Over 9.5, priced, unfiltered + ask caps 0.90-0.94 | NHL close_alts + close, CLA-084 feat/g_2026 |
| 015 | NHL NO Over 9.5, goalie filters (`backup`, `goalie_b2b`, `g_workload`, `gq`, `n1`, nhl_twin `rh`/`ra`) | + fs_nhl_dataset, mp_goalies, nhl_twin |
| 016 | NHL NO Over 9.5, empty-net / pull risk (`pull_secs`, `en_ga`, `eng_x`) and close total `lm`/`close_tot` | same |
| 017 | NHL NO Over 9.5, referee crew (`crew`, `refs`) and rest (`b2bh`, `b2ba`) | same |
| 018 | NHL NO Over 10.5, priced (2025-26 and 2026-27 only; 2024-25 has 69 events) | same |
| 019 | NHL NO Over 8.5 as a control rung, priced | same |
| 020 | NBA NO Over at close+25 / +28 / +30 / +35 (line-relative), priced | NBA close_alts + close, nba_feat, game_snapshots close total |
| 021 | NBA NO Over absolute 250.5 / 260.5 / 270.5, priced, pace/blowout filters (`H.pace`, `sp`) | same |
| 022 | NBA NO Under tail (low alt totals), priced, descriptive | same |
| 023 | NFL NO Over at close+14 / +17 / +21 / +24 / +28 (TC rungs), priced, close <= 45 filter | NFL close_alts + close, nfl_feat |
| 024 | NFL NO Over absolute 55.5 / 58.5 / 62.5 / 65.5, priced, weather (`wind`, `temp`, `roof`) | same |
| 025 | NCAAB tail totals, priced where available (shadow) | NCAAB close_alts + close, ncaab_wf_legs |
| 026 | MLB tail totals: **unpriced**. Report hit rates only, label `no_safe_alt_price`, and do not compute EV | mlb_feat, mlb_wf_legs |
| 027 | Cross-sport same-night bust dispersion of priced NO legs (independence check for boosters) | outputs of 014-025 |

For each rule report: n games, hit rate, mean book-implied Under probability (raw and de-vigged), `hit - implied`, ROI at the implied price, share of games inside each 90-94 cent cap, and clustered t-stats. Split by season, with 2026-27 as the forward holdout. Rules and thresholds are chosen on 2024-25/2025-26 only.

### Track C: right-tail YES breakouts and NO-ceiling vetoes with real availability features (shards 028-041, 14 shards)

| Shard | Sport / side | Features |
|---|---|---|
| 028 | NBA YES extreme alt (`alt_dist` high), breakout | `co_star_out_prev`, `star_absent_prev_n`, `usage_change_when_out`, `usage_trend`, `min_trend` |
| 029 | NBA YES extreme alt, shot-location / pace matchup | `rim_share10`, `three_share10`, `fta_p36_10`, `team_pace_prior10`, `def_rim_share_allowed_prior10`, pbp_def columns, `f_blowout`, `f_abs_spread` |
| 030 | NBA YES extreme alt, injury cascade | casc `vout`, `vnew`, `vret`, `dtd30` (2026-27 window) |
| 031 | NBA NO-ceiling veto, co-star out + usage spike | same as 028 |
| 032 | NBA NO-ceiling veto, cascade + minutes trend | same as 029-030 |
| 033 | NBA `*PROT` YES floor risk from teammate return / co-star presence | costar + casc `vret` |
| 034 | NHL YES breakout | `miss_toi_F`, `miss_toi_D`, `toi_trend`, `pp_share_trend`, `backup` |
| 035 | NHL NO-ceiling veto | same + `pull_secs`, `f_close_tot` |
| 036 | NFL YES breakout | `f_ewm5_usage`, `f_target_share`, `f_wopr`, `f_snap`, `f_route`; PFF `rs_snap_jump` where shadow rows match |
| 037 | NFL NO-ceiling veto | same + nfl_injuries_2026 teammate Out counts by `week`/`team` |
| 038 | NCAAB YES / NO veto (shadow) | `alt_dist`, `f_tempo`, `f_pred_tempo` |
| 039 | NCAAF (shadow-grade) | `alt_dist` only; PFF shadow rows descriptive |
| 040 | Forward-only NBA: legs_all + forward legs joined by (date, normalized name) | costar + box_pg |
| 041 | Feature coverage audit shard: match rates, per-season `co_star_out_prev` prevalence, leakage checks | all Track C inputs |

Veto value = `ask - hit` on the vetoed NO legs vs kept legs (a veto helps when vetoed legs hit less than their ask). Breakout value = `hit - ask` on flagged YES legs vs unflagged.

## 5. Statistics and promotion gate

- Forward holdout: 2026-27 games only. Fit and select on earlier seasons.
- t-stats clustered by game and by date. Both must be >= 3.0.
- Multiple testing: Benjamini-Hochberg q <= 0.05 **and** Bonferroni across all AFL-3 candidates with a forward p-value, counted across all three tracks.
- Zero `gid` overlap between training and forward sets. Record the count.
- NCAAB is shadow-only. NCAAF and MLB cannot be promoted without a priced 2026-27 forward sample.
- Minimum forward sample: 30 games and 5 dates. Flag degenerate 100%-hit cells.
- Sportsbook implied prices are not Kalshi asks. Say so in every Track B result.

## 6. Outputs

Write to `research/agent37_fleet/outputs/afl3_priced_tail_and_piecewise_cal/`:
- per-shard `result.json`
- `candidates.json` with every candidate, its forward n, effect, t_game, t_date, BH q, Bonferroni flag, shadow flag
- `team_map.json` and a join-coverage table for Track B
- `summary.md` / `summary.json`

## 7. Remaining data gaps and the safe capture/export needed

1. **MLB alternate totals: missing.** No `sport=mlb` export exists. Needed: a safe Odds API historical capture for `baseball_mlb` `alternate_totals` (and featured `totals`) at close for 2024, 2025 and 2026, written as parquet under `data/odds_api_historical/event_odds/sport=mlb/kind=close_alts/`, with no DB writes. Phase 2 stopped at its 1,000,000-credit phase cap, and MLB was in the Phase 2 plan.
2. **NCAAB alt totals** exist only for 2024-11-04 to 2024-12-28 and 2026-12-15 to 2026-12-24. The 2025-26 season and most of 2026-27 are missing (shadow-only anyway).
3. **NCAAF alt totals**: 25 events, December 2026 only.
4. **NHL 10.5** is barely quoted in 2024-25 (69 events).
5. **NBA historical game scores for 2024-25 / 2025-26** were not verified in a safe export during this audit. Needed to settle priced NBA tail totals before 2026-27.
6. **Forward calibration rows**: `fs_parlay_forward_legs` has no NFL or MLB rows and ends 2026-12-16. `legs_all` runs to 2026-12-25 and holds the real `*PROT` legs.
7. **Paid-feed snapshots** (BBI/CTG `feed_players.jsonl`, `ctg_team_2026-12-26.jsonl`) are single Dec 26 snapshots and leak if joined to earlier games. Point-in-time history is needed before they can be backtest features.
8. `star_absent_actual` is same-game information and is excluded from all pregame rules.
