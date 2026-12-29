# AFL-3: real Kalshi ask stress test and NBA 0.90-0.95 shrinkage

Research only. NBA and NFL only (core 6 sports scope). No protected live databases were opened (master.db, pm.db, snapshots.db, WAL/SHM, :8787). No live model or parlay builder was edited. No bets. No git push.

## Verdict

**No AFL-3 candidate is promoted.** Across 327 eligible hypotheses, 0 cleared game-clustered and date-clustered |t| >= 3.0 in the beneficial direction together with BH q <= 0.05 and Bonferroni <= 0.05.

The AFL-1 NBA and NFL hgb_s edge winners **cannot be re-scored as the full hgb_s architecture on real Kalshi asks**. The historical seasons AFL-1 used have no real Kalshi asks, and the 2026-27 real-Kalshi exports do not contain the rolling player features hgb_s needs. What was run instead is a labeled transfer of hgb_s, described below. It does not reproduce the AFL-1 edge.

## Batch telemetry

| wave | batch id | shards | parallel | runtime | est. cost | result |
|---|---|---|---|---|---|---|
| main | 621461690a6f4c7c8a79dd9c99bd3d12 | 12 | 12 x 4 GB | 355 s | $0.009052 | 3 ok, 9 failed (two worker bugs) |
| retry 1 (shards 3-11, bugs fixed) | e064e302881b4dac8637417f69607fe5 | 9 | 9 x 4 GB | 363 s | $0.006897 | 9 ok |
| retry 2 (Track 2 shards 8-11, parlay sampler extended to 10-30 legs) | cfdbe08f093e4748a5e251a414e82b0c | 4 | 4 x 4 GB | 637 s | $0.005173 | 4 ok |

- Final shard status: 12/12 ok. Every AFL-3 sandbox was deleted (cleanup_errors empty in all three waves).
- AFL-3 estimated cost: about $0.0211. The account balance at the last status check was $55.844391, but 38 sandboxes from another fleet batch (de8cd00a9457) were running at that time, so the balance also reflects that batch's spend.
- active_count was 38 at that check, all from batch de8cd00a9457. No AFL-3 sandbox remained.
- Parallelism: 12 shards, not 24-40. The sweep has 12 distinct jobs, and splitting them further would not have changed the results. Other fleet work was also using Tier 2 capacity.
- Wall clock: about 21:20 to 21:47 PT, including both retries.

## Data provenance

| dataset | price | rows used | dates | notes |
|---|---|---|---|---|
| fs_parlay_legs NBA | translated_main_fair (631,421) / consensus_main (147,886) | 779,307 | 2023-10-24..2026-04-12 | proxy, not Kalshi |
| fs_parlay_legs NFL | book_contract | 82,076 | 2023-09-07..2026-01-04 | sportsbook contracts, not Kalshi |
| fs_parlay_forward_legs NBA | kalshi_ask | 7,230 deduped | 2026-12-01..2026-12-16 | real Kalshi; no rolling features |
| loss_autopsy/legs_all.jsonl (= runpod payload kalshi_graded_legs.jsonl) NBA | real Kalshi placement ask | 5,016 raw; 2,707 unique ticker-side pregame graded | 2026-12-01..2026-12-25 | 492 in-game rows excluded |
| legs_all NFL | real Kalshi placement ask | 422 raw; 182 unique ticker-side pregame graded | 2026-12-17..2026-12-25 | 81 in-game rows excluded; 3 dates, 6 games |
| real_kalshi_combos leg grades NBA | real Kalshi side_ask | 9,957 raw; 4,940 unique ticker-side graded | 2026-10-21..2026-12-26 | |
| real_kalshi_combos leg grades NFL | real Kalshi side_ask | 2,370 raw; 856 unique ticker-side graded | 2026-10-29..2026-12-26 | |
| nfl_specialist ns9 NFL 2026 quotes | real Kalshi yes/no ask | 3,725 | 2026-12-24..2026-12-28 | 0 graded outcomes, so not scoreable; the 131 rows dated 2026-12-28 are holdout and were not used |
| kalshi_mult_rows (RFQ) | posted vs filled multipliers | 250 deduped with both values | 2026-10-28..2026-12-26 | haircut curve |

