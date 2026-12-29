# NCAAB Kalshi leg calibration v1: preregistration (CoS-037)

Written 2026-12-16 17:09 PST, before any calibrator was fit or any OOS metric was computed. Paper only. Read-only on every input.
Author: NCAAB Specialist. Output folder: research/ncaab/calibration/ (nothing else is written).

## Why
Slate Planner marks all NCAAB legs `UNCALIBRATED_paper_model` (CoS-037, research/blindspots/2026-12-16_slate-pool-raw-ncaab-labelled-calibrated.md).
The p it serves is `model_p_raw` from research/model_continuous/quote_time_log snapshots = the frozen shadow model
`cbb_track_travel_v1_2026-11-30` (research/cbb_track_2026-11-30/shadow/quotes.jsonl `model_p`), passed through serve_p (kept only if 0.05 < p < 0.95).
This prereg calibrates exactly that model's p, per leg family and side, and decides out of sample whether a calibrated p can be trusted
for the 80% leg floor and for 90%+ parlay legs.

## Data (all read-only)
- DEV: research/cbb_track_2026-11-30/data/scored_contracts.parquet phase=development (2025-26 season, last pre-start candle).
  Supplementary TRAINING only: the frozen travel ridge was fit on seasons 2024-2026, so DEV is partly in-sample. Never a test fold.
- NOV: same file, phase=replay_2026, PT dates 2026-11-01..2026-11-27 (frozen-model replay on as-of features; real Kalshi last pre-start candle).
  Walk-forward test fold 1 (consistency check) and training for later dates.
- BARRED: PT dates 2026-11-28..2026-11-29. Excluded from all fits and all scores (listed only as a count).
- FWD (primary test): research/cbb_track_2026-11-30/shadow/quotes.jsonl, last quote per ticker observed strictly before start_utc, PT dates 2026-12-01 onward;
  model p and YES/NO asks come from the same record (exactly what the quote-time log sees). Outcome = `outcome` from
  research/ncaab/capture/settled_last_pretip.parquet (ESPN finals, strict > vs .5 strikes, no price used). Tickers without a settled outcome are dropped and counted.
  Lag = start_utc - observed_at; FRESH sensitivity = lag <= 60 min.
- Families: GAME (winner), SPREAD (incl. alts), TOTAL (incl. alts). 1H, 1H SPREAD, 1H TOTAL, TEAM TOTAL have NO served model
  (the shadow model only prices KXNCAAMBGAME/SPREAD/TOTAL), so they are NOT_AVAILABLE, not tested.

## Legs
Each contract gives two legs: YES (p = model_p, ask = yes ask, y = outcome) and NO (p = 1 - model_p, ask = no ask
[FWD: recorded no_ask; NOV/DEV: 1 - yes_bid, the Kalshi identity], y = 1 - outcome).
Groups = family x side: GAME_YES, GAME_NO, SPREAD_YES, SPREAD_NO, TOTAL_YES (Over), TOTAL_NO (Under).
Fit/eval domain per group: legs with raw side p >= 0.50 (the side the model favours; parlay legs live here). This makes YES and NO genuinely different data
(TOTAL_YES = Overs the model likes, TOTAL_NO = Unders the model likes).

## Methods
- M1 PRIMARY (the only certifiable method in v1): Platt, logit(p_cal) = a + b*logit(p_raw), per group, unregularised MLE, p clipped to [1e-4, 1-1e-4].
- M2 Beta calibration: logit(p_cal) = c + a*ln(p) - b*ln(1-p). Reported only.
- M3 Isotonic (sklearn, out_of_bounds=clip, output clipped to [0.01, 0.99]). Reported only.
- M4 Market anchor diagnostic: logit(p_cal) = a + b*logit(p_raw) + c*logit(ask). Reported only (it is not a model-only p).
If M1 fails and another method would pass, that is labelled EXPLORATORY, never certified in v1.

## Walk-forward
For each test PT date D (NOV and FWD dates), fit on all eligible legs with PT date < D from DEV + NOV + FWD (BARRED excluded), apply to D.
A group with < 200 training legs or < 50 training games on date D is not calibrated that day (cal_p = NaN, counted).
One refit per date. No tuning after seeing FWD.

## Metrics (per group; FWD primary, FWD-FRESH and NOV reported separately)
Brier and log loss: cal vs raw vs ask. Reliability by cal_p bin [0.80,0.85) [0.85,0.90) [0.90,0.95) [0.95,1] and bands >= 0.80, >= 0.85, >= 0.90, >= 0.95:
n legs, n games, n dates, mean cal_p, hit rate, game-clustered bootstrap 95% CI of hit rate (2000 resamples of game_id, seed 0), hit - mean cal_p, ECE (10 equal-width bins),
max bin error; mean ask, hit - mean ask, Brier(cal) - Brier(ask) with clustered 95% CI, fee-adjusted return r = (y - a - 0.07*a*(1-a))*100 cents per $1 contract with clustered 95% CI.

## Certification gates (M1 only, evaluated on FWD walk-forward)
- G0 sample: FWD n_dates >= 14, >= 300 eligible legs, >= 100 games.
- G1 project gate (same standard as scripts/fit_cal_blend.py): cal beats raw on Brier AND log loss on the FWD aggregate AND on every FWD date with >= 30 legs in the group.
- G2 80 band: legs with cal_p >= 0.80: hit - mean cal_p >= -0.02 AND clustered 95% CI upper bound of hit >= mean cal_p (not significantly overconfident). Needs >= 100 legs, >= 40 games.
- G3 NOV consistency: NOV walk-forward band cal_p >= 0.80 not significantly overconfident (CI upper >= mean cal_p).
- G4 FRESH: FWD lag <= 60 band >= 0.80 not significantly overconfident.
- G5 90 band (only for CERTIFIED_90): legs with cal_p >= 0.90 in FWD: >= 100 legs, >= 40 games, >= 10 dates; hit - mean cal_p >= -0.01; CI upper >= mean cal_p; CI lower >= 0.85.
Status: CERTIFIED_90 (G0-G5 pass) | CERTIFIED_80 (G0-G4 pass; cal_p usable for the 80% floor, not for 90%+ legs) | FAIL (any of G1-G4 fails with enough data) |
TOO_SHORT (G0 or a band sample minimum not met) | NOT_AVAILABLE (no model).
vs-ask edge is REPORTED, not a calibration gate: a calibrated p can be honest and still lose to the ask. Downstream beat-ask+fee and 8+-point rules still apply.

## Artifact
ncaab_calibrator_v1.json: M1 params per group refit on all eligible non-barred data with a settled outcome at run time, plus train window, walk-forward OOS metrics and status per group.
Only groups with status CERTIFIED_* carry certified=true. Raw p outside a certified group stays UNCALIBRATED.
Shadow preview of today's unplayed slate from the latest quote-time-log snapshot (read-only). Nothing is wired into Slate Planner, Leg Provenance or Bet Placer by this work.
