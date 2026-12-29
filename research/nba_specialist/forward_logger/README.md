# NBA paper forward logger (from the Dec 17 2026 slate)

Paper only. Owner: NBA Specialist. Public, unauthenticated GETs only. **No bets, no orders, no DB access, no git-tracked source edits.**
Every script installs a Python audit hook (fl_common.py) that raises on any open of master.db / snapshots.db / odds_hist.db /
pm.db / any *.db, *.db-wal, *.db-shm, *.sqlite file, on any sqlite3.connect, and on any write outside this folder (or /tmp).
Each runs.jsonl row carries audit.db_touches (must be 0).

Why: the Dec 16 report (../2026-12-16_blowout_and_teammate_mixture_report.md) said the blowout-minutes and Q/DTD-teammate
mixture tests are blocked on (1) pregame starters, (2) T-5 closing spread/total, (3) "teammate sits" projections,
(4) status timeline + played, (5) volume toward a 100-game forward holdout. This suite logs all five, plus the full Kalshi
player-prop ladder (40-60c mid/main lines and 70-95c alts, YES and NO) with the low-alt-YES paper flags from /workspace/lowalt_yes.
Preregistered metrics and pass bars: PREREG.md.

## Commands (run from this folder: cd /workspace/master-betting/research/nba_specialist/forward_logger)

Pre-slate (Pacific). Each run logs every untipped game in scope; each game's rows are tagged with its own minutes_to_tip and an
auto checkpoint label (T-90 / T-60 / T-30 within +-10 min, T-5 = 0-15 min before tip, else adhoc):

    python3 log_pregame.py --date $(TZ=America/Los_Angeles date +%F)                           # on demand / morning opening ladder
    python3 log_pregame.py --date $(TZ=America/Los_Angeles date +%F) --max-minutes-to-tip 100  # T-90/T-60/T-30/T-5 loop runs

Recommended routine: one morning run (opening ladder; Kalshi lists NBA props ~8 PM-1 AM PT the night before), then every 15 min
from 100 min before the first tip until the last tip with --max-minutes-to-tip 100. A 15-minute cadence lands every game in each
T-90/T-60/T-30 window and at least once in the 0-15 min T-5 window. Reruns inside the same 5-minute slot add nothing (idempotent).

Post-slate (after the last game is final, e.g. ~1:30 AM PT or the next morning):

    python3 grade_slate.py --date 2026-12-17          # grades logs/2026-12-17, refreshes summary.md + summary.json

Maintenance / verification:

    python3 history.py --backfill 2026-10-20          # (re)build data/hist_box.jsonl; idempotent, skips stored games
    python3 -m unittest -v tests.test_forward_logger  # offline unit tests (parsers, flags, no-lookahead, idempotency, DB guard)
    python3 verify_lowalt.py                          # cross-check hist_miss_rate vs /workspace/lowalt_yes + replay scorecard
    python3 log_pregame.py --date 2026-12-16 --dry-run --include-started && python3 grade_slate.py --date 2026-12-16 --dry-run

--dry-run writes to dryrun/ (never counted). --include-started is refused without --dry-run, so post-tip captures can never enter logs/.

## Outputs (logs/<date>/, append-only; graded_* are derived and rewritten by grade_slate.py)

| File | One row per | Key fields |
|---|---|---|
| injuries.jsonl | source x player x capture | status (OUT/DOUBTFUL/QUESTIONABLE/DTD/PROBABLE/AVAILABLE), status_raw, source (nba_official_pdf, nba_com_inactive, rotowire, espn), source_stamp, captured_at_pt, minutes_to_tip, checkpoint |
| lineups.jsonl | player-game x capture | is_starter, starter_status (confirmed/expected/bench), starter_source (nba.com_daily_lineups, else rotowire), nba_* and rw_* raw flags |
| lines.jsonl | game x source x capture | home_spread, total, source (espn_scoreboard_odds:<book>, kalshi_ladder_implied_50pct), is_closing_t5 (0-15 min before tip) |
| ladder.jsonl | Kalshi strike x side x capture (unchanged legs skipped) | ticker, threshold, side, ask/bid (+ yes/no both), price_band, is_mid_40_60, is_alt_70_95, ladder_key, raw_model_p, model_p (serve-capped), cal_p (engine/alt_ladder cal_prob, same as forward tracker), hist_n, hist_miss_rate, flag_drop_lowalt_yes_miss15, cal_p_blend40, model_below_ask, flag_trap_miss_gt15, qdtd_mates, p_if_mate_out, p_mix, cond_proj_method, unmodeled_reason |
| cond_proj.jsonl | Q/DTD/Doubtful teammate x player x market x capture | mean_base, scale_if_out, mean_if_out, share, share_source, cond_proj_method |
| graded_injuries.jsonl | injury row | played (minutes > 0), box_min, is_latest_pretip, is_consensus_latest |
| graded_lineups.jsonl | player-game (last pre-tip) | actual_starter, played |
| graded_ladder.jsonl | (ticker, side), last pre-tip snapshot | result hit/miss/DNP from ESPN box, actual, kalshi_result (DNP settles "scalar"), grade_mismatch |
| graded_games.jsonl | game | final score, close_home_spread/close_total (T-5), starters_confirmed, clean_blowout_game, clean_qdtd_game |

