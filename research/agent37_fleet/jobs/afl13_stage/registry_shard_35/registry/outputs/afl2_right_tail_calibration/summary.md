# AFL-2 right-tail and calibration sweep

Research only. Core 6 sports only. NCAAB is shadow-only. No protected live databases were opened. No bets were placed.

## Batch

- Main batch: bfcf968852f149758eb3e5982cda2fec, 44 shards, 4 GB each, parallel 39 so the launch fit beside the remaining AFL-1 sandboxes (11 sandboxes / 44 GB reserved at admission). Runtime 797 s. Estimated cost $0.05345. All 44 sandbox jobs exited 0 and were deleted.
- First pass left 16 shards with worker errors: track A shards 0-5, 7-9, 11 (isotonic predict failed on NaN model_p) and NHL shards 18-23 (merge suffix collision on eng_x). Those 16 were rerun after fixes.
- Retry batch: 761d944884424d1bbf6c79533b21599c, 16 shards, 4 GB, parallel 16. Runtime 620 s. Estimated cost $0.01961. All deleted.
- Final shard status: 44/44 ok.
- Combined estimated cost: about $0.073.
- Balance after completion: $55.873165. active_count: 0. Auto top-up off.

## Promotion bar

Promotion requires a 2026-27 forward holdout, game-clustered and date-clustered t-stat >= 3.0, positive effect, Benjamini-Hochberg q <= 0.05 and Bonferroni across the 901 candidates that had a forward p-value, and not NCAAB shadow.

Recorded game-id overlap across walk-forward folds and between train and forward: 0.

Promoted after caveats: 0.

A mechanical screen that ignored metric caveats flagged 12 non-shadow rows and 65 NCAAB shadow rows. None of the 12 survive the caveats below.

## Track A — calibration (shards 0-17)

Segments: *PROT/floor YES, NO ceilings, and 0.80-0.95+ bands. Sweeps: ask-shrinkage alpha 0 to 1 step 0.05, temperature grid, Platt, beta, isotonic, ask caps, and model-minus-ask gates.

Forward overconfidence that is visible but not a promoted fix:

- NBA floor/PROT YES, forward ask 0.90-0.95: n=1255, hit 0.873 vs mean ask 0.921, gap -4.8 pts, clustered t -3.45. Model 0.95+ on the same segment: n=191, hit 0.995 vs mean model 0.964, gap +3.0 pts, t +4.63 (underconfident, not overconfident).
- NBA bands, forward ask 0.90-0.95: n=3374, hit 0.901 vs ask 0.923, gap -2.2 pts, t -3.31.
- NBA NO ceilings, forward ask 0.95+: n=645, hit 0.930 vs ask 0.969, gap -3.9 pts, t -2.14 (same direction, below |t|=3).
- NFL PROT/floor YES forward is small: scored n=73, only 4 games and 2 dates. Hit 0.671 vs mean model 0.855. Calibrators did not clear the bar.
- NHL has no *PROT market. Floor YES proxy forward n=56. No calibrator cleared t>=3.
- NCAAF has no ask and no side. Floor/NO proxies use rg and model_p. Best forward Brier improvements have t < 1.5.
- MLB walk-forward legs have no ask and no 2026-27 season (latest holdout is 2025). Not eligible for 2026-27 promotion. Band gaps on the 2025 holdout are about 0.

Best forward Brier improvement by non-shadow shard stayed below t=3, except a numerical artifact: NFL shard 3 temp_1.00 had Brier improvement 5e-18 and t_game 3.08 with date t missing. That is not a real improvement.

NCAAB shadow: shrinking toward the ask (best alpha 0.10) improved forward Brier by about 0.009-0.011 with t about 6.7-7.6, and those rows passed BH and Bonferroni. Shadow-only, so not promoted. NCAAB forward ask bands are overconfident, especially 0.95+: bands segment n=8713, hit 0.955 vs ask 0.979, gap -2.4 pts, t -7.34.

## Track B — extreme tail-total NO (shards 18-31)

