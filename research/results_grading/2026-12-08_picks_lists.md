# Dec 8 2026 picks lists: grading (Results & Grading, Wed Dec 9 2026, ~10:35 AM PT)

Sources: `data/pick_log_results_backfill_20261208plus.jsonl` (Issues Bot, commit 4db838395; 4,950 graded) and `research/issues_bot/pick_log_backfill/audit_ungraded.jsonl` (324 open), joined to pick_log in `data/master.db` (**read-only**, `mode=ro`) on pick_log_id = pick_log.id. pick_log.result is still NULL on all 5,274 Dec 8 rows (not merged). Dabble normal-line set = the Dec 8 rows of `data/iteration/dabble_2026-12-09/normal_line_audit_2026-10-21_2026-12-08.json.gz` (the script behind this morning's "Dabble normal comparison"). List files: `data/lists/*2026-12-08*` and master.db `list_snapshots` (read-only). Scripts: `/workspace/rg_picks_dec8/*.py` (scratch, not committed).

## 1. The daily lists had no picks on Dec 8
Every Dec 8 list file in `data/lists` has 0 pick rows, and every Dec 8 snapshot in `list_snapshots` has n=0:

| list | files (Dec 8) | snapshots (all versions) | why empty (from snapshot params) |
|---|---|---|---|
| all100 (NBA/NHL/NFL/MLB) | 4 files, 0 rows | no all100/top100 snapshot since Nov 7 | "No eligible pregame-frozen legs for games that have not started" |
| alt50 (all/NBA/NFL/NHL) | 4 files, 0 rows | 4 snapshots, n=0 | all/NBA: 198 candidates, 0 verified, all dropped "missing ticker"; NFL/NHL: 0 candidates |
| props50 (NBA/NHL/NFL/MLB) | 8 files, 0 rows | NBA 9, NHL 12, NFL 1, MLB 1 versions, all n=0 | NBA e.g. v2 10:02 AM PT: "no Dabble line at this strike" 40, "over 6 legs from one game" 39, "Dabble quote older than 2h" 10. NHL e.g. v8 3:34 PM PT: "no Dabble line at this strike" 276, "projection outside 24h freshness window" 182 |
| top50 | 1 file, 0 rows | none | "No eligible pregame-frozen picks" |
| unders | 2 files, 0 rows | 8 versions, n=0 | v3 10:06 AM PT: "not an under in a qualifying market" 655, "Model missing or outside (0,1]" 38 |

So there is nothing to grade for all100, alt50, props50, top50 or unders on Dec 8. The list builder produced no list. That is a build-process gap for Issues (the lists can't be scored if they are never built). Confidence: high (checked files and DB).

## 2. Other Dec 8 pick sources in pick_log (graded with the backfill)
Deduped to unique contracts (first pregame capture per venue+leg_key). "pred" = model_prob where present, else blended_prob.

| source (pick_log page/ranking_source) | sport | graded | open | hits | hit rate | mean model p | mean blended p |
|---|---|---|---|---|---|---|---|
| /api/picks "most_likely" = "best_value" (identical leg sets in all 14 batches) | NBA | 23 | 0 | 12 | 52.2% | 59.5% | 55.0% |
| same | NHL | 21 | 0 | 10 | 47.6% | 50.6% | 51.5% |
| same | all | 44 | 0 | 22 | 50.0% | 55.3% | 53.3% |
| gap_scan (all venues) | NBA | 42 | 0 | 17 | 40.5% | 44.0% | 46.5% |
| gap_scan | NHL | 75 | 4 | 38 | 50.7% | 53.8% (33 rows) | 56.3% |
| outside-models capper:sam | NBA | 2 | 0 | 0 | 0% | none | 49.7% (1 row) |

- /api/picks board: 22 of 44 hit, 5 pts below its mean model p. NBA misses include Kris Murray PRA over 11.5 (model 70.3%, actual 7), Jayson Tatum PRA under 41.5 (62.5%, actual 46), Vassell pts under 11.5 (54.5%, actual 16), Wiggins pts under 14.5 (62.9%, actual 16).
- gap_scan Kalshi NBA: 0 of 13 hit. All 13 are long-shot alt overs (ask 4-21c, model 6-25%), e.g. Harper pts over 29.5 (actual 5), Queta pts over 19.5 (actual 8). These are long-shot YES legs, not high-probability picks.

## 3. Dabble normal lines, Dec 8
| sport | graded | open | hits | hit rate | mean blended p | mean market no-vig | mean model p (rows with model) |
|---|---|---|---|---|---|---|---|
| NBA | 379 | 17 | 214 | 56.5% | 54.7% | 54.6% (343) | 54.6% (221; hit there 54.8%) |
| NHL | 698 | 90 | 415 | 59.5% | 61.6% | 62.8% (510) | 58.4% (416; hit there 58.2%) |
| all | 1,077 | 107 | 629 | 58.4% | 59.2% | 59.5% (853) | 57.1% (637) |

This matches this morning's report (Dec 8 adds 629-448 = 58.4%, n=1,077). The backfill and the Dabble audit agree on every shared row: 629 win/win, 448 loss/loss, 107 unresolved/open.
Open 107 (not counted as misses): 99 player absent from box (28 of them on the ESPN injury list), 8 NHL name variants (Marner, Novak, TJ Hughes, Kokko). Their mean predicted p is 59.6%.

## 4. Calibration by model-probability band, Dabble (first pregame row per venue+leg_key, rows with model_prob; same method as this morning's calib_picklog script)
Baseline Dec 2-7 reproduces this morning's numbers exactly (NBA 60-65 59.0 vs 62.3; NHL 65-70 62.3 vs 67.5). CI = 95%, clustered by game.

| sport | band | Dec 2-7 n / hit / model (gap) | Dec 8 n / hit / model (gap, CI) |
|---|---|---|---|
| NBA | <50 | 765 / 48.6 / 43.3 (+5.3) | 60 / 53.3 / 44.6 (+8.7) |
| NBA | 50-60 | 1,578 / 57.1 / 54.9 (+2.2) | 108 / 54.6 / 54.9 (-0.2) |
| NBA | 60-65 | 432 / 59.0 / 62.3 (-3.3) | 24 / 45.8 / 62.1 (**-16.2**, -23.7 to -8.8) |
| NBA | 65-70 | 262 / 62.6 / 67.1 (-4.5) | 24 / 66.7 / 67.3 (-0.7) |
| NBA | 70-75 | 89 / 64.0 / 72.3 (-8.2) | 5 / 60.0 / 71.7 (-11.7) |
| NHL | <50 | 258 / 54.7 / 44.9 (+9.7) | 67 / 47.8 / 44.4 (+3.3) |
| NHL | 50-60 | 791 / 54.2 / 54.9 (-0.7) | 187 / 56.7 / 55.1 (+1.6) |
| NHL | 60-65 | 304 / 59.9 / 62.1 (-2.3) | 57 / 57.9 / 62.6 (-4.7) |
| NHL | 65-70 | 204 / 62.3 / 67.5 (-5.2) | 52 / 67.3 / 67.8 (-0.4) |
| NHL | 70-75 | 163 / 66.3 / 71.9 (-5.6) | 42 / 73.8 / 71.9 (+1.9) |
| NHL | 75+ | 25 / 68.0 / 78.0 | 11 / 45.5 / 80.2 |

Dec 8 NBA = 2 games (BOS-ATL, SAS-MEM), so the NBA 60-65 band CI is not meaningful as a game-level test. It continues the baseline direction (over-confident 60-75), but one night with 2 games cannot confirm it. Confidence: low for Dec 8 specifically; moderate that NBA 60-75 is over-confident overall (baseline).
The NHL 75+ rows with a model are mostly NHL points under and SOG under (see section 5).

## 5. Biggest miss groups, Dabble normal lines Dec 8 (verified actuals from the backfill)
"pred" = model_prob if present, else blended_prob. Excess misses = actual misses minus sum(1 - pred).

| group | graded | misses | hit | pred | excess misses | has model p? | baseline |
|---|---|---|---|---|---|---|---|
| NHL assists under | 138 | 53 | 61.6% | 68.5% | +9.6 | no (0 rows) | Dec 2-7: 68.9% vs 68.3% (n=595); Nov 9-Dec 7: 68.6% vs 68.4% (n=2,847) |
| NHL shots on goal under | 212 | 87 | 59.0% | 62.9% (model) | +8.3 | yes (211) | Dec 2-7: 59.7% vs 62.3% (n=814) |
| NHL goals under | 100 | 30 | 70.0% | 75.1% | +5.1 | no | Dec 2-7: 73.1% vs 75.6% (n=442) |
| NHL points under | 27 | 13 | 51.9% | 59.6% | +2.1 | yes (26) | Dec 2-7: 47.7% vs 59.3% (n=132, CI -20.2 to -3.0) |
| NHL assists over | 26 | 17 | 34.6% | 49.2% | +3.8 | no | Dec 2-7: 48.7% vs 47.1% (n=119) |

High-probability subset (pred >= 70%): NHL assists under 42/68 = 61.8% vs 75.3% (gap -13.5, game-clustered CI -26.7 to -0.3, 10 games). Baseline Dec 2-7 for the same subset: 76.6% vs 75.8%. So this group was calibrated before Dec 8 and missed on Dec 8. NHL goals under >=70%: 72.8% vs 78.0% (baseline 74.7% vs 78.4%). NHL SOG under >=70%: 71.7% vs 73.5% (baseline 70.6% vs 72.5%).

Named misses (highest predicted p; actual from the backfill):
- NHL assists under 0.5: Kapanen (pred 81.3%, 1 ast, MIN@EDM 1-5), Drury (80.5%, 1, CGY@NSH 6-5), R. Andersson (80.5%, 1, MTL@VGK 3-5), Halliday (78.9%, 1) and Zetterlund (78.7%, 2) (OTT@ANA 6-1), Samberg (77.8%, 1, WPG@PHI 4-3), Greig (76.5%, 1), Shea (76.1%, 1), Backlund (75.9%, 2), Trouba (75.3%, 1).
- NHL SOG under: A. Carrier under 1.5 (model 85.2%, blend 54.5%, 2 SOG), Frondell under 2.5 (81.7%, 4), Rinzel under 2.5 (78.1%, 5), Luostarinen under 1.5 (72.9%, 5), Forsberg under 3.5 (71.3%, 6), Burns under 1.5 (69.9%, 5).
- NHL goals under 0.5: Colton (86.1%, 1), W. Carrier (84.5%, 1), Mittelstadt (82.7%, 1), Amadio (82.5%, 1), Sharangovich (80.9%, 1).
- NHL points under 1.5: Stutzle (model 82.5%, 2), Eichel (78.7%, 2), Aho (75.7%, 3), Scheifele (73.7%, 2).

Why they missed (verified only): the listed players recorded 1 or more assists/goals/points, or more shots than the under line, in the final box. I checked whether the assists-under misses line up with high-scoring games. They don't: MIN@EDM (6 goals) was -19 pts and CAR@NYR (6 goals) was +16 pts. So I have no verified game-level cause.

Fix candidates for Model Researcher:
1. **NHL assists/goals under have no model_prob** (0 of 138 and 0 of 100 rows). Their "pred" is the blended/market number. They break the rule that every pick carries a calibrated model p. Fix: give these markets a model probability, or label them market-only and keep them out of "model" lists. This is a build/coverage issue, not a calibration fix. Confidence: high that the coverage gap exists.
2. **NHL assists under, high-p tail:** Dec 8 61.8% vs 75.3% (n=68), but calibrated over Nov 9-Dec 7 (74.9% vs 75.8%, n=1,344). Treat Dec 8 as a flag to watch, not a proven bias. Re-grade on Dec 9+ before changing anything. Confidence: low.
3. **NHL SOG under: the raw model is above the blend and the result.** Dec 8 model 62.9% vs blend 58.5% vs hit 58.8%. Use the blend (or shrink model toward market) for NHL SOG under. Confidence: low-moderate (one day; baseline model 62.3% vs hit 59.7%).
4. **NHL points under:** over-confident on Dec 8 and in the baseline (47.7% vs 59.3%, n=132; p>=70 subset 47.1% vs 73.7%, n=34). This matches this morning's Kalshi finding that NHL player-points NO is over-confident. Shrink toward the market. Confidence: moderate.

## 6. Dabble slips (existing ledger rule: payout > 0 counts as a win)
`research/dabble_tracking/results_ledger.csv`, Dec 8: 8 entries, staked $14.00, payout $3.76, P&L -$10.24. 7 of 8 paid something (counted as partial wins under the rule), but only 01a25814 returned its stake ($2.00 back) and none made money. Unchanged from this morning.

## Bottom line
- Daily lists (all100/alt50/props50/top50/unders) Dec 8: **0 picks, nothing to grade**. High confidence.
- /api/picks board: 22/44 = 50.0% vs model 55.3%.
- Dabble normal lines: 629/1,077 = 58.4%, about at its predicted level overall (blended 59.2%). The misses cluster in NHL under props, mostly NHL assists under (no model p) and NHL SOG under (model above blend).
