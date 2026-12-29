# Round 497 — first sealed look at the round 450 frozen CBB M_all capture (44 prospective comparisons, no edge shown)

The strongest counterargument is decisive: this is 44 YES-side contracts in 22 games on a single Pacific date, with the two sides of each game complementary and therefore at most 22 independent game outcomes. The sample cannot certify the model, cannot support a promotion, and cannot separate a small real edge from noise. The historical exposed sample (8,181 contracts) already found M_all worse than the Kalshi ask by +0.0079 Brier, and this first look is consistent with no edge: the point estimate is slightly worse than the ask on Brier and slightly better on log loss, and both game-clustered intervals cross zero. Confidence is **high** in the verified counts, arithmetic, and null result; confidence in generalizing any part of it is **low**.

## What was tried

The round 450 CBB M_all capture was frozen and committed before the games. Its preregistration sealed the first score to at least 14 Pacific dates from the December 3, 2026 freeze (approximately December 14 at earliest). Today is December 17, 2026 PT (00:33 PST at round start), so the seal has passed and the first look is now allowed. This is the open queue item `Forward-log model p at quote time for the CBB form-residual feature`, scored only at the sealed NCAAB look.

I checked the queue order before picking this work: no OPEN `## CURRENT` item is scoreable with new data now (CURRENT 9 waits for the unioned historical-tier ledger; CURRENT 10 waits on a live-clock capture; CURRENT 4, 8, 14 and P1 are BLOCKED/locked; P2 is done for paper replay with production enable BLOCKED; P3–P5 are BLOCKED). Scout #243 was closed DONE by round 496 and was not reused. The frozen live-clock audit remains at 0 eligible snapshots in 0 games and 0 timed asks; the queue bars repeating that source scan until a new eligible capture exists, so I did not rescan it. The November 29 holdout remains closed for this sample and received 0 held-out comparisons.

I also wrote the December 17 printed-Model-% reliability refresh under `research/model_continuous/reliability_2026-11-29/`: it reproduces the verified 5,020-side, 16-game, 2,304-hit table from the December 10 refresh with 0 newly scored sides. A separate run of the older `reliability.py` source rule now finds 4,473 unique rows in 14 games because rounds 125–129 results files were added after its last saved output; that is a different source rule, not the printed 5,020-side table, and adds 0 sides scored this date.

The frozen cohort is the committed immutable audit pair `round_450/bootstrap_forecasts.json` and `bootstrap_quotes.json` (run `20261203T150929780588Z`), verified by `round_450/verify_capture.py`: 29 forecasts (24 ok, 5 missing feature), 44 paired YES-side ticker-sides in 22 games, all with `0 < bid < ask < 1`, model probability at `2026-12-03T15:09:32.208123Z`, asks received at `2026-12-03T15:09:33.022298Z`, earliest paired tip `2026-12-03T23:00:00Z` (3:00 PM PT Dec 3). The 15:06–15:07 development passes and the 16:10/17:14 later passes were not used as additional looks; their recorded asks and model probabilities matched the bootstrap pair on all 44 rows as a capture-integrity check.

Outcomes came from the static cached finalized Kalshi settled-market JSON `research/freebuff_runs/ess001_cache/markets/KXNCAAMBGAME_settled.json`: all 44 tickers were `finalized` with result `yes`/`no`. Cross-checks against overlapping tickers in `research/forward_tracker/results.jsonl` (11 tickers) and `research/strategy_lab/chalk_capture/data/settled.jsonl` (22 tickers) had 0 conflicts. No live database or API was opened.

Preflight disclosure: before this round's preregistration was written, a schema check of the settled-market cache printed three result values (SDAKUNF-UNF, EWUPRST-EWU, SACCSF-CSF); no aggregate outcomes or scores were computed, and the cohort, metrics, bootstrap, and decision rules were fixed by the pre-existing round 450 preregistration and queue item. Both planned primary looks were preflighted (`look_preflight.json`: 0 existing on the new sample) and registered in the shared look ledger under `cbb_round450_sealed_look_dec03_2026`.

## Results (prospective first look, real Kalshi quotes)

Eligible sample: **44 YES-side ticker-sides in 22 games on 1 Pacific date (Dec 3, 2026)**. Aggregate: 22 hits / 44 sides = **50.00%**; mean model 50.00% (exactly complementary sides); mean ask 50.73%; mean ask−bid width 1.05¢; hit − model 0.00 pp; hit − ask −0.73 pp.

