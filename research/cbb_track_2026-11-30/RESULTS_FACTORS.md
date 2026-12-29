# NCAAB factor-vs-actuals (paper only)

Source: `factor_results.json` from `analyze_factors.py`. Seed 20261130, 2,000 game-clustered bootstrap draws.

**This is not a T0 look and is not promotion evidence.** Training is seasons 2024-2026 (n=18,835). The 2026-27 window is 1,477 finals with forecasts, starts through 2026-11-28T19:00Z, already exposed chronologically, before T0 (2026-11-29 00:25:44 PT). This track still has **n_ask=0**: this model's p and a Kalshi ask were never both observed before start. In-sample LR is not OOS evidence. Kalshi residual tests use already-exposed replay rows, not the sealed 14-day shadow look.

Sign conventions: rest = home rest days minus away rest days (`rest_diff = hr-ar`). Travel = away miles minus home miles. "Priced in" means the factor's slope on (actual minus market) has a 95% CI that includes 0. Kalshi tests use winner mid residual; sportsbook close spread residual is context (17,096 joined closes, only 140 in 2027).

## Table

| Factor | Real in-sample? | Real on 2026-27 actuals? | Adds over ratings (OOS RMSE)? | Already priced in? | Confidence |
|---|---|---|---|---|---|
| Ratings | Yes. Slope 0.9928 [0.9765, 1.0104]; IQR effect +14.90 pts (n=18,835) | Yes. Slope 1.1369 [1.0806, 1.1927]; IQR effect +24.07 pts (n=1,477) | n/a (this is the baseline) | Yes on Kalshi winner mid, replay_2026 (n=2,016 rows / 1,034 games; slope CI includes 0). Close *margin* residual also includes 0; close *win* residual does not (thin 2027 closes) | High for a real ratings-margin link and for being in the Kalshi mid. Not a T0 vs-ask result |
| Pace | Yes as a margin association. Slope 0.2624 [0.1732, 0.3534]; IQR effect +0.97 pts. May be confounded with style/quality | Missing. No pace column on the 2027 forecast file | Missing (insufficient OOS) | Yes on Kalshi development mid and on close spread residual. No pace column in replay_2026 | Medium in-sample; OOS vs actuals not measured |
| Home court (team HFA) | Yes. Slope 0.5629 [0.4262, 0.6993] per unit HFA; IQR effect +1.44 pts | Missing. 2027 forecasts lack `home_hfa`; a ~neutral fallback is nearly constant (IQR 0) and is not used | Not tested (same degenerate 2027 encoding; an earlier RMSE drop was discarded) | Kalshi development mid: yes (CI includes 0). replay_2026: inconclusive (bad encoding). Close spread residual (mostly 2024-2026): **not** fully priced (slope 0.127 [0.032, 0.216]) | Medium that team HFA is real in-sample. Low that any leftover is a usable unpriced Kalshi edge |
| Rest | Yes in the tails. Slope -0.9382 [-1.0146, -0.8646] (n=18,835). IQR is 0 (most games have rest_diff=0) | Yes as an association. Slope -0.8975 [-1.0278, -0.7770]; IQR effect -1.65 pts | No. OLS add RMSE 15.2135 to 15.2319, diff +0.0184 [-0.0932, +0.1324], CI includes 0 | Yes on Kalshi replay_2026 mid and on close spread residual. A small development-phase mid residual is not used as the primary call | Medium that the slope is a real association. The sign is the *opposite* of "more home rest helps home" and is likely confounded (layout rust, scheduling). It does not beat a ratings baseline OOS |
| Travel | Yes as an association, but the wrong sign for a clean fatigue effect. Slope -0.001663 [-0.001996, -0.001347]; IQR effect -0.86 pts | Yes, same wrong-sign association. Slope -0.002110 [-0.003539, -0.000844]; IQR effect -1.07 pts | OLS add: no. RMSE 15.2135 to 15.2132, diff -0.00030 [-0.00734, +0.00723], CI includes 0 | Yes on Kalshi replay_2026 mid and on close spread residual | Medium for a real (confounded) association. **No new travel residual study.** The already-measured frozen residual vs actuals improved RMSE 15.134 to 15.043, diff -0.0914 [-0.1830, -0.0010], but that residual already lost to the Kalshi ask on Nov 1-28 and is not promotion evidence (IDEA-92) |

## IDEA-92

The 3-in-5 flag (pre-declared sign: fatigue hurts the tired team) and true back-to-back (previous tip within 30 hours) stay **sealed-window only**, as already written in `PREREG_SHADOW.md`. They will be scored at the single look after n_days >= 14 Pacific dates. The travel / back-to-back residual that already lost on Nov 1-28 was **not** rerun as a new study.

## IDEA-93 (pull-when-leading): missing

A historical CBB pull-when-leading rate cannot be built from historical player boxes, and it cannot be built without running `research/cbb/prepare.py` in place (forbidden) or otherwise writing into `data/cbb`.

Verified on disk:

- `data/cbb/player_box_2023.parquet` through `player_box_2027.parquet` have traditional box columns only (minutes, FG, starter, team_score, and the rest of a standard box). No play-by-play, no score at substitution, no lineups-on-court.
- No pbp files under `data/cbb`.
- ESPN summaries that include Substitution plays with `homeScore` / `awayScore` exist only for season 2027: 1,533 files under `data/cbb/summaries` (every-20th file and a 40-file edge sample were all year 2027; the 40-file sample all had substitution plays) and 1,295 files under `research/college_pregame_2026-11-28/summaries` (20-file sample all year 2027). The paper track data directory has no summaries.

A later paper-only 2026-27-only extension from those on-disk summaries is possible without `prepare.py` in place. That is not the requested historical-player-box factor and was not built here.

## Promotion status

Unchanged: n_ask=0. No segment has beaten the ask OOS under this model's T0 rule. The factor layer does not change that.