NHL (CLA-084 feat.jsonl, g_hist.jsonl, g_2026.jsonl, fs_nhl_dataset.parquet):

- No ask on these game files. Ask caps 90-94 cents were not applied and were not fabricated.
- Walk-forward model probabilities from wf_lr.jsonl did not attach on the 2026 forward rows, so the forward statistic is hit minus a fixed 0.90 reference, not hit minus ask and not hit minus model.
- 2026 forward, NO 9.5 all games: n=600, hit 0.923, t 2.15 vs 0.90. Does not clear.
- 2026 forward, NO 10.5 all games: n=600, hit 0.942, t 4.35 vs 0.90, BH and Bonferroni pass. Descriptive only because the reference is not a price.
- 2026 forward, NO 10.5 and pull_secs below median: n=66, hit 0.985, t 5.35 vs 0.90, BH and Bonferroni pass. Same caveat, and the subset is small.
- Same-night bust dispersion for NO 9.5 all games: OOS 2025 ratio 0.98, forward 2026 ratio 1.10. Near 1, consistent with same-night independence.

NBA / NCAAB-shadow (CLA-085):

- No ask. Metric is hit minus model p.
- Stored offsets are k=20, 25, 30, 35. Spec range close+25 to close+42 is only partly present; 40 and 42 are absent.
- NBA forward fold starts 2026-12-16. Several k=30/k=35 filters hit 100% on 24-30 games, with t-stats 90-130. Those t-stats are degenerate (zero outcome variance) and are not promotions.
- NBA k=20 garbage-time below median: n=27, hit 0.963, hit-minus-model +9.1 pts, t 2.47. Does not clear.

NFL / MLB (CLA-086):

- No ask.
- NFL classes are line-relative TC offsets, not absolute 55.5-65.5 quotes.
- Best NFL forward 2026: TC28 and close total <= 45, n=128, hit 0.992, hit-minus-model +2.2 pts, t 2.83. BH pass, Bonferroni fail, t < 3.
- MLB latest holdout is 2025, not 2026-27. Best: R09 and temperature <= 60, n=197, hit 0.990, t 3.60, BH pass, Bonferroni fail, and not a 2026-27 forward holdout.

## Track C — right-tail breakouts and NO-ceiling vetoes (shards 32-43)

co_star_out_prev is absent on every staged file. It was skipped and recorded. No crash.

- NBA YES extreme alt-dist breakout: forward n=324, hit 0.886, hit-minus-ask +3.8 pts, t 2.03. Does not clear.
- NBA NO-ceiling veto, extreme alt-dist: veto n=133, ask-minus-hit +3.7 pts, t 1.00. Does not clear.
- NHL NO-ceiling veto, high l10 side rate: n=453, ask-minus-hit +3.3 pts, t 1.08. Does not clear.
- NCAAB shadow NO-ceiling veto_all: n=19289, ask-minus-hit +1.9 pts, t 4.08, BH and Bonferroni pass. This flags the whole NO-ceiling set, so it is not a selective veto, and NCAAB is shadow-only.
- NCAAF track C only has alt_dist among the requested feature columns. No candidate cleared.
- MLB track C has no 2026-27 forward rows and no usage/availability columns.

## Missing data

- co_star_out_prev: absent everywhere staged.
- NHL tail-total asks: absent. Ask caps 90-94 cents not evaluated.
- NBA/NCAAB/NFL/MLB CLA tail legs: no ask.
- MLB 2026-27 forward: absent.
- *PROT markets: present for NBA and NFL in legs_all.jsonl only. Other sports use floor-YES proxies, labeled as such.
- Line-relative offsets 40 and 42: absent from CLA-085 legs.

## Files

- Per-shard results: outputs/afl2_right_tail_calibration/000 through 043 /output/result.json
- Failed first-pass copies for retried shards: result_failed_attempt.json
- Candidate table: candidates.json
- Summary: summary.json, summary.md
- Runner summaries: runner_summary_main.json, runner_summary_retry.json
