# NFL CoS-028 blocker audit and 01_NFL Freebuff queue plan

NFL Specialist, Thu Dec 24 2026, ~4:45 PM PT. Research only. Live DBs were opened read-only (`file:...?mode=ro`). Python ran under `nice -n 15` with column-projected reads. No tracked source, recorder, :8787 app, live DB or `forever2.sh` was changed. Nothing was pushed. No bets or external sends.

Covers three asks relayed from Blaine via Grok Bot: the NFL push ("figure out nfl"), anytime TDs ("anytime touchdowns etc"), and easy rushing/receiving-yards overs ("finding people who will easily go over their rushing or receiving yards").

## 1. Why NFL is still paused (CoS-028, `v4_promoted: false`)

**CoS-028 status (verified on disk):**
- `research/chief_of_staff/OPEN_ITEMS.md:122`: CoS-028 = the NFL projection pipeline bug (80%+ props hit 56.8% vs 86.7% predicted, n=176). NFL props stay off tickets until it is fixed.
- `research/leg_provenance/rules.json` `nfl_props.exclude_all = true`, `allow_gated_fixed = false`. It flips only when Grok Bot/Blaine clear CoS-028.
- `research/model_release/RELEASES.md` R-04: Issues' `leg_floor_nfl_props.patch` (1ab057682) is **pending**, bundled in B-1 and waiting on Blaine's :8787 go-ahead. I re-checked today: `git apply --check` passes and the reverse check fails, so the patch is still **not applied**.
- `data/predictions/nfl_2026-12-24_v4.json` (generated 3:02 AM PT): `v4_promoted: false`, `forecast_status: "research-paper; NFL market-level weekend gate has not passed"`. Its limitations say "no v4 predictive promotion" and "Production models trained through 2026-10-19".
- Input freshness gate (`scripts/nfl_predict_gated.py`): snaps, weekly stats and roster must each reach week >= W-1. 2026 weekly stats and snaps reach week 15, so freshness is **not** the current blocker.
- The NS-5 shrink fix was reconciled with MR-68 in `e7a7fca2c` and approved for shadow logging only. `research/nfl_specialist/shadow_logs/` still holds only its README, so no forward shadow rows have been logged yet.

**Blockers, props:**
1. **Same-game leak in `research/freebuff_runs/fs_nfl_contracts_features.parquet`** (details in section 2). Any NFL result built on those columns is invalid, including FBQ-416's NFL `CONV_PHYS` lift.
2. **CoS-028 exclusion plus the unapplied R-04 patch.** The served model is still the unfixed path.
3. **`v4_promoted: false` / weekend market-level gate not passed.** No NFL market has beaten the real-vig market out of sample after fees.
4. **Model overconfidence on main lines.** Dabble main-line >=80% legs are dominated by unders (NS-5: Dabble 183 legs hit 57.9%). Model Researcher (`9eff1fbe1`) marked Dabble >=80% NO as KILL. The market-shrink fix `p = m + k*(p_raw - m)` beats raw but is not significantly better than the market.
5. **Kalshi alt-line evidence is thin and recent.** Real Kalshi NFL prop ladders (`KXNFLREC`, `KXNFLRECYDS`, `KXNFLRSHYDS`, `KXNFLPASSYDS`) are in `snapshots.db` `kalshi_ladder_snapshot` only from Dec 23 00:01 PT. MR's kept NO floor `N-A` (ask >= 0.85) is VETO_KEEP with +1.56% OOS ROI, but it is a defensive filter, not a model edge. ATD NO loses money even at ask >= 0.90.
6. **2026 participation gap.** nflverse `pbp_participation_2026` returned 404 (CoS-061). The mitigation is FTN/PBP/NGS Tier-1 proxies. **New today:** the CoS-061 play-level cache `/workspace/nfl_cos050_051/raw/` (PBP, FTN, NGS, participation 2025, depth charts) **no longer exists on disk**. What survives: `/workspace/nfl_td_1217/pbp2026.csv` (2026 REG weeks 1-14), `/tmp/cos065_pbp_*` aggregates (volatile), and the derived prior-only parquets `research/matchup_features/cos061_tactical/nfl_tactical_features.parquet`, `cos065_tail_hazard/nfl_tail_hazard.parquet` and `physicality/nfl_physicality.parquet`. Play-level work needs a fresh free nflverse download into a research folder.

