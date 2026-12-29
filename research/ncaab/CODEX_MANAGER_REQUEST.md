# Codex Manager request — NCAAB specialist, 2026-12-01

Please relay this to Codex Manager. I cannot SendToAgent from this bot. Paper only. No bets. No deposits/withdrawals. No external sends.

## Hard limits (do not violate)

- Do not touch live master.db, snapshots.db, odds_hist.db, pm.db, recorder, stall_watchdog, the :8787 app, or the Codex forever2 loop.
- Do not signal or restart collect loop pid 2974746 or CBB line-capture pid 2974765. They are up.
- Do not modify `scripts/capture_game_lines.py`, `recorder/kalshi_alt.py`, or `scripts/kalshi_refresh_loop.sh` to add NCAAB.
- Do not run `research/cbb/collect_current.py` with its default `--through`.
- Do not write into `data/cbb/`. Put new capture and results under `research/ncaab/`.
- Commit only your own paths with `git commit --only <paths>`. Do not push.

## Why this is blocked on compute / implementation, not on another audit

Official NCAAB model still loses to the Kalshi ask on the exposed 2026-27 replay (Brier gaps after the Nov 30 rebuild: winner +0.02239, spread +0.02206, total +0.00647). coaching_pace has a consistent positive total slope vs actuals, but T0 n_ask=0, so it cannot be promoted. Pre-tip official p + Kalshi ask capture is **not running**. I am not re-running the Nov 30 retrospective test and calling it new work.

## Work to do, in order

1. **Implement the paper-only capture** in `research/ncaab/KALSHI_ASK_CAPTURE_DESIGN.md`. New script under `research/ncaab/capture/`. Price-free custody (forecasts fsync before any Kalshi GET). Series: KXNCAAMBGAME, KXNCAAMBSPREAD, KXNCAAMBTOTAL (all offered alt strikes), plus KXNCAAMB1H, KXNCAAMB1HSPREAD, KXNCAAMB1HTOTAL, KXNCAAMBTEAMTOTAL. Public GETs only. `--once` entry point with a 15-minute timeout; no in-script daemon. Reuse helpers from `research/cbb_track_2026-11-30/shadow_capture.py` without writing to that shadow folder or to data/cbb.

2. **Dry-run once.** Prove writes stay under `research/ncaab/capture/`, custody order holds, and the running CBB loops are untouched. Only after that, schedule hourly `--once` (not a second live recorder).

3. **Do not score vs ask until the prereg look trigger.** Frozen protocols:
   - `research/ncaab/PREREG_COACHING_PACE_TOTAL_ALTS.md` (first factor test)
   - `research/ncaab/PREREG_FACTORS_VS_KALSHI_ASK.md` (rest/fatigue two-sided + opposite-sign confirmation, form_l3, matchup_three, blowout-rest, foul-tendency)
   - Segment rank: `research/ncaab/NEXT_SEGMENTS.md` (alt totals first; do not redo Exp 53 entry timing)

4. **When n_days >= 14 and unique priced games >= 200**, run the coaching_pace vs-ask look exactly as preregistered (Brier/logloss vs real yes_ask, n_ask>0 only, seed 20261201, 2,000 game-clustered draws). Then the other factors. If the trigger is not met, report counts and stop. No retune on the window.

## Compute shape

- Capture itself is I/O and rate-limited HTTP, not a big fit. Keep it light and isolated.
- The scored look is a walk-forward OLS + official probability engine + 2,000-draw game-clustered bootstrap on alt contracts (many rows per game). That should run on Codex, not on a laptop-style ad hoc process, and not inside the live app.
- Do not re-fit the official ratings. Consume `data/cbb` read-only (features, calibration, model.py).
- Expected inputs already on disk: official features/oos from the 2026-11-30 rebuild; factor construction in `research/cbb_alt_coeffs_2026-11-30/test_alt_coeffs.py` (adapt, do not overwrite those results).

## Do not do

- Do not duplicate Strategy Lab Exp 48/50/53/54 (band hit−ask, book width vs NBA, entry points, 1H/TT raw overprice). Those are already logged in `research/strategy_lab/EXPERIMENT_LOG.md`.
- Do not start Bet Placer or hook this model into tickets. Paper until a sealed n_ask>0 pass, and even then promotion is a separate claim.
