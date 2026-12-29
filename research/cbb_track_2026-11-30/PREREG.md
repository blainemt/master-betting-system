# PREREG: NCAAB pregame model track (paper only)

Frozen: 2026-11-30, America/Los_Angeles. Paper research only.

## What this is
Build a leak-free men's college basketball (NCAAB / CBB) pregame track for win probability, spread (margin), and total. Compare those forecasts to real Kalshi pre-start prices, sportsbook closes where they exist, and a market-anchored baseline. Apply the project's promotion rule honestly. No bets, no RFQs, no production promote, and no changes to Bet Placer, live daemons, live DBs, R_prod, FITTED_MARKUP, or supervisor.sh.

This is a new paper directory. It does not rewrite `research/college_pregame_2026-11-28/` or frozen PREREGs (`holdout_2026-11-29/PREREG.md`, `live_clock_2026-11-29/PREREG.md`).

## Hard exclusions
- Do not write to `/workspace/master-betting/data/cbb` or run `research/cbb/prepare.py` in place.
- If games need refreshing, run prepare logic with output only under `research/cbb_track_2026-11-30/data/`. Snapshot `data/cbb` mtimes before and after and verify no change.
- Do not open Nov 28-29 paper-trial leg_grades or Nov 29 live ticket settlements to fit or choose a rule.
- Do not add a Bet Placer freshness gate.
- Do not kill or start supervisors or daemons.
- Do not rerun collectors unless they are append-only public GETs that do not touch live daemons or live DBs, and only if this prereg needs the data. Any network call has a timeout.
- No live shadow capture run in this pass; the capture plan is proposed only.

## Data refresh (declared before running)
`data/cbb/games.parquet` (mtime 2026-11-29 15:18 PT) has 2026-27 finals only through 2026-11-03 (212 finals). Scoreboard JSON already on disk holds STATUS_FINAL events through 2026-11-28. This track will rebuild a games/participation table from existing on-disk schedules, team/player boxes, scoreboards, and summaries, writing only to `research/cbb_track_2026-11-30/data/`. No new ESPN scoreboard fetch is required for games through 2026-11-28.

T0 games (start strictly after 2026-11-29 00:25:44 PST) have no STATUS_FINAL rows in the on-disk scoreboards (latest final start observed in those files: 2026-11-28T19:00Z). This pass will not fetch later scoreboards to grade T0.

Optional public GET, paper dir only: a gazetteer of city coordinates (for travel miles) may be downloaded once with a timeout into `research/cbb_track_2026-11-30/data/`, with URL, UTC time, and SHA-256 recorded. It must not be written under `data/cbb`.

## Training and holdout
- Ratings warm-up may use season 2023 (2022-23). Supervised score-model training uses seasons 2024, 2025, and 2026 only (ending-year convention: 2023-24 through 2025-26).
- Hold out season 2027 (2026-27) entirely from coefficient fitting, feature selection, and any market blend fit.
- 2026-27 outcomes and Kalshi prices through 2026-11-28 were already examined in `research/college_pregame_2026-11-28/`. Any rescore of that window is an exposed diagnostic, not a sealed holdout and not promotion evidence.
- Official promotion sample (T0): games starting strictly after 2026-11-29 00:25:44 PST, with this track's model p and a Kalshi ask both observed before start. If either is missing, the game does not enter n_ask. n_ask of zero, or any in-sample / exposed window, is non-evidence, not a winner.

## Model (must include all of these)
Leak-free pregame features, available strictly before tip:
- Team ratings: opponent-adjusted offense, defense, and tempo (Elo/SRS-style ridge as in `research/cbb/model.py` / college-pregame CBB v2).
- Pace / predicted tempo.
- Rest: days since each team's previous game (capped), including a back-to-back flag.
- Travel: pre-tip scheduled venue versus each team's usual home venue; miles (haversine from gazetteer city/state) and a timezone-shift proxy from state. Neutral sites assign travel to both teams. Missing coordinates are flagged and not silently filled with future information.
- Home court: home indicator, shrunk team home factor, and neutral-site flag.
- Prior-season continuity / returning-minute priors already used by v1/v2, only when their receipt time is before the game.