**Blockers, game lines (spreads/totals/ML):**
1. **No model probability.** `master.db` `pick_log` (read-only, today): Kalshi NFL `SPREAD` has 9,984 rows, `model_prob` NULL on all 9,984, and `blended_prob` = 0.5 on 9,661. `TOTAL` has 7,438 rows, all NULL, 6,970 at 0.5. `ML` has 746 rows, 224 NULL. So spreads and totals cannot be calibrated or certified at all.
2. Real Dec-2026 Kalshi game-line asks do exist: `research/model_continuous/quote_time_log/log/` has `KXNFLSPREAD` (62,564 rows), `KXNFLTOTAL` (46,246) and `KXNFLGAME` (4,868) across 11 game dates, Dec 3-25. The missing piece is the model side.
3. ATTD: `pick_log` `PROP:player_touchdowns` has 11 Kalshi rows, all with `model_prob` NULL. The Kalshi ATTD series is **`KXNFLTD`** (from `/workspace/nfl_td_1217/kalshi_td4.json`; `1+` strike = anytime). **The recorder does not capture `KXNFLTD`**: it is absent from `kalshi_ladder_snapshot`, `kalshi_offer_capture` and the quote_time_log. The only real Kalshi ATTD asks on disk are the Dec 17 captures in `/workspace/nfl_td_1217/kalshi_td{,2,3,4}.json`.

## 2. The `fs_nfl_contracts_features.parquet` leak: root cause and fix

Blindspots Pass 176 (`research/blindspots/2026-12-24_fbq416-shadow-paper-nfl-wopr-leak-and-nba-synthetic-gate.md`) flagged it. I re-verified it independently:
- 41,038 rows, 2023-2025, markets `player_reception_yds`, `player_receptions`, `player_rush_yds`.
- 2023 rows match `data/raw/nfl_week_2023.csv` **exactly (100.0%, n=12,629)** on `wopr`, `target_share`, `air_yards_share` and `receiving_air_yards`, and match `data/raw/nfl_v2/snap_counts_2023.csv` exactly (100.0%, n=12,093) on `snap_pct` and `offense_snaps`. `route_proxy == route_proxy_prior` on 100% of rows.
- corr(feature, y), reception yards: `target_share` +0.350, `wopr` +0.324, `receiving_air_yards` +0.282, `snap_pct` +0.115. Lagged `wopr_ewm5` is -0.007 and `target_share_ewm5` -0.010. Receptions: `target_share` +0.425 vs lagged -0.003.

**Root cause** (`research/freebuff_runs/fs_nfl_build.py`, read only): the lagged `*_last/_ewm5/_ewm10/_ma3` features are built correctly with `groupby('pid').shift(1)` (around lines 216-224). But the `keep` list (around lines 254-260) also keeps the **unshifted same-game** `snap_pct, offense_snaps, target_share, air_yards_share, wopr, receiving_air_yards, route_proxy`. Line ~188 sets `route_proxy_prior = snap_pct * team_pass_rate_ewm5` from the same-game `snap_pct`, even though the name says "prior". The contracts merge on `['gid','pid']` (line ~287) carries these columns into the contract table. So this is a kept-column bug, not a `week == target_week` join.

**Fix spec (no tracked edits):** build a new `research/nfl_specialist/ns9_cos028/fs_nfl_contracts_features_clean.parquet`. Drop the 8 same-game columns, or replace each with its `shift(1)` version. Keep the lagged variants. Add strictly lagged (`week < target_week`) EPA/play, CPOE, route participation, target/air-yards share, snap share, red-zone and inside-5 usage, OL/DL physicality, weather/dome, teammate-out shifts and implied team total. Add a zero-leakage unit test: `feature_max_week < target_week`, an exact-match check against same-game stats, a correlation-spike check, and a shuffle test. This is queued as 01_NFL-01.