Final holdout: Dec 28, 2026 - Feb 25, 2027. It was excluded at staging, and every shard re-checked it: holdout rows = 0 in all 12 shards. No repo document defines a different Dec 28 - Feb 25 window. Some Freebuff notes call "post-Dec 25" an untouched holdout; under that stricter convention, rows dated Dec 26 would also be excluded. Those rows are combo-leg NBA/NFL rows dated 2026-12-26 only.

Multiple-testing ledger convention: the canonical repo ledger is `research/freebuff_runs/experiment_log.jsonl` (append-only, XRES-004 helper). AFL-3 cross-references it and did not append to it, to avoid changing a shared frozen ledger. All AFL-3 versions are in `multiple_testing_ledger.csv` / `.jsonl`.

## Track 1: AFL-1 hgb_s winners on real Kalshi asks

### Proxy reproduction (confirms the AFL-1 numbers, on proxy prices)

hgb_s retrained exactly as in AFL-1 (same features, hyperparameters, seed, walk-forward seasons, zero gid overlap).

| sport | season | rule | n | net ROI | t_game | t_date |
|---|---|---|---|---|---|---|
| NBA | 2024-25 | edge EV>0.04 | 10,584 | +5.31% | 6.17 | 6.34 |
| NBA | 2025-26 | edge EV>0.04 | 8,687 | +6.58% | 9.61 | 9.45 |
| NBA | 2024-25 | edge EV>0.06 | 3,629 | +9.09% | 6.92 | 7.66 |
| NBA | 2025-26 | edge EV>0.06 | 2,973 | +9.62% | 8.87 | 8.47 |
| NFL | 2024-25 | edge EV>0.04 | 2,731 | +11.71% | 4.31 | 4.22 |
| NFL | 2025-26 | edge EV>0.04 | 725 | +34.11% | 8.66 | 7.60 |
| NFL | 2024-25 | edge EV>0.06 | 1,965 | +18.42% | 5.60 | 5.29 |
| NFL | 2025-26 | edge EV>0.06 | 412 | +37.78% | 7.50 | 7.11 |

New detail: the NBA edge sits entirely in the translated_main_fair rows. On the consensus_main subset, NBA hgb_s edge EV>0.04 lost 15.88% (n=224, t_game -2.15) in 2024-25 and 9.44% (n=36) in 2025-26.

### Real Kalshi asks (transfer)

Two transfer variants, both trained on all proxy-priced historical seasons:
- `hgb_s_transfer_nanfeat`: the historical model applied with the rolling features missing. It is badly shifted (NBA legs_all mean p 0.723 vs hit 0.875) and almost never finds edge. It is not a valid test of hgb_s.
- `hgb_s_transfer_mktstruct_only`: hgb_s retrained with the rolling features masked in training too, so train and test use the same inputs (line, alt_dist, side, market, ask). This is a reduced model, not the AFL-1 architecture.

Kalshi "N+" thresholds were mapped to line N-0.5, and market names were mapped to the historical names (pts/reb/ast/tpm; reception_yds/receptions/rush_yds).

| sport | dataset | predictor | rule | n | hit | mean ask | net ROI | t_game | t_date |
|---|---|---|---|---|---|---|---|---|---|
| NBA | legs_all | mktstruct_only | EV>0.04 | 32 | 0.656 | 0.624 | +2.50% | 0.17 | 0.31 |
| NBA | legs_all | mktstruct_only | EV>0.06 | 7 | 0.571 | 0.586 | -5.19% | -0.14 | n/a |
| NBA | combo | mktstruct_only | EV>0.04 | 49 | 0.673 | 0.620 | +6.01% | 0.54 | 0.69 |
| NBA | combo | mktstruct_only | EV>0.06 | 10 | 0.700 | 0.539 | +26.14% | 0.71 | 0.70 |
| NBA | fs_forward | mktstruct_only | EV>0.04 | 687 | 0.841 | 0.817 | +1.70% | 1.05 | 1.10 |
| NBA | fs_forward | mktstruct_only | EV>0.06 | 252 | 0.817 | 0.777 | +3.62% | 1.29 | 1.51 |
| NBA | fs_forward | mktstruct_only | EV>0.08 | 123 | 0.837 | 0.763 | +7.97% | 2.09 | 1.97 |
| NFL | legs_all | mktstruct_only | EV>0.04 | 0 | | | | | |
| NFL | combo | mktstruct_only | EV>0.04 | 2 | | | | | |
| NFL | combo | nanfeat | EV>0.04 | 148 | 0.730 | 0.759 | -5.29% | -1.25 | -1.51 |
| NFL | combo | nanfeat | EV>0.06 | 129 | 0.713 | 0.745 | -5.76% | -1.19 | -1.35 |

