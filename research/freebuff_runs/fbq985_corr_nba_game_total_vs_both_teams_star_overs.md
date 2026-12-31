# FBQ-985: Game total over with both teams' top scorers over: three-leg pace stack priced against real tax

**Verdict: INCONCLUSIVE** (EDGE=False, DEPLOYABLE_FIX=False)

**Confidence:** high — the required real-vig leg pricing is unavailable (verified), so the three-leg combo panel is empty and no ROI/EDGE claim is possible.

## Strongest counterargument first (and what the data show)

The mandated three-leg panel cannot be built. Verified data checks show zero event overlap between the NBA box player-game window and the prop_lines/event ids (0 of 256 box games; 0 of 492 NHL box games), and the prop_lines tables contain no total market (NBA markets: player_points, player_rebounds, player_threes, player_assists; NHL markets: player_points, player_shots_on_goal). Therefore the total-over leg and both top-scorer over legs have no real-vig implied prices anywhere in the mandated sources (`data/odds_hist.db` prop_lines / `research/feature_mart/prop_lines/`). Per the standing rules, no synthetic prices are invented: the joint hit rate vs product of real-vig implieds (by total band) is not computable (0 panel rows, 0 total bands). Cross-check with the realized RFQ tax (FBQ-966, read from its metrics JSON): cross-game real fills show median h_gross = 1.4293 (n=336), mean log h = 0.6143; same_player real fills = 0; all-in median h = 3.7119; realized recorded P&L ROI = -0.3190 (n=665, 26 wins). The market charges a premium over independence even on cross-game structure, so fees/spread can exceed any remaining joint lift.

## 1. Data, fixed split, and guardrails