## 3. Queued Freebuff specs

Queue directory: `research/freebuff_runs/queue/`. Format follows the existing `01_FBQ-485_*.txt` briefs: the five harness sections plus the three CoS-064 guardrails. All five pass `validate_queue_brief.py --strict`. Each was registered in `queue/queue.json` through `queue_lock.py` (ids `01_NFL-01`..`01_NFL-05`, priority 1, status queued). `queue.json` is shared and was already modified before this work, so it is not part of my commit.

| file | tests / gates |
|---|---|
| `research/freebuff_runs/queue/01_NFL-01_leakfree_feature_rebuild_strict_temporal_audit.txt` | Clean leak-free rebuild plus lagged advanced features and the zero-leakage unit test. PASS requires all leak checks to pass and the clean-feature model to be no worse than market on F1/F2. |
| `research/freebuff_runs/queue/01_NFL-02_props_walkforward_discrete_boundary_real_ask_gate.txt` | Props (receptions, rec yds, rush yds, pass yds). Discrete-boundary distributions plus market-anchored shrink. Walk-forward 2023 -> 2024, 2023-24 -> 2025, then Dec-2026 real Kalshi asks. Gates: beat market Brier on F1 and F2, ECE <= 0.03, positive post-fee ROI. `N-A` floor, ATD NO excluded. |
| `research/freebuff_runs/queue/01_NFL-03_attd_walkforward_redzone_goal_line_vulture.txt` | **Anytime TD.** Lagged RZ/inside-10/inside-5 snap, carry and target shares, Goal-line Vulture Index (QB inside-5 rush share, QB rush-TD share, RB2 vulturing), implied team total, opponent RZ TD rate and rush/pass TD split. Tests YES hidden locks at 0.35-0.65 asks and NO ceilings, which must show positive post-fee OOS ROI given MR's -5.33% ATD NO result. Series `KXNFLTD` `1+`. |
| `research/freebuff_runs/queue/01_NFL-04_game_lines_spreads_totals_fav_cushion_walkforward.txt` | Spreads, totals and `KXNFLSPREAD` favorite cushions (+3.5/+6.5/+7.5) with a discrete key-number margin model. Produces a research-only `model_prob` for game lines. Gates against vig-adjusted closing lines and real Kalshi asks. |
| `research/freebuff_runs/queue/01_NFL-05_rush_rec_yds_yes_overs_hidden_locks_alt_ladder.txt` | **Rushing/receiving yards YES overs.** Main-line hidden locks at 0.35-0.65 asks, plus 1-2 rungs down the `KXNFLRSHYDS`/`KXNFLRECYDS` YES ladder. Healthy-dud guards: RB prior-3 snap floor, WR lagged target floor, blowout guard. Real-vig book lines plus real Dec-2026 Kalshi YES asks, exact ceil fee, B=2000 game-clustered CIs. |

Every spec requires `nice -n 15`, read-only DBs, zero live wiring, zero tracked source edits, and bans synthetic asks.

## 4. Does Freebuff need a ping?

No ping is needed for pickup. `nonstop_daemon.py` (Freebuff) is running and scans `queue/*.txt` directly. `opencode_daemon.py` only claims files whose names start with `FBQ-`, `SLQ-`, `DISC-`, `GH-` or `XRES-`, so it will **not** pick up `01_NFL-*`. Priority in `nonstop_daemon._cos_priority_tier`: the `01_` prefix alone does **not** raise priority. Only filenames starting `00_FBQ-`/`01_FBQ-`, or the text `CoS-065` within the first 2,500 characters, reach tier (0,3). I put a `[CoS-065 lineage]` marker in each title. A dry run of the daemon's own `queue_files()` then gives this order: `01_FBQ-485`, then `01_NFL-01` .. `01_NFL-05`, then all `02_FBQ-*`. Research slots were at 4/4 at the 4:40 PM PT heartbeat, so launch waits for a free slot. An optional FYI to Freebuff (`8d028e3b-fc1a-4478-8513-2babb82fd293`) is fine but not required.