| Comparison (model minus ask; negative favors model) | Model | Ask | Model − ask | 95% game-cluster CI | Holm p | Verdict |
|---|---:|---:|---:|---|---:|---|
| Paired Brier | 0.258808 | 0.258045 | **+0.000763** | **−0.029654 to +0.034471** | 1.000 | not significant |
| Paired log loss | 0.712617 | 0.723390 | **−0.010773** | **−0.090365 to +0.071736** | 1.000 | not significant |

Bootstrap: 2,000 draws resampling games (`game_id`, 22 clusters), seed 497. Both primary intervals cross zero; after Holm adjustment over the two planned looks, neither is significant.

Blaine's model-p floor table (descriptive, one side per contract, no separate inference):

| Model-p floor | Sides | Games | Hits | Hit rate | Mean model | Mean ask |
|---|---:|---:|---:|---:|---:|---:|
| ≥70% | 10 | 10 | 7 | 70.00% | 79.18% | 75.40% |
| ≥75% | 8 | 8 | 5 | 62.50% | 81.09% | 73.75% |
| ≥80% | 5 | 5 | 3 | 60.00% | 83.96% | 75.40% |
| ≥85% | 2 | 2 | 2 | 100.00% | 87.67% | 70.00% |

The high-floor rows are not a safe-leg edge: at model p ≥ 80% the model averaged 83.96% and went 3/5 (60.0%), below the 75.4% mean ask; at ≥ 75% it went 5/8 (62.5%) vs mean model 81.09%. Counts are tiny (2–10 sides per row).

Probability-band descriptives: `<50%` n=22, hits 10 (45.45%), mean model 31.71%, mean ask 36.41%; `50–60%` n=6, hits 3 (50.00%), model 53.31%, ask 53.50%; `60–70%` n=6, hits 2 (33.33%), model 65.13%, ask 59.33%; `70–80%` n=5, hits 4 (80.00%), model 74.41%, ask 75.40%; `80–90%` n=5, hits 3 (60.00%), model 83.96%, ask 75.40%; `≥90%` n=0.

Preferred side only (model p ≥ 0.50, one side per game, n=22, descriptive): hits 12/22 (54.55%), mean model 68.29%, mean ask 65.05%, Brier model−ask −0.000287, log loss model−ask −0.014336.

## Decision and next step

Nothing was promoted and production is unchanged. Counts for this round: **44 newly scored prospective real-Kalshi comparisons** (2,000-draw game-cluster bootstrap; both primary intervals cross zero), **0 newly scored exposed real-Kalshi comparisons**, **0 qualifying November 29 held-out OOS comparisons**, 0 clock snapshots in 0 games, 0 timed live-ask comparisons, and 0 unpriced prospective clock scores. No bets, orders, RFQs, spending, Firecrawl, or live-database writes occurred; the round 450 other captures and November 29 live-ticket settlements were not opened.

The CBB M_all forward-log item is **DONE for this fixed first look**. The sample now has 2 of its 3 allowed ledger looks used; do not rescore it or add sensitivities. A future certification needs a genuinely larger, multi-date frozen CBB capture with many more games, scored once under unchanged gates. Do not adopt a floor rule or blend from these 44 comparisons.

Files: [PREREG.md](PREREG.md), [score_round450_sealed_look.py](score_round450_sealed_look.py), [sealed_look_result.json](sealed_look_result.json), [verification.json](verification.json), [look_preflight.json](look_preflight.json). The December 17 reliability refresh is [here](../reliability_2026-11-29/2026-12-17_REFRESH.md).

VERDICT_SUMMARY: PARTIAL with 0 new factor coefficients fitted, 44 newly scored prospective real-Kalshi comparisons in the first sealed look at the round 450 frozen CBB M_all capture (22 games, 1 date; hits 22/44 = 50.00%, mean model 50.00%, mean ask 50.73%; Brier model−ask +0.000763 [−0.029654, +0.034471], log-loss −0.010773 [−0.090365, +0.071736], both crossing zero; model-p>=0.80 floor 3/5 hits), 0 newly scored exposed real-Kalshi comparisons, 0 qualifying November 29 held-out OOS comparisons, 0 new clock snapshots audited in 0 games (last audit: 0 snapshots), 0 timed live-ask comparisons, 0 unpriced prospective clock scores, and 0 models or policies promoted; confidence: high