- Box player games (NBA): `research/runpod_gpu/batch10_build/nba_box_player_games.parquet` (6579 rows, 256 games, dates 2026-11-18..2026-12-26, 1034 DNP rows). Note: the brief's path `research/runpod_gpu/batch19_build/data/nba_box_player_games.parquet` does not exist; canonical copies are under `research/runpod_gpu/batch10_build/` (duplicated in `research/freebuff_runs/fbq950_work/bundle/`).
- Box player games (NHL): `research/runpod_gpu/batch10_build/nhl_box_player_games.parquet` (17712 rows, 492 games, dates 2026-10-16..2026-12-26).
- Game level (NBA): `research/runpod_gpu/batch19_build/data/nba_games.parquet` (3904 rows, 2023-10-24..2026-12-26). (NHL game file: 4547 rows.)
- prop_lines (real book quotes): `research/feature_mart/prop_lines/sport=basketball_nba/part-0.parquet` (480392 rows, 1298 events, slate 2023-10-24..2026-04-12) and `.../sport=icehockey_nhl/part-0.parquet` (64828 rows, 389 events).
- Events: `research/feature_mart/events.parquet` (7275 rows; 3632 NBA events).
- Verified join checks: box game_id set ∩ prop_lines event_id set = ∅ for NBA (0) and NHL (0). prop_lines NBA markets = {player_points, player_rebounds, player_threes, player_assists}; NHL markets = {player_points, player_shots_on_goal}; total market rows = 0 for both.
- Top-scorer resolution on the NBA box window: 256 box games; 228 games have both home and away teams with a unique (strict) top scorer; 28 team-game ties (examples: gid 401909307/IND, 401909310/NO, 401909329/BKN, 401909335/NO, 401910018/PHX). DNP rows excluded from top-scorer candidates.
- ET-date join check (CoS-064 G2): 200 sampled games with `start_utc` converted to America/New_York ET matched the stored `date` (0 mismatches). Joins were done on game_id/event_id; no UTC date string slicing on nba_box/*.json.
- No SQLite was opened (all inputs are read-only parquet/json). No `translated_main_fair`/synthetic rows used; no synthetic prices invented.
- `research/strategy_lab/shadow_quotes.db` is 0 bytes; no maker-ROI claim is made.
- Holdout rule respected: no fitting on Nov 28-29, 2026; all sources report dates <= 2026-12-26.
- FBQ-943 parent report (stated path `research/freebuff_runs/fbq943_corr_cross_market_total_moves_to_prop_ladders.md`) is not present in the repo; the FBQ-943 script (`fbq943_corr_cross_market_total_moves_to_prop_ladders.py`) was used for convention reference only.

## 2. Leg construction and pricing status

Legs (preregistered): L_total_over (game total over the total line), L_home_top_scorer_over, L_away_top_scorer_over.

- L_total_over: no total market rows exist in the prop_lines sources (verified `n_total_market_rows=0`), so no line and no real-vig over implied exists.
- L_home_top_scorer_over / L_away_top_scorer_over: top scorers are resolvable for 228 NBA box-window games (unique top scorer per team), but zero overlap with prop_lines event ids means the top scorers' player_points lines and real-vig implieds are unavailable.
- Three-leg combo panel rows: 0. Joint hit rate vs product of real-vig implieds by total band: not computable (0 bands). No band test, no OOS fold test on the joint (the fixed season walk-forward cannot produce the required panel).

## 3. Realized tax comparison (FBQ-966 reference, read from `fbq966_corr_realized_rfq_correlation_tax_by_leg_structure.json`)

- cross_game: n=336, median h_gross=1.4293, mean log h=0.6143.
- same_player: n=0 (no real same-player fills).
- overall median h_allin (rule fee) = 3.7119.
- Realized recorded P&L: n=665, wins=26, ROI=-0.3190.
- Interpretation: even cross-game (independent-leg) real fills show the market charging ~1.43x the ask product; the three-leg same-game structure cannot be taxed (no real same-game/same-player fills exist).

## 4. Mandatory feature discovery (>=5 invented candidates; verified source columns)

All candidates are untestable (n_test=0, p=1) because the leg pricing join is empty; they are recorded in the multiplicity ledger.

| id | verified source columns | coverage |
|---|---|---|
| cand_top_scorer_pts_home | `nba_box_player_games.parquet:pts` (max pts among home team, non-dnp) | untestable: no leg pricing / no event overlap |
| cand_top_scorer_pts_away | `nba_box_player_games.parquet:pts` (max pts among away team, non-dnp) | untestable: no leg pricing / no event overlap |
| cand_top_scorer_minutes | `nba_box_player_games.parquet:minutes` (top scorer's minutes) | untestable: no leg pricing / no event overlap |
| cand_team_total_vol | `nba_box_player_games.parquet:team_pts, opp_pts` (team total std over window) | untestable: no leg pricing / no event overlap |
| cand_prior5_top_scorer_pts_mean | `nba_box_player_games.parquet:pts, game_id` (prior-5 window within box coverage) | untestable: no leg pricing / no event overlap |
| cand_pbp_prior_q1_minutes_share | `research/feature_mart/pbp/nba_player_box.parquet:q1_minutes, minutes_box` | untestable: pbp covers only 6 ET dates; no join to prop_lines leg pricing |
| cand_prop_line_fair_gap | `research/feature_mart/prop_lines/sport=basketball_nba/part-0.parquet:over_fair_novig` | untestable: no total market; box/prop event overlap zero |

Multiplicity ledger: 7 tests, all n_test=0 (p=1); BH q<=0.05: 0; Holm q<=0.05: 0.

## 5. Dec-2026 F3 audit (secondary execution check)

Derived F3 panel (from FBQ-966 metrics): rows=37485, unique tickers=19101, ET dates=20, coverage gate (15+ dates, 23k+ legs)=True. `research/forward_tracker/results.jsonl` contains no KXNBAGAME/KXNHLGAME tickers (only KXNCAABGAME etc.), so no settled game-market results exist for the F3 execution comparison. F3 status: INCONCLUSIVE.

## 6. Gate checks

| Gate | Required | Observed | Pass |
|---|---|---|---|
| Three-leg real-vig panel buildable | all 3 legs with real-vig implieds | 0 panel rows; L_total no total market; top-scorer lines unavailable (zero event overlap) | False |
| Joint hit rate vs product of real-vig implieds by total band | >=1 total band with >=1 game | no bands (0 rows) | False |
| Fee-adjusted OOS ROI at real prices >0 | ROI>0, game- and ET-date-clustered 95% CI lower bounds >0 | not computable (no real prices) | False |
| n>=50 bets over >=15 ET dates | n>=50, dates>=15 | n=0 | False |
| BH q<=0.05 and Holm<=0.05 | both <=0.05 | 0 / 0 (no tests) | False |
| Model beats B1_market_close and Kalshi mid on Brier/log-loss | deltas <0 with clustered CI upper bounds <0 | unavailable | False |
| Price-matched placebo comparison | p<=0.05 | unavailable | False |
| No synthetic ask ROI / real Kalshi asks only | 0 synthetic/fair==ask rows | 0 synthetic rows (no rows at all) | True |
| F3 Dec-2026 coverage (15+ ET dates, 23k+ legs) | 15+ dates, 23k+ legs | 37485 rows, 20 dates, gate True | True (coverage gate) |
| No maker claim (shadow db empty) | — | shadow_quotes.db 0 bytes | True |

## 7. Why no edge and next branches

1. **The signal cannot be tested at real prices.** The three-leg combo has zero real-vig leg prices (verified), so no joint lift, no fee-adjusted ROI, no bootstrap CI, no fold consistency, and no B1/Kalshi-mid comparison can be evaluated. Verdict INCONCLUSIVE (required data missing), not NO EDGE.
2. **The market already prices the structure.** FBQ-966 shows cross-game real fills trade at median h=1.4293 (market premium ~1.43x the ask product) and realized recorded P&L is -31.90%; same-game/same-player real fills do not exist, so the same-game tax cannot be assessed.

Next branches:
1. Obtain multi-season box player-game coverage overlapping prop_lines/event ids (or total market lines) so the three-leg combo panel can be built from real-vig prices; then rerun the joint hit rate vs product of real-vig implieds by total band and the fixed season walk-forward.
2. Collect settled Dec-2026 Kalshi NFL/NHL game-market results (KXNFLGAME/KXNHLGAME) to enable the canonical FBQ-911 Design B F3 execution check.

## 8. Artifacts and compliance

- Report: `research/freebuff_runs/fbq985_corr_nba_game_total_vs_both_teams_star_overs.md`
- Metrics: `research/freebuff_runs/fbq985_corr_nba_game_total_vs_both_teams_star_overs.json`
- Script: `research/freebuff_runs/fbq985_corr_nba_game_total_vs_both_teams_star_overs.py`
- OOS predictions CSV: not kept (verdict is not EDGE or DEPLOYABLE FIX).
- Compliance: no SQLite opened; no translated_main_fair/synthetic-ask rows; real-vig consensus only where available (none for the three legs); ET slate-date joins; no bets, trading APIs, live models, recorders, or git push; no git-tracked study report overwritten; no secrets printed.
