# CBB team-history freshness — checkpoint (started 2026-11-10 ~8:15 AM PT, Grok Bot, no Codex)

Problem: CBB history in history_snapshot.json ends Nov 4 (data/cbb/features.parquet max start 2026-11-06 03:30Z); CBB game-line forecasts abstain after the 3-day guard. CBB rows need pregame opponent-adjusted features (raw_margin, raw_total, predicted_pace), so a refresh means re-running the research/cbb pipeline, not appending finals.

Constraint: data/cbb/features.parquet is hashed by frozen manifests (gamelines_rebuild input_manifest, gamelines_round_77/79 state_before, cbb_round_6), so do NOT rebuild in place.

Step 1 (running): isolated copy at /workspace/grok_sandboxes/cbb_20261110 (research/cbb + data/cbb), running
  collect_current.py --from-day 2026-11-01 --through 2026-11-09 -> prepare.py -> model.py --through 2026-11-10
  (ESPN GETs only). Logs + DONE marker in that folder.

Pre-stated success criterion for step 2: in the sandbox features, rows dated <= Nov 4 must reproduce the original features (raw_margin/raw_total/predicted_pace within 1e-6 for games whose result date precedes the fit day), and Nov 5–9 finals must be present with scores matching ESPN. Only then consider a point-in-time CBB history adapter; otherwise record as blocked.

## Step 1 result (8:15 AM PT): pipeline refreshed in sandbox, criterion met
- collect_current (ESPN GETs) → prepare → model --through 2026-11-10 ran clean (exit 0, ~2 min). Sandbox features: 25,719 rows (was 25,431), now through Nov 10 PT; finals Nov 4–9: 26/65/72/61/36/50 (2 Nov 9 games non-final); 67 Nov 10 games forecast pregame (0 final).
- Reproduction: all 25,431 original rows overlap; 0 score mismatches; raw_margin/raw_total/tempo identical (≤1e-6) on every row except 15 Nov 5 PT games. Those 15 differ (max 2.85 pt margin) because the original Nov 4 build had no Nov 4 finals (0/26 final) and the refresh correctly uses them as earlier-day inputs. So the refresh is reproducible and strictly fresher.
- Sanity on new finals (raw pre-calibration features, Nov 5–9, 284 games): margin MAE 15.1 (2025 opening week 14.8, 2026 opening week 16.8), side accuracy 84.2% (87.3% both prior opening weeks), raw margin bias +10.4 (prior +10.9/+11.9; the downstream mean model corrects this). Teams with 0 prior games: MAE 23.8, bias +21.1 (n=58) — the known opening-week weakness. In line with history; not a model improvement. accuracy.json.
- Not done: copy into data/cbb (frozen manifests hash it) or wire a CBB history adapter. Next: build `models/history_freshness_cbb.py` that reads sandbox-style refreshed features from a separate path (e.g. data/cbb_fresh/), point-in-time by fit day, and score fresh CBB forecasts vs Kalshi captures Nov 5–9.

## Step 2 (8:40 AM PT): prospective CBB vs Kalshi capture for Nov 10
- In the sandbox I ran evaluate.py, which regenerates current_predictions (592 rows, through Nov 10). It also refit production calibration and gates; all still report "no demonstrated paired OOS edge over closing market".
- Then I ran score_kalshi.py --date 2026-11-10. It is GET-only, makes no orders, and computes probabilities before it looks at quotes. Result: 201 Kalshi events, 3,626 contract-sides pregame (earliest tip 00:00Z = 4 PM PT), 0 eligible. 14 events didn't map (non-D1 opponent names).
- Copied to kalshi_prospective_20261110.json (sha256 b0dcb8b9615a700fc88bd09fda82ddd9971a8a61f99cdba253032787483b9cf1).
- Grading plan, after finals: log loss and Brier of model_p vs market mid per kind (moneyline/spread/total/1H), clustered by game. Success = model beats market mid on log loss with game-clustered CI upper < 0. Expect a null: prior seasons showed no OOS edge over the close.
- Correction (8:44 AM PT): the capture covers 56 games, not 201; 201 is the number of Kalshi events, since each game has up to 4 series. One game (start 05:00Z, Nov 9 PT 9 PM) had already finished when captured. Its 54 sides are excluded from grading. Graded set: 3,572 pregame sides, 55 games.

## Step 3 (2026-11-11 ~07:58 PT): Nov 10 prospective GRADED — NULL (market better)
grade_kalshi.py → grade_kalshi.json; ESPN scoreboard saved (espn_scoreboard_20261110.json). 1,657 yes-sides with two-sided mid / 55 games (129 without a mid, 27 started at capture, excluded; 0 ambiguous team matches).
Pooled LL model 0.5215 vs market mid 0.4801; model−market CI +0.013..+0.068 (market better). By kind: moneyline 0.444 vs 0.369 (CI +0.009..+0.134), spread 0.488 vs 0.443, total 0.557 vs 0.515, 1H winner 0.505 vs 0.537 (CI −0.16..+0.07, n 77, noise). Criterion FAIL, as expected; CBB model stays uncertified.