The independent model reads no Kalshi prices and no sportsbook lines. Features for a game day use only earlier game days.

Practical construction: start from the already-built CBB v2 rating/rest/home/pace forecasts (price-free), then fit a residual travel/rest adjustment by ridge (fixed alpha one hundred) on pre-2027 games only. Residual RMSE / SDs stay at the frozen v2 values; they are not retuned on 2026-27. Do not search a feature grid against 2026-27 Kalshi scores.

## Comparisons
On the same contracts:
- (a) Kalshi YES ask at the last full pre-start candle (or a timestamped snapshot strictly before start). Mid = (bid+ask)/2. NO ask = one minus YES bid. Require 0 < bid <= ask < 1. Hourly candles have volume but not size; snapshot size/volume are reported in the audit, not assumed to be a fill.
- (b) Sportsbook explicit close from `data/cbb/closing_lines.parquet` where available (context only; retrospective provider closes, not Kalshi execution).
- (c) Market-anchored baseline: L2 logistic `sigmoid(a + b*logit(model) + c*logit(mid))`, C=1, fit only on earlier-season priced CBB Kalshi observations (development window already used in the Nov 28 replay: starts before 2026-08-01), minimum one hundred games and both classes. Coefficients cannot be fit on 2026-27.

## Metrics (declared)
Brier and log loss, model minus ask (and minus mid, minus close, minus blend). Negative means the candidate beats the benchmark (same sign as `SEGMENT_SCOREBOARD.md`). Paired 95% game-clustered percentile bootstrap, two thousand resamples, seed 20261130. Also: hit minus ask by price band; calibration by band; distribution of (model minus ask). One game may contribute many correlated strikes; all of a game are resampled together.

## Promotion rule
Only out-of-sample winners versus the ask count. A cell with n_ask = 0 or an in-sample / already-exposed window is reported as NON-EVIDENCE, never as a winner, and is not promoted. This track's travel-augmented model did not exist before tip for T0 games, so this model's T0 n_ask is zero in this pass even if older v2 shadow forecasts and Nov 28 snapshots exist. Those v2 files may be inventoried as coverage, not as a promotion test of this model.

A future one-look rule (not run now): after at least forty T0+ games (or fourteen Pacific dates) with this model's p and a Kalshi ask both logged before start, and with settlements, evaluate Brier and log loss versus ask with the same game-clustered intervals. Promotion requires both score differences favoring the model, intervals excluding zero, the existing claim/prereg confirmation, and no use of that look to retune the model.

## Shadow-capture plan (propose only; do not run live)
Extend the existing paper shadow under `research/college_pregame_2026-11-28/shadow/` (already froze v2 forecasts at 2026-11-28T23:24:42Z for fifty 2026-11-29 CBB games). For each upcoming NCAAB game, log before tip: model p / mean and SD for margin and total, feature as-of, and Kalshi yes_bid, yes_ask, sizes, volume, open interest, and fetch time for winner, spread, and total. Write only under this paper directory or the existing unpromoted shadow folder. Public GETs with timeouts. No RFQs, no orders, no live DB writes, no Bet Placer hook.

## Counter-case
Thin Kalshi liquidity, noisy early-season samples, and limited injury information are the case to beat. The audit must quantify two-sided quote share, median spread, and volume, and must say plainly whether NCAAB Kalshi gaps look larger than NBA in the files, with confidence. Do not claim an edge without an OOS timed-ask sample for this model.

## Outputs
`REPORT.md`, `audit_data.py`, `prepare_redirected.py`, `fit_eval.py`, `audit.json`, `results.json`, and refreshed tables under `data/`. Add NCAAB rows to `research/model_continuous/SEGMENT_SCOREBOARD.md` without editing other segments' rows; n_ask and OOS status stated honestly.