Brier vs the real Kalshi ask (positive means worse than the ask):
- NBA mktstruct_only: legs_all +0.0010 (t_game 1.80), combo +0.0012 (t_game 2.65), fs_forward +0.0011 (t_game 2.39).
- NFL mktstruct_only: legs_all +0.0177, combo +0.0112 (t_game 3.65).
- The logged production f_p_model on NBA fs_forward beat the ask: -0.0011 (t_game -2.52, t_date -2.09). That is below the bar.

Logged production probabilities (not hgb_s) on real asks, edge EV>0.04: NBA legs_all model_p -0.90% (n=135), cal_p +9.94% (n=52, t 1.45); NBA combo model_p -1.25% (n=276); NFL combo model_p -1.62% (n=63). None cleared.

Buying every real-ask leg, net of fee: NBA legs_all -0.75% (n=2,707), NBA combo -0.87% (n=4,940), NBA fs_forward -2.59% (n=7,230), NFL combo -3.73% (n=856), NFL legs_all +2.58% (n=182, 3 dates, not significant).

Fee and slippage sensitivity (cent-rounded fee, +1c, +2c) is in the ledger. It does not change any conclusion.

**Track 1 conclusion:** the AFL-1 NBA/NFL hgb_s edge is not confirmed on real Kalshi asks. The full architecture cannot be scored there with the available safe exports, and the reduced transfer shows no significant edge.

### NFL p_lgbm_tail >= 0.85 anomaly audit

- Price source is confirmed as `book_contract`: sportsbook over/under decimal odds, with vig. It is not a Kalshi ask.
- No side swap or price mismatch. Across 41,038 paired contracts, YES ask + NO ask averages 1.0666 and is above 1 on 100% of pairs. YES hit + NO hit = 1. corr(YES ask, 1 - NO ask) = 0.997.
- The selected legs are almost all NO near the modal line (2025-26: 147/147 NO, median line-vs-modal 0), so an ask of about 0.54 is the ordinary main-line under price.
- Outcomes match actual < line on 95.2% of the selected legs. 34% of them have actual = 0, against 9.9% for baseline NO legs near the modal line. Excluding the zero-stat legs, the hit rate is still 0.928 (n=97).
- The tail model disagrees with simpler models on these legs: p_prior 0.454, p_param 0.470, p_logit 0.710, p_lgbm_tail 0.889.
- On real Kalshi NFL asks, logged model floors >= 0.85 have mean ask 0.886-0.903 and net ROI between -1.8% and +8.0%, with |t| < 1 or t undefined. The sportsbook gap does not show up at real Kalshi prices.
- Conclusion: the price source is genuine sportsbook pricing, not a data error. The result is a model-vs-sportsbook disagreement concentrated in NO legs with collapsed outcomes. It is not evidence of executable Kalshi edge, and it stays unpromoted.

## Track 2: NBA 0.90-0.95 ask pocket, targeted shrinkage, 10-30 leg parlays

Walk-forward by date: targets are fit on strictly earlier dates, and the first 4 dates are training only. Evaluation sets:
- union = legs_all plus combo ticker-sides not already in legs_all, 2026-10-21..2026-12-26
- fs_forward NBA, 2026-12-01..2026-12-16, kept separate because it has no ticker to dedupe on

Segments: prot_floor_yes (*PROT YES, or floor YES with model or ask >= 0.80) and ask_band (ask 0.80-1.00).

36 candidates per segment and dataset: identity; global alpha 0.1-0.5 toward the base rate; logit temperature 1.05/1.10/1.20; beta calibration; piecewise on [0.90, 0.95] and [0.88, 0.96] with alpha 0.25-1.0 toward the training pocket hit rate, shifts of 0.01-0.05, an empirical ask-band curve, and model blends 0.25/0.50; pocket exclusion; ask caps 0.90/0.92/0.95.

### Pocket calibration on evaluation dates (hit minus ask)