Pick snapshot for grading = last pre-tip row per (ticker, side). Because unchanged legs are skipped, captured_at_pt is when those
values were first seen; runs.jsonl lists every re-check.

## Definitions (verified against /workspace/lowalt_yes)
- hist_miss_rate / hist_n: player's own prior games strictly before the slate date (deduped by date, current game excluded).
  YES (stat >= k) misses when value < k; NO misses when value >= k (feats.py emp_fail). Rate null under 3 games; flags need hist_n >= 5
  (oos2/oos3 emp() and run_oos "usable"). verify_lowalt.py: 6,535 of 6,560 legs match lowalt_yes emp_fail exactly, the other 25 within 5 points.
- Low alt YES = side YES and ask >= 0.85 (also logged: is_lowalt_yes_thr = mech.py LOW thresholds REB<=4, AST<=4, 3PT<=2, PTS<=10).
- flag_drop_lowalt_yes_miss15 = low alt YES and hist_n >= 5 and hist_miss_rate >= 0.15 (oos2/oos3 "drop emp_fail>=0.15").
- cal_p_blend40 = 0.6*cal_p + 0.4*(1 - hist_miss_rate) when hist_n >= 5, else cal_p (oos3 bl(), fit.json W=0.4).
- model_below_ask = cal_p < ask (oos2 "drop cal_p<ask"); raw_below_ask = served model_p < ask.
- flag_trap_miss_gt15 = hist_n >= 5 and hist_miss_rate > 0.15, both sides (multi_season_test "prior_miss>15%").
- Mid/main anchor = ask 0.40-0.60; alt ladder = same (player, event, market, side) with ask in [0.70,0.85) or [0.85,0.95) (run_oos TEST 4).

## Conditional "if ruled out" projections: exact boundary
The live model (models/v2/nba/predict_daily.py) cannot be rerun cleanly with a teammate forced Out:
1. models/lab/vacated.snapshot_status opens recorder.storage.path() (the recorder snapshots DB, protected) with sqlite3 to read injury statuses.
2. run() refetches the season into data/raw (fetch_range / fetch_game / scoreboard_updates), i.e. writes under data/.
3. run() refuses past dates, and injury input comes from fetch_injuries_fresh (files in data/raw/injuries), so a forced-Out
   variant needs either a patched injury feed or code changes to git-tracked source.
So the suite logs the highest-fidelity read-only proxy, tagged
cond_proj_method = "share_redistribution_rho0.5_v1(proxy: archived pregame PMF mean-scaled by 1+rho*share; NOT a model rerun)":
the player's served PMF from the latest data/predictions/nba_<date>*.json is mean-scaled by 1 + 0.5 x share, where share = the absent
teammate's forecast mean / the sum of the other active teammates' means (same math as blowout_mixture/evaluate.py). If the forecast
zeroed that teammate (it was built while he was Out), his own pre-date season mean is used (share_source=hist_mean_fallback).
p_mix weights plays/sits by walk-forward play rates from graded forward logs (prior Q .50, DTD .70, Doubtful .20, Probable .90, strength 10).
A true model rerun needs Blaine's approval to read the recorder DB read-only, or an owner change to predict_daily.py that accepts an
injected status map and writes to a scratch folder.

## Known limits
- NBA.com daily lineups JSON 404s until it is published on game day; RotoWire is server-rendered only for today's slate. Starter flags
  therefore start with the same-day runs.
- ESPN scoreboard odds (DraftKings) are used when present; the Kalshi 50% implied main line is always logged as a second source.
- The official injury PDF is the latest report at or before the run (ET stamp), filtered to the slate's game date.
- Kalshi settles DNP player props as "scalar" (void-like); the scorecard excludes DNP legs from hit rate / Brier and counts them.
- logs/, data/, cache/, dryrun/ and replay_lowalt/ are gitignored (a full ladder run is up to ~9 MB); summary.md and summary.json are committed.