| segment | dataset | pocket n | hit | mean ask | gap | t_game | t_date |
|---|---|---|---|---|---|---|---|
| prot_floor_yes | union | 749 | 0.900 | 0.920 | -2.0 pts | -1.64 | -1.40 |
| prot_floor_yes | fs_forward | 310 | 0.890 | 0.926 | -3.5 pts | -1.80 | -1.75 |
| ask_band | union | 1,639 | 0.913 | 0.920 | -0.7 pts | -0.88 | -0.86 |
| ask_band | fs_forward | 1,198 | 0.912 | 0.927 | -1.5 pts | -1.90 | -1.83 |

The direction matches AFL-2 (asks overconfident), but after dedupe, removing in-game rows, and dropping the first 4 dates, the pocket gap is not significant on its own here.

### Leg-level shrinkage

- Best Brier improvement vs the raw ask: fs_forward prot_floor_yes pocket, empirical curve, -0.00143 (t_game -1.08, t_date -0.84).
- union prot_floor_yes pocket, global alpha 0.5: -0.0005 (t -1.62 / -1.68).
- Several candidates made Brier significantly worse, for example union ask_band, wide shift 0.05: +0.0015 (t_game 4.09, t_date 3.37).
- Exclusion and ask-cap rules: the kept legs still lose after fees. Example: fs_forward ask_band, exclude pocket, kept-leg net ROI -3.20% (t_game -3.59).
- No shrinkage candidate cleared the bar.

### 10-30 leg parlay impact (multi-leg-per-game slate resampling)

Sampling allows several legs from the same game, because 83% of real Kalshi combo tickets have more than one leg per game. One-leg-per-game sampling could not build 20-30 leg parlays at all. Posted multiplier is the product of 1/ask. The RFQ haircut uses the empirical tier medians: <50x 0.896, 50-100x 0.706, 100-250x 0.644, 250-500x 0.658, 500-1000x 0.577, >=1000x 0.323.

Baseline (identity ask), union prot_floor_yes:

| legs | parlays | dates | joint hit | realized / predicted (ask) | EV no haircut | EV tier haircut |
|---|---|---|---|---|---|---|
| 10 | 3,857 | 29 | 0.230 | 0.797 | -23.3% | -31.3% |
| 15 | 3,458 | 26 | 0.144 | 0.897 | -15.9% | -24.7% |
| 20 | 3,192 | 24 | 0.083 | 0.959 | -19.8% | -28.5% |
| 25 | 2,793 | 21 | 0.058 | 1.186 | +1.0% | -9.6% |
| 30 | 2,394 | 18 | 0.037 | 1.245 | +8.0% | -10.8% |

- Shrinkage changes joint Brier only slightly. The best per-k improvements are between -0.0002 and -0.009, and none has |t_date| > 1.3.
- Shrinkage does not change which legs are bought, so realized EV is unchanged for pure shrinkage.
- Exclusion and ask caps change the pool. Their EV swings are inconsistent across datasets and leg counts. Example: exclude-pocket on union prot_floor_yes gives tier-haircut EV of +49.7% at 20 legs and +171% at 25 legs, but -3.1% at 30 legs. On union ask_band the same rule gives -29.7%, -33.9% and -42.5%. Simulated parlays within a date overlap heavily, so these EVs are diagnostic only and were not eligible for promotion.

## Multiple testing

- Ledger rows: 3,006, covering every tested version, including proxy reproductions, sensitivity cost models, diagnostics, and parlay rows.
- Promotion family: 327 eligible hypotheses (real Kalshi ask, n >= 100, base cost model, with a p-value). p is the more conservative of the game-clustered and date-clustered p-values.
- BH q <= 0.05 and Bonferroni across m = 327: 0 promoted.
- Small-n real-ask pockets with high ROI exist, for example NBA legs_all logged cal_use NO-side edge EV>0.04: +20.9%, n=35. They are below n=100, are not hgb_s, and are not eligible.

## Files

- `summary.md`, `summary.json`
- `multiple_testing_ledger.csv`, `multiple_testing_ledger.jsonl`
- `shards/000` .. `shards/011` (rows.csv, scores.csv, parlays.csv, result.json)
- Raw waves: `batch_raw/`, `batch_retry/`, `batch_retry2/`
- Code: `research/agent37_fleet/jobs/afl3_worker.py`, `afl3_build_inputs.py`, `afl3_aggregate.py`, manifests `afl3_manifest.json`, `afl3_retry_manifest.json`, `afl3_retry2_manifest.json`
